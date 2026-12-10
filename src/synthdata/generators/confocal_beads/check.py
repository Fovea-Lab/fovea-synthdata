"""Recover bead centers from the exported image before reading the answer key."""

import csv
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from xml.etree import ElementTree

import numpy as np
from scipy.ndimage import center_of_mass, label, sum_labels
from scipy.optimize import linear_sum_assignment
from tifffile import TiffFile

from .generator import STACK_PATH, TRUTH_PATH

MATCH_TOLERANCE_UM = 0.15


@dataclass
class Check:
    stage: int
    name: str
    passed: bool
    detail: dict


@dataclass
class Report:
    stage1: list[Check]
    stage2: list[Check]

    @property
    def passed(self):
        return all(check.passed for check in self.stage1 + self.stage2)


def recover_centers(stack_path: Path) -> np.ndarray:
    """Estimate centroids in XYZ µm with TIFF pixels and OME spacing as the only inputs."""
    with TiffFile(stack_path) as file:
        series = file.series[0]
        if series.axes != "ZYX" or not file.ome_metadata:
            raise ValueError("Expected one ZYX OME-TIFF stack")
        pixels = ElementTree.fromstring(file.ome_metadata).find(".//{*}Pixels")
        if pixels is None or any(pixels.get(f"PhysicalSize{axis}Unit") != "µm" for axis in "XYZ"):
            raise ValueError("OME-TIFF must contain X, Y and Z spacing in µm")
        try:
            spacing = np.array([float(pixels.attrib[f"PhysicalSize{axis}"]) for axis in "XYZ"])
        except (KeyError, ValueError) as exc:
            raise ValueError("OME-TIFF must contain valid X, Y and Z spacing") from exc
        if not np.all(np.isfinite(spacing) & (spacing > 0)):
            raise ValueError("OME-TIFF spacing must be finite and positive")
        image = series.asarray().astype(float)

    background = np.median(image)
    noise = 1.4826 * np.median(np.abs(image - background))
    components, count = label(image > background + max(5, 7 * noise))
    ids = np.arange(1, count + 1)
    selected = ids[sum_labels(np.ones_like(image), components, ids) >= 4]
    if not selected.size:
        return np.empty((0, 3))
    zyx = np.asarray(center_of_mass(image - background, components, selected))
    return zyx[:, ::-1] * spacing


def check(out: Path, *, write=True) -> Report:
    measured = recover_centers(out / STACK_PATH)
    with (out / TRUTH_PATH).open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    truth = np.array([[float(row[f"{axis}_um"]) for axis in "xyz"] for row in rows]).reshape(-1, 3)
    distances = np.linalg.norm(measured[:, None, :] - truth[None, :, :], axis=2)
    predicted_ids, truth_ids = linear_sum_assignment(distances)
    errors = distances[predicted_ids, truth_ids]
    matched_count = int(np.count_nonzero(errors <= MATCH_TOLERANCE_UM))
    pairs = [
        {
            "bead_id": int(rows[truth_id]["bead_id"]),
            "recovered_xyz_um": measured[predicted_id].tolist(),
            "error_3d_um": float(error),
        }
        for predicted_id, truth_id, error in zip(predicted_ids, truth_ids, errors, strict=True)
    ]
    report = Report([], [
        Check(2, "Detected the expected bead count", len(measured) == len(truth) > 0,
              {"detected": len(measured), "expected": len(truth)}),
        Check(2, "Localized all beads within 0.15 µm", matched_count == len(truth) > 0, {
            "matched": matched_count,
            "tolerance_3d_um": MATCH_TOLERANCE_UM,
            "rmse_3d_um": float(np.sqrt(np.mean(errors**2))) if errors.size else None,
            "assignments": pairs,
        }),
    ])
    if write:
        directory = out / "check"
        directory.mkdir(exist_ok=True)
        (directory / "report.json").write_text(
            json.dumps({**asdict(report), "passed": report.passed}, indent=2) + "\n", encoding="utf-8",
        )
        lines = ["# Simulated confocal bead recovery", ""]
        lines += [f"- {'PASS' if result.passed else 'FAIL'} · {result.name}" for result in report.stage2]
        lines += ["", "| Bead | 3D error (µm) |", "| --- | ---: |"]
        lines += [f"| {pair['bead_id']} | {pair['error_3d_um']:.4f} |" for pair in pairs]
        (directory / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report
