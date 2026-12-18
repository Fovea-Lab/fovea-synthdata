> **AI authorship:** Created by OpenAI Codex. **Model:** the exact runtime model identifier was not exposed to the assistant.

# Python SDK

Install the generator you want to use in a Python 3.12+ environment.

```sh
python -m pip install 'fovea-synthdata[particle_plate]'
```

This example changes the mean diameter in the large-particle condition to 24 pixels. It uses the same preset as the [command line example](cli.md#example).

```python
from synthdata import sdk

design = sdk.load_preset("particle_plate/small")
design["conditions"]["large"]["diameter"]["mean"] = 24
settings = sdk.validate_design(design)
sdk.preview(settings).save("particles.png")

manifest = sdk.generate(settings, "out/python-particles", writer="tiff")
print(manifest.seed, manifest.extra["n_images"])
print(sdk.check("out/python-particles").passed)
```

With the bundled seed, the script prints `7 64` (seed and image count) and `True` (recovery check passed).

## Find a generator and prepare a design

| Call | Returns |
| --- | --- |
| `sdk.list_generators()` | Registered generator names. |
| `sdk.catalog(*, q="", application="", tag="")` | A list of summaries. All search terms must match. Application and tag filters match whole labels, ignoring case. |
| `sdk.describe_generator(name)` | A dictionary with `settings_schema` (JSON Schema), `editor`, `presets`, `writers`, `default_writer` and `capabilities`. |
| `sdk.list_presets(generator)` | Preset IDs such as `particle_plate/small`. |
| `sdk.load_preset(preset)` | A fresh, editable dictionary. |
| `sdk.preset_yaml(preset)` | The original YAML string, including comments. |
| `sdk.validate_design(design)` | A Pydantic model with defaults filled in. |

Rendering accepts either a dictionary or a validated model. The `generator` field selects the schema. Check `capabilities` before requesting an animation, check or report.

For example, `sdk.catalog(application="Trajectory analysis", q="hologram")` finds generators for tracking particles in holograms.

## Preview and generate

| Call | Returns |
| --- | --- |
| `sdk.preview(design, *, per_condition=1, tile=256)` | A Pillow contact sheet. Use at least one sample per condition and a tile size of at least 32 pixels. |
| `sdk.preview_animation(design, *, tile=256)` | GIF bytes for a time series. Tile sizes range from 32 to 512 pixels. |
| `sdk.generate(design, out, *, writer=None, workers=1, progress=None, overwrite=False)` | A `Manifest` with the seed, writer, design hash, file checksums and generator-specific `extra` metadata. |
| `sdk.extend_hologram(dataset, target_frames, out, *, workers=1, progress=None)` | A new [hologram](../generators/hologram.md) manifest. Specify the new total frame count and a separate directory. Only generated populations support extension. |

Paths accept strings or `pathlib.Path` objects. Use an empty or new directory for generation. **`overwrite=True` deletes the entire previous SynthData dataset directory.**

Omit `writer` for the generator default. Set `workers` to a positive integer. To track rendering, pass a callback that accepts two integers (`done`, `total`) as the `progress` argument.

## Inspect a completed dataset

| Call | Returns |
| --- | --- |
| `sdk.check(dataset, *, write=True)` | A recovery report with a Boolean `.passed` result. Set `write=False` to skip saving the report. |
| `sdk.report(dataset, out=None, *, sections=None, overwrite=False)` | A `ReportResult` with `.out`, `.metrics`, `.sections` and `.notes`. Requires the `report` extra and a [particle plate](../generators/particle-plate.md). |

The HTML report defaults to `DATASET/report/index.html`. Pass section keys or numbers as a list of strings to refresh selected sections of an existing report.

[Documentation](../README.md) · [API reference](../interfaces.md)
