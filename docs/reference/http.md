> **AI authorship:** Created by OpenAI Codex. **Model:** the exact runtime model identifier was not exposed to the assistant.

# HTTP API

Install the `api` extra and the generator you plan to use. For the [particle plate](../generators/particle-plate.md) example, run these commands in a Python 3.12+ environment.

```sh
python -m pip install 'fovea-synthdata[api,particle_plate]'
synthdata-api
```

The local server provides [interactive API docs](http://127.0.0.1:8000/docs), the [OpenAPI schema](http://127.0.0.1:8000/openapi.json) and [Studio](../studio.md). Use `--host` and `--port` to change the listening address.

## Generate and check a dataset

In a second terminal, use Bash, `curl` with `--json` support and `jq` to set the mean diameter to 24 pixels, preview the change and generate TIFFs. Run this in a fresh directory for `preview.png` and `manifest.json`.

```bash
(
  set -eo pipefail
  api=http://127.0.0.1:8000
  request=$(curl -fsS "$api/generators/particle_plate/presets/small" |
    jq '.conditions.large.diameter.mean = 24 | {design: .}')
  curl -fsS "$api/validate" --json "$request" | jq .valid
  curl -fsS "$api/preview" --json "$request" -o preview.png
  id=$(jq '. + {writer: "tiff"}' <<< "$request" | curl -fsS "$api/runs" --json @- | jq -er .id)
  while true; do
    run=$(curl -fsS "$api/runs/$id")
    case $(jq -r .status <<< "$run") in
      succeeded) break ;;
      failed|cancelled) jq -r '.error // .status' <<< "$run" >&2; exit 1 ;;
      *) sleep 1 ;;
    esac
  done
  curl -fsS "$api/runs/$id/artifacts/manifest.json" -o manifest.json
  curl -fsS -X POST "$api/runs/$id/check" | jq .passed
)
```

## Endpoints

For validation, previews and generation, send the preset object in the JSON field `design`. Only generation accepts an optional `writer` alongside `design`.

| Request | Result |
| --- | --- |
| `GET /catalog` | Generator summaries. Combine text search (`q`) with exact, case-insensitive `application` and `tag` filters. |
| `GET /generators` | Registered generator names. |
| `GET /generators/{name}` | Settings schema, editor fields, presets, writers and capabilities. |
| `GET /generators/{name}/presets/{preset}` | Editable design object. |
| `POST /validate` | `valid` and the design with defaults applied. |
| `POST /preview` | PNG contact sheet. |
| `POST /preview/animation` | Animated GIF for generators with the `animation` capability. |
| `POST /runs` | HTTP 202 with `id` and `status`. |
| `GET /runs/{run_id}` | Status, progress when available, artifact paths on success or an error on failure. |
| `POST /runs/{run_id}/pause` | Pause a queued job or request a pause at the next checkpoint. |
| `POST /runs/{run_id}/resume` | Continue with the same ID and seed. |
| `POST /runs/{run_id}/cancel` | Cancel the job and discard partial output. |
| `GET /runs/{run_id}/artifacts/{path}` | File at a relative path listed in `artifacts`. |
| `POST /runs/{run_id}/check` | Recovery report for generators with the `check` capability. Adds JSON and Markdown reports to `artifacts`. |
| `POST /runs/{run_id}/extend` | HTTP 202 with a child run for a completed [hologram](../generators/hologram.md) with generated populations. Send the new **total** frame count, e.g. `{"target_frames": 30}`. |

For request errors, inspect `detail`. Common responses include 404 for an unknown resource, 409 for an unfinished dataset, 422 for invalid input, 429 for a full queue or a busy check, and 503 for missing dependencies.

## Export a design for Studio

With the server running, use `curl` and `jq` to save a 30-frame design with 20 particles. Open **Particle tracking** in [Studio](../studio.md#save-or-import-a-design) and import `tracking-design.json`. Install the `particle_tracking` extra to render the movie.

```sh
curl -fsS http://127.0.0.1:8000/generators/particle_tracking/presets/small \
  | jq '.frames = 30 | .particles = 20' > tracking-design.json
```

## Runs and storage

HTTP and [MCP](mcp.md) each render one job at a time. Poll a run as it moves from `queued` to `running` and then `succeeded`, `failed` or `cancelled`. A successful render can still fail a recovery check. Read the report's `passed` field.

For active jobs, poll through `pausing` or `cancelling` until the state changes. A paused render holds its worker. Keep the server running to resume it.

Completed datasets persist under `~/.local/share/fovea-synthdata/runs`. Set `SYNTHDATA_OUTPUT_DIR` to change the root. Both services can access every run in a shared root. Keep the server on loopback for local use. A shared deployment needs authentication and access controls.

[Documentation](../README.md) · [API reference](../interfaces.md)
