> **AI authorship:** Created by OpenAI Codex. **Model:** the exact runtime model identifier was not exposed to the assistant.

# Particle tracking

Test whether a tracker preserves particle identities when the signal fades. The generator renders the same paths in a bright movie and a dim one. Nearby particles can bind, move together and separate.

![A simulated fluorescence field beside the recent paths of its particles](../../web/public/gallery/particle_tracking.png)

## Generate and inspect

```sh
python -m pip install 'fovea-synthdata[particle_tracking]'
synthdata preset export particle_tracking/small -o tracking.yaml
synthdata generate tracking.yaml -o out/tracking
```

The small preset (seed 7) produces 24 frames with 12 particles per frame and 288 observations. In [Studio](../studio.md), choose **Render time-lapse** to see the two exposures alongside the known paths.

## Read the outputs

| File | Contents |
| --- | --- |
| `images/bright.tif`, `images/dim.tif` | Matched 16-bit photon-count movies with time, row and column axes |
| `truth/tracks.csv` | Frame, elapsed seconds, ID, x/y coordinates, binding state and partner ID |
| `acquisition.json`, `design.yaml`, `manifest.json` | Calibration, method reference, resolved settings, versions and file checksums |

Run your tracker on each movie separately. Match predictions to `truth/tracks.csv` by frame and position, then compare missed detections and identity switches. Frame indices start at zero. Coordinates are in pixels, and `acquisition.json` gives seconds per frame and micrometers per pixel.

## Vary the signal or motion

Lower `dim_peak_photons` in `tracking.yaml` and generate into a new directory. With the same seed, the bright movie and particle paths stay fixed. Adjust `binding_radius_um`, `binding_probability` and `unbinding_probability` to change how often particles move together. The probabilities apply per frame.

The [motion model](../methods.md#particle-tracking) uses Brownian motion with reflecting boundaries, inspired by the second AnDi Challenge. Gaussian spots and Poisson sampling simulate the observations. [Methods paper](https://pmc.ncbi.nlm.nih.gov/articles/PMC12283970/) · [AnDi generator](https://github.com/AnDiChallenge/andi_datasets) · [Video tutorial](https://andichallenge.github.io/andi_datasets/tutorials/creating_videos_phenom.html)

[Documentation](../README.md) · [API reference](../interfaces.md)
