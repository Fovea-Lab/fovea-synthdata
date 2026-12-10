"""A confluent, nucleus-anchored 2D Cellular Potts relaxation."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray
from skimage.measure import label

from synthdata.core.generator import GenerationError

from .cells import SitePlan, rasterise_fine
from .design import Generation

# Ordered eight-neighbor ring. Even indices are the four edge-neighbors.
RING = ((-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, -1))
CARDINAL = RING[::2]


@dataclass
class Layer:
    nuclei: NDArray[np.uint32]
    cells: NDArray[np.uint32]
    fine_nuclei: NDArray[np.uint32]
    fine_cells: NDArray[np.uint32]
    target_areas: NDArray[np.float64]
    metrics: dict[str, int | float]


def _grow_seeds(seeds: NDArray[np.uint32]) -> NDArray[np.uint32]:
    """Fill the finite field by seeded four-neighbor growth, with raster-order ties."""
    labels = seeds.copy()
    h, w = labels.shape
    flat = labels.ravel()
    queue = deque(np.flatnonzero(flat).tolist())
    while queue:
        i = queue.popleft()
        y, x = divmod(i, w)
        for dy, dx in CARDINAL:
            if 0 <= y + dy < h and 0 <= x + dx < w:
                j = i + dy * w + dx
                if flat[j] == 0:
                    flat[j] = flat[i]
                    queue.append(j)
    return labels


def _can_remove(ring: int) -> bool:
    """Require all same-cell edge-neighbors to stay linked locally after a removal."""
    remaining = {i for i in range(8) if ring & (1 << i)}
    edges = remaining & {0, 2, 4, 6}
    if not edges:
        return False
    start = edges.pop()
    remaining.remove(start)
    queue = [start]
    while queue:
        i = queue.pop()
        for j in ((i - 1) % 8, (i + 1) % 8):
            if j in remaining:
                remaining.remove(j)
                edges.discard(j)
                queue.append(j)
    return not edges


CAN_REMOVE = tuple(_can_remove(i) for i in range(256))


def _junctions(labels: np.ndarray) -> tuple[np.ndarray, int]:
    horizontal = labels[:, :-1] != labels[:, 1:]
    vertical = labels[:-1, :] != labels[1:, :]
    boundary = np.zeros(labels.shape, bool)
    boundary[:, :-1] |= horizontal
    boundary[:, 1:] |= horizontal
    boundary[:-1, :] |= vertical
    boundary[1:, :] |= vertical
    return boundary, int(horizontal.sum() + vertical.sum())


def _relax(initial: np.ndarray, protected: np.ndarray, target: np.ndarray, settings: Generation,
           rng: np.random.Generator) -> tuple[np.ndarray, dict[str, int | float]]:
    """Accept only downhill, connectivity-preserving neighbor-copy moves."""
    cells = initial.copy()
    h, w = cells.shape
    areas = np.bincount(cells.ravel(), minlength=len(target))
    typical = target[1:].mean()
    area_weight = settings.layer_area_stiffness / typical**2
    edge_weight = settings.layer_junction_tension / np.sqrt(typical)

    def energy(edges):
        return float(area_weight * np.square(areas[1:] - target[1:]).sum() + edge_weight * edges)

    boundary, edges = _junctions(cells)
    initial_energy, initial_edges = energy(edges), edges
    accepted = 0
    for _ in range(settings.layer_sweeps):
        candidates = np.argwhere(boundary & ~protected)
        changed = 0
        for y, x in candidates[rng.permutation(len(candidates))].tolist():
            old = int(cells[y, x])
            neighbors = [int(cells[y + dy, x + dx]) if 0 <= y + dy < h and 0 <= x + dx < w else 0
                         for dy, dx in RING]
            dy, dx = CARDINAL[int(rng.integers(4))]
            if not (0 <= y + dy < h and 0 <= x + dx < w):
                continue
            new = int(cells[y + dy, x + dx])
            if new == old:
                continue
            edge_change = neighbors[::2].count(old) - neighbors[::2].count(new)
            area_change = 2 * ((areas[new] - target[new]) - (areas[old] - target[old]) + 1)
            if area_weight * area_change + edge_weight * edge_change >= -1e-12:
                continue
            ring = sum(1 << i for i, value in enumerate(neighbors) if value == old)
            if CAN_REMOVE[ring]:
                cells[y, x] = new
                areas[old] -= 1
                areas[new] += 1
                changed += 1
        accepted += changed
        boundary, edges = _junctions(cells)
    return cells, {
        "layer_initial_energy": initial_energy, "layer_final_energy": energy(edges),
        "layer_initial_junction_length_px": initial_edges, "layer_final_junction_length_px": edges,
        "layer_moves_accepted": accepted,
    }


def simulate_layer(plan: SitePlan, shape: tuple[int, int], ss: int, settings: Generation,
                   rng: np.random.Generator) -> Layer:
    """Relax the shared compartment labels while keeping one nucleus anchored per cell."""
    nuclei, _ = rasterise_fine(plan, shape, 1)
    fine_nuclei, _ = rasterise_fine(plan, shape, ss)
    if not plan.cells:
        empty = {"layer_initial_energy": 0.0, "layer_final_energy": 0.0,
                 "layer_initial_junction_length_px": 0, "layer_final_junction_length_px": 0,
                 "layer_moves_accepted": 0}
        return Layer(nuclei, nuclei.copy(), fine_nuclei, fine_nuclei.copy(), np.zeros(1), empty)
    if any(len(cell.nuclei) != 1 for cell in plan.cells):
        raise GenerationError("monolayer mechanics requires exactly one nucleus per cell")

    parents = np.zeros(len(plan.cells) + 1, np.uint32)
    radii = np.zeros(len(plan.cells) + 1, np.float64)
    for cell in plan.cells:
        parents[cell.nuclei[0].nucleus_id] = cell.cell_id
        radii[cell.cell_id] = cell.body_diameter / 2

    # Pin any native pixel that receives a nucleus subpixel so both sampling grids agree on ownership.
    seeds = parents[nuclei]
    for dy in range(ss):
        for dx in range(ss):
            sub = parents[fine_nuclei[dy::ss, dx::ss]]
            if ((seeds != 0) & (sub != 0) & (seeds != sub)).any():
                raise GenerationError("two nuclei compete for one monolayer pixel")
            seeds[sub != 0] = sub[sub != 0]
    if np.unique(nuclei[nuclei != 0]).size != len(plan.cells):
        raise GenerationError("monolayer needs a visible nucleus for every cell")
    initial = _grow_seeds(seeds)
    if label(initial, connectivity=1).max() != len(plan.cells):
        raise GenerationError("could not initialize connected monolayer compartments")

    requested_area = np.square(radii)
    target = requested_area * (initial.size / requested_area.sum())
    cells, metrics = _relax(initial, seeds > 0, target, settings, rng)
    fine_cells = cells.repeat(ss, axis=0).repeat(ss, axis=1)
    return Layer(nuclei, cells, fine_nuclei, fine_cells, target, metrics)
