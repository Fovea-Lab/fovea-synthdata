"""Expose a single calibrated optical z-stack through the SynthData catalog."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

import yaml

from synthdata.core.catalog import catalog_from_json
from synthdata.core.generator import GenerationError, prepare_output
from synthdata.core.provenance import write_manifest

from .design import ConfocalBeadsDesign

STACK_PATH = "images/beads.ome.tif"
TRUTH_PATH = "truth/beads.csv"


class OmeTiffWriter:
    name = "ome_tiff"

    def open(self, out, design, layout):
        from tifffile import TiffWriter

        (out / "images").mkdir()
        self.stream = TiffWriter(out / STACK_PATH, ome=True)
        self.metadata = layout

    def write(self, item):
        self.stream.write(item, photometric="minisblack", metadata=self.metadata)

    def close(self):
        self.stream.close()


@catalog_from_json(Path(__file__).with_name("catalog.json"))
class ConfocalBeadsGenerator:
    name = "confocal_beads"
    version = "0.1.0"
    Design = ConfocalBeadsDesign
    default_writer = OmeTiffWriter.name
    writers = {OmeTiffWriter.name: OmeTiffWriter}

    def presets(self):
        return {"small": Path(__file__).parent / "designs" / "small.yaml"}

    def load_design(self, source):
        if isinstance(source, Path) or (
            isinstance(source, str) and "\n" not in source and source.endswith((".yaml", ".yml"))
        ):
            source = yaml.safe_load(Path(source).read_text(encoding="utf-8"))
        elif isinstance(source, str):
            source = yaml.safe_load(source)
        return self.Design.model_validate(source)

    def dump_design(self, design):
        return yaml.safe_dump(self.load_design(design).model_dump(mode="json"), sort_keys=False)

    def preview(self, design, n_per_condition=1):
        from .render import render

        design = self.load_design(design)
        return render(design), design

    def contact_sheet(self, preview, tile=256):
        from .preview import contact_sheet

        return contact_sheet(*preview, tile)

    def generate(self, design, out, writer=None, workers=1, progress=None, overwrite=False):
        from .render import CENTERS_XYZ_UM, SHAPE_ZYX, render

        design = self.load_design(design)
        writer = writer or self.default_writer
        if writer not in self.writers:
            raise GenerationError(f"Unknown writer {writer!r}. Available format: {self.default_writer}")
        out = Path(out)
        prepare_output(out, overwrite)
        resolved = self.dump_design(design)
        image = render(design)
        spacing = dict(X=design.pixel_size_um, Y=design.pixel_size_um, Z=design.z_step_um)
        # tifffile otherwise assigns a time-based UUID to the OME header.
        dataset_id = uuid5(NAMESPACE_URL, f"fovea-synthdata/{self.name}/{self.version}/{resolved}")
        metadata = {"axes": "ZYX", "UUID": str(dataset_id)}
        for axis, pitch in spacing.items():
            metadata[f"PhysicalSize{axis}"] = pitch
            metadata[f"PhysicalSize{axis}Unit"] = "µm"
        output = self.writers[writer]()
        output.open(out, design, metadata)
        try:
            output.write(image)
        finally:
            output.close()
        if progress:
            progress(1, 1)

        (out / "design.yaml").write_text(resolved, encoding="utf-8")
        (out / "truth").mkdir()
        with (out / TRUTH_PATH).open("w", newline="", encoding="utf-8") as stream:
            rows = csv.writer(stream)
            rows.writerow(("bead_id", "x_um", "y_um", "z_um"))
            for bead_id, center in enumerate(CENTERS_XYZ_UM, start=1):
                rows.writerow((bead_id, *center))
        acquisition = {
            "synthetic": True,
            "image": STACK_PATH,
            "axes": "ZYX",
            "shape": SHAPE_ZYX,
            "spacing_xyz_um": spacing,
            "coordinates": "Zero-based sample centers. X increases right, Y down, and Z with plane index.",
            "intensity": "One count per detected electron, rounded and clipped to uint16.",
            "model": "Shift-invariant effective Gaussian PSF for subresolution point emitters. "
                     "Integrated over XY raster pixels and sampled at Z focal positions.",
        }
        (out / "acquisition.json").write_text(json.dumps(acquisition, indent=2) + "\n", encoding="utf-8")
        return write_manifest(
            out, generator=self.name, generator_version=self.version, seed=design.seed,
            design_yaml=resolved, writer=writer,
            extra={"n_stacks": 1, "n_planes": SHAPE_ZYX[0], "n_beads": len(CENTERS_XYZ_UM)},
        )

    def check(self, path, *, write=True):
        from .check import check

        return check(path, write=write)
