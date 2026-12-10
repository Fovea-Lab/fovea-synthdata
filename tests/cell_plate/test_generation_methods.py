import json

import numpy as np
import pytest

from synthdata.core.generator import GenerationError
from synthdata.core.provenance import sha256_file
from synthdata.generators.cell_plate import channels, render
from synthdata.generators.cell_plate.cells import CellSpec, RadiusFn, SitePlan, rasterise_fine
from synthdata.generators.cell_plate.design import bundled_designs, load_design
from synthdata.generators.cell_plate.generator import CellPlateGenerator
from synthdata.generators.cell_plate.layout import assign
from synthdata.generators.cell_plate.reader import read_site, read_truth_masks


def _design(**generation):
    raw = load_design(bundled_designs()["small"]).model_dump(mode="json")
    raw["generation"] = generation
    raw["plate"]["format"] = {"rows": 2, "cols": 2}
    raw["compounds"] = {"DMSO": raw["compounds"]["DMSO"]}
    raw["layout"] = {"fixed": {"A01": "DMSO", "B02": "DMSO"}, "blanks": 2}
    raw["qc_defects"] = raw["expectations"] = None
    return load_design(raw)


def _cell(i, x, diameter):
    return CellSpec(i, x, 24.0, RadiusFn(diameter, 0.0, 0.0, ()), [], diameter, 0.0, 0.0)


def test_shared_contact_resolves_overlap_before_marker_rendering(monkeypatch):
    plan = SitePlan([_cell(1, 24.0, 22.0), _cell(2, 36.0, 32.0)], 2, 2)
    shape = (64, 64)
    monkeypatch.setitem(channels.PATTERNS, "AGP", lambda crop, _: crop.body.astype(float))
    independent = render.render_ideal(plan, _design(), np.random.default_rng(42), shape)["AGP"]
    shared_design = _design(boundaries="shared_contact")
    shared = render.render_ideal(plan, shared_design, np.random.default_rng(42), shape)["AGP"]
    _, labels = rasterise_fine(plan, shape, render.SUPERSAMPLE)
    assert independent.max() == 2
    assert np.array_equal(shared, labels > 0)
    assert ((labels[:, :-1] == 1) & (labels[:, 1:] == 2)).any()
    _, biased = rasterise_fine(plan, shape, render.SUPERSAMPLE, contact_size_bias=1.0)
    assert np.count_nonzero(biased == 2) > np.count_nonzero(labels == 2)
    assert np.array_equal(biased > 0, labels > 0)


def test_shared_contact_truth_measures_visible_areas_and_preserves_parent_nuclei():
    design = _design(boundaries="shared_contact", contact_size_bias=0.5)
    result = render.render_site(design, assign(design)[0], 1)
    for nucleus in result.nucleus_rows:
        assert np.all(result.cell_mask[result.nuclei_mask == nucleus["nucleus_id"]] == nucleus["cell_id"])
    for cell in result.cell_rows:
        assert cell["visible_body_area_px2"] == np.count_nonzero(result.cell_mask == cell["cell_id"])
    assert any(cell["contact_length_px"] > 0 for cell in result.cell_rows)


def test_learned_requires_registered_model_before_writing(monkeypatch, tmp_path):
    monkeypatch.setenv("SYNTHDATA_CELL_MODELS", str(tmp_path))
    with pytest.raises(GenerationError, match="model 'missing' is missing"):
        CellPlateGenerator().generate(_design(appearance="learned", model_id="missing"), tmp_path / "plate")
    assert not (tmp_path / "plate").exists()


def test_onnx_appearance_runs_through_preview_and_generation(monkeypatch, tmp_path):
    onnx = pytest.importorskip("onnx")
    pytest.importorskip("onnxruntime")
    model_file = tmp_path / "test_model.onnx"
    helper = onnx.helper
    tensor = onnx.TensorProto
    shape = [1, 2, "height", "width"]
    graph = helper.make_graph(
        [helper.make_node("Slice", ["conditioning", "starts", "ends", "axes"], ["signal"]),
         helper.make_node("Add", ["signal", "noise"], ["log_gain"])],
        "test appearance",
        [helper.make_tensor_value_info("conditioning", tensor.FLOAT, [1, 6, *shape[2:]]),
         helper.make_tensor_value_info("noise", tensor.FLOAT, shape)],
        [helper.make_tensor_value_info("log_gain", tensor.FLOAT, shape)],
        [helper.make_tensor(name, tensor.INT64, [1], [value])
         for name, value in (("starts", 0), ("ends", 2), ("axes", 1))],
    )
    model = helper.make_model(graph, ir_version=9, opset_imports=[helper.make_opsetid("", 17)])
    helper.set_model_props(model, {"synthdata.contract": "synthdata.cell_plate.appearance.v1",
                                   "synthdata.channels": json.dumps(["DNA", "AGP"])})
    onnx.save(model, model_file)
    monkeypatch.setenv("SYNTHDATA_CELL_MODELS", str(tmp_path))

    generator = CellPlateGenerator()
    config = {"boundaries": "shared_contact"}
    plain = _design(**config)
    learned = _design(**config, appearance="learned", model_id="test_model")
    fixture = generator.preview(plain).tiles["DMSO"][0]
    styled = generator.preview(learned).tiles["DMSO"][0]
    assert not np.array_equal(styled.channels["AGP"], fixture.channels["AGP"])

    out = tmp_path / "plate"
    generator.generate(learned, out, writer="tiff", workers=2)
    assert load_design(out / "design.yaml").generation.model_sha256 == sha256_file(model_file)
    images = read_site(out, styled.slot.plate_name, styled.slot.well, 1)
    nuclei, cells = read_truth_masks(out, styled.slot.plate_name, styled.slot.well, 1)
    for name, expected in styled.channels.items():
        assert np.array_equal(images[name], expected)
    assert np.array_equal(nuclei, fixture.nuclei_mask)
    assert np.array_equal(cells, fixture.cell_mask)

    wrong_pin = _design(**config, appearance="learned", model_id="test_model", model_sha256="0" * 64)
    with pytest.raises(GenerationError, match="differs from the resolved SHA-256"):
        generator.preview(wrong_pin)
