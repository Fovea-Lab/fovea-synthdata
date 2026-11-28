"""Inline vector Lorenz–Mie fields and trajectories in object-space micrometres."""

from collections import defaultdict

import numpy as np


TRUTH_COLUMNS = (
    "frame", "time_s", "track_id", "material", "shape", "x_um", "y_um", "z_um",
    "diameter_um", "refractive_index", "angle_deg", "hydrodynamic_radius_um",
    "diffusion_um2_s", "drift_z_um_s",
)


def calibration(design):
    """Only quantities available to an observer, independent of specimen and motion."""
    pitch = design.sample_pitch_um
    return {
        "axes": "TYX", "width": design.width_px, "height": design.height_px,
        "frames": design.frames, "fps": design.fps, "frame_interval_s": design.frame_interval_s,
        "time_origin_s": 0, "pixel_size_um": pitch, "origin_xy_um": [pitch / 2, pitch / 2],
        "fov_xy_um": list(design.fov_xy_um), "sample_depth_um": design.depth_um,
        "focus_z_um": design.focus_z_um, "z_bounds_um": [-design.focus_z_um, design.depth_um-design.focus_z_um],
        "wavelength_um": design.wavelength_um, "medium_index": design.medium_index,
        "temperature_k": design.temperature_k, "viscosity_mpa_s": design.viscosity_mpa_s,
        "gain_adu_per_electron": design.gain_adu_per_electron, "offset_adu": design.offset_adu,
        "blank_electrons": design.blank_electrons, "read_noise_electrons": design.read_noise_electrons,
        "shot_noise": design.shot_noise,
        "coordinates": "x increases with column, y with row, world z increases away from the detector. "
                       "Optical defocus is world z minus focus_z_um. Frame 0 is at time 0.",
        "model": "Independent nonabsorbing Lorenz-Mie spheres in a homogeneous medium, coherent "
                 "vector-field sum and x-polarized unit plane wave. Point-sampled pixels and instantaneous "
                 "exposures. A dimer consists of two touching equal-volume lobes in the detector plane. "
                 "Neglects inter-particle and inter-lobe multiple scattering, aberrations and finite aperture.",
    }


def _initialize(design):
    bounds = np.array([*design.fov_xy_um, design.depth_um])
    rng = np.random.default_rng(np.random.SeedSequence([design.seed, 1]))
    n_max = max((pop.count for pop in design.populations), default=0)
    shared_quantiles = rng.random(n_max) if design.match_diameters else None
    positions, particles = [], []
    viscosity = design.viscosity_mpa_s * 1e-3
    for pop in design.populations:
        for local_id in range(pop.count):
            quantile = rng.random() if shared_quantiles is None else shared_quantiles[local_id]
            diameter = pop.diameter_min_um + quantile * (pop.diameter_max_um - pop.diameter_min_um)
            radius_m = diameter * .5e-6
            hydro_m = pop.hydrodynamic_ratio * radius_m
            diffusion = 1e12 * 1.380649e-23 * design.temperature_k / (6 * np.pi * viscosity * hydro_m)
            settling = -1e6 * 2 * pop.density_contrast_kg_m3 * 9.80665 * radius_m**3 / (9 * viscosity * hydro_m)
            moving = design.motion == "brownian"
            particles.append(dict(
                track_id=len(particles)+1, material=pop.material, shape=pop.shape,
                diameter_um=float(diameter), refractive_index=rng.uniform(pop.index_min, pop.index_max),
                angle_deg=pop.initial_angle_deg, rotation_deg_s=pop.rotation_deg_s,
                hydrodynamic_radius_um=float(hydro_m * 1e6), diffusion_um2_s=float(diffusion) if moving else 0.,
                drift_z_um_s=float(settling+design.flow_z_um_s) if moving else 0.,
            ))
            positions.append(rng.random(3) * bounds)
    return particles, np.array(positions, dtype=float).reshape(-1, 3), bounds


def iter_states(design, start_frame=0, stop_frame=None):
    """Yield frame-number/rows pairs. Skipping optical frames replays only cheap motion steps."""
    stop = design.frames if stop_frame is None else stop_frame
    if not 0 <= start_frame <= stop <= design.frames:
        raise ValueError("requested frame interval is outside this acquisition")
    if design.trajectories:
        by_frame = defaultdict(list)
        for point in design.trajectories:
            if start_frame <= point.frame < stop:
                by_frame[point.frame].append(point)
        for frame in range(start_frame, stop):
            rows = []
            for point in sorted(by_frame[frame], key=lambda point: point.track_id):
                rows.append({**point.model_dump(), "time_s": frame/design.fps,
                             "hydrodynamic_radius_um": None, "diffusion_um2_s": None, "drift_z_um_s": None})
            yield frame, rows
        return

    particles, positions, bounds = _initialize(design)
    dt = design.frame_interval_s
    sigma = np.sqrt(2 * dt * np.array([p["diffusion_um2_s"] for p in particles]))[:, None]
    velocities = np.array([[design.flow_x_um_s, design.flow_y_um_s, p["drift_z_um_s"]]
                           for p in particles]).reshape(-1, 3)
    for frame in range(stop):
        if frame and design.motion == "brownian":
            rng = np.random.default_rng(np.random.SeedSequence([design.seed, 2, frame]))
            displaced = positions + dt * velocities + sigma * rng.normal(size=positions.shape)
            # Reflect every step at the chamber faces, including multi-face overshoots.
            phase = np.remainder(displaced, 2 * bounds)
            positions = np.minimum(phase, 2 * bounds - phase)
        if frame < start_frame:
            continue
        rows = []
        for prop, xyz in zip(particles, positions):
            row = prop.copy()
            rotation = row.pop("rotation_deg_s")
            row["angle_deg"] = (row["angle_deg"] + rotation * frame * dt) % 360
            row.update(frame=frame, time_s=frame/design.fps, x_um=float(xyz[0]),
                       y_um=float(xyz[1]), z_um=float(xyz[2]))
            rows.append(row)
        yield frame, rows


def _components(rows):
    for row in rows:
        radius = row["diameter_um"] / 2
        x, y, z = (row[k] for k in ("x_um", "y_um", "z_um"))
        index = row["refractive_index"]
        if row["shape"] == "sphere":
            yield x, y, z, radius, index
        else:
            lobe = radius / np.cbrt(2.)
            theta = np.deg2rad(row["angle_deg"])
            dx, dy = lobe*np.cos(theta), lobe*np.sin(theta)
            yield x-dx, y-dy, z, lobe, index
            yield x+dx, y+dy, z, lobe, index


def _radial_fields(radius, defocus, rho_max, step, instrument, index):
    """Interpolate demodulated fields along symmetry rays of the polarized sphere."""
    from pylorenzmie.theory import Sphere
    from pylorenzmie.theory.LorenzMie import LorenzMie

    rho = np.arange(int(np.ceil(rho_max / step)) + 2, dtype=float) * step
    samples = rho / instrument.magnification
    zeros = np.zeros_like(samples)
    coords = np.stack((np.r_[samples, zeros], np.r_[zeros, samples]))
    sphere = Sphere(z_p=defocus / instrument.magnification, a_p=radius, n_p=index)
    field = LorenzMie(coordinates=coords, particle=sphere, instrument=instrument).field()
    count = len(rho)
    parallel, perpendicular, axial = field[0, :count], field[0, count:], field[2, :count]
    k = 2*np.pi * instrument.n_m / instrument.wavelength
    demodulate = np.exp(-1j * k * (np.hypot(rho, defocus) - defocus))
    amplitudes = np.array([perpendicular, parallel - perpendicular, axial]) * demodulate
    return amplitudes, np.diff(amplitudes, axis=1)


def normalized_intensity(rows, cal):
    """Sum the incident and all scattered vector fields before taking squared magnitude."""
    from pylorenzmie.theory import Instrument

    width, height, pitch = cal["width"], cal["height"], cal["pixel_size_um"]
    x = cal["origin_xy_um"][0] + np.arange(width)*pitch
    y = cal["origin_xy_um"][1] + np.arange(height)*pitch
    instrument = Instrument(wavelength=cal["wavelength_um"], n_m=cal["medium_index"], magnification=pitch)
    k = 2 * np.pi * instrument.n_m / instrument.wavelength
    step = min(.05, cal["wavelength_um"] / (8*cal["medium_index"]))
    field = np.zeros((3, height, width), dtype=np.complex128)
    field[0] = 1
    for cx, cy, cz, radius, index in _components(rows):
        if index == cal["medium_index"]:
            continue
        dx, dy, z = x - cx, y - cy, cz - cal["focus_z_um"]
        max_rho = np.hypot(np.abs(dx).max(), np.abs(dy).max())
        amps, slopes = _radial_fields(radius, z, max_rho, step, instrument, index)
        for start in range(0, height, 64):
            tile = slice(start, start+64)
            rho = np.hypot(dx, dy[tile, None])
            t = rho / step
            i = t.astype(np.intp)
            frac = t - i
            cos_phi = np.divide(dx, rho, out=np.ones_like(rho), where=rho != 0)
            sin_phi = np.divide(dy[tile, None], rho, out=np.zeros_like(rho), where=rho != 0)
            phase = np.exp(1j*k*(np.hypot(rho, z) - z))
            perpendicular = amps[0, i] + frac*slopes[0, i]
            difference = (amps[1, i] + frac*slopes[1, i]) * cos_phi
            axial = amps[2, i] + frac*slopes[2, i]
            field[0, tile] += phase * (perpendicular + difference*cos_phi)
            field[1, tile] += phase * difference * sin_phi
            field[2, tile] += phase * axial * cos_phi
    intensity = np.zeros((height, width))
    for component in field:
        intensity += component.real**2 + component.imag**2
    return intensity


def iter_frames(design, start_frame=0, stop_frame=None):
    """Yield one uint16 observation and its matching material states at a time."""
    cal = calibration(design)
    for frame, rows in iter_states(design, start_frame, stop_frame):
        electrons = normalized_intensity(rows, cal) * design.blank_electrons
        camera = np.random.default_rng(np.random.SeedSequence([design.seed, 3, frame]))
        if design.shot_noise:
            electrons = camera.poisson(electrons).astype(float)
        if design.read_noise_electrons:
            electrons += camera.normal(0, design.read_noise_electrons, electrons.shape)
        adu = np.rint(electrons * design.gain_adu_per_electron + design.offset_adu)
        yield {"hologram": np.clip(adu, 0, 65535).astype(np.uint16)}, rows
