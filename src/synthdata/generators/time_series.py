"""Common dataset layout for seeded, single-field microscopy time series."""

from __future__ import annotations

import csv
import json
from contextlib import ExitStack
from importlib.resources import files
from pathlib import Path

import yaml

from synthdata.core.generator import GenerationError, prepare_output
from synthdata.core.provenance import write_manifest


class TiffSeriesWriter:
    """Append each camera exposure to its own TYX stack and stream object observations."""

    def open(self, out, design, layout=None):
        self.out = Path(out)
        (self.out / "images").mkdir()
        (self.out / "truth").mkdir()
        self.resources = ExitStack()
        self.stacks = {}
        self.csv = None
        self.tracks = {}
        self.rows_written = 0
        self.has_parents = False

    def write(self, item):
        from tifffile import TiffWriter

        images, rows = item
        for key, image in images.items():
            if key not in self.stacks:
                directory = "truth" if key == "labels" else "images"
                self.stacks[key] = self.resources.enter_context(TiffWriter(self.out / directory / f"{key}.tif"))
            self.stacks[key].write(image, contiguous=True, photometric="minisblack", metadata={"axes": "TYX"})
        for row in rows:
            if self.csv is None:
                stream = self.resources.enter_context((self.out / "truth/tracks.csv").open("w", newline="", encoding="utf-8"))
                self.csv = csv.DictWriter(stream, fieldnames=list(row))
                self.csv.writeheader()
                self.has_parents = "parent_id" in row
            self.csv.writerow(row)
            track_id, frame = row["track_id"], row["frame"]
            if track_id not in self.tracks:
                self.tracks[track_id] = [row.get("parent_id"), frame, frame]
            self.tracks[track_id][2] = frame
            self.rows_written += 1

    def close(self):
        self.resources.close()

    def write_lineage(self):
        with (self.out / "truth/lineage.csv").open("w", newline="", encoding="utf-8") as stream:
            table = csv.writer(stream)
            table.writerow(["track_id", "parent_id", "first_frame", "last_frame"])
            for track_id, (parent, first, last) in sorted(self.tracks.items()):
                table.writerow([track_id, parent, first, last])


class TimeSeriesGenerator:
    """Subclasses yield the observed images and object truth for successive time points."""

    default_writer = "tiff"
    writers = {"tiff": TiffSeriesWriter}

    def presets(self):
        directory = files(type(self).__module__.rsplit(".", 1)[0]).joinpath("designs")
        return {p.name[:-5]: p for p in directory.iterdir() if p.name.endswith(".yaml")}

    def load_design(self, source):
        if isinstance(source, self.Design):
            return source
        if isinstance(source, Path) or (isinstance(source, str) and "\n" not in source
                                       and source.endswith((".yaml", ".yml"))):
            source = yaml.safe_load(Path(source).read_text(encoding="utf-8"))
        elif isinstance(source, str):
            source = yaml.safe_load(source)
        return self.Design.model_validate(source)

    def dump_design(self, design):
        return yaml.safe_dump(self.load_design(design).model_dump(mode="json"), sort_keys=False)

    def preview(self, design, n_per_condition=1):
        from .time_series_preview import sample_movie

        return sample_movie(self, self.load_design(design), count=3)

    def contact_sheet(self, preview, tile=256):
        from .time_series_preview import contact_sheet

        return contact_sheet(preview, tile)

    def preview_animation(self, design, tile=256):
        from .time_series_preview import animation, sample_movie

        return animation(sample_movie(self, self.load_design(design), count=36), tile)

    def generate(self, design, out, writer=None, workers=1, progress=None, overwrite=False):
        design = self.load_design(design)
        writer = writer or self.default_writer
        if writer not in self.writers:
            raise GenerationError(f"Unknown writer {writer!r}. Available formats: {', '.join(self.writers)}")
        out = Path(out)
        prepare_output(out, overwrite)
        resolved = self.dump_design(design)
        (out / "design.yaml").write_text(resolved, encoding="utf-8")
        output = self.writers[writer]()
        output.open(out, design)
        try:
            for index, frame in enumerate(self.frames(design), start=1):
                output.write(frame)
                if progress:
                    progress(index, design.frames)
        finally:
            output.close()
        if output.has_parents:
            output.write_lineage()
        acquisition = {
            "axes": "TYX", "frames": design.frames, "frame_interval_s": design.frame_interval_s,
            "pixel_size_um": design.pixel_size_um, "shape": [design.frames, design.size_px, design.size_px],
            "time_origin_s": 0, "coordinates": "Zero-based pixel centers; x increases right and y down.",
            "observations": {k: f"images/{k}.tif" for k in output.stacks if k != "labels"},
            "model": self.model_description, "method_reference": self.method_reference,
        }
        (out / "acquisition.json").write_text(json.dumps(acquisition, indent=2) + "\n", encoding="utf-8")
        return write_manifest(out, generator=self.name, generator_version=self.version, seed=design.seed,
                              design_yaml=resolved, writer=writer,
                              extra={"n_frames": design.frames, "n_tracks": len(output.tracks),
                                     "n_observations": output.rows_written})
