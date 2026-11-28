import json

import pytest
import yaml
from pydantic import BaseModel, ValidationError
from typer.testing import CliRunner
from jsonschema import Draft202012Validator

from synthdata import sdk
from synthdata.cli import app
from synthdata.core import registry
from synthdata.core.catalog import catalog_from_json


@pytest.mark.parametrize("name", ["particle_plate", "cell_plate"])
def test_public_catalog_and_editable_preset(tmp_path, monkeypatch, name):
    monkeypatch.chdir(tmp_path)
    catalog = sdk.describe_generator(name)
    assert catalog["default_writer"] in catalog["writers"]
    assert "plate" in catalog["settings_schema"]["properties"]
    assert "check" in catalog["capabilities"]
    assert ("report" in catalog["capabilities"]) == (name == "particle_plate")
    preset = f"{name}/small"
    assert preset in catalog["presets"]

    cli = CliRunner()
    assert json.loads(cli.invoke(app, ["describe", name]).stdout) == catalog
    assert cli.invoke(app, ["preset", "list", name]).stdout.splitlines() == catalog["presets"]
    out = tmp_path / "mine.yaml"
    result = cli.invoke(app, ["preset", "export", preset, "-o", str(out)])
    assert result.exit_code == 0, result.output
    settings = sdk.load_preset(preset)
    assert catalog["quick_settings"]
    for field in catalog["quick_settings"]:
        value = settings
        for key in field["path"].split("."):
            value = value[key]
        assert field["label"] and isinstance(value, (int, float))
    assert yaml.safe_load(out.read_text()) == settings
    settings["seed"] += 21
    assert sdk.validate_design(settings).seed == settings["seed"]
    assert sdk.load_preset(preset)["seed"] != settings["seed"]
    out.write_text("my private changes")
    assert cli.invoke(app, ["preset", "export", preset, "-o", str(out)]).exit_code != 0
    assert out.read_text() == "my private changes"


def test_validation_precedes_writes(tmp_path):
    design = sdk.load_preset("particle_plate/small")
    design["plate"]["sites_per_well"] = 0
    out = tmp_path / "bad"
    with pytest.raises(ValidationError, match="sites_per_well"):
        sdk.generate(design, out)
    assert not out.exists()


def test_bundled_designs_conform_to_the_published_settings_schema():
    for name in sdk.list_generators():
        validator = Draft202012Validator(sdk.describe_generator(name)["settings_schema"])
        for preset in sdk.list_presets(name):
            validator.validate(sdk.load_preset(preset))


def test_catalog_filters_without_importing_generators(monkeypatch):
    def unexpected_import(name):
        pytest.fail(f"catalog imported generator {name}")

    monkeypatch.setattr(registry, "get", unexpected_import)
    entries = sdk.catalog(q="phase  LINEAGE", application="trajectory analysis", tag="Phase contrast")
    assert [row["name"] for row in entries] == ["cell_lineage"]
    assert sdk.catalog(q="phase", application="Cell phenotyping") == []
    assert sdk.catalog(tag="Fluor") == []
    assert sdk.catalog(q="time_lapse") == sdk.catalog(q="time-lapse") == sdk.catalog(q="time lapse")
    assert [row["name"] for row in sdk.catalog()] == sdk.list_generators()


def test_builtin_editor_fields_address_real_settings():
    for name in sdk.list_generators():
        detail = sdk.describe_generator(name)
        preset = sdk.validate_design(sdk.load_preset(f"{name}/small")).model_dump()
        assert detail["applications"] and detail["editor"]["groups"]
        for group in detail["editor"]["groups"]:
            for field in group["fields"]:
                value = preset
                for segment in field["path"].split("."):
                    value = value[segment]
                assert isinstance(value, (str, bool, float, int))
                assert "quick" not in field


def test_independent_json_editor_registration(tmp_path, monkeypatch):
    class Design(BaseModel):
        caption: str = "Field A"
        counter: int = 1

    class Example:
        name = "example"
        version = "1"
        writers = {"test": object()}
        default_writer = "test"

    Example.Design = Design
    path = tmp_path / "catalog.json"
    fields = [{"path": "caption", "widget": "text"}, {"path": "counter", "label": "Count", "quick": True}]
    definition = {"title": "Example", "description": "A registered generator.",
                  "applications": ["Diagnostics"], "tags": ["Images"],
                  "editor": {"groups": [{"title": "Labels", "fields": fields}]}}
    path.write_text(json.dumps(definition))
    monkeypatch.setattr(registry, "_custom", {})
    registry.register(catalog_from_json(path)(Example)())
    assert [row["name"] for row in sdk.catalog(application="diagnostics")] == ["example"]
    detail = sdk.describe_generator("example")
    assert detail["editor"]["groups"][0]["fields"] == [fields[0], {"path": "counter", "label": "Count"}]
    assert detail["quick_settings"] == [{"path": "counter", "label": "Count"}]
    assert detail["settings_schema"]["properties"]["caption"]["default"] == "Field A"

    fields.append({"path": "counter"})
    invalid = tmp_path / "invalid.json"
    invalid.write_text(json.dumps(definition))
    with pytest.raises(ValueError, match="each editor field path must appear only once"):
        catalog_from_json(invalid)


@pytest.mark.parametrize("preset", ["../docs/research", "particle_plate/../default", "small", "cell_plate/nope"])
def test_only_bundled_presets_are_read(preset):
    with pytest.raises((KeyError, ValueError)):
        sdk.load_preset(preset)


def test_tiff_channel_names_must_be_filename_components():
    design = sdk.load_preset("cell_plate/small")
    design["plate"]["channels"][0]["name"] = "a/b"
    with pytest.raises(ValidationError, match="channels.0.name"):
        sdk.validate_design(design)


def test_cell_preview_shows_each_requested_site():
    design = sdk.load_preset("cell_plate/small")
    design.update(compounds={"DMSO": {"role": "negative_control"}}, doses={}, expectations=None,
                  layout={"fixed": {"A01": "DMSO"}}, qc_defects=None)
    design["plate"].update(format={"rows": 1, "cols": 1}, sites_per_well=2)
    image = sdk.preview(design, per_condition=2, tile=32)
    assert image.size == (2 * len(design["plate"]["channels"]) * 32, 32 + 18)
