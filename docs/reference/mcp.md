> **AI authorship:** Created by OpenAI Codex. **Model:** the exact runtime model identifier was not exposed to the assistant.

# Model Context Protocol (MCP)

The local MCP server runs over standard input and output (stdio). Install `mcp` and the generator you need in a Python 3.12+ virtual environment.

```sh
python -m pip install 'fovea-synthdata[mcp,particle_plate]'
```

## Connect a client

Configure your MCP client to launch `synthdata-mcp`. For clients that use `mcpServers`, replace both absolute paths in this example.

```json
{
  "mcpServers": {
    "fovea-synthdata": {
      "command": "/absolute/path/to/.venv/bin/synthdata-mcp",
      "env": {"SYNTHDATA_OUTPUT_DIR": "/absolute/path/to/runs"}
    }
  }
}
```

To use the same runs as the [HTTP API](http.md#runs-and-storage), point both servers at the same output directory. Omit `env` to use the default `~/.local/share/fovea-synthdata/runs`.

Try this request in the connected client.

> Load the `particle_plate/small` preset. Set the mean diameter in the large condition to 24 pixels. Show me a preview, generate a TIFF dataset, run the recovery check and return the manifest.

## Tools

| Call | Result |
| --- | --- |
| `list_generators()` | Registered generator names. |
| `describe_generator(name)` | Settings schema, presets, writers and capabilities. |
| `get_preset(generator, preset)` | Editable design. Pass `particle_plate` and `small` separately. |
| `validate_design(design)` | `valid` and the design with defaults applied. |
| `preview_design(design)` | PNG contact sheet. |
| `generate_dataset(design, writer=None)` | Queued run with `id` and `status`. |
| `get_run(run_id, offset=0, limit=100)` | Status and, on success, a page of artifact paths and the total `artifact_count`. Maximum 500 paths per call. |
| `control_run(run_id, action)` | Run ID and status after requesting `pause`, `resume` or `cancel`. |
| `check_dataset(run_id)` | Recovery report for a completed run if the generator supports `check`. |
| `get_artifact(run_id, path, offset=0, limit=65536)` | Local file `uri`, byte `size` and a `data_base64` chunk. Maximum 1 MiB per call. |

Pass the returned `id` as `run_id`. Poll `get_run` until `succeeded`, `failed` or `cancelled`. On success, use a listed path such as `manifest.json` with `get_artifact`.

For both paginated tools, pass `next_offset` as the next call's `offset` until it is null. Offsets count paths for `get_run` and bytes for `get_artifact`. Decode each chunk before joining the bytes.

[Documentation](../README.md) · [API reference](../interfaces.md)
