"""Public Python interface for discovering, configuring, and running generators."""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from typing import TYPE_CHECKING, Any, TypedDict

import yaml
from pydantic import BaseModel

from synthdata.core import registry
from synthdata.core.generator import ProgressFn
from synthdata.core.provenance import Manifest, read_manifest

if TYPE_CHECKING:
    from PIL import Image
    from synthdata.generators.cell_plate.check import Report as CellReport
    from synthdata.generators.confocal_beads.check import Report as ConfocalReport
    from synthdata.generators.confocal_cell.check import Report as ConfocalCellReport
    from synthdata.generators.particle_plate.check import Report as ParticleReport
    from synthdata.report.build import ReportResult


def list_generators() -> list[str]:
    """Return the names of the available generators."""
    return registry.names()


class GeneratorSummary(TypedDict):
    name: str
    title: str
    description: str
    applications: list[str]
    tags: list[str]
    thumbnail: str | None
    thumbnail_alt: str | None


def _summary(name: str, gen: Any) -> GeneratorSummary:
    # Display fields are optional on programmatically registered generators.
    return {
        "name": name,
        "title": getattr(gen, "title", name.replace("_", " ").capitalize()),
        "description": getattr(gen, "description", ""),
        "applications": list(getattr(gen, "applications", ())),
        "tags": list(getattr(gen, "tags", ())),
        "thumbnail": getattr(gen, "thumbnail", None),
        "thumbnail_alt": getattr(gen, "thumbnail_alt", None),
    }


def _search_text(text: str) -> str:
    return text.casefold().replace("_", " ").replace("-", " ")


def catalog(*, q: str = "", application: str = "", tag: str = "") -> list[GeneratorSummary]:
    """Search display metadata and filter by exact application and tag, ignoring case."""
    terms = _search_text(q).split()
    application, tag = application.strip().casefold(), tag.strip().casefold()
    entries = []
    for name in list_generators():
        row = _summary(name, registry.catalog_source(name))
        if application and application not in (label.casefold() for label in row["applications"]):
            continue
        if tag and tag not in (label.casefold() for label in row["tags"]):
            continue
        text = " ".join([name, row["title"], row["description"], *row["applications"], *row["tags"]])
        searchable = _search_text(text)
        if all(term in searchable for term in terms):
            entries.append(row)
    return entries


def _preset_paths(generator: str) -> dict[str, Path]:
    gen = registry.get(generator)
    # Older programmatically registered generators may have no bundled presets.
    return gen.presets() if hasattr(gen, "presets") else {}


def list_presets(generator: str) -> list[str]:
    """Return qualified preset IDs for one generator."""
    return [f"{generator}/{name}" for name in sorted(_preset_paths(generator))]


def describe_generator(name: str) -> dict[str, Any]:
    """Describe the settings (JSON Schema), formats, presets, and operations."""
    gen = registry.get(name)
    capabilities = ["validate", "preview", "generate"]
    if hasattr(gen, "preview_animation"):
        capabilities.append("animation")
    if hasattr(gen, "check"):
        capabilities.append("check")
    if hasattr(gen, "report_inputs"):
        capabilities.append("report")
    quick = [dict(field) for field in getattr(gen, "quick_settings", ())]
    editor = getattr(gen, "editor", None)
    groups = [{"title": "Settings", "fields": quick}] if quick else []
    return {
        **_summary(name, gen),
        "version": gen.version,
        "presets": list_presets(name),
        "quick_settings": quick,
        "editor": editor.model_dump(exclude_none=True) if editor is not None else {"groups": groups},
        "writers": sorted(gen.writers),
        "default_writer": gen.default_writer,
        "capabilities": capabilities,
        "settings_schema": gen.Design.model_json_schema(),
    }


def preset_yaml(preset: str) -> str:
    """Return the original bundled YAML text, including example comments."""
    generator, separator, name = preset.partition("/")
    if not separator or not generator or not name or "/" in name:
        raise ValueError("use a preset ID of the form generator/preset")
    presets = _preset_paths(generator)
    if name not in presets:
        raise KeyError(f"unknown preset {preset!r}; available for {generator}: {', '.join(sorted(presets))}")
    return presets[name].read_text(encoding="utf-8")


def load_preset(preset: str) -> dict[str, Any]:
    """Load an independent, editable copy of the settings in a bundled preset."""
    return yaml.safe_load(preset_yaml(preset))


def validate_design(design: dict | BaseModel) -> BaseModel:
    """Validate the settings and return the generator's typed design with defaults."""
    _, validated = registry.resolve_design(design)
    return validated


@contextmanager
def _dependencies(extra: str):
    try:
        yield
    except ModuleNotFoundError as exc:
        raise ImportError(f"missing dependency {exc.name!r}; install 'fovea-synthdata[{extra}]'") from exc


def preview(design: dict | BaseModel, *, per_condition: int = 1, tile: int = 256) -> Image.Image:
    """Render the configured generator's contact sheet in memory."""
    if per_condition < 1 or tile < 32:
        raise ValueError("per_condition must be at least 1 and tile must be at least 32")
    gen, validated = registry.resolve_design(design)
    with _dependencies(gen.name):
        return gen.contact_sheet(gen.preview(validated, per_condition), tile=tile)


def preview_animation(design: dict | BaseModel, *, tile: int = 256) -> bytes:
    """Render a short GIF across the configured time series, with reference annotations."""
    if not 32 <= tile <= 512:
        raise ValueError("animation tile size must be between 32 and 512 pixels")
    gen, validated = registry.resolve_design(design)
    if not hasattr(gen, "preview_animation"):
        raise ValueError(f"{gen.name} does not generate a time series")
    with _dependencies(gen.name):
        return gen.preview_animation(validated, tile=tile)


def generate(
    design: dict | BaseModel,
    out: str | Path,
    *,
    writer: str | None = None,
    workers: int = 1,
    progress: ProgressFn | None = None,
    overwrite: bool = False,
) -> Manifest:
    """Write a dataset and return its manifest, including the seed and file checksums."""
    if workers < 1:
        raise ValueError("workers must be at least 1")
    gen, validated = registry.resolve_design(design)
    with _dependencies(gen.name):
        return gen.generate(validated, Path(out), writer=writer, workers=workers,
                            progress=progress, overwrite=overwrite)


def check(dataset: str | Path, *, write: bool = True) -> CellReport | ConfocalReport | ConfocalCellReport | ParticleReport:
    """Run the dataset generator's recoverability checks; inspect report.passed."""
    path = Path(dataset)
    gen = registry.get(read_manifest(path).generator)
    if not hasattr(gen, "check"):
        raise ValueError(f"no check is implemented for generator {gen.name!r}")
    with _dependencies(gen.name):
        return gen.check(path, write=write)


def extend_hologram(dataset: str | Path, target_frames: int, out: str | Path, *,
                    workers: int = 1, progress: ProgressFn | None = None) -> Manifest:
    """Append camera frames from a completed generated population into a child dataset."""
    from synthdata.generators.hologram.continuation import publish_extension

    with _dependencies("hologram"):
        return publish_extension(dataset, target_frames, out, workers=workers, progress=progress)


def report(dataset: str | Path, out: str | Path | None = None, *,
           sections: list[str] | None = None, overwrite: bool = False) -> ReportResult:
    """Build an HTML truth report for a generator that supports reporting."""
    path = Path(dataset)
    gen = registry.get(read_manifest(path).generator)
    if not hasattr(gen, "report_inputs"):
        raise ValueError(f"no report is implemented for generator {gen.name!r}")
    with _dependencies("report"):
        from synthdata.report import build_report

        return build_report(gen.report_inputs(path), Path(out) if out is not None else path / "report",
                            sections=sections, overwrite=overwrite)
