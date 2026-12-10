"""Analytic geometry for a stylized, static single-cell actomyosin phantom."""

from dataclasses import dataclass

import numpy as np
from scipy.spatial import cKDTree

SHAPE_ZYX = (41, 400, 400)
SPACING_XYZ_UM = (0.10, 0.10, 0.20)
CENTER_XY_UM = np.array([19.95, 19.95])


@dataclass
class Bundle:
    id: int
    centerline_xyz_um: np.ndarray
    radius_um: float
    brightness: float


@dataclass
class Focus:
    id: int
    center_xyz_um: np.ndarray
    bundle_id: int | None
    brightness: float


def geometry():
    """Generate physical centerlines and foci before optics or voxelization."""
    t = np.linspace(-1, 1, 601)
    bundles = []
    basal = (
        # Lateral offset, half-length, height, bend, radius, relative signal.
        (-8.8, 11.6, 1.30, 1.1, 0.20, 1.00),
        (-4.6, 13.8, 1.42, -0.5, 0.18, 0.86),
        (-0.6, 15.7, 1.28, 1.3, 0.22, 1.12),
        (3.8, 14.9, 1.73, 0.6, 0.19, 0.93),
        (8.0, 12.8, 1.42, -0.7, 0.21, 1.03),
    )
    for bundle_id, (offset, half_length, height, bend, radius, brightness) in enumerate(basal, 1):
        x = CENTER_XY_UM[0] + half_length * t
        y = CENTER_XY_UM[1] + offset + 1.3 * t + bend * (1 - t**2)
        z = height + 0.22 * (1 - t**2) + 0.16 * t
        bundles.append(Bundle(bundle_id, np.column_stack([x, y, z]), radius, brightness))
    x = CENTER_XY_UM[0] - 2.2 + 4.9 * t + 0.7 * (1 - t**2)
    y = CENTER_XY_UM[1] + 9.7 * t
    z = 3.8 + 1.12 * (1 - t**2) + 0.18 * t
    bundles.append(Bundle(6, np.column_stack([x, y, z]), 0.20, 0.92))

    sites = {
        1: (103, 194, 297, 397, 501),
        3: (88, 181, 366, 452, 537),
        4: (102, 224, 340, 461),
        6: (105, 228, 375, 503),
    }
    foci = []
    for bundle in bundles:
        for j, point in enumerate(sites.get(bundle.id, ())):
            center = bundle.centerline_xyz_um[point] + [0.012, (-1)**j * 0.075, 0.057]
            foci.append(Focus(len(foci) + 1, center, bundle.id, 0.90 + 0.07 * (j % 4)))
    # Put a focus on each bundle at their projected crossing to exercise Z discrimination.
    basal_crossing, dorsal_crossing = bundles[2], bundles[5]
    distances, basal_indices = cKDTree(basal_crossing.centerline_xyz_um[:, :2]).query(
        dorsal_crossing.centerline_xyz_um[:, :2]
    )
    closest = int(np.argmin(distances))
    foci.append(Focus(len(foci) + 1, basal_crossing.centerline_xyz_um[basal_indices[closest]], 3, 1.0))
    foci.append(Focus(len(foci) + 1, dorsal_crossing.centerline_xyz_um[closest], 6, 1.0))
    for point in [(12.37, 17.48, 3.38), (24.11, 24.68, 3.34), (25.75, 15.96, 3.12)]:
        foci.append(Focus(len(foci) + 1, np.array(point), None, 0.92))
    return bundles, foci


def cell_and_cortex():
    """Sample a spread footprint with a gently raised dorsal surface."""
    nz, ny, nx = SHAPE_ZYX
    sx, sy, sz = SPACING_XYZ_UM
    x = (np.arange(nx) * sx - CENTER_XY_UM[0])[None, None, :]
    y = (np.arange(ny) * sy - CENTER_XY_UM[1])[None, :, None]
    z = (np.arange(nz) * sz)[:, None, None]
    y_sheared = y - 0.09 * x
    lateral_radius = ((x + 0.013 * y_sheared**2) / 18.4)**2 + (y_sheared / 14.6)**2
    floor = 0.42 + 0.54 * lateral_radius
    roof = 0.90 + 6.30 * np.sqrt(np.maximum(0, 1 - lateral_radius))
    cell = (lateral_radius < 1) & (z >= floor) & (z <= roof)
    cortex = cell & ((roof - z <= 0.30) | (lateral_radius >= 0.94))
    return cell, cortex


def object_region(points_xyz_um, radius_um):
    """Return a tight ZYX crop and a world-space tube or sphere in that crop."""
    spacing = np.asarray(SPACING_XYZ_UM)
    xyz_min = np.maximum(0, np.floor((points_xyz_um.min(axis=0) - radius_um) / spacing).astype(int))
    xyz_max = np.minimum(
        SHAPE_ZYX[::-1],
        np.ceil((points_xyz_um.max(axis=0) + radius_um) / spacing).astype(int) + 1,
    )
    x, y, z = [np.arange(lo, hi) * step for lo, hi, step in zip(xyz_min, xyz_max, spacing, strict=True)]
    grid = np.stack(np.meshgrid(z, y, x, indexing="ij")[::-1], axis=-1)
    mask = cKDTree(points_xyz_um).query(grid)[0] <= radius_um
    region = tuple(slice(lo, hi) for lo, hi in zip(xyz_min[::-1], xyz_max[::-1], strict=True))
    return region, mask
