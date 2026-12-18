> **AI authorship:** Created by OpenAI Codex. **Model:** the exact runtime model identifier was not exposed to the assistant.

# Generate your first dataset

Use the `particle_plate/small` preset to test how well a pipeline counts particles when they touch. The preset fixes the seed at 7 so you can repeat the experiment.

## Install the particle generator

Use Python 3.12 or newer in a virtual environment. The package is called `fovea-synthdata`. The command and Python import are both `synthdata`.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install 'fovea-synthdata[particle_plate]'
```

On Windows, activate the environment with `.venv\Scripts\Activate.ps1` in PowerShell. From a source checkout, use `python -m pip install '.[particle_plate]'` to install the local version.

## Generate and check a plate

Run these commands in a fresh directory. If you already ran the [README quickstart](../README.md#quickstart), skip to the [results](#read-the-results).

```sh
synthdata preset export particle_plate/small -o particles.yaml
synthdata generate particles.yaml -o out/particles --writer tiff
synthdata check out/particles
```

The first command saves an editable design. The second renders two sites per well across 32 wells, for a total of 64 images and 1,123 particles. The last command runs a reference analysis on those images.

## Read the results

Open `out/particles/check/report.md`. The reference analysis estimates a median diameter of **13.06 pixels** in the control wells and **20.00 pixels** in the large-particle wells. The report lists the tolerances for each check.

To evaluate your own pipeline, give it the TIFFs in `out/particles/images/` and the well assignments in `out/particles/platemap.csv`. Save its predictions before comparing them with the instance masks in `masks/` and the measurements in `truth/`.

For example, use Python to look up the expected counts for the two fields on the [project homepage](../README.md).

```python
import pandas as pd

particles = pd.read_parquet("out/particles/truth/particles.parquet")
site = particles.query("plate == 'plate01' and site == 1")
print(site.groupby("well").size().loc[["A01", "H01"]])
```

Expect **15** particles in the control field A01 and **52** in the crowded field H01. If your pipeline undercounts H01, inspect the matching mask to see which neighboring particles it merged.

## Repeat the experiment

Keep `design.yaml` and `manifest.json` with the dataset. They record the resolved settings, seed, versions, writer and checksums. To compare a change, [increase the particle diameter](generators/particle-plate.md#change-the-particle-diameter) and generate into a new folder.

[All generator guides](README.md#generator-guides) · [Studio](studio.md) · [Command line](reference/cli.md) · [Python SDK](reference/python.md)
