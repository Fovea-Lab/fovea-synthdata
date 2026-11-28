"""Declarative display metadata for the catalog and generator editors."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
GeneratorType = TypeVar("GeneratorType", bound=type)


class _Definition(BaseModel):
    model_config = ConfigDict(extra="forbid")


class EditorField(_Definition):
    path: str = Field(pattern=r"^[A-Za-z_][\w-]*(\.[A-Za-z_][\w-]*)*$")
    label: Label | None = None
    widget: Literal["number", "text", "select", "checkbox"] | None = None
    quick: bool = Field(default=False, exclude=True)


class EditorGroup(_Definition):
    title: Label
    fields: list[EditorField] = Field(min_length=1)


class Editor(_Definition):
    groups: list[EditorGroup]
    extension: Label | None = None

    @model_validator(mode="after")
    def unique_fields(self):
        paths = [field.path for group in self.groups for field in group.fields]
        if len(paths) != len(set(paths)):
            raise ValueError("each editor field path must appear only once")
        return self


class CatalogDefinition(_Definition):
    title: Label
    description: Label
    applications: list[Label] = Field(min_length=1)
    tags: list[Label] = Field(default_factory=list)
    thumbnail: str | None = None
    thumbnail_alt: str | None = None
    editor: Editor

    @model_validator(mode="after")
    def unique_facets(self):
        for name in ("applications", "tags"):
            labels = getattr(self, name)
            if len({label.casefold() for label in labels}) != len(labels):
                raise ValueError(f"{name} contains duplicate labels")
        return self


@lru_cache
def read_catalog(path: Path) -> CatalogDefinition:
    try:
        return CatalogDefinition.model_validate_json(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError(f"invalid catalog definition {path}: {exc}") from exc


def catalog_from_json(path: Path):
    """Attach JSON presentation and compatible display attributes to a generator class."""
    definition = read_catalog(path)

    def decorate(generator: GeneratorType) -> GeneratorType:
        generator.title = definition.title
        generator.description = definition.description
        generator.applications = tuple(definition.applications)
        generator.tags = tuple(definition.tags)
        generator.thumbnail = definition.thumbnail
        generator.thumbnail_alt = definition.thumbnail_alt
        generator.editor = definition.editor
        generator.quick_settings = tuple(
            {"path": field.path, "label": field.label or field.path}
            for group in definition.editor.groups for field in group.fields if field.quick
        )
        return generator

    return decorate
