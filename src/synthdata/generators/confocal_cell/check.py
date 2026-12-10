"""Trace image components in 3D before opening the simulator's answer key."""

import csv
import json
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path
from xml.etree import ElementTree

import numpy as np
from scipy.ndimage import find_objects, label
from scipy.optimize import linear_sum_assignment
from scipy.spatial import cKDTree, distance
from skimage.morphology import skeletonize
from tifffile import TiffFile

from .files import BUNDLES_PATH, FOCI_PATH, IMAGE_CHANNELS, STACK_PATH

BUNDLE_DISTANCE_UM = 0.35
MIN_BUNDLE_COVERAGE = 0.90
FOCUS_DISTANCE_UM = 0.28
ASSOCIATION_DISTANCE_UM = 0.55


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
        return all(result.passed for result in self.stage1 + self.stage2)


def _read_image(path):
    with TiffFile(path) as file:
        if len(file.series) != 1 or file.series[0].axes != "CZYX" or not file.ome_metadata:
            raise ValueError("Expected a single CZYX OME-TIFF series")
        pixels = ElementTree.fromstring(file.ome_metadata).find(".//{*}Pixels")
        if pixels is None or any(pixels.get(f"PhysicalSize{axis}Unit") != "µm" for axis in "XYZ"):
            raise ValueError("OME-TIFF must contain X, Y and Z spacing in µm")
        channels = tuple(channel.get("Name") for channel in pixels.findall("{*}Channel"))
        if channels != IMAGE_CHANNELS or file.series[0].shape[0] != len(IMAGE_CHANNELS):
            raise ValueError("OME-TIFF must contain F-actin and Myosin II channels in that order")
        try:
            spacing = np.array([float(pixels.attrib[f"PhysicalSize{axis}"]) for axis in "XYZ"])
        except (KeyError, ValueError) as exc:
            raise ValueError("OME-TIFF must contain valid X, Y and Z spacing") from exc
        if not np.all(np.isfinite(spacing) & (spacing > 0)):
            raise ValueError("OME-TIFF spacing must be finite and positive")
        return file.series[0].asarray(), spacing


def _components(image, noise_multiplier):
    background_samples = image.ravel()[::19]
    background = float(np.median(background_samples))
    noise = 1.4826 * np.median(np.abs(background_samples - background))
    components, _ = label(image > background + max(5, noise_multiplier * noise),
                          structure=np.ones((3, 3, 3)))
    return components, background


def _trace_bundles(image, spacing):
    components, _ = _components(image, 8)
    traces = []
    for number, region in enumerate(find_objects(components), 1):
        extent_zyx = np.array([bounds.stop - bounds.start for bounds in region])
        if np.linalg.norm(extent_zyx[::-1] * spacing) < 3:
            continue
        mask = components[region] == number
        skeleton = np.argwhere(skeletonize(mask, method="lee"))
        if len(skeleton):
            offset = np.array([bounds.start for bounds in region])
            traces.append((skeleton + offset)[:, ::-1] * spacing)
    return traces


def _find_foci(image, spacing):
    components, background = _components(image, 7)
    centers = []
    for number, region in enumerate(find_objects(components), 1):
        mask = components[region] == number
        voxels = np.argwhere(mask)
        if len(voxels) >= 4:
            weights = image[region][mask].astype(float) - background
            offset = np.array([bounds.start for bounds in region])
            center_zyx = np.average(voxels, weights=weights, axis=0) + offset
            centers.append(center_zyx[::-1] * spacing)
    return np.asarray(centers).reshape(-1, 3)


def recover(stack_path: Path):
    """Return image-derived XYZ traces, focus centers and associations in µm."""
    image, spacing = _read_image(stack_path)
    traces = _trace_bundles(image[0], spacing)
    centers = _find_foci(image[1], spacing)
    # Associate within 3D distance to a recovered centerline, with None for an unassigned focus.
    if not traces:
        return traces, centers, [None] * len(centers)
    distances = np.stack([cKDTree(trace).query(centers)[0] for trace in traces], axis=1)
    nearest = distances.argmin(axis=1)
    associations = [int(i) if row[i] <= ASSOCIATION_DISTANCE_UM else None
                    for row, i in zip(distances, nearest, strict=True)]
    return traces, centers, associations


def _xyz(row):
    return [float(row[f"{axis}_um"]) for axis in "xyz"]


def _read_truth(out):
    bundles = defaultdict(list)
    with (out / BUNDLES_PATH).open(newline="", encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            bundles[int(row["bundle_id"])].append(_xyz(row))
    with (out / FOCI_PATH).open(newline="", encoding="utf-8") as stream:
        foci = list(csv.DictReader(stream))
    return {bundle: np.array(points) for bundle, points in bundles.items()}, foci


def _compare_traces(traces, truth):
    expected_ids = list(truth)
    coverage = np.zeros((len(truth), len(traces)))
    precision = np.zeros_like(coverage)
    for row, centers in enumerate(truth.values()):
        expected = cKDTree(centers)
        for col, recovered in enumerate(traces):
            precision[row, col] = (expected.query(recovered)[0] <= BUNDLE_DISTANCE_UM).mean()
            coverage[row, col] = (cKDTree(recovered).query(centers)[0] <= BUNDLE_DISTANCE_UM).mean()

    scores = np.minimum(coverage, precision)
    gt_indices, predicted = linear_sum_assignment(scores, maximize=True)
    matched = {}
    details = []
    for row, col in zip(gt_indices, predicted, strict=True):
        valid = scores[row, col] >= MIN_BUNDLE_COVERAGE
        if valid:
            matched[col] = expected_ids[row]
        details.append({
            "bundle_id": expected_ids[row],
            "coverage": float(coverage[row, col]),
            "precision": float(precision[row, col]),
            "matched": bool(valid),
        })
    return matched, details


def check(out: Path, *, write=True) -> Report:
    traces, centers, associations = recover(out / STACK_PATH)
    truth_bundles, truth_foci = _read_truth(out)
    matched, bundle_metrics = _compare_traces(traces, truth_bundles)
    expected_centers = np.array([_xyz(row) for row in truth_foci]).reshape(-1, 3)
    distances = distance.cdist(centers, expected_centers)
    measured_ids, expected_ids = linear_sum_assignment(distances)
    metrics = []
    for observed, expected in zip(measured_ids, expected_ids, strict=True):
        error = distances[observed, expected]
        row = truth_foci[expected]
        expected_bundle = int(row["bundle_id"]) if row["bundle_id"] else None
        associated_trace = associations[observed]
        recovered_bundle = matched.get(associated_trace)
        correct = (associated_trace is None if expected_bundle is None else recovered_bundle == expected_bundle)
        metrics.append({
            "focus_id": int(row["focus_id"]),
            "center_xyz_um": centers[observed].tolist(),
            "distance_um": float(error),
            "localized": bool(error <= FOCUS_DISTANCE_UM),
            "expected_bundle_id": expected_bundle,
            "recovered_bundle_id": recovered_bundle,
            "correct_association": correct and bool(error <= FOCUS_DISTANCE_UM),
        })
    localized = sum(row["localized"] for row in metrics)
    correct = sum(row["correct_association"] for row in metrics)
    errors = [row["distance_um"] for row in metrics if row["localized"]]
    report = Report([], [
        Check(2, "Traced all actin bundles in 3D", len(matched) == len(traces) == len(truth_bundles) > 0, {
            "detected": len(traces), "expected": len(truth_bundles), "matched": len(matched),
            "tolerance_um": BUNDLE_DISTANCE_UM, "minimum_bidirectional_fraction": MIN_BUNDLE_COVERAGE,
            "bundles": bundle_metrics,
        }),
        Check(2, "Localized all myosin II foci in 3D", localized == len(centers) == len(truth_foci) > 0, {
            "detected": len(centers), "expected": len(truth_foci), "matched": localized,
            "tolerance_um": FOCUS_DISTANCE_UM,
            "rmse_um": float(np.sqrt(np.mean(np.square(errors)))) if errors else None,
        }),
        Check(2, "Assigned myosin II foci to the correct actin bundles", correct == len(centers) == len(truth_foci) > 0, {
            "correct": correct, "expected": len(truth_foci), "association_distance_um": ASSOCIATION_DISTANCE_UM,
            "foci": metrics,
        }),
    ])
    if write:
        directory = out / "check"
        directory.mkdir(exist_ok=True)
        payload = {**asdict(report), "passed": report.passed}
        (directory / "report.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        lines = ["# Simulated whole-cell confocal recovery", ""]
        lines += [f"- {'PASS' if item.passed else 'FAIL'} · {item.name}" for item in report.stage2]
        lines += ["", f"Traced bundles {len(matched)}/{len(truth_bundles)}.",
                  f"Localized myosin foci {localized}/{len(truth_foci)}.",
                  f"Correct myosin assignments {correct}/{len(truth_foci)}."]
        (directory / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report
