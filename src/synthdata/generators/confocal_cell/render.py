"""Convert the intrinsic fluorophore scene to two synthetic confocal channels."""

from itertools import product

import numpy as np
from scipy.ndimage import gaussian_filter

from synthdata.core.rng import stream

from .scene import SHAPE_ZYX, SPACING_XYZ_UM, cell_and_cortex, geometry, object_region

FWHM_PER_SIGMA = np.sqrt(8 * np.log(2))


def _image(source, lateral_fwhm_um, axial_fwhm_um, design, channel):
    # The in-house bead phantom uses the same Gaussian width convention. Here we
    # convolve an extended source grid, with separate effective widths per color.
    fwhm_zyx = np.array([axial_fwhm_um, lateral_fwhm_um, lateral_fwhm_um])
    sigma = fwhm_zyx / (FWHM_PER_SIGMA * np.asarray(SPACING_XYZ_UM[::-1]))
    gaussian_filter(source, sigma, output=source, mode="constant")
    source += design.background_electrons
    output = np.empty(SHAPE_ZYX, dtype=np.uint16)
    shot_rng = stream(design.seed, channel, 0)
    read_rng = stream(design.seed, channel, 1)
    for z, expectation in enumerate(source):
        shot = shot_rng.poisson(expectation)
        read = read_rng.normal(0, design.read_noise_electrons, expectation.shape)
        output[z] = np.rint(shot + read).clip(0, 65535)
    return output


def _splat(source, xyz_um, signal):
    # Share a subvoxel emitter between its eight neighboring sample centers.
    fractional = xyz_um[::-1] / np.asarray(SPACING_XYZ_UM[::-1])
    base = np.floor(fractional).astype(int)
    weight = fractional - base
    for corner in product((0, 1), repeat=3):
        contribution = np.prod(np.where(corner, weight, 1 - weight))
        source[tuple(base + corner)] += signal * contribution


def render(design):
    bundles, foci = geometry()
    cell, cortex = cell_and_cortex()
    image = np.empty((2, *SHAPE_ZYX), dtype=np.uint16)
    labels = np.zeros((4, *SHAPE_ZYX), dtype=np.uint8)
    labels[0] = cell
    labels[1] = cortex
    actin = cell.astype(np.float32) * 3
    actin[cortex] += 20
    for bundle in bundles:
        region, mask = object_region(bundle.centerline_xyz_um, bundle.radius_um)
        labels[2][region][mask] = bundle.id
        actin[region][mask] += bundle.brightness * design.actin_electrons_per_source_voxel
    image[0] = _image(actin, design.actin_lateral_fwhm_um, design.actin_axial_fwhm_um, design, 0)
    del actin

    myosin = np.zeros(SHAPE_ZYX, dtype=np.float32)
    for focus in foci:
        region, mask = object_region(focus.center_xyz_um[None, :], 0.16)
        labels[3][region][mask] = focus.id
        _splat(myosin, focus.center_xyz_um, focus.brightness * design.myosin_electrons_per_focus)
    image[1] = _image(myosin, design.myosin_lateral_fwhm_um, design.myosin_axial_fwhm_um, design, 1)
    return image, labels, bundles, foci
