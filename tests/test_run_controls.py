"""Exercise run controls at deterministic boundaries between rendered images."""

import time
from threading import Event
from uuid import uuid4

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("filelock")
from fastapi.testclient import TestClient

from synthdata import sdk
from synthdata.core.generator import prepare_output
from synthdata.core.provenance import write_manifest
from synthdata.http_api import create_app
from synthdata.service import QueueFull, RunService


def wait_for_status(read_status, expected):
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        status = read_status()
        if status["status"] == expected:
            return status
        time.sleep(0.01)
    pytest.fail(f"Expected {expected}, last status was {status}")


def finish(dataset):
    return write_manifest(dataset, generator="particle_plate", generator_version="1", seed=1,
                          design_yaml="{}", writer="tiff")


@pytest.mark.parametrize("action", ["resume", "cancel"])
def test_http_controls_stop_at_image_boundary(tmp_path, monkeypatch, action):
    first_image, allow_checkpoint, second_image = Event(), Event(), Event()

    def render(model, out, *, progress, **kwargs):
        prepare_output(out, overwrite=False)
        (out / "first.image").touch()
        first_image.set()
        assert allow_checkpoint.wait(10)
        progress(1, 2)
        (out / "second.image").touch()
        second_image.set()
        progress(2, 2)
        return finish(out)

    monkeypatch.setattr(sdk, "generate", render)
    with TestClient(create_app(tmp_path)) as client:
        design = sdk.load_preset("particle_plate/small")
        response = client.post("/runs", json={"design": design})
        assert response.status_code == 202
        run_id = response.json()["id"]
        url = f"/runs/{run_id}"
        try:
            assert first_image.wait(10)
            reply = client.post(url + "/pause")
            assert reply.status_code == 200
            assert reply.json()["status"] == "pausing"
            allow_checkpoint.set()
            paused = wait_for_status(lambda: client.get(url).json(), "paused")
            assert paused["progress"] == {"completed": 1, "total": 2}
            assert client.post(url + "/pause").json()["status"] == "paused"
            assert not second_image.wait(0.1)
            assert client.get(url + "/artifacts/first.image").status_code == 409
            reply = client.post(f"{url}/{action}")
            assert reply.status_code == 200
            terminal = "succeeded" if action == "resume" else "cancelled"
            result = wait_for_status(lambda: client.get(url).json(), terminal)
            assert second_image.is_set() == (action == "resume")
            if action == "resume":
                assert client.get(url + "/artifacts/second.image").status_code == 200
            else:
                assert not (tmp_path / run_id / "dataset").exists()
                assert not list((tmp_path / run_id).rglob("first.image"))
            assert client.post(url + "/cancel").json() == result
        finally:
            allow_checkpoint.set()
            client.post(url + "/cancel")
    with TestClient(create_app(tmp_path)) as restarted:
        assert restarted.get(url).json() == result
        assert restarted.post(f"/runs/{uuid4().hex}/pause").status_code == 404


def test_cancel_queued_releases_capacity_while_worker_is_busy(tmp_path, monkeypatch):
    entered, finish_render = Event(), Event()
    rendered = []

    def render(model, out, **kwargs):
        rendered.append(out.parent.name)
        prepare_output(out, overwrite=False)
        entered.set()
        assert finish_render.wait(10)
        return finish(out)

    monkeypatch.setattr(sdk, "generate", render)
    service = RunService(tmp_path, capacity=2)
    design = sdk.load_preset("particle_plate/small")
    try:
        first = service.submit(design)["id"]
        assert entered.wait(10)
        queued = service.submit(design)["id"]
        with pytest.raises(QueueFull):
            service.submit(design)
        assert service.control(queued, "cancel")["status"] == "cancelled"
        replacement = service.submit(design)["id"]
        assert service.status(first)["status"] == "running"
        assert service.status(replacement)["status"] == "queued"
        assert rendered == [first]
    finally:
        finish_render.set()
        service.close()
    assert rendered == [first, replacement]
    assert service.status(first)["status"] == service.status(replacement)["status"] == "succeeded"
    assert not (tmp_path / queued / "dataset").exists()


def test_controls_preserve_legacy_terminal_runs(tmp_path):
    completed, failed = tmp_path / uuid4().hex, tmp_path / uuid4().hex
    prepare_output(completed / "dataset", overwrite=False)
    finish(completed / "dataset")
    failed.mkdir()
    (failed / "error").write_text("original failure")
    service = RunService(tmp_path)
    try:
        for run, status in ((completed, "succeeded"), (failed, "failed")):
            original = service.status(run.name)
            assert original["status"] == status
            for action in ("pause", "resume", "cancel"):
                assert service.control(run.name, action) == original
    finally:
        service.close()
