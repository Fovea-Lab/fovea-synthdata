"""Expose calibrated mixed-colloid acquisitions through the shared catalog."""

import csv
import json
import shutil
from importlib.metadata import version
from pathlib import Path

from synthdata.core.generator import GenerationError, prepare_output
from synthdata.core.provenance import read_manifest, sha256_file, write_manifest
from synthdata.generators.time_series import TimeSeriesGenerator

from .design import HologramDesign
from .render import TRUTH_COLUMNS, calibration, iter_frames


class HologramTiffWriter:
    """Write a single multidimensional TIFF series from a stream of camera frames."""

    def write(self, path, frames, design):
        import tifffile

        shape = (design.frames, design.height_px, design.width_px)
        tifffile.imwrite(
            path, data=frames, shape=shape, dtype="uint16", photometric="minisblack",
            metadata={"axes": "TYX", "frame_interval_s": design.frame_interval_s,
                      "pixel_size_um": design.sample_pitch_um},
        )


class HologramGenerator(TimeSeriesGenerator):
    name = "hologram"
    title = "Holographic microscopy"
    description = "Generate inline holograms of moving colloids with known 3D trajectories, sizes and materials."
    tags = ("Microscopy", "Holography", "3D", "Tracking", "Particles", "Time series")
    thumbnail = "/gallery/hologram.png"
    thumbnail_alt = "Interference fringes from silicone oil and protein aggregate models in a simulated hologram."
    version = "0.1.0"
    Design = HologramDesign
    writers = {"tiff": HologramTiffWriter}
    quick_settings = tuple({"path": field, "label": label} for field, label in (
        ("seed", "Random seed"), ("frames", "Frames"), ("fps", "Frames per second"),
        ("width_px", "Detector width (px)"), ("field_width_um", "Field width (µm)"),
        ("depth_um", "Chamber depth (µm)"),
    ))

    def preview(self, design, n_per_condition=1):
        from .preview import samples

        return samples(self.load_design(design), max(1, n_per_condition))

    def contact_sheet(self, preview, tile=256):
        from .preview import sheet

        return sheet(preview, tile)

    def preview_animation(self, design, tile=256):
        from .preview import animation, samples

        return animation(samples(self.load_design(design), 12), tile)

    def generate(self, design, out, writer=None, workers=1, progress=None, overwrite=False, *, parent=None):
        import tifffile

        design = self.load_design(design)
        if writer not in {None, self.default_writer}:
            raise GenerationError("Holograms use the tiff writer")
        out = Path(out)
        extra = {}
        start = 0
        if parent is not None:
            from .continuation import extension_design

            parent = Path(parent).resolve()
            if out.resolve().is_relative_to(parent) or parent.is_relative_to(out.resolve()):
                raise ValueError("parent and extended acquisitions require separate output folders")
            if extension_design(parent, design.frames) != design:
                raise ValueError("the extended acquisition must preserve the parent's design")
            previous = read_manifest(parent)
            if previous.generator_version != self.version or previous.extra.get("renderer_versions") != _versions():
                raise ValueError("continuation requires the same generator and rendering library versions")
            for name in ("movie.tif", "calibration.json", "truth/particles.csv"):
                if sha256_file(parent / name) != previous.files.get(name):
                    raise ValueError(f"parent acquisition differs from its manifest at {name}")
            start = previous.extra["n_frames"]
            extra["parent_manifest_sha256"] = sha256_file(parent / "manifest.json")
        prepare_output(out, overwrite)
        resolved = self.dump_design(design)
        (out / "design.yaml").write_text(resolved, encoding="utf-8")
        (out / "calibration.json").write_text(json.dumps(calibration(design), indent=2) + "\n", encoding="utf-8")
        (out / "truth").mkdir()
        table = out / "truth/particles.csv"
        if parent:
            shutil.copyfile(parent / "truth/particles.csv", table)
        with table.open("a", newline="", encoding="utf-8") as stream:
            states = csv.DictWriter(stream, fieldnames=TRUTH_COLUMNS)
            if not parent:
                states.writeheader()

            def exposures():
                if parent:
                    with tifffile.TiffFile(parent / "movie.tif") as source:
                        if len(source.pages) != start:
                            raise ValueError("parent movie length differs from its manifest")
                        for index, page in enumerate(source.pages, start=1):
                            if progress:
                                progress(index, design.frames)
                            yield page.asarray()
                for index, (images, rows) in enumerate(iter_frames(design, start_frame=start), start=start+1):
                    states.writerows(rows)
                    if progress:
                        progress(index, design.frames)
                    yield images["hologram"]

            self.writers[self.default_writer]().write(out / "movie.tif", exposures(), design)
        if design.trajectories:
            n_tracks = len({p.track_id for p in design.trajectories})
            observations = len(design.trajectories)
        else:
            n_tracks = sum(p.count for p in design.populations)
            observations = n_tracks * design.frames
            extra["extension"] = {"frames": design.frames, "fps": design.fps}
        extra.update(n_tracks=n_tracks, n_frames=design.frames, n_observations=observations, renderer_versions=_versions())
        return write_manifest(out, generator=self.name, generator_version=self.version, seed=design.seed,
                              design_yaml=resolved, writer=self.default_writer, extra=extra)


def _versions():
    return {name: version(name) for name in ("numpy", "pylorenzmie", "tifffile")}
