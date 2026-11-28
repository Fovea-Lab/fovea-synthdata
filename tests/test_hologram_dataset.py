"""Check the movie and answer-key contract exposed by the catalog."""

import csv
import json

import pytest

from synthdata import sdk


def test_single_blank_exposure_has_units_and_an_empty_answer_key(tmp_path):
    np = pytest.importorskip("numpy")
    tifffile = pytest.importorskip("tifffile")
    pytest.importorskip("pylorenzmie")
    design = dict(generator="hologram", frames=1, width_px=48, height_px=24, sampling="magnification",
                  sensor_pixel_um=6, magnification=30, populations=[], blank_electrons=500,
                  shot_noise=False, read_noise_electrons=0, offset_adu=20)
    manifest = sdk.generate(design, tmp_path / "blank")
    folder = tmp_path / "blank"
    with tifffile.TiffFile(folder / "movie.tif") as movie:
        assert movie.series[0].shape == (1, 24, 48)
        assert movie.series[0].axes == "TYX"
        assert np.all(movie.pages[0].asarray() == 520)
    with (folder / "truth/particles.csv").open() as stream:
        rows = csv.DictReader(stream)
        assert "diameter_um" in rows.fieldnames and not list(rows)
    public = json.loads((folder / "calibration.json").read_text())
    assert public["pixel_size_um"] == .2 and public["fov_xy_um"] == pytest.approx([9.6, 4.8])
    assert manifest.extra["n_tracks"] == 0
    other = sdk.generate({**design, "populations": [{"material": "test", "count": 2}]}, tmp_path / "populated")
    assert other.files["calibration.json"] == manifest.files["calibration.json"]


def test_sparse_supplied_trajectories_keep_frame_index_and_identity(tmp_path):
    tifffile = pytest.importorskip("tifffile")
    pytest.importorskip("pylorenzmie")
    point = dict(track_id=13, material="reference", shape="sphere", x_um=3, y_um=3,
                 z_um=5, diameter_um=1.2, refractive_index=1.45)
    design = dict(generator="hologram", frames=3, fps=10, width_px=24, height_px=24,
                  shot_noise=False, read_noise_electrons=0,
                  trajectories=[dict(point, frame=0), dict(point, frame=2, x_um=5)])
    manifest = sdk.generate(design, tmp_path)
    with (tmp_path / "truth/particles.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    assert [(r["track_id"], float(r["time_s"])) for r in rows] == [("13", 0), ("13", .2)]
    assert all(r["diffusion_um2_s"] == "" for r in rows)
    with tifffile.TiffFile(tmp_path / "movie.tif") as movie:
        assert movie.pages[1].asarray().min() == movie.pages[1].asarray().max()
        assert movie.pages[0].asarray().min() < movie.pages[0].asarray().max()
    assert "extension" not in manifest.extra
