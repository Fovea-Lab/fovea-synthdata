"""Mask-conditioned, local ONNX appearance models for the Cell Painting renderer."""

from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path

import numpy as np

from synthdata.core.generator import GenerationError
from synthdata.core.provenance import sha256_bytes, sha256_file
from synthdata.generators.cell_plate.design import CellPlateDesign, Generation

MODEL_DIR_ENV = "SYNTHDATA_CELL_MODELS"
MODEL_CONTRACT = "synthdata.cell_plate.appearance.v1"
CONDITIONING_SCALE = 1024.0


def _model_path(model_id: str) -> Path:
    directory = os.environ.get(MODEL_DIR_ENV)
    if not directory:
        raise GenerationError(f"learned appearance requires {MODEL_DIR_ENV} to point to a local model directory")
    root = Path(directory).resolve()
    path = (root / f"{model_id}.onnx").resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise GenerationError(f"learned appearance model {model_id!r} is missing from {MODEL_DIR_ENV}")
    return path


@lru_cache(maxsize=2)
def _session(path: Path, expected_sha256: str):
    try:
        import onnxruntime as ort
    except ModuleNotFoundError as exc:
        raise GenerationError("learned appearance requires onnxruntime (install it in the SynthData environment)") from exc

    blob = path.read_bytes()
    if sha256_bytes(blob) != expected_sha256:
        raise GenerationError(f"learned appearance model {path.stem!r} differs from the resolved SHA-256")
    options = ort.SessionOptions()
    options.intra_op_num_threads = 1  # each process can render a site independently
    try:
        session = ort.InferenceSession(blob, sess_options=options, providers=["CPUExecutionProvider"])
    except Exception as exc:
        raise GenerationError(f"could not load learned appearance model {path.stem!r}: {exc}") from exc

    metadata = session.get_modelmeta().custom_metadata_map
    inputs = {item.name: item for item in session.get_inputs()}
    outputs = {item.name: item for item in session.get_outputs()}
    if (metadata.get("synthdata.contract") != MODEL_CONTRACT
            or set(inputs) != {"conditioning", "noise"} or set(outputs) != {"log_gain"}
            or any(item.type != "tensor(float)" or len(item.shape) != 4
                   for item in (*inputs.values(), *outputs.values()))):
        raise GenerationError(f"learned appearance model {path.stem!r} must implement {MODEL_CONTRACT}")
    return session


def _check_model(session, model_id: str, names: list[str], shape: tuple[int, int]) -> None:
    metadata = session.get_modelmeta().custom_metadata_map
    try:
        channels = json.loads(metadata.get("synthdata.channels", "null"))
    except ValueError as exc:
        raise GenerationError(f"learned appearance model {model_id!r} has invalid channel metadata") from exc
    if channels != names:
        raise GenerationError(f"learned appearance model {model_id!r} expects channels {channels!r}; design has {names!r}")

    count = len(names)
    expected = {"conditioning": (1, count + 4, *shape), "noise": (1, count, *shape),
                "log_gain": (1, count, *shape)}
    for port in (*session.get_inputs(), *session.get_outputs()):
        if any(isinstance(dim, int) and dim != size for dim, size in zip(port.shape, expected[port.name])):
            raise GenerationError(
                f"learned appearance model {model_id!r} port {port.name!r} cannot use shape {expected[port.name]}"
            )


def resolve_model(design: CellPlateDesign) -> CellPlateDesign:
    """Check a model before output is opened and pin its bytes in the resolved design."""
    settings = design.generation
    path = _model_path(settings.model_id)
    digest = settings.model_sha256 or sha256_file(path)
    session = _session(path, digest)
    image = design.plate.image
    _check_model(session, settings.model_id, [c.name for c in design.plate.channels], (image.height, image.width))
    return design.model_copy(update={"generation": settings.model_copy(update={"model_sha256": digest})})


def _inner_boundary(labels: np.ndarray) -> np.ndarray:
    edge = np.zeros(labels.shape, bool)
    horizontal = labels[:, 1:] != labels[:, :-1]
    vertical = labels[1:, :] != labels[:-1, :]
    edge[:, 1:] |= horizontal
    edge[:, :-1] |= horizontal
    edge[1:, :] |= vertical
    edge[:-1, :] |= vertical
    return edge & (labels > 0)


def conditioning_tensor(channels: dict[str, np.ndarray], nuclei: np.ndarray, cells: np.ndarray) -> np.ndarray:
    """Build the versioned ONNX conditioning tensor used for fitting and inference."""
    signal = np.stack(tuple(channels.values()), dtype=np.float32)
    masks = np.stack((cells > 0, nuclei > 0, _inner_boundary(cells), _inner_boundary(nuclei)))
    return np.concatenate((signal / (signal + CONDITIONING_SCALE), masks))[None, ...]


def render_learned(settings: Generation, channels: dict[str, np.ndarray], nuclei: np.ndarray,
                   cells: np.ndarray, rng: np.random.Generator) -> dict[str, np.ndarray]:
    """Modulate each pre-optics channel on its procedural support with a bounded, learned gain."""
    path = _model_path(settings.model_id)
    digest = settings.model_sha256 or sha256_file(path)
    session = _session(path, digest)
    _check_model(session, settings.model_id, list(channels), cells.shape)

    conditioning = conditioning_tensor(channels, nuclei, cells)
    noise = rng.standard_normal((1, len(channels), *cells.shape), dtype=np.float32)
    try:
        [gain] = session.run(["log_gain"], {"conditioning": conditioning, "noise": noise})
    except Exception as exc:
        raise GenerationError(f"learned appearance model {settings.model_id!r} failed during inference: {exc}") from exc
    if gain.shape != noise.shape or not np.isfinite(gain).all():
        raise GenerationError("learned appearance returned an invalid log_gain array")
    multiplier = np.exp(settings.appearance_strength * np.clip(gain[0], -1.0, 1.0))
    return {name: image * factor for (name, image), factor in zip(channels.items(), multiplier)}
