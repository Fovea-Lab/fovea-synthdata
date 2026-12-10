"""SynthData catalog integration and calibrated 3D dataset writer."""

import csv
import json
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

import yaml

from synthdata.core.catalog import catalog_from_json
from synthdata.core.generator import GenerationError, prepare_output
from synthdata.core.provenance import write_manifest

from .design import ConfocalCellDesign
from .files import BUNDLES_PATH, FOCI_PATH, IMAGE_CHANNELS, LABEL_CHANNELS, LABELS_PATH, STACK_PATH


class OmeTiffWriter:
    name = "ome_tiff"

    def open(self, out, design, layout):
        self.out = out
        self.spacing, self.dataset_key = layout
        (out / "images").mkdir()
        (out / "truth").mkdir()

    def write(self, item):
        from tifffile import imwrite

        image, labels = item
        for path, array, channels in (
            (STACK_PATH, image, IMAGE_CHANNELS),
            (LABELS_PATH, labels, LABEL_CHANNELS),
        ):
            # Fixed OME identifiers keep independently generated file hashes identical.
            metadata = {"axes": "CZYX", "Channel": {"Name": list(channels)},
                        "UUID": str(uuid5(NAMESPACE_URL, f"{self.dataset_key}/{path}"))}
            for axis, step in zip("XYZ", self.spacing, strict=True):
                metadata[f"PhysicalSize{axis}"] = step
                metadata[f"PhysicalSize{axis}Unit"] = "µm"
            imwrite(self.out / path, array, ome=True, photometric="minisblack",
                    metadata=metadata, compression="zlib")

    def close(self):
        pass  # imwrite closes each TIFF before returning.


@catalog_from_json(Path(__file__).with_name("catalog.json"))
class ConfocalCellGenerator:
    name = "confocal_cell"
    version = "0.1.0"
    Design = ConfocalCellDesign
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

        image, _, _, _ = render(self.load_design(design))
        return image

    def contact_sheet(self, preview, tile=256):
        from .preview import contact_sheet

        return contact_sheet(preview, tile)

    def generate(self, design, out, writer=None, workers=1, progress=None, overwrite=False):
        from .render import render
        from .scene import SPACING_XYZ_UM

        design = self.load_design(design)
        writer = writer or self.default_writer
        if writer not in self.writers:
            raise GenerationError(f"Unknown writer {writer!r}. Available format: {self.default_writer}")
        out = Path(out)
        prepare_output(out, overwrite)
        resolved = self.dump_design(design)
        image, labels, bundles, foci = render(design)
        dataset_key = f"fovea-synthdata/{self.name}/{self.version}/{resolved}"
        output = self.writers[writer]()
        output.open(out, design, (SPACING_XYZ_UM, dataset_key))
        try:
            output.write((image, labels))
        finally:
            output.close()

        (out / "design.yaml").write_text(resolved, encoding="utf-8")
        with (out / BUNDLES_PATH).open("w", newline="", encoding="utf-8") as stream:
            rows = csv.writer(stream)
            rows.writerow(("bundle_id", "point_index", "x_um", "y_um", "z_um", "radius_um"))
            for bundle in bundles:
                rows.writerows((bundle.id, i, *point, bundle.radius_um)
                               for i, point in enumerate(bundle.centerline_xyz_um))
        with (out / FOCI_PATH).open("w", newline="", encoding="utf-8") as stream:
            rows = csv.writer(stream)
            rows.writerow(("focus_id", "x_um", "y_um", "z_um", "bundle_id"))
            rows.writerows((focus.id, *focus.center_xyz_um, focus.bundle_id) for focus in foci)
        acquisition = {
            "synthetic": True,
            "image": STACK_PATH,
            "axes": "CZYX",
            "shape": list(image.shape),
            "channels": IMAGE_CHANNELS,
            "spacing_xyz_um": dict(zip("XYZ", SPACING_XYZ_UM, strict=True)),
            "coordinates": "Zero-based voxel centers. X increases right, Y down, and Z with plane index.",
            "intensity": "One count per detected electron, rounded and clipped to uint16.",
            "model": "Static spread-cell geometry and channel-specific effective Gaussian confocal blur.",
        }
        (out / "acquisition.json").write_text(json.dumps(acquisition, indent=2) + "\n", encoding="utf-8")
        if progress:
            progress(1, 1)
        return write_manifest(
            out, generator=self.name, generator_version=self.version, seed=design.seed,
            design_yaml=resolved, writer=writer,
            extra={"n_stacks": 1, "n_planes": image.shape[1], "n_bundles": len(bundles), "n_foci": len(foci)},
        )

    def check(self, path, *, write=True):
        from .check import check

        return check(path, write=write)
