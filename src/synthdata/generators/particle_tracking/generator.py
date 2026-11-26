"""Paired fluorescence movies of Brownian particles that bind in encounters.

The free/bound scenario draws on the second AnDi Challenge (Muñoz-Gil et al.,
2025, doi:10.1038/s41467-025-61949-x). This is a native Brownian simulation.
AnDi 2.1.13 requires NumPy <=1.26.4 and the catalog uses NumPy >=2.
"""

import numpy as np

from synthdata.generators.time_series import TimeSeriesGenerator
from .design import ParticleTrackingDesign


def _reflect(values, low, high):
    """Fold overshoots into the allowed interval, including multiple reflections."""
    width = high - low
    period = np.where(width == 0, 1.0, 2 * width)
    reflected = low + width - np.abs(np.mod(values - low, period) - width)
    return np.where(width == 0, low, reflected)


def _advance(xy, partner, pair_indices, design, rng):
    left, right = pair_indices
    # Release each bound pair once. Released particles can bind on the next step.
    paired = np.flatnonzero(partner > np.arange(partner.size))
    released = paired[rng.random(len(paired)) < design.unbinding_probability]
    eligible = partner < 0
    partner[partner[released]] = -1
    partner[released] = -1
    if design.binding_probability > 0:
        nearby = np.sum((xy[left] - xy[right]) ** 2, axis=1) <= (
            design.binding_radius_um / design.pixel_size_um
        ) ** 2
        candidates = np.flatnonzero(eligible[left] & eligible[right] & nearby)
        candidates = candidates[rng.random(len(candidates)) < design.binding_probability]
        for index in rng.permutation(candidates):
            a, b = left[index], right[index]
            if partner[a] == -1 and partner[b] == -1:
                partner[a], partner[b] = b, a

    free = partner < 0
    limit = design.size_px - 1.0
    scale = np.sqrt(2 * design.frame_interval_s) / design.pixel_size_um
    free_steps = rng.normal(size=(free.sum(), 2)) * scale * np.sqrt(design.free_diffusion_um2_s)
    xy[free] = _reflect(xy[free] + free_steps, 0.0, limit)

    # Bound partners translate together. Reflect the midpoint within tighter
    # bounds to preserve separation even when a pair reaches the edge.
    a = np.flatnonzero(partner > np.arange(partner.size))
    b = partner[a]
    offset = (xy[b] - xy[a]) / 2
    centers = (xy[a] + xy[b]) / 2
    steps = rng.normal(size=centers.shape) * scale * np.sqrt(design.bound_diffusion_um2_s)
    centers = _reflect(centers + steps, np.abs(offset), limit - np.abs(offset))
    xy[a], xy[b] = centers - offset, centers + offset


def _spots(xy, size, sigma):
    """Sample Gaussian intensity at integer pixel centers within four sigma."""
    signal = np.zeros((size, size))
    radius = int(np.ceil(4 * sigma))
    for x, y in xy:
        col, row = int(np.rint(x)), int(np.rint(y))
        x0, x1 = max(0, col - radius), min(size, col + radius + 1)
        y0, y1 = max(0, row - radius), min(size, row + radius + 1)
        dx = (np.arange(x0, x1) - x) / sigma
        dy = (np.arange(y0, y1) - y) / sigma
        signal[y0:y1, x0:x1] += np.outer(np.exp(-0.5 * dy**2), np.exp(-0.5 * dx**2))
    return signal


class ParticleTrackingGenerator(TimeSeriesGenerator):
    name = "particle_tracking"
    title = "Particle tracking"
    description = "Track fluorescent particles that bind and move together in matched bright and dim movies."
    tags = ("Microscopy", "Tracking", "Particles", "Time series", "Fluorescence")
    thumbnail = "/gallery/particle_tracking.png"
    thumbnail_alt = "Fluorescent point particles and their paths across successive frames."
    method_reference = "https://doi.org/10.1038/s41467-025-61949-x"
    model_description = (
        "A native two-dimensional Brownian simulation pairs nearby particles for shared motion, "
        "then renders their positions twice with Gaussian spots and Poisson photon counts."
    )
    display_names = {"bright": "Bright signal", "dim": "Dim signal"}
    version = "0.1.0"
    Design = ParticleTrackingDesign
    quick_settings = (
        {"path": "particles", "label": "Particles"},
        {"path": "frames", "label": "Frames"},
        {"path": "free_diffusion_um2_s", "label": "Free diffusion (µm²/s)"},
        {"path": "binding_probability", "label": "Binding chance per frame"},
        {"path": "dim_peak_photons", "label": "Dim signal (peak photons)"},
        {"path": "seed", "label": "Random seed"},
    )

    def frames(self, design: ParticleTrackingDesign):
        streams = np.random.SeedSequence(design.seed).spawn(4)
        motion, background_rng, bright_rng, dim_rng = map(np.random.default_rng, streams)
        xy = motion.uniform(0, design.size_px - 1, (design.particles, 2))
        partner = np.full(design.particles, -1, dtype=int)
        pairs = np.triu_indices(design.particles, 1)
        for frame in range(design.frames):
            if frame:
                _advance(xy, partner, pairs, design, motion)
            spot = _spots(xy, design.size_px, design.psf_sigma_px)
            background = background_rng.poisson(design.background_photons, spot.shape)
            bright = background + bright_rng.poisson(spot * design.bright_peak_photons)
            dim = background + dim_rng.poisson(spot * design.dim_peak_photons)
            # Simulate a saturating 16-bit detector and keep raw photon counts.
            images = {
                "bright": bright.clip(max=65535).astype("uint16"),
                "dim": dim.clip(max=65535).astype("uint16"),
            }
            rows = [
                {
                    "frame": frame,
                    "time_s": frame * design.frame_interval_s,
                    "track_id": index + 1,
                    "x_px": float(x),
                    "y_px": float(y),
                    "bound": bool(partner[index] >= 0),
                    "partner_track_id": int(partner[index]) + 1 if partner[index] >= 0 else None,
                }
                for index, (x, y) in enumerate(xy)
            ]
            yield images, rows
