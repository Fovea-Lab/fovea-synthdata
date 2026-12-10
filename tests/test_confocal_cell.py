"""Known-answer and negative controls for whole-cell confocal recovery."""

import csv
import json
from xml.etree import ElementTree

import numpy as np
import pytest
import tifffile
from typer.testing import CliRunner

from synthdata import sdk
from synthdata.cli import app


@pytest.fixture(scope="module")
def dataset(tmp_path_factory):
    design = sdk.load_preset("confocal_cell/small")
    out = tmp_path_factory.mktemp("whole-cell") / "dataset"
    manifest = sdk.generate(design, out)
    return design, out, manifest


def _metadata(path):
    with tifffile.TiffFile(path) as file:
        series = file.series[0]
        pixels = ElementTree.fromstring(file.ome_metadata).find(".//{*}Pixels")
        assert series.axes == "CZYX"
        for axis, pitch in zip("XYZ", (0.1, 0.1, 0.2), strict=True):
            assert pixels.attrib[f"PhysicalSize{axis}Unit"] == "µm"
            assert float(pixels.attrib[f"PhysicalSize{axis}"]) == pitch
        return tuple(channel.get("Name") for channel in pixels.findall("{*}Channel")), series.asarray()


def test_confocal_cell_catalog_formats_and_determinism(dataset, tmp_path):
    design, out, manifest = dataset
    detail = sdk.describe_generator("confocal_cell")
    assert detail["default_writer"] == "ome_tiff" and "check" in detail["capabilities"]
    assert sdk.catalog(q="confocal single cell")[0]["name"] == "confocal_cell"
    preview = sdk.preview(design, tile=72)
    assert preview.mode == "RGB" and preview.width == 216
    progressed = []
    repeat = sdk.generate(design, tmp_path / "repeat", workers=2, progress=lambda *step: progressed.append(step))
    assert repeat.files == manifest.files
    assert progressed == [(1, 1)]

    channels, image = _metadata(out / "images/cell.ome.tif")
    assert channels == ("F-actin", "Myosin II")
    assert image.shape == (2, 41, 400, 400) and image.dtype == np.uint16

    labels, truth = _metadata(out / "truth/labels.ome.tif")
    assert labels == ("Cell", "Actin cortex", "Actin bundle ID", "Myosin focus ID")
    assert truth.shape == (4, 41, 400, 400) and truth.dtype == np.uint8
    assert np.unique(truth[2]).tolist() == list(range(7))
    assert np.unique(truth[3]).tolist() == list(range(24))
    assert not np.any((truth[1:] > 0) & (truth[0] == 0))


def test_image_only_recovery_distinguishes_bundles_at_the_same_xy(dataset, tmp_path):
    _, out, _ = dataset
    image_path = out / "images/cell.ome.tif"
    isolated_image = tmp_path / image_path.name
    isolated_image.symlink_to(image_path)
    from synthdata.generators.confocal_cell.check import recover

    traces, centers, associated = recover(isolated_image)
    assert len(traces) == 6 and len(centers) == 23
    assert associated.count(None) == 3
    with (out / "truth/myosin_foci.csv").open(newline="") as stream:
        truth = {int(row["focus_id"]): row for row in csv.DictReader(stream)}
    xyz = np.array([[float(truth[i][f"{axis}_um"]) for axis in "xyz"] for i in (19, 20)])
    assert np.linalg.norm(xyz[0, :2] - xyz[1, :2]) < 0.03
    assert abs(xyz[0, 2] - xyz[1, 2]) > 3.4

    report = sdk.check(out, write=False)
    assert report.passed and not (out / "check").exists()
    actin, foci, assignment = (item.detail for item in report.stage2)
    assert actin["matched"] == 6 and min(row["coverage"] for row in actin["bundles"]) >= 0.90
    assert foci["matched"] == 23 and foci["rmse_um"] < 0.04
    by_id = {row["focus_id"]: row for row in assignment["foci"]}
    assert [by_id[i]["recovered_bundle_id"] for i in (19, 20)] == [3, 6]
    assert assignment["correct"] == 23


def test_cli_rejects_axially_shifted_myosin_with_unchanged_detection_count(dataset, tmp_path):
    _, original, _ = dataset
    out = tmp_path / "shifted"
    (out / "images").mkdir(parents=True)
    (out / "truth").symlink_to(original / "truth", target_is_directory=True)
    (out / "manifest.json").symlink_to(original / "manifest.json")
    _, image = _metadata(original / "images/cell.ome.tif")
    image[1] = np.roll(image[1], 5, axis=0)  # 1 µm axial shift; every focus stays within the volume.
    metadata = {"axes": "CZYX", "Channel": {"Name": ["F-actin", "Myosin II"]}}
    for axis, spacing in zip("XYZ", (0.1, 0.1, 0.2), strict=True):
        metadata[f"PhysicalSize{axis}"] = spacing
        metadata[f"PhysicalSize{axis}Unit"] = "µm"
    tifffile.imwrite(out / "images/cell.ome.tif", image, ome=True, photometric="minisblack", metadata=metadata)
    result = CliRunner().invoke(app, ["check", str(out)])
    assert result.exit_code == 1, result.output
    report = json.loads((out / "check/report.json").read_text())
    actin, foci, assignment = report["stage2"]
    assert report["passed"] is False and actin["passed"]
    assert foci["detail"]["detected"] == 23 and foci["detail"]["matched"] == 0
    assert assignment["detail"]["correct"] == 0


def test_scoring_rejects_swapped_associations_at_the_xy_crossing(dataset, tmp_path):
    _, original, _ = dataset
    (tmp_path / "images").symlink_to(original / "images", target_is_directory=True)
    (tmp_path / "manifest.json").symlink_to(original / "manifest.json")
    (tmp_path / "truth").mkdir()
    (tmp_path / "truth/actin_centerlines.csv").symlink_to(original / "truth/actin_centerlines.csv")
    with (original / "truth/myosin_foci.csv").open(newline="") as stream:
        fields = csv.DictReader(stream)
        rows = list(fields)
    with (tmp_path / "truth/myosin_foci.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields.fieldnames)
        writer.writeheader()
        for row in rows:
            if row["focus_id"] in {"19", "20"}:
                row["bundle_id"] = {"3": "6", "6": "3"}[row["bundle_id"]]
            writer.writerow(row)

    report = sdk.check(tmp_path, write=False)
    actin, foci, assignment = report.stage2
    assert actin.passed and foci.passed
    assert not assignment.passed and assignment.detail["correct"] == 21
