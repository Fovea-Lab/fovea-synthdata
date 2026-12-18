> **AI authorship:** Created by OpenAI Codex. **Model:** the exact runtime model identifier was not exposed to the assistant.

# Studio

Studio runs on your computer. Use it to edit a design, preview the result and generate a dataset. To browse and download ready-made examples, visit the [public gallery](https://fovea-lab.github.io/fovea-synthdata/).

## Start Studio

In a Python 3.12+ environment, install the `api` extra and the [generators](README.md#generator-guides) you need. This example installs the particle plate generator.

```sh
python -m pip install 'fovea-synthdata[api,particle_plate]'
synthdata-api
```

Open [Studio](http://127.0.0.1:8000/) and leave the terminal running. The catalog lists every generator. Rendering requires its package extra.

## Generate a particle plate

1. Open **Particle plate** and choose **small** under **Starter preset**.
2. Set **Large-condition diameter (px)** to **24**. Select **Render preview** to see the change.
3. Choose **tiff** under **Output format**, then **Generate dataset**.
4. When the run succeeds, select **Check dataset**. Compare the results with the [particle diameter example](generators/particle-plate.md#change-the-particle-diameter).
5. Under **Generated files**, filter by `manifest.json`, `images/` or `masks/` to download individual files.

For movies, choose **Render time-lapse**. Generators with a built-in recovery check show **Check dataset** after generation.

## Save or import a design

**Save design** downloads the current settings as JSON. To reuse a design from Studio or the gallery, open its generator and select **Import JSON**. The [CLI](reference/cli.md) also accepts the downloaded JSON as its design file.

## Manage runs

Runs continue if you leave the page. **Pause** and **Resume** keep the same run ID. **Cancel** discards the unfinished dataset. See [runs and storage](reference/http.md#runs-and-storage) for the output location and server settings.

## Install all generators

```sh
python -m pip install 'fovea-synthdata[api,particle_plate,cell_plate,particle_tracking,cell_lineage,confocal_beads,confocal_cell,hologram]'
```

The optional `hologram` extra uses [PyLorenzMie](methods.md#holographic-microscopy). The browser build includes third-party notices in `assets/third-party-licenses.json`.

## Run from source

The published wheel includes Studio. To build it from a clone, use Node.js 22.12+, pnpm 10 and uv from the repository root.

```sh
pnpm --dir web install --frozen-lockfile
pnpm --dir web run build
uv run --locked --all-extras synthdata-api
```

For live frontend changes, run `pnpm --dir web dev` in a second terminal. Vite proxies requests to `http://127.0.0.1:8000`. Set `SYNTHDATA_API_URL` to use a different server.

[Documentation](README.md) · [HTTP API](reference/http.md)
