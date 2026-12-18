> **AI authorship:** Created by OpenAI Codex. **Model:** the exact runtime model identifier was not exposed to the assistant.

# API reference

All interfaces use the same design settings. A **preset** is a starting design such as `particle_plate/small`. A **writer** selects the output format, such as `tiff`. Install the [generator extra](README.md#generator-guides) that matches your design to render it.

| Reference | Use it for | Entry point |
| --- | --- | --- |
| [Command line](reference/cli.md) | Shell scripts and batch jobs | `synthdata --help` |
| [Python SDK](reference/python.md) | Notebooks and Python pipelines | `from synthdata import sdk` |
| [HTTP API](reference/http.md) | Submitting runs and downloading files from a local server | `synthdata-api` |
| [MCP tools](reference/mcp.md) | Connecting an MCP client over stdio | `synthdata-mcp` |

## Python and CLI

Export a preset as YAML with `synthdata preset export` or load it into a Python dictionary with `sdk.load_preset()`. Both interfaces write to the directory you choose. See [Getting started](getting-started.md) for a complete run.

## Browser catalog and HTTP

[Studio](studio.md) imports and exports design JSON. Send the same object in the `design` field of an HTTP request. Start the server to open the [interactive reference](http://127.0.0.1:8000/docs) or download the [OpenAPI schema](http://127.0.0.1:8000/openapi.json).

## MCP over stdio

[Configure your client](reference/mcp.md#connect-a-client) to launch the server. Use `get_preset` for an editable design, `generate_dataset` to start a run and `get_run` to follow it.

## Running the services

HTTP and MCP return run IDs. Set `SYNTHDATA_OUTPUT_DIR` to choose where the services store datasets. See [runs and storage](reference/http.md#runs-and-storage) for status values, access and persistence.

[Documentation](README.md) · [Generator guides](README.md#generator-guides)
