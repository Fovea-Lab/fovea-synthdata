> **AI authorship:** Created by OpenAI Codex. **Model:** the exact runtime model identifier was not exposed to the assistant.

# Command line

Run `synthdata --help` to list commands or `synthdata COMMAND --help` for options. The base package supports discovery and preset export. Install the matching generator extra to preview or generate data.

## Example

```sh
python -m pip install 'fovea-synthdata[particle_plate]'
synthdata preset export particle_plate/small -o plate.yaml
synthdata preview plate.yaml -o plate.png
synthdata generate plate.yaml -o out/plate --writer tiff
synthdata check out/plate
```

See [Getting started](../getting-started.md) to interpret the results or the [Python SDK](python.md) to edit the design in a notebook. Wherever a command takes `-o`, you can also use `--out`.

## Discover generators and presets

| Command | Result |
| --- | --- |
| `synthdata list` | List registered generator names. |
| `synthdata describe GENERATOR` | Print JSON with the settings schema, presets, supported writers and capabilities. |
| `synthdata preset list [GENERATOR]` | List preset IDs for one generator or the entire catalog. |
| `synthdata preset export GENERATOR/PRESET -o FILE` | Save an editable YAML design. The file must be new. |

## Render a design

`synthdata preview DESIGN [-o FILE]` writes a contact sheet to `preview.png` by default. Use `--per-condition` for the number of samples per condition (default 1) and `--tile` for tile size in pixels (default 256, minimum 32).

`synthdata generate DESIGN -o DIRECTORY` reads the design, renders the dataset and writes `manifest.json` last. Use a new or empty output directory.

| Option | Effect |
| --- | --- |
| `--writer NAME` | Choose a format from `describe`. Defaults to the generator's preferred writer. |
| `--seed N` | Override the design seed with a nonnegative integer. |
| `--workers N` | Request parallel rendering where supported. Defaults to the CPU count, capped at 8. |
| `--overwrite` | Delete and replace the entire existing SynthData dataset directory. |

## Work with a dataset

| Command | Result |
| --- | --- |
| `synthdata check DATASET` | Run the generator's recovery checks. Read `check/report.md` or parse `check/report.json`. A failed check exits with status 1. |
| `synthdata report DATASET [-o DIRECTORY]` | Build an offline [particle plate](../generators/particle-plate.md) report at `DATASET/report/index.html` by default. Requires the `report` extra. |
| `synthdata extend-hologram DATASET --target-frames N -o DIRECTORY` | Extend a [hologram](../generators/hologram.md) with generated populations to **N total frames** in a separate directory. |

Check `capabilities` in `synthdata describe GENERATOR` for `check` and `report` support. For an existing report, use `--sections 1,2` to refresh selected sections by number or key, or `--overwrite` to rebuild the full report.

## Local applications

`synthdata app` opens the Streamlit particle plate editor with the `app` extra. [Studio](../studio.md) and the [HTTP API](http.md) use the separate `synthdata-api` command. For [MCP](mcp.md) clients, launch `synthdata-mcp` over stdio.

[Documentation](../README.md) · [API reference](../interfaces.md)
