"""Fit a small stochastic appearance model to generated, synthetic-only training fields."""

import argparse
import json
from pathlib import Path

import numpy as np
import onnx
import onnxruntime
from numpy.lib.stride_tricks import sliding_window_view
from onnx import TensorProto, helper, numpy_helper
from scipy.ndimage import convolve, gaussian_filter

from synthdata.core.rng import stream
from synthdata.generators.cell_plate.appearance import MODEL_CONTRACT, conditioning_tensor
from synthdata.generators.cell_plate.cells import sample_cells
from synthdata.generators.cell_plate.design import bundled_designs, load_design
from synthdata.generators.cell_plate.layer import simulate_layer
from synthdata.generators.cell_plate.layout import assign
from synthdata.generators.cell_plate.render import NS_CELLS, NS_CHANNEL, NS_LAYER, SUPERSAMPLE, downsample, render_ideal

TRAIN_SEEDS = (3100, 3101, 3102, 3103)
HOLDOUT_SEED = 3104
SMOOTH = np.array([[1, 2, 1], [2, 4, 2], [1, 2, 1]], dtype=np.float32) / 6


def synthetic_pair(seed):
    design = load_design(bundled_designs()["monolayer"]).model_copy(update={"seed": seed})
    slot = assign(design)[0]
    image = design.plate.image
    shape = (image.height, image.width)
    key = (slot.plate, slot.row, slot.col, 1)
    plan = sample_cells(design, slot, 1, stream(seed, NS_CELLS, *key), outer=True)
    layer = simulate_layer(plan, shape, SUPERSAMPLE, design.generation, stream(seed, NS_LAYER, *key))
    ideal = render_ideal(plan, design, stream(seed, NS_CHANNEL, *key), shape, layer=layer)
    features = conditioning_tensor({name: downsample(array) for name, array in ideal.items()},
                                   layer.nuclei, layer.cells)[0]
    dna, agp, _, nucleus, cell_edge, nucleus_edge = features

    def soft(plane, sigma):
        return gaussian_filter(plane, sigma, mode="constant")

    # A known synthetic target, combining edge contrast and cross-channel structure.
    mean = np.stack((0.35 * soft(nucleus_edge, 0.8) - 0.18 * soft(dna, 1.2),
                     0.60 * soft(cell_edge, 0.9) + 0.12 * soft(nucleus, 1.3) - 0.15 * soft(agp, 0.7)))
    rng = np.random.default_rng(seed)
    disturbance = np.stack([convolve(sample, SMOOTH, mode="constant")
                            for sample in rng.standard_normal(mean.shape, dtype=np.float32)])
    return features, mean + 0.06 * disturbance


def patches(features):
    windows = sliding_window_view(np.pad(features, ((0, 0), (1, 1), (1, 1))), (3, 3), axis=(1, 2))
    return windows.transpose(1, 2, 0, 3, 4).reshape(-1, features.shape[0] * 9)


def export(kernels, noise_sd):
    shape = [1, 2, "height", "width"]
    cond = helper.make_tensor_value_info("conditioning", TensorProto.FLOAT, [1, 6, *shape[2:]])
    noise = helper.make_tensor_value_info("noise", TensorProto.FLOAT, shape)
    gains = helper.make_tensor_value_info("log_gain", TensorProto.FLOAT, shape)
    noise_kernels = (noise_sd[:, None, None, None] * SMOOTH[None, None]).astype(np.float32)
    graph = helper.make_graph([
        helper.make_node("Conv", ["conditioning", "fit"], ["mean"], pads=[1, 1, 1, 1]),
        helper.make_node("Conv", ["noise", "variation"], ["residual"], group=2, pads=[1, 1, 1, 1]),
        helper.make_node("Add", ["mean", "residual"], ["log_gain"]),
    ], "synthetic monolayer appearance", [cond, noise], [gains],
        [numpy_helper.from_array(kernels, "fit"), numpy_helper.from_array(noise_kernels, "variation")])
    model = helper.make_model(graph, ir_version=9, opset_imports=[helper.make_opsetid("", 17)])
    helper.set_model_props(model, {
        "synthdata.contract": MODEL_CONTRACT,
        "synthdata.channels": json.dumps(["DNA", "AGP"]),
        "synthdata.training_data": "SynthData monolayer preset and analytic targets, no external assets",
        "synthdata.train_seeds": json.dumps(TRAIN_SEEDS),
        "synthdata.holdout_seed": str(HOLDOUT_SEED),
    })
    onnx.checker.check_model(model)
    return model.SerializeToString()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="Path for a new .onnx model")
    args = parser.parse_args()
    features, targets = zip(*(synthetic_pair(seed) for seed in TRAIN_SEEDS))
    x = np.concatenate([patches(field)[::4] for field in features])
    y = np.concatenate([target.reshape(2, -1).T[::4] for target in targets])
    coefficients = np.linalg.lstsq(x, y, rcond=1e-5)[0]
    residuals = y - x @ coefficients
    model = export(coefficients.T.reshape(2, 6, 3, 3).astype(np.float32), residuals.std(axis=0))
    holdout, truth = synthetic_pair(HOLDOUT_SEED)
    session = onnxruntime.InferenceSession(model, providers=["CPUExecutionProvider"])
    [predicted] = session.run(["log_gain"], {"conditioning": holdout[None], "noise": np.zeros_like(truth[None])})
    heldout_rmse = float(np.sqrt(np.mean((predicted[0] - truth) ** 2)))
    baseline_rmse = float(np.sqrt(np.mean(truth ** 2)))
    if not heldout_rmse < baseline_rmse:
        raise RuntimeError("learned model did not improve on zero log gain for the held-out synthetic field")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("xb") as f:
        f.write(model)
    print(json.dumps({"training_seeds": TRAIN_SEEDS, "holdout_seed": HOLDOUT_SEED,
                      "heldout_log_gain_rmse": heldout_rmse, "zero_gain_rmse": baseline_rmse}, indent=2))


if __name__ == "__main__":
    main()
