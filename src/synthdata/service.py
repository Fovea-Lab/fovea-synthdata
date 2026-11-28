"""Local generation jobs shared by the HTTP and stdio servers."""

from __future__ import annotations

import io
import json
import os
import re
import shutil
from dataclasses import dataclass
from pathlib import Path
from threading import Condition, Event, Thread
from typing import Literal
from uuid import uuid4

from filelock import FileLock, Timeout
from pydantic import BaseModel

from synthdata import sdk
from synthdata.core.generator import SENTINEL
from synthdata.core.provenance import MANIFEST_NAME, read_manifest, sha256_file


class QueueFull(RuntimeError):
    """This server already has the maximum number of outstanding jobs."""


class RunNotReady(RuntimeError):
    """The requested run does not have a completed dataset."""


def validate(design: dict) -> dict:
    model = sdk.validate_design(design)
    return {"valid": True, "design": model.model_dump(mode="json", exclude_none=True)}


def preview_png(design: dict) -> bytes:
    with io.BytesIO() as output:
        sdk.preview(design).save(output, format="PNG")
        return output.getvalue()


class _Cancelled(Exception):
    pass


@dataclass
class _Job:
    run: Path
    design: BaseModel
    writer: str | None
    owner: FileLock
    parent: tuple[Path, str] | None = None


def _set_state(run: Path, state: str) -> None:
    # All writers hold state.lock. Atomic replacement also protects crash recovery.
    temporary = run / "state.tmp"
    temporary.write_text(state, encoding="ascii")
    temporary.replace(run / "state")


class RunService:
    """A single render worker per server. Completed runs survive restarts."""

    def __init__(self, root: Path | None = None, *, capacity: int = 8):
        default = Path.home() / ".local" / "share" / "fovea-synthdata" / "runs"
        self.root = Path(root or os.environ.get("SYNTHDATA_OUTPUT_DIR", default)).expanduser().resolve()
        self.capacity = capacity
        self.queue = Condition()
        self.pending: dict[str, _Job] = {}
        self.active = False
        self.closing = Event()
        self.worker: Thread | None = None

    def close(self) -> None:
        with self.queue:
            self.closing.set()
            self.queue.notify_all()
        if self.worker is not None:
            self.worker.join()

    def submit(self, design: dict, writer: str | None = None) -> dict:
        model = sdk.validate_design(design)
        writers = sdk.describe_generator(model.generator)["writers"]
        if writer is not None and writer not in writers:
            raise ValueError(f"Unknown writer {writer!r}. Available writers: {', '.join(writers)}")
        return self._enqueue(model, writer, uuid4().hex)

    def extend_hologram(self, run_id: str, target_frames: int) -> dict:
        from synthdata.generators.hologram.continuation import extension_design

        run, _ = self._ready(run_id)
        parent = run / "dataset"
        digest = sha256_file(parent / MANIFEST_NAME)
        design = extension_design(parent, target_frames)
        # Separate server processes may handle duplicate clicks or a timed-out
        # request. Publish the intended run ID before enqueueing that request.
        record = run / f"extend-{target_frames}.json"
        with FileLock(run / f"extend-{target_frames}.lock"):
            if record.is_file():
                request = json.loads(record.read_text())
                if request["parent_sha256"] != digest:
                    raise ValueError("the source run changed since its continuation request")
                child_id = request["id"]
                try:
                    existing = self.status(child_id)
                except KeyError:
                    pass  # The owner stopped or the queue was full before admitting this job.
                else:
                    if existing["status"] not in {"failed", "cancelled"}:
                        return existing
                    child_id = uuid4().hex
            else:
                child_id = uuid4().hex
            temporary = record.with_suffix(".tmp")
            temporary.write_text(json.dumps({"id": child_id, "parent_sha256": digest}))
            temporary.replace(record)
            return self._enqueue(design, None, child_id, parent=(parent, digest))

    def _enqueue(self, model: BaseModel, writer: str | None, run_id: str, *,
                 parent: tuple[Path, str] | None = None) -> dict:
        with self.queue:
            if self.closing.is_set():
                raise QueueFull("Generation service is shutting down.")
            # A different server can cancel queued jobs in this storage directory.
            for job in list(self.pending.values()):
                if (job.run / "state").read_text() == "cancelled":
                    self.pending.pop(job.run.name)
                    job.owner.release()
            if len(self.pending) + self.active >= self.capacity:
                raise QueueFull("Generation queue is full. Retry once a run finishes.")
            run = self.root / run_id
            run.mkdir(parents=True, mode=0o700)
            owner = FileLock(run / "worker.lock", thread_local=False)
            owner.acquire()
            try:
                _set_state(run, "queued")
                self.pending[run.name] = _Job(run, model, writer, owner, parent)
                if self.worker is None:
                    self.worker = Thread(target=self._work, name="synthdata", daemon=True)
                    self.worker.start()
                self.queue.notify_all()
            except BaseException:
                self.pending.pop(run.name, None)
                owner.release()
                raise
        return {"id": run.name, "status": "queued"}

    def _next(self) -> _Job | None:
        # Skip paused entries so another queued job can use this worker.
        for job in list(self.pending.values()):
            run = job.run
            with FileLock(run / "state.lock"):
                state = (run / "state").read_text()
                if state == "paused" and not self.closing.is_set():
                    continue
                self.pending.pop(run.name)
                if state in {"cancelled", "paused"}:
                    _set_state(run, "cancelled")
                    job.owner.release()
                    continue
                (run / "running").touch()
                _set_state(run, "running")
                return job
        return None

    def _work(self) -> None:
        while True:
            with self.queue:
                job = self._next()
                if job is None:
                    if self.closing.is_set():
                        return
                    # A resume can arrive from another server process.
                    self.queue.wait(timeout=0.1 if self.pending else None)
                    continue
                self.active = True
            try:
                self._render(job)
            finally:
                with self.queue:
                    self.active = False
                    job.owner.release()
                    self.queue.notify_all()

    def _checkpoint(self, run: Path, progress: tuple[int, int] | None = None) -> None:
        while True:
            with FileLock(run / "state.lock"):
                if progress is not None:
                    completed, total = progress
                    temporary = run / "progress.tmp"
                    temporary.write_text(json.dumps({"completed": completed, "total": total}))
                    temporary.replace(run / "progress.json")
                    progress = None
                state = (run / "state").read_text()
                if state == "cancelling" or (state in {"paused", "pausing"} and self.closing.is_set()):
                    raise _Cancelled()
                if state == "running":
                    return
                if state == "pausing":
                    _set_state(run, "paused")
            self.closing.wait(0.1)

    def _render(self, job: _Job) -> None:
        run = job.run
        # Publish atomically after a final checkpoint, including any late control
        # request received while the generator was writing truth or hashing files.
        partial = run / "partial"
        try:
            self._checkpoint(run)
            def progress(done, total):
                self._checkpoint(run, (done, total))

            if job.parent is None:
                sdk.generate(job.design, partial, writer=job.writer, workers=1, progress=progress)
            else:
                parent, digest = job.parent
                if sha256_file(parent / MANIFEST_NAME) != digest:
                    raise ValueError("the source hologram changed after continuation was queued")
                manifest = sdk.extend_hologram(parent, job.design.frames, partial, workers=1, progress=progress)
                if manifest.extra["parent_manifest_sha256"] != digest:
                    raise ValueError("the source hologram changed while extending its recording")
            while True:
                self._checkpoint(run)
                with FileLock(run / "state.lock"):
                    if (run / "state").read_text() == "running":
                        partial.rename(run / "dataset")
                        _set_state(run, "succeeded")
                        return
        except Exception as exc:
            with FileLock(run / "state.lock"):
                if not isinstance(exc, _Cancelled) and (run / "state").read_text() != "cancelling":
                    self._fail(run, exc)
                    return
                _set_state(run, "cancelling")
            try:
                if partial.exists():
                    shutil.rmtree(partial)
            except OSError as cleanup_error:
                with FileLock(run / "state.lock"):
                    self._fail(run, cleanup_error)
            else:
                with FileLock(run / "state.lock"):
                    _set_state(run, "cancelled")

    @staticmethod
    def _fail(run: Path, exc: Exception) -> None:
        temporary = run / "error.tmp"
        temporary.write_text(f"{type(exc).__name__}: {exc}", encoding="utf-8")
        temporary.replace(run / "error")
        _set_state(run, "failed")

    def _run_dir(self, run_id: str) -> Path:
        if not re.fullmatch(r"[0-9a-f]{32}", run_id):
            raise KeyError("Unknown run")
        run = self.root / run_id
        if run.is_symlink() or not run.is_dir():
            raise KeyError(f"Unknown run {run_id}")
        return run

    @staticmethod
    def _terminal(run: Path) -> dict | None:
        if (run / "error").is_file():
            return {"id": run.name, "status": "failed", "error": (run / "error").read_text(encoding="utf-8")}
        dataset = run / "dataset"
        if (dataset / MANIFEST_NAME).is_file():
            manifest = read_manifest(dataset)
            paths = sorted(path for path in manifest.files if path != SENTINEL)
            if (run / "checked").is_file():
                paths.extend(["check/report.json", "check/report.md"])
            result = {"id": run.name, "status": "succeeded", "artifacts": [MANIFEST_NAME, *paths]}
            if manifest.generator == "hologram" and "extension" in manifest.extra:
                result["extension"] = manifest.extra["extension"]
            return result
        return None

    def _status_locked(self, run: Path) -> dict:
        run_id = run.name
        state_file = run / "state"
        state = state_file.read_text() if state_file.exists() else None
        if state == "cancelled":
            return {"id": run_id, "status": state}
        result = self._terminal(run)
        if result is not None:
            return result
        # A lock also covers queued work. An unlocked unfinished job lost its
        # worker (e.g. on restart). Re-read once under the lock to avoid a race.
        try:
            with FileLock(run / "worker.lock", timeout=0):
                return self._terminal(run) or {
                    "id": run_id, "status": "failed", "error": "Generation was interrupted."
                }
        except Timeout:
            result = {"id": run_id, "status": state or ("running" if (run / "running").is_file() else "queued")}
            progress = run / "progress.json"
            if progress.is_file():
                result["progress"] = json.loads(progress.read_text())
            return result

    def status(self, run_id: str) -> dict:
        run = self._run_dir(run_id)
        with FileLock(run / "state.lock"):
            return self._status_locked(run)

    def control(self, run_id: str, action: Literal["pause", "resume", "cancel"]) -> dict:
        if action not in {"pause", "resume", "cancel"}:
            raise ValueError(f"Unknown run action {action!r}")
        run = self._run_dir(run_id)
        with FileLock(run / "state.lock"):
            result = self._status_locked(run)
            state = result["status"]
            if state in {"succeeded", "failed", "cancelled", "cancelling"}:
                return result
            if not (run / "state").is_file():
                raise RunNotReady("This run's worker predates run controls.")
            started = (run / "running").is_file()
            if action == "cancel":
                state = "cancelling" if started else "cancelled"
            elif action == "pause" and state in {"running", "queued"}:
                state = "pausing" if started else "paused"
            elif action == "resume" and state in {"paused", "pausing"}:
                state = "running" if started else "queued"
            if state != result["status"]:
                _set_state(run, state)
        with self.queue:
            self.queue.notify_all()
        return {**result, "status": state}

    def _ready(self, run_id: str) -> tuple[Path, dict]:
        status = self.status(run_id)
        if status["status"] != "succeeded":
            raise RunNotReady(f"Run {run_id} is {status['status']}")
        return self.root / run_id, status

    def check(self, run_id: str) -> dict:
        run, _ = self._ready(run_id)
        dataset = run / "dataset"
        marker = run / "checked"
        if not marker.is_file():
            try:
                with FileLock(self.root / "check.lock", timeout=0):
                    if not marker.is_file():
                        sdk.check(dataset)
                        marker.touch()
            except Timeout as exc:
                raise QueueFull("Another dataset check is running. Retry once it finishes.") from exc
        return json.loads((dataset / "check" / "report.json").read_text(encoding="utf-8"))

    def artifact(self, run_id: str, path: str) -> Path:
        run, status = self._ready(run_id)
        if path not in status["artifacts"]:
            raise KeyError(f"Unknown artifact {path!r}")
        dataset = run / "dataset"
        file = (dataset / path).resolve()
        if not file.is_relative_to(dataset) or not file.is_file():
            raise KeyError(f"Artifact {path!r} is unavailable")
        return file
