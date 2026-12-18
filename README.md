> **AI authorship:** Created by OpenAI Codex. **Model:** the exact runtime model identifier was not exposed to the assistant.

# Fovea SynthData

Generate reproducible microscopy images, movies and z-stacks with known ground truth. Compare your pipeline’s predictions with the simulated masks, tracks and measurements.

[Documentation](https://github.com/Fovea-Lab/fovea-synthdata/tree/main/docs) · [Example datasets](https://fovea-lab.github.io/fovea-synthdata/) · [API reference](https://github.com/Fovea-Lab/fovea-synthdata/blob/main/docs/interfaces.md) · [PyPI](https://pypi.org/project/fovea-synthdata/)

[![Simulated microscopy images paired with their instance masks. The control field has 15 particles and the crowded field has 52.](https://raw.githubusercontent.com/Fovea-Lab/fovea-synthdata/main/docs/assets/particle-small.png)](https://github.com/Fovea-Lab/fovea-synthdata/blob/main/docs/generators/particle-plate.md)

## Quickstart

With Python 3.12 or newer, generate the particle plate shown above and run the built-in check.

```sh
python -m pip install 'fovea-synthdata[particle_plate]'
synthdata preset export particle_plate/small -o particles.yaml
synthdata generate particles.yaml -o out/particles --writer tiff
synthdata check out/particles
```

Open `out/particles/check/report.md` to see what the reference pipeline recovered from 64 images across 32 wells.

To edit designs and preview results in your browser, [install Studio](https://fovea-lab.github.io/fovea-synthdata/#/install).

---

Mehdi Molaei and Fovea Lab · [Citation](https://github.com/Fovea-Lab/fovea-synthdata/blob/main/CITATION.cff) · [Contributing](https://github.com/Fovea-Lab/fovea-synthdata/blob/main/CONTRIBUTING.md) · [Apache 2.0](https://github.com/Fovea-Lab/fovea-synthdata/blob/main/LICENSE)
