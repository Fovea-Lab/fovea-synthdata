"""A growing 2D microcolony with simulated phase contrast and a known lineage.

The application and its agent-based approach are inspired by CellSium (Sachs
et al., Bioinformatics Advances, 2022, https://doi.org/10.1093/bioadv/vbac053,
https://github.com/modsim/CellSium). The capsule dynamics and image formation
below are original, simplified models. Intensities are illustrative and are
not calibrated to a phase-contrast microscope.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np

from synthdata.core.catalog import catalog_from_json
from synthdata.generators.time_series import TimeSeriesGenerator

from .design import CellLineageDesign


@dataclass
class Rod:
    track_id: int
    parent_id: int | None
    generation: int
    center: np.ndarray  # x, y, in micrometers relative to the image center
    angle: float
    width: float
    birth_length: float
    cycle_s: float
    age_s: float

    @property
    def length(self):
        return self.birth_length * (1 + self.age_s / self.cycle_s)

    @property
    def axis(self):
        return np.array((np.cos(self.angle), np.sin(self.angle)))


def _founders(design, rng):
    rods = []
    orientation = rng.uniform(-np.pi, np.pi)
    for i in range(design.founders):
        phi = orientation + 2 * np.pi * i / design.founders
        radius = 0 if design.founders == 1 else 1.1 + 0.35 * design.founders
        center = radius * np.array((np.cos(phi), np.sin(phi)))
        cycle = rng.uniform(0.9, 1.1) * design.generation_time_s
        rods.append(Rod(i + 1, None, 0, center, orientation + rng.normal(0, 0.18),
                        rng.uniform(0.85, 1.0), rng.uniform(2.1, 2.4),
                        cycle, rng.uniform(0.12, 0.6) * cycle))
    return rods


def _advance(rods, elapsed, next_id, design, rng):
    grown = []
    for rod in rods:
        rod.age_s += elapsed
        if rod.age_s < rod.cycle_s:
            grown.append(rod)
            continue
        # The parent disappears. Both daughters inherit its physical position
        # along the long axis and continue growing for the remainder of the step.
        excess = rod.age_s - rod.cycle_s
        for side in (-1, 1):
            center = rod.center + side * rod.axis * (rod.birth_length / 2 + 0.025)
            grown.append(Rod(next_id, rod.track_id, rod.generation + 1, center,
                             rod.angle + rng.normal(0, 0.13), rod.width, rod.birth_length,
                             rng.uniform(0.9, 1.1) * design.generation_time_s, excess))
            next_id += 1
    return grown, next_id


def _pack(rods, field_um):
    """Relax closest pairs of beads on the capsule centerlines, including torque."""
    centers = np.array([rod.center for rod in rods])
    angles = np.array([rod.angle for rod in rods])
    radii = np.array([rod.width / 2 for rod in rods])
    half_spines = np.array([rod.length / 2 for rod in rods]) - radii
    left, right = np.triu_indices(len(rods), 1)
    bead_distances = half_spines[:, None] * np.linspace(-1, 1, 7)

    for _ in range(12):
        axes = np.stack((np.cos(angles), np.sin(angles)), axis=1)
        extent = np.abs(axes) * half_spines[:, None] + radii[:, None]
        bound = field_um / 2 - extent
        np.clip(centers, -bound, bound, out=centers)

        # Only check rods whose bounding circles can touch.
        separation = centers[right] - centers[left]
        reach = half_spines[left] + half_spines[right] + radii[left] + radii[right]
        nearby = (separation**2).sum(axis=1) < reach**2
        a, b = left[nearby], right[nearby]
        if not len(a):
            break
        beads = centers[:, None, :] + axes[:, None, :] * bead_distances[:, :, None]
        deltas = beads[b, None, :, :] - beads[a, :, None, :]
        distance_sq = (deltas**2).sum(axis=3)
        closest = distance_sq.reshape(len(a), -1).argmin(axis=1)
        ia, ib = np.unravel_index(closest, distance_sq.shape[1:])
        row = np.arange(len(a))
        distances = np.sqrt(distance_sq[row, ia, ib])
        overlap = radii[a] + radii[b] - distances
        pushing = overlap > 0.002
        if not pushing.any():
            break
        offsets = deltas[row, ia, ib][pushing]
        a, b, ia, ib = a[pushing], b[pushing], ia[pushing], ib[pushing]
        distances = distances[pushing]
        push_size = 0.42 * overlap[pushing]
        push = offsets * (push_size / np.maximum(distances, 1e-10))[:, None]
        coincident = distances < 1e-10
        if coincident.any():
            # Coincident beads have no contact normal. Use the left rod's
            # perpendicular, oriented toward the right rod's center.
            left_axes = axes[a[coincident]]
            normals = np.stack((-left_axes[:, 1], left_axes[:, 0]), axis=1)
            relative_centers = centers[b[coincident]] - centers[a[coincident]]
            normals[(normals * relative_centers).sum(axis=1) < 0] *= -1
            push[coincident] = normals * push_size[coincident, None]
        shifts = np.zeros_like(centers)
        np.add.at(shifts, a, -push)
        np.add.at(shifts, b, push)
        centers += shifts
        turns = np.zeros_like(angles)
        for indices, beads_at_contact, force in ((a, ia, -push), (b, ib, push)):
            perpendicular = axes[indices, 0] * force[:, 1] - axes[indices, 1] * force[:, 0]
            torque = bead_distances[indices, beads_at_contact] * perpendicular
            np.add.at(turns, indices, torque / (half_spines[indices]**2 + radii[indices]**2))
        angles += np.clip(turns, -0.12, 0.12)
    for rod, center, angle in zip(rods, centers, angles):
        rod.angle = float(angle)
        extent = np.abs(rod.axis) * ((rod.length - rod.width) / 2) + rod.width / 2
        rod.center = np.clip(center, extent - field_um / 2, field_um / 2 - extent)


def _render(rods, frame, design, rng):
    from scipy.ndimage import gaussian_filter

    size, scale = design.size_px, design.pixel_size_um
    labels = np.zeros((size, size), dtype=np.uint16)
    depth = np.zeros((size, size), dtype=np.float32)
    rows = []
    for rod in rods:
        x, y = rod.center / scale + (size - 1) / 2
        axis_x, axis_y = rod.axis
        half_spine = (rod.length - rod.width) / (2 * scale)
        radius = rod.width / (2 * scale)
        margin = int(np.ceil(half_spine + radius)) + 1
        x0, x1 = max(0, int(x) - margin), min(size, int(x) + margin + 1)
        y0, y1 = max(0, int(y) - margin), min(size, int(y) + margin + 1)
        yy, xx = np.ogrid[y0:y1, x0:x1]
        dx, dy = xx - x, yy - y
        along = np.clip(dx * axis_x + dy * axis_y, -half_spine, half_spine)
        dist_sq = (dx - along * axis_x)**2 + (dy - along * axis_y)**2
        radius_fraction = 1.0
        cycle_fraction = rod.age_s / rod.cycle_s
        if cycle_fraction > 0.6:
            progress = (cycle_fraction - 0.6) / 0.4
            waist = np.exp(-0.5 * (along / (0.6 * radius))**2)
            # Keep a one-pixel half-width so the parent still has a sampled bridge.
            radius_fraction = np.maximum(1 / radius, 1 - 0.82 * progress * waist)
        profile = np.sqrt(np.maximum(0, radius_fraction**2 - dist_sq / radius**2))
        patch = depth[y0:y1, x0:x1]
        closer = profile > patch
        labels[y0:y1, x0:x1][closer] = rod.track_id
        patch[closer] = profile[closer]
        rows.append(dict(frame=frame, track_id=rod.track_id, x_px=float(x), y_px=float(y),
                         parent_id=rod.parent_id, time_s=frame * design.frame_interval_s,
                         generation=rod.generation, length_um=rod.length, width_um=rod.width,
                         angle_rad=rod.angle))

    core = gaussian_filter(depth, sigma=0.12 / scale)
    surround = gaussian_filter(depth, sigma=0.42 / scale)
    # A broad halo around a dark rod creates an approximate phase-contrast appearance.
    signal = 126 - 145 * core + 98 * surround
    if design.noise_sd:
        signal += rng.normal(0, design.noise_sd, signal.shape)
    image = np.clip(signal, 0, 255).astype(np.uint8)
    return {"phase_contrast": image, "labels": labels}, rows


@catalog_from_json(Path(__file__).with_name("catalog.json"))
class CellLineageGenerator(TimeSeriesGenerator):
    name = "cell_lineage"
    version = "0.2.0"
    method_reference = "https://doi.org/10.1093/bioadv/vbac053"
    model_description = (
        "Growing 2D rods relax local contacts and narrow at the midpoint before dividing on seeded "
        "clocks. The growth, contacts, constriction, and dark-core, bright-halo optics are illustrative."
    )
    display_names = {"phase_contrast": "Phase contrast", "labels": "Cell identities"}
    Design = CellLineageDesign

    def frames(self, design):
        motion_seed, image_seed = np.random.SeedSequence(design.seed).spawn(2)
        motion_rng = np.random.default_rng(motion_seed)
        image_rng = np.random.default_rng(image_seed)
        rods = _founders(design, motion_rng)
        next_id = design.founders + 1
        field_um = design.size_px * design.pixel_size_um
        for frame in range(design.frames):
            if frame:
                rods, next_id = _advance(rods, design.frame_interval_s, next_id, design, motion_rng)
            _pack(rods, field_um)
            yield _render(rods, frame, design, image_rng)
