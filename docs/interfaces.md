> **AI authorship:** Created by OpenAI Codex. **Model:** the exact runtime model identifier was not exposed to the assistant.

# Use a design from Python, the CLI, HTTP or MCP

A design identifies its generator and contains the settings for one experiment. The four interfaces accept the same settings and preserve the seed, resolved design, and output files. Run the commands below in a Python 3.12+ environment. To install from a clone, replace `fovea-synthdata` with `.` inside the install argument.

## Python and CLI

```sh
python -m pip install 'fovea-synthdata[particle_plate,cell_plate]'
synthdata list
synthdata describe particle_plate
synthdata preset list cell_plate
synthdata preset export particle_plate/small -o my-plate.yaml
synthdata preview my-plate.yaml -o preview.png
synthdata generate my-plate.yaml -o my-data --writer tiff
synthdata check my-data
```

`describe` returns the available presets, writers, operations and JSON Schema for the generator's settings. A base install supports discovery, validation, and preset export. Install the matching generator extra for rendering. The optional `report` extra adds `synthdata report DATASET` for particle plates.

```python
from synthdata import sdk

print(sdk.list_generators())
catalog = sdk.describe_generator("particle_plate")
print(catalog["presets"], catalog["writers"])
design = sdk.load_preset("particle_plate/small")
design["conditions"]["large"]["diameter"]["mean"] = 24
settings = sdk.validate_design(design)
sdk.preview(settings).save("my-preview.png")
manifest = sdk.generate(settings, "python-data", writer="tiff")
print(manifest.design_sha256, manifest.extra["n_images"])
print(sdk.check("python-data").passed)
```

Each output directory belongs to one dataset. Generation writes the manifest last and refuses a nonempty output directory by default. The manifest records file hashes, seed, writer and generator version. Use it to compare results across interfaces with identical designs and software versions.

## Browser catalog and HTTP

FastAPI serves the generator catalog at `/` and the interactive API reference at `/docs`. Each entry in `GET /catalog` contains its title, description, applications, topic tags and thumbnail. Use `application` and `tag` for exact labels (case-insensitive) and `q` for text search. Filters combine. The unfiltered endpoint lists all registered generators.

For example, to find holographic generators for trajectory analysis, run the following against the local API. The Python equivalent is `sdk.catalog(application="Trajectory analysis", q="hologram")`.

```sh
curl -fsSG http://127.0.0.1:8000/catalog \
  --data-urlencode 'application=Trajectory analysis' \
  --data-urlencode 'q=hologram' | jq '.[].title'
```

`GET /generators/{name}` returns the grouped editor fields, settings schema, presets, writers and supported operations. A **design JSON** holds the values for a single experiment. The browser can import and export it, and the same object is accepted under `design` by `/validate`, `/preview` and `/runs`. This command makes an editable file from the small particle-tracking preset.

```sh
curl -fsS http://127.0.0.1:8000/generators/particle_tracking/presets/small \
  | jq '.frames = 30 | .particles = 20' > tracking-design.json
```

From a development checkout, run `pnpm --dir web install --frozen-lockfile` followed by `pnpm --dir web run build` **before starting** `synthdata-api`. Release builds include the compiled UI in the wheel. For frontend development, start FastAPI and run `pnpm --dir web dev` in a second terminal. The Vite dev server proxies API requests to `http://127.0.0.1:8000`. Set `SYNTHDATA_API_URL` when the API uses a different address.

```sh
python -m pip install 'fovea-synthdata[particle_plate,cell_plate,api]'
SYNTHDATA_OUTPUT_DIR=./runs synthdata-api --host 127.0.0.1 --port 8000
```

Open the interactive API reference at `http://127.0.0.1:8000/docs`. From a second terminal, run this example with `curl` and `jq`. It edits the same particle diameter, downloads a preview, submits a TIFF run, waits for its manifest, and prints the recoverability verdict.

```sh
set -e
api=http://127.0.0.1:8000
curl -fsS "$api/generators/particle_plate/presets/small" |
  jq '.conditions.large.diameter.mean = 24 | {design: .}' > request.json
curl -fsS "$api/validate" --json @request.json | jq '.valid'
curl -fsS "$api/preview" --json @request.json -o http-preview.png
id=$(jq '. + {writer:"tiff"}' request.json | curl -fsS "$api/runs" --json @- | jq -er .id)
while true; do
  state=$(curl -fsS "$api/runs/$id")
  case "$(echo "$state" | jq -r .status)" in
    succeeded) break ;;
    failed|cancelled) echo "$state" | jq -r '.error // .status' >&2; exit 1 ;;
    *) sleep 1 ;;
  esac
done
curl -fsS "$api/runs/$id/artifacts/manifest.json" -o manifest.json
curl -fsS -X POST "$api/runs/$id/check" | jq .passed
```

The status response lists relative artifact paths. Append a listed path to `/runs/{id}/artifacts/` to download that file. A completed check adds its reports to the artifact list. Generation returns HTTP 202 with a run ID. Invalid settings return 422, unfinished datasets return 409, and a busy queue returns 429.

**Save design** in the browser downloads your current settings. **Render preview** produces a PNG you can download. **Generate dataset** starts a background run that continues when you leave the page.

Use **Pause**, **Resume**, or **Cancel** in the run panel. The same controls are available over HTTP.

```sh
curl -fsS -X POST "$api/runs/$id/pause"
curl -fsS "$api/runs/$id" | jq .status
curl -fsS -X POST "$api/runs/$id/resume"
# To stop this run and discard its partial dataset:
curl -fsS -X POST "$api/runs/$id/cancel"
```

The built-in generators check for requests between imaging sites and before publishing the finished dataset. An in-progress site or final file write can take time. Poll until `paused` or `cancelled` to confirm the worker has stopped. Resuming a paused run continues with the original run ID and seed. Cancelling discards partial output. A running job that you pause holds its worker until you resume or cancel it. Keep the server running to resume a paused job.

## MCP over stdio

Install `fovea-synthdata[particle_plate,cell_plate,mcp]` into a dedicated environment. Configure the MCP client to launch its installed executable. For example, substitute the absolute paths for your machine in this client configuration.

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

Try this request in the connected client:

> Load the small particle plate preset. Change the mean diameter for the large condition to 24 pixels and show me the preview. Generate TIFFs, check the dataset, and return the manifest.

| Task | MCP tool |
| --- | --- |
| Discover generators and settings | `list_generators`, `describe_generator` |
| Load and check editable settings | `get_preset`, `validate_design` |
| Preview without generating a dataset | `preview_design` |
| Start, follow, pause, resume, or cancel a run | `generate_dataset`, `get_run`, `control_run` |
| Check or retrieve the result | `check_dataset`, `get_artifact` |

Use the ID returned by `generate_dataset` for the remaining calls. `get_run` pages artifact names, and `get_artifact` returns a local file URI and base64 bytes. Pass its `next_offset` back to retrieve the rest of a large file.

## Running the services

HTTP and MCP use the same on-disk run layout. Set `SYNTHDATA_OUTPUT_DIR` to share a run directory or choose separate roots. The default is `~/.local/share/fovea-synthdata/runs`. Completed datasets persist across restarts. Each server renders one job at a time. Local users administer storage and can remove completed run directories when finished.

HTTP listens on loopback by default. The service assumes a trusted caller with access to every run in its output root. For a shared deployment, put authentication and access controls in front of it and provision storage for the selected designs.
