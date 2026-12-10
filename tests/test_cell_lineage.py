from collections import defaultdict

import numpy as np
import pytest
from pydantic import ValidationError
from scipy.ndimage import label as connected_components

from synthdata.generators.cell_lineage import CellLineageGenerator
from synthdata.generators.cell_lineage.design import CellLineageDesign
from synthdata.generators.cell_lineage.generator import Rod, _pack


@pytest.mark.parametrize("preset", ["small", "default", "large"])
def test_movie_matches_masks_and_binary_lineage(preset):
    generator = CellLineageGenerator()
    design = generator.load_design(generator.presets()[preset])
    lifespan = defaultdict(list)
    parents = {}
    daughters = defaultdict(set)
    previous_image = None
    count = 0
    for count, (images, rows) in enumerate(generator.frames(design), 1):
        t = count - 1
        image, labels = images["phase_contrast"], images["labels"]
        assert image.shape == labels.shape == (design.size_px, design.size_px)
        assert labels.dtype == np.uint16 and image.dtype == np.uint8
        assert previous_image is None or not np.array_equal(image, previous_image)
        previous_image = image
        ids = [row["track_id"] for row in rows]
        assert len(set(ids)) == len(rows)
        assert set(np.unique(labels)) == {0, *ids}
        for row in rows:
            cell = row["track_id"]
            assert labels[round(row["y_px"]), round(row["x_px"])] == cell
            assert (row["frame"], row["time_s"]) == (t, t * design.frame_interval_s)
            assert parents.setdefault(cell, row["parent_id"]) == row["parent_id"]
            lifespan[cell].append(t)
            if row["parent_id"] is not None:
                daughters[row["parent_id"]].add(cell)
    assert count == design.frames
    assert sum(parent is None for parent in parents.values()) == design.founders
    assert daughters
    if preset == "large":
        assert len(daughters) >= 10
        assert design.size_px * design.pixel_size_um == 48
    for parent, children in daughters.items():
        assert len(children) == 2
        assert all(lifespan[parent][-1] + 1 == lifespan[child][0] for child in children)
    assert all(ts == list(range(ts[0], ts[-1] + 1)) for ts in lifespan.values())


def test_contact_separates_coincident_capsules_without_shifting_pair_center():
    rods = [
        Rod(track_id=track_id, parent_id=None, generation=0, center=np.zeros(2),
            angle=0.0, width=0.9, birth_length=2.2, cycle_s=3600, age_s=0)
        for track_id in (1, 2)
    ]

    _pack(rods, field_um=16)

    projected_half_widths = [
        abs(rod.axis[1]) * (rod.length - rod.width) / 2 + rod.width / 2
        for rod in rods
    ]
    spacing = abs(rods[1].center[1] - rods[0].center[1])
    assert spacing >= sum(projected_half_widths) - 0.002
    np.testing.assert_allclose((rods[0].center + rods[1].center) / 2, 0, atol=1e-12)


def test_parent_pinches_in_images_and_masks_before_daughter_ids_appear():
    generator = CellLineageGenerator()
    design = generator.load_design(generator.presets()["small"])
    movie = generator.frames(design.model_copy(update={"noise_sd": 0}))
    waist_sizes = []
    midpoint_intensities = []
    for _ in range(4):
        images, rows = next(movie)
        (parent,) = rows
        assert parent["track_id"] == 1
        labels = images["labels"]
        assert set(np.unique(labels)) == {0, 1}
        assert connected_components(labels == 1)[1] == 1

        y, x = np.nonzero(labels == 1)
        angle = parent["angle_rad"]
        along = (x - parent["x_px"]) * np.cos(angle) + (y - parent["y_px"]) * np.sin(angle)
        waist_sizes.append(np.count_nonzero(np.abs(along) < 0.75))
        midpoint = round(parent["y_px"]), round(parent["x_px"])
        midpoint_intensities.append(images["phase_contrast"][midpoint])

    assert waist_sizes[0] > waist_sizes[2] > waist_sizes[3] > 0
    assert midpoint_intensities[0] < midpoint_intensities[1] < midpoint_intensities[2] < midpoint_intensities[3]

    images, daughters = next(movie)
    assert {row["track_id"]: row["parent_id"] for row in daughters} == {2: 1, 3: 1}
    assert set(np.unique(images["labels"])) == {0, 2, 3}


def test_noise_changes_images_while_preserving_the_simulated_colony():
    generator = CellLineageGenerator()
    clean = CellLineageDesign(frames=3, noise_sd=0)
    noisy = CellLineageDesign(frames=3, noise_sd=15)
    for a, b, c in zip(generator.frames(clean), generator.frames(clean), generator.frames(noisy), strict=True):
        assert a[1] == b[1] == c[1]
        assert np.array_equal(a[0]["phase_contrast"], b[0]["phase_contrast"])
        assert np.array_equal(a[0]["labels"], c[0]["labels"])
        assert not np.array_equal(a[0]["phase_contrast"], c[0]["phase_contrast"])


@pytest.mark.parametrize("values", [
    {"frames": 1},
    {"noise_sd": float("nan")},
    {"frames": 120, "founders": 6, "generation_time_s": 900},
    {"frames": 120, "size_px": 512},
    {"size_px": 96, "pixel_size_um": 0.065},
    {"frame_interval_s": 1800, "generation_time_s": 900},
])
def test_rejects_unsampled_or_oversized_movies(values):
    with pytest.raises(ValidationError):
        CellLineageDesign(**values)


def test_small_export_round_trips_known_lineage(tmp_path):
    import csv
    from tifffile import TiffFile

    generator = CellLineageGenerator()
    design = generator.load_design(generator.presets()["small"])
    generator.generate(design, tmp_path)
    with TiffFile(tmp_path / "truth/labels.tif") as labels, TiffFile(tmp_path / "images/phase_contrast.tif") as images:
        assert labels.series[0].shape == images.series[0].shape == (16, 128, 128)
        assert labels.series[0].axes == images.series[0].axes == "TYX"
        label_frames = labels.asarray()
    with (tmp_path / "truth/tracks.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    with (tmp_path / "truth/lineage.csv").open(newline="") as stream:
        tracks = list(csv.DictReader(stream))
    assert len(rows) == 35
    assert len(tracks) == 7
    assert len({row["parent_id"] for row in tracks if row["parent_id"]}) == 3
    for row in rows:
        y, x = round(float(row["y_px"])), round(float(row["x_px"]))
        assert label_frames[int(row["frame"]), y, x] == int(row["track_id"])
