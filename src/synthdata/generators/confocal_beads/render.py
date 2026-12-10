"""Sample an effective confocal PSF for three inert fluorescent bead surrogates."""

import numpy as np
from scipy.special import ndtr

from synthdata.core.rng import stream

SHAPE_ZYX = (25, 64, 64)
CENTERS_XYZ_UM = (
    (1.038, 1.142, 0.661),
    (2.657, 1.456, 1.266),
    (1.574, 2.774, 1.783),
)
FWHM_PER_SIGMA = np.sqrt(8 * np.log(2))


def render(design):
    """Integrate over the lateral raster pitch and sample each axial focal position."""
    planes, height, width = SHAPE_ZYX
    pitch = design.pixel_size_um
    x_edges = (np.arange(width + 1) - 0.5) * pitch
    y_edges = (np.arange(height + 1) - 0.5) * pitch
    z_centers = np.arange(planes) * design.z_step_um
    lateral_sigma = design.lateral_fwhm_um / FWHM_PER_SIGMA
    axial_sigma = design.axial_fwhm_um / FWHM_PER_SIGMA

    expected = np.full(SHAPE_ZYX, design.background_electrons)
    for x_um, y_um, z_um in CENTERS_XYZ_UM:
        x = np.diff(ndtr((x_edges - x_um) / lateral_sigma))
        y = np.diff(ndtr((y_edges - y_um) / lateral_sigma))
        z = np.exp(-0.5 * ((z_centers - z_um) / axial_sigma) ** 2)
        expected += design.focus_electrons * z[:, None, None] * y[None, :, None] * x[None, None, :]

    shot = stream(design.seed, 0).poisson(expected)
    read = stream(design.seed, 1).normal(0, design.read_noise_electrons, SHAPE_ZYX)
    return np.rint(shot + read).clip(0, 65535).astype(np.uint16)
