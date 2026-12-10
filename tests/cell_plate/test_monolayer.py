"""Checks for confluent mechanics and for the saved fluorescence/label pairs."""

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy.ndimage import distance_transform_edt
from skimage.measure import label

from synthdata.core.provenance import sha256_file
from synthdata.generators.cell_plate.appearance import _inner_boundary
from synthdata.generators.cell_plate.design import bundled_designs, load_design
from synthdata.generators.cell_plate.generator import CellPlateGenerator
from synthdata.generators.cell_plate.layout import assign
from synthdata.generators.cell_plate.reader import read_site, read_truth_masks
from synthdata.generators.cell_plate.render import render_site


def test_relaxation_moves_shared_junctions_without_moving_nuclei():
    design = load_design(bundled_designs()["monolayer"])
    slot = assign(design)[0]
    zero = design.model_copy(update={"generation": design.generation.model_copy(update={"layer_sweeps": 0})})
    initial = render_site(zero, slot, 1)
    relaxed = render_site(design, slot, 1)

    assert np.array_equal(initial.nuclei_mask, relaxed.nuclei_mask)
    assert not np.array_equal(initial.cell_mask, relaxed.cell_mask)
    metrics = relaxed.image_rows[0]
    assert metrics["layer_moves_accepted"] > 0
    assert metrics["layer_final_energy"] < metrics["layer_initial_energy"]
    assert metrics["layer_initial_energy"] == initial.image_rows[0]["layer_final_energy"]
    actual = np.array([row["visible_body_area_px2"] for row in relaxed.cell_rows])
    target = np.array([row["layer_target_area_px2"] for row in relaxed.cell_rows])
    edges = sum(row["contact_length_px"] for row in relaxed.cell_rows) / 2
    assert target.sum() == pytest.approx(relaxed.cell_mask.size)
    assert edges == metrics["layer_final_junction_length_px"]
    energy = (design.generation.layer_area_stiffness * np.square((actual - target) / target.mean()).sum()
              + design.generation.layer_junction_tension * edges / np.sqrt(target.mean()))
    assert energy == pytest.approx(metrics["layer_final_energy"])
    repeated = render_site(design, slot, 1)
    assert np.array_equal(repeated.cell_mask, relaxed.cell_mask)
    assert np.array_equal(repeated.channels["AGP"], relaxed.channels["AGP"])


@pytest.fixture(scope="module")
def procedural_plate(tmp_path_factory):
    design = load_design(bundled_designs()["monolayer"])
    out = tmp_path_factory.mktemp("procedural") / "plate"
    CellPlateGenerator().generate(design, out, writer="tiff")
    return out


def _assert_written_alignment(out):
    assert CellPlateGenerator().check(out, write=False).passed
    truth = pd.read_parquet(out / "truth/nuclei.parquet")

    for well in ("A01", "A02"):
        nuclei, cells = read_truth_masks(out, "plate01", well, 1)
        image = read_site(out, "plate01", well, 1)
        assert cells.min() == 1 and np.unique(cells).size == 16
        assert label(cells, connectivity=1).max() == 16
        for row in truth[truth.well == well].itertuples():
            assert np.all(cells[nuclei == row.nucleus_id] == row.cell_id)
        assert image["DNA"][nuclei > 0].mean() > 5 * image["DNA"][nuclei == 0].mean()
        junction_distance = distance_transform_edt(~_inner_boundary(cells))
        assert image["AGP"][junction_distance <= 1].mean() > 1.2 * image["AGP"][junction_distance >= 5].mean()


def test_written_monolayer_tiffs_align_with_instance_labels(procedural_plate):
    _assert_written_alignment(procedural_plate)


def test_synthetic_fit_renders_aligned_fluorescence(tmp_path, monkeypatch, procedural_plate):
    pytest.importorskip("onnx")
    pytest.importorskip("onnxruntime")
    fitter = Path(__file__).resolve().parents[2] / "examples" / "fit_monolayer_appearance.py"
    checkpoint = tmp_path / "monolayer-synthetic.onnx"
    result = subprocess.run([sys.executable, str(fitter), str(checkpoint)], capture_output=True, text=True, check=True)
    scores = json.loads(result.stdout)
    assert scores["heldout_log_gain_rmse"] < scores["zero_gain_rmse"]
    monkeypatch.setenv("SYNTHDATA_CELL_MODELS", str(tmp_path))

    design = load_design(bundled_designs()["monolayer"]).model_dump(mode="json")
    design["generation"].update(appearance="learned", model_id=checkpoint.stem, appearance_strength=0.8)
    out = tmp_path / "learned"
    CellPlateGenerator().generate(design, out, writer="tiff")
    assert load_design(out / "design.yaml").generation.model_sha256 == sha256_file(checkpoint)
    _assert_written_alignment(out)
    for well in ("A01", "A02"):
        key = ("plate01", well, 1)
        for baseline, fitted in zip(read_truth_masks(procedural_plate, *key), read_truth_masks(out, *key)):
            assert np.array_equal(baseline, fitted)
        assert not np.array_equal(read_site(procedural_plate, *key)["AGP"], read_site(out, *key)["AGP"])


def test_monolayer_refuses_multinucleate_assay_design():
    design = load_design(bundled_designs()["small"]).model_dump(mode="json")
    design["generation"]["boundaries"] = "monolayer"
    with pytest.raises(ValueError, match="CPD-008.*one nucleus per cell"):
        load_design(design)
