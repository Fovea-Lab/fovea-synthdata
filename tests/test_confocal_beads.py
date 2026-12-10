"""Known-answer checks for the small confocal phantom."""

import csv
import json
from xml.etree import ElementTree

import numpy as np
import pytest
import tifffile

from synthdata import sdk
from synthdata.cli import app
from typer.testing import CliRunner


def test_confocal_stack_is_seeded_and_recovers_physical_coordinates(tmp_path):
    design = sdk.load_preset("confocal_beads/small")
    assert sdk.catalog(q="confocal")[0]["name"] == "confocal_beads"
    assert sdk.describe_generator("confocal_beads")["default_writer"] == "ome_tiff"
    assert sdk.preview(design, tile=96).size == (288, 132)

    out = tmp_path / "beads"
    first = sdk.generate(design, out)
    assert first.files == sdk.generate(design, tmp_path / "repeat", workers=2).files

    with tifffile.TiffFile(out / "images/beads.ome.tif") as stack:
        assert stack.series[0].axes == "ZYX"
        assert stack.series[0].shape == (25, 64, 64)
        assert stack.series[0].dtype == np.uint16
        pixels = ElementTree.fromstring(stack.ome_metadata).find(".//{*}Pixels")
        for axis, expected in (("X", 0.08), ("Y", 0.08), ("Z", 0.15)):
            assert float(pixels.attrib[f"PhysicalSize{axis}"]) == expected
            assert pixels.attrib[f"PhysicalSize{axis}Unit"] == "µm"
    with (out / "truth/beads.csv").open() as truth:
        assert len(list(csv.DictReader(truth))) == 3

    report = sdk.check(out, write=False)
    assert report.passed and not (out / "check").exists()
    metrics = report.stage2[1].detail
    assert metrics["matched"] == 3
    assert metrics["rmse_3d_um"] == pytest.approx(0.0073, abs=0.003)


def test_cli_recovery_fails_for_shifted_stack_with_the_same_bead_count(tmp_path):
    runner = CliRunner()
    path = tmp_path / "small.yaml"
    exported = runner.invoke(app, ["preset", "export", "confocal_beads/small", "-o", str(path)])
    assert exported.exit_code == 0, exported.output
    out = tmp_path / "generated"
    generated = runner.invoke(app, ["generate", str(path), "-o", str(out)])
    assert generated.exit_code == 0, generated.output
    successful = runner.invoke(app, ["check", str(out)])
    assert successful.exit_code == 0, successful.output

    stack = out / "images/beads.ome.tif"
    shifted = np.roll(tifffile.imread(stack), 5, axis=2)
    metadata = {"axes": "ZYX"}
    for axis, pitch in zip("XYZ", (0.08, 0.08, 0.15), strict=True):
        metadata[f"PhysicalSize{axis}"] = pitch
        metadata[f"PhysicalSize{axis}Unit"] = "µm"
    tifffile.imwrite(stack, shifted, ome=True, photometric="minisblack", metadata=metadata)
    failure = runner.invoke(app, ["check", str(out)])
    assert failure.exit_code == 1, failure.output
    report = json.loads((out / "check/report.json").read_text())
    assert report["passed"] is False
    assert report["stage2"][0]["passed"] is True
    assert report["stage2"][1]["detail"]["matched"] == 0
