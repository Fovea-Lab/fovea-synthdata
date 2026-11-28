import numpy as np
import pytest
from pydantic import ValidationError

from synthdata.generators.particle_tracking import ParticleTrackingGenerator


def test_motion_is_independent_of_optics_and_reproducible():
    generator = ParticleTrackingGenerator()
    design = generator.Design(frames=8, particles=7, size_px=32, seed=4)
    first = list(generator.frames(design))
    repeat = list(generator.frames(design))
    changed = list(generator.frames(design.model_copy(update={"bright_peak_photons": 150})))
    for t, ((images, truth), (same_images, same_truth), (changed_images, other_truth)) in enumerate(
        zip(first, repeat, changed, strict=True)
    ):
        assert truth == same_truth == other_truth
        assert [row["track_id"] for row in truth] == list(range(1, 8))
        assert all(row["frame"] == t and row["time_s"] == t * design.frame_interval_s for row in truth)
        assert list(images) == ["bright", "dim"]
        for name in images:
            assert images[name].shape == (32, 32)
            assert images[name].dtype == np.uint16
            np.testing.assert_array_equal(images[name], same_images[name])
        np.testing.assert_array_equal(images["dim"], changed_images["dim"])
        assert not np.array_equal(images["bright"], changed_images["bright"])
    assert first[0][1] != next(generator.frames(design.model_copy(update={"seed": 14})))[1]


def test_bound_pairs_preserve_separation_at_reflecting_walls():
    generator = ParticleTrackingGenerator()
    design = generator.Design(
        frames=9, particles=2, size_px=24, binding_radius_um=100, binding_probability=1,
        unbinding_probability=0, bound_diffusion_um2_s=100, frame_interval_s=20, seed=19,
    )
    movie = list(generator.frames(design))
    positions = np.array([[(r["x_px"], r["y_px"]) for r in rows] for _, rows in movie])
    assert positions.min() >= 0 and positions.max() <= design.size_px - 1
    separation = positions[:, 0] - positions[:, 1]
    np.testing.assert_allclose(separation, np.broadcast_to(separation[0], separation.shape))
    assert not np.allclose(positions[0], positions[-1])
    assert [row["partner_track_id"] for row in movie[0][1]] == [None, None]
    for _, rows in movie[1:]:
        assert all(row["bound"] for row in rows)
        assert [row["partner_track_id"] for row in rows] == [2, 1]
    forced_release = list(generator.frames(design.model_copy(update={"unbinding_probability": 1})))
    assert all(row["partner_track_id"] is None and not row["bound"] for row in forced_release[2][1])


def test_bright_image_agrees_with_true_coordinates_and_dim_can_be_dark():
    generator = ParticleTrackingGenerator()
    design = generator.Design(
        seed=13, frames=2, size_px=48, particles=1, bright_peak_photons=9000,
        dim_peak_photons=0, background_photons=0, free_diffusion_um2_s=0,
    )
    movie = list(generator.frames(design))
    for images, (particle,) in movie:
        y, x = np.unravel_index(np.argmax(images["bright"]), images["bright"].shape)
        assert abs(x - particle["x_px"]) < 0.65 and abs(y - particle["y_px"]) < 0.65
        assert not images["dim"].any()
    assert movie[0][1][0]["x_px"] == pytest.approx(movie[1][1][0]["x_px"])
    assert movie[0][1][0]["y_px"] == pytest.approx(movie[1][1][0]["y_px"])


@pytest.mark.parametrize("settings", [
    {"frames": 1}, {"dim_peak_photons": 70}, {"pixel_size_um": float("inf")},
    {"frames": 512, "size_px": 512}, {"frames": 512, "particles": 256},
])
def test_rejects_invalid_or_oversized_movies(settings):
    with pytest.raises(ValidationError):
        ParticleTrackingGenerator.Design(**settings)
