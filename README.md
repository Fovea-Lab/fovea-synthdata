> **AI authorship:** Created by OpenAI Codex. **Model:** the exact runtime model identifier was not exposed to the assistant.

# Fovea SynthData

**Test your microscopy pipeline against known ground truth.** Fovea SynthData is an open-source Python package with a local browser app, Studio. Seven generators produce synthetic images, movies and 3D stacks alongside the masks, tracks and measurements you need to evaluate your results.

[**Gallery**](https://fovea-lab.github.io/fovea-synthdata/) · [User guides](https://github.com/Fovea-Lab/fovea-synthdata/tree/main/docs) · [API reference](https://github.com/Fovea-Lab/fovea-synthdata/blob/main/docs/interfaces.md) · [PyPI](https://pypi.org/project/fovea-synthdata/)

![Seven generator previews showing fluorescent cells, particle masks, holograms, bead projections, a microcolony and its lineage, two-channel confocal projections and particle tracks.](https://raw.githubusercontent.com/Fovea-Lab/fovea-synthdata/369bc7f2b63348bd9aa8f41293ff9f5197990f33/docs/assets/generators.png)

## What can you test?

Open any example in the gallery to preview the images and download the dataset, ground truth and editable design. No installation is required.

| Generator | What to measure |
| --- | --- |
| [Cell Painting plate](https://fovea-lab.github.io/fovea-synthdata/#/generators/cell_plate) | Check nucleus assignments in cells with multiple nuclei. |
| [Particle plate](https://fovea-lab.github.io/fovea-synthdata/#/generators/particle_plate) | Measure how crowding affects particle counts and diameter estimates. |
| [Holographic microscopy](https://fovea-lab.github.io/fovea-synthdata/#/generators/hologram) | Estimate 3D particle trajectories from interference fringes. |
| [Confocal bead z-stack](https://fovea-lab.github.io/fovea-synthdata/#/generators/confocal_beads) | Measure localization error in micrometers along each axis. |
| [Dividing microcolony](https://fovea-lab.github.io/fovea-synthdata/#/generators/cell_lineage) | Track cells through division and verify parent–daughter relationships. |
| [Confocal single cell](https://fovea-lab.github.io/fovea-synthdata/#/generators/confocal_cell) | Match myosin foci to actin bundles that cross in projection. |
| [Particle tracking](https://fovea-lab.github.io/fovea-synthdata/#/generators/particle_tracking) | Compare tracking errors in bright and dim movies of the same paths. |

To compare two versions of a pipeline, run both on the same images before scoring their predictions against the separate ground truth. Save the resolved design and dataset manifest to repeat the experiment. The manifest records the seed, software versions and file checksums.

## Quickstart

### Open Studio

Start from a preset or import a design from the gallery. Studio lets you change settings and preview the result before generating a full dataset.

With **Python 3.12 or newer**, install Studio and the two-channel confocal generator for this example.

```sh
python -m pip install 'fovea-synthdata[api,confocal_cell]'
synthdata-api
```

Open [Studio](http://127.0.0.1:8000/), choose **Confocal single cell** and select **Render preview**. Try lowering the myosin signal while keeping the seed fixed. Select **Generate dataset** to save the OME-TIFF stack, 3D labels and reference coordinates.

![Studio showing the small confocal preset, signal and noise settings, actin and myosin projections, and the OME-TIFF generation workflow.](https://raw.githubusercontent.com/Fovea-Lab/fovea-synthdata/369bc7f2b63348bd9aa8f41293ff9f5197990f33/docs/assets/studio.png)

[Installation options for all seven generators](https://fovea-lab.github.io/fovea-synthdata/#/install)

### Use Python or the command line

The same presets work in scripts and notebooks. Install the tracking generator with `python -m pip install 'fovea-synthdata[particle_tracking]'`. This example creates two movies with identical particle paths and different signal levels.

```python
from synthdata import sdk

preset = "particle_tracking/small"
design = sdk.load_preset(preset)
sdk.generate(design, "out/tracking")
```

Compare your tracker’s results on `bright.tif` and `dim.tif` with the paths in `out/tracking/truth/tracks.csv`.

Run `synthdata list` to see all generators or `synthdata preset list` to find a starting design.

## Documentation and support

- [Generator guides](https://github.com/Fovea-Lab/fovea-synthdata/tree/main/docs/generators) describe settings, output files and how to interpret ground truth.
- [Interface reference](https://github.com/Fovea-Lab/fovea-synthdata/blob/main/docs/interfaces.md) covers the CLI, Python SDK, HTTP API and MCP tools.
- [Simulation methods](https://github.com/Fovea-Lab/fovea-synthdata/blob/main/docs/methods.md) explain the assumptions, validation limits and scientific sources for each model.

[Open an issue](https://github.com/Fovea-Lab/fovea-synthdata/issues/new/choose) for help or to suggest a generator. See [Contributing](https://github.com/Fovea-Lab/fovea-synthdata/blob/main/CONTRIBUTING.md) to get involved.

Developed by **Mehdi Molaei and Fovea Lab**. [Cite the software](https://github.com/Fovea-Lab/fovea-synthdata/blob/main/CITATION.cff) · [Apache License 2.0](https://github.com/Fovea-Lab/fovea-synthdata/blob/main/LICENSE)
