import numpy as np
import pytest
from pydantic import ValidationError

from synthdata.generators.hologram.design import HologramDesign
from synthdata.generators.hologram.render import calibration, iter_frames, iter_states, normalized_intensity


def point(**changes):
    base = dict(frame=0, track_id=8, material="silicone", x_um=2.3, y_um=3.1, z_um=16.,
                diameter_um=1.5, refractive_index=1.41)
    return {**base, **changes}


def test_sampling_conventions_and_input_bounds():
    for extra in (dict(sampling="field_of_view", field_width_um=8),
                  dict(sampling="magnification", sensor_pixel_um=6, magnification=24),
                  dict(sampling="pixel_size", pixel_size_um=.25)):
        design = HologramDesign(width_px=32, height_px=16, **extra)
        assert design.fov_xy_um == (8, 4)
        assert calibration(design)["origin_xy_um"] == [.125, .125]
    with pytest.raises(ValidationError, match="duplicate"):
        HologramDesign(trajectories=[point(), point()])
    with pytest.raises(ValidationError, match="outside the chamber"):
        HologramDesign(trajectories=[point(z_um=201)])
    with pytest.raises(ValidationError, match="outside this acquisition"):
        HologramDesign(frames=1, trajectories=[point(frame=1)])


def test_direct_multi_sphere_solver_with_index_above_and_below_medium():
    pytest.importorskip("pylorenzmie")
    from pylorenzmie.theory import Instrument, Sphere
    from pylorenzmie.theory.LorenzMie import LorenzMie

    design = HologramDesign(width_px=33, height_px=24, sampling="pixel_size", medium_index=1.4,
                            trajectories=[point(), point(track_id=2, x_um=3.4, z_um=22, refractive_index=1.36)])
    _, rows = next(iter_states(design))
    cal = calibration(design)
    pitch = cal["pixel_size_um"]
    instrument = Instrument(wavelength=design.wavelength_um, n_m=design.medium_index, magnification=pitch)
    spheres = [Sphere(x_p=r["x_um"]/pitch - .5, y_p=r["y_um"]/pitch - .5,
                      z_p=(r["z_um"] - design.focus_z_um)/pitch,
                      a_p=r["diameter_um"]/2, n_p=r["refractive_index"]) for r in rows]
    y, x = np.indices((design.height_px, design.width_px))
    reference = LorenzMie(coordinates=np.vstack([x.ravel(), y.ravel()]), particle=spheres,
                          instrument=instrument).hologram().reshape(y.shape)
    error = normalized_intensity(rows, cal) - reference
    assert np.sqrt(np.mean(error**2)) < 2e-4


def test_external_states_drive_pixels_and_shape():
    pytest.importorskip("pylorenzmie")
    config = dict(width_px=32, height_px=24, sampling="pixel_size", frames=3, shot_noise=False,
                  read_noise_electrons=0, blank_electrons=2000., offset_adu=80)
    design = HologramDesign(**config, trajectories=[
        point(shape="dimer"), point(frame=2, shape="dimer", angle_deg=90)])
    frames = list(iter_frames(design))
    assert [len(rows) for _, rows in frames] == [1, 0, 1]
    exposure = [images["hologram"] for images, _ in frames]
    assert np.all(exposure[1] == 2080)
    assert not np.array_equal(exposure[0], exposure[2])
    assert frames[0][1][0]["diffusion_um2_s"] is None
    assert frames[2][1][0]["time_s"] == pytest.approx(2/15)
    neutral = HologramDesign(**config, trajectories=[point(refractive_index=design.medium_index)])
    assert np.array_equal(next(iter_frames(neutral))[0]["hologram"], exposure[1])


def test_tail_pixel_and_motion_prefix_are_independent_of_run_length():
    pytest.importorskip("pylorenzmie")
    design = HologramDesign(width_px=24, height_px=16, frames=2, match_diameters=True)
    extended = design.model_copy(update={"frames": 5})
    early, full, tail = list(iter_frames(design)), list(iter_frames(extended)), list(iter_frames(extended, 2))
    for (image, truth), (reference, expected) in zip(early+tail, full, strict=True):
        assert np.array_equal(image["hologram"], reference["hologram"])
        assert truth == expected
    rows = full[0][1]
    for oil, protein in zip(rows[:2], rows[2:]):
        assert oil["diameter_um"] == protein["diameter_um"]
        assert oil["diffusion_um2_s"] == protein["diffusion_um2_s"]
        assert oil["drift_z_um_s"] == -protein["drift_z_um_s"] > 0
    fixed = design.model_copy(update={"motion": "static"})
    times = list(iter_states(fixed))
    for first, second in zip(times[0][1], times[1][1]):
        assert first["x_um"] == second["x_um"] and first["z_um"] == second["z_um"]
        assert first["diffusion_um2_s"] == first["drift_z_um_s"] == 0
