> **AI authorship:** Created by OpenAI Codex. **Model:** the exact runtime model identifier was not exposed to the assistant.

# Fovea SynthData documentation

- [Getting started](getting-started.md) — Generate a particle plate, run the reference check and compare counts with ground truth.
- [Studio](studio.md) — Edit a design, preview images and download results in your browser.
- [Example gallery](https://fovea-lab.github.io/fovea-synthdata/) — Download sample datasets and their designs without installing anything.

## Generator guides

Each guide includes installation, a runnable preset and a description of the output files. Install the extras you need together, for example `python -m pip install 'fovea-synthdata[particle_plate,cell_plate]'`.

| Guide | What to test | Data and ground truth | Package extra |
| --- | --- | --- | --- |
| [Particle plate](generators/particle-plate.md) | Counting, segmentation and size | TIFF or OME-Zarr images, instance masks and particle measurements | `particle_plate` |
| [Cell Painting plate](generators/cell-plate.md) | Channel loading and nucleus-to-cell assignment | Multichannel TIFF or OME-Zarr images, paired masks and cell measurements | `cell_plate` |
| [Particle tracking](generators/particle-tracking.md) | Tracking through binding and separation | Bright and dim movies of the same paths, coordinates and binding partners | `particle_tracking` |
| [Dividing microcolony](generators/cell-lineage.md) | Cell tracking and parent–daughter assignment | Phase-contrast movie, labeled frames and lineage table | `cell_lineage` |
| [Confocal bead z-stack](generators/confocal-beads.md) | 3D localization | OME-TIFF stack and bead coordinates in µm | `confocal_beads` |
| [Confocal single cell](generators/confocal-cell.md) | Actin tracing and myosin localization | Two-channel OME-TIFF, 3D labels, bundle centerlines and focus coordinates | `confocal_cell` |
| [Holographic microscopy](generators/hologram.md) | 3D tracking and material classification | Holograms, camera calibration and particle states for every frame | `hologram` |

## API reference

[Compare interfaces](interfaces.md) · [Command line](reference/cli.md) · [Python SDK](reference/python.md) · [HTTP API](reference/http.md) · [MCP tools](reference/mcp.md)

## Methods and citation

See [simulation methods](methods.md) for assumptions, validation limits and sources. Cite [the software](../CITATION.cff) and the methods you use. Each dataset's `manifest.json` links to the matching release under `extra.citation`.

> Molaei, Mehdi, and Fovea Lab. *Fovea SynthData* (version 0.2.0) [Computer software]. Fovea Lab.

SynthData is released under [Apache 2.0](../LICENSE). Third-party software retains its own licenses. The optional hologram renderer uses [PyLorenzMie 3.4.0](https://pypi.org/project/pylorenzmie/3.4.0/) under GPL-3.0-or-later.

## Development

[Contributing](../CONTRIBUTING.md) · [Add a generator](adding-a-generator.md) · [Build and publish the gallery](publishing-experience.md) · [Report a vulnerability](../SECURITY.md)
