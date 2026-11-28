"""Hologram continuation through the SDK and the generator controller."""

import csv
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import time
from threading import Event
from uuid import uuid4

import numpy as np
import pytest

from synthdata import sdk
from synthdata.core import registry
from synthdata.core.provenance import hash_tree, sha256_file


SMALL = {"generator": "hologram", "frames": 2, "height_px": 16, "width_px": 16,
         "populations": [{"material": "oil", "count": 2}]}


def test_sdk_continues_from_preserved_parent_once(tmp_path, monkeypatch):
    tifffile = pytest.importorskip("tifffile")
    pytest.importorskip("filelock")
    parent, child, full = (tmp_path / name for name in ("parent", "child", "full"))
    sdk.generate(SMALL, parent)
    sdk.generate({**SMALL, "frames": 5}, full)
    source_files = hash_tree(parent)
    source_manifest = sha256_file(parent / "manifest.json")
    gen = type(registry.get("hologram"))
    original = gen.generate
    rendered = []
    from synthdata.generators.hologram import generator
    original_frames = generator.iter_frames
    first_rendered = []

    def frames(design, *, start_frame):
        first_rendered.append(start_frame)
        yield from original_frames(design, start_frame=start_frame)

    def counted(self, *args, **kwargs):
        rendered.append(kwargs["parent"])
        return original(self, *args, **kwargs)

    monkeypatch.setattr(gen, "generate", counted)
    monkeypatch.setattr(generator, "iter_frames", frames)
    with ThreadPoolExecutor(max_workers=2) as pool:
        manifests = list(pool.map(lambda _: sdk.extend_hologram(parent, 5, child), range(2)))
    assert rendered == [parent]
    assert first_rendered == [SMALL["frames"]]
    assert manifests[0] == manifests[1]
    assert manifests[0].extra["parent_manifest_sha256"] == source_manifest
    assert hash_tree(parent) == source_files
    assert sha256_file(parent / "manifest.json") == source_manifest
    np.testing.assert_array_equal(tifffile.imread(child / "movie.tif"), tifffile.imread(full / "movie.tif"))
    np.testing.assert_array_equal(tifffile.imread(child / "movie.tif")[:2], tifffile.imread(parent / "movie.tif"))
    truth = Path("truth/particles.csv")
    assert (full / truth).read_bytes() == (child / truth).read_bytes()
    with (child / truth).open() as stream:
        assert len(list(csv.DictReader(stream))) == 10
    with pytest.raises(ValueError, match="exceed"):
        sdk.extend_hologram(parent, 2, child)
    with pytest.raises(ValueError, match="different completed"):
        sdk.extend_hologram(parent, 4, child)
    with pytest.raises(ValueError, match="separate"):
        sdk.extend_hologram(parent, 4, parent / "child")


def test_http_reuses_child_across_servers_and_restart(tmp_path):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from synthdata.http_api import create_app

    def finish(client, run_id):
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            state = client.get(f"/runs/{run_id}").json()
            if state["status"] in {"succeeded", "cancelled", "failed"}:
                assert state["status"] == "succeeded", state
                return state
            time.sleep(.015)
        pytest.fail("hologram generation timed out")

    with TestClient(create_app(tmp_path)) as first, TestClient(create_app(tmp_path)) as second:
        parent = first.post("/runs", json={"design": SMALL}).json()["id"]
        ready = finish(first, parent)
        assert ready["extension"] == {"frames": 2, "fps": 15.0}
        path = f"/runs/{parent}/extend"
        assert first.post(path, json={"target_frames": 1}).status_code == 422
        assert first.post(path, json={"target_frames": "4"}).status_code == 422
        with ThreadPoolExecutor(max_workers=2) as pool:
            replies = list(pool.map(lambda client: client.post(path, json={"target_frames": 4}), (first, second)))
        assert [r.status_code for r in replies] == [202, 202]
        child = replies[0].json()["id"]
        assert child != parent and replies[1].json()["id"] == child
        assert finish(second, child)["extension"]["frames"] == 4
        assert first.get(f"/runs/{parent}").json() == ready
    with TestClient(create_app(tmp_path)) as restarted:
        state = restarted.post(path, json={"target_frames": 4}).json()
        assert state["status"] == "succeeded" and state["id"] == child


def test_extension_requires_generated_population(tmp_path):
    from synthdata.generators.hologram.continuation import extension_design
    root = tmp_path / "imported"
    design = {**SMALL, "populations": [], "trajectories": [{
        "frame": 0, "track_id": 1, "material": "oil", "x_um": 5, "y_um": 5,
        "z_um": 5, "diameter_um": 1.5, "refractive_index": 1.41}]}
    manifest = sdk.generate(design, root)
    assert "extension" not in manifest.extra
    with pytest.raises(ValueError, match="supplied trajectories"):
        extension_design(root, 4)


def test_interrupted_extension_can_retry_without_a_partial_dataset(tmp_path):
    parent, child = tmp_path / "parent", tmp_path / "child"
    sdk.generate(SMALL, parent)
    before = hash_tree(parent)

    def stop_at_new_frame(done, total):
        if done > SMALL["frames"]:
            raise InterruptedError("stopped while writing an additional exposure")

    with pytest.raises(InterruptedError):
        sdk.extend_hologram(parent, 4, child, progress=stop_at_new_frame)
    assert not child.exists()
    assert hash_tree(parent) == before
    assert sdk.extend_hologram(parent, 4, child).extra["n_frames"] == 4


@pytest.mark.parametrize("outcome", ["failed", "cancelled"])
def test_server_retries_a_failed_or_cancelled_child(tmp_path, monkeypatch, outcome):
    from synthdata.service import RunService

    parent_id = uuid4().hex
    sdk.generate(SMALL, tmp_path / parent_id / "dataset")
    entered, proceed = Event(), Event()
    original_extend = sdk.extend_hologram

    def hold(*args, **kwargs):
        entered.set()
        assert proceed.wait(10)
        if outcome == "failed":
            raise ValueError("simulated worker failure")
        return original_extend(*args, **kwargs)

    service = RunService(tmp_path)
    try:
        monkeypatch.setattr(sdk, "extend_hologram", hold)
        first = service.extend_hologram(parent_id, 4)["id"]
        assert entered.wait(10)
        if outcome == "cancelled":
            service.control(first, "cancel")
        proceed.set()
        deadline = time.monotonic() + 10
        while service.status(first)["status"] != outcome and time.monotonic() < deadline:
            time.sleep(.01)
        assert service.status(first)["status"] == outcome
        assert not (tmp_path / first / "dataset").exists()
        monkeypatch.setattr(sdk, "extend_hologram", original_extend)
        retry = service.extend_hologram(parent_id, 4)["id"]
        assert retry != first
        assert service.extend_hologram(parent_id, 4)["id"] == retry
    finally:
        proceed.set()
        service.close()
    assert service.status(retry)["status"] == "succeeded"
