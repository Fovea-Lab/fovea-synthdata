> **AI authorship:** Created by OpenAI Codex. **Model:** the exact runtime model identifier was not exposed to the assistant.

# Particle tracking

Render the same fluorescent particles under two signal levels. The particles diffuse inside a reflecting field. Nearby particles can bind and move together, then separate. Independent random streams govern motion and photon noise. Editing the dim exposure leaves the true paths and bright exposure reproducible.

![A simulated fluorescence field beside the recent paths of its particles](../../web/public/gallery/particle_tracking.png)

Start with `particle_tracking/small`. In the catalog, choose **Render preview** to play the two exposures alongside the known paths. Reduce the dim peak signal and render again. With the bundled small design (seed 7), 12 identities are observed over 24 frames and the truth file has 288 rows. Positions are in pixels, frame numbering starts at zero, and the acquisition file gives seconds per frame and micrometers per pixel.

| File | Contents |
| --- | --- |
| `images/bright.tif`, `images/dim.tif` | Matched 16-bit photon-count movies with time, row and column axes |
| `truth/tracks.csv` | Frame, elapsed seconds, ID, x/y coordinates, binding state and partner ID |
| `acquisition.json`, `design.yaml`, `manifest.json` | Calibration, method reference, resolved settings, versions and file checksums |

This native Python generator uses a two-state Brownian model inspired by the second AnDi Challenge. Each bound pair translates together. Gaussian spots and Poisson sampling model the observations. The AnDi package independently publishes a broader collection of diffusion models and a DeepTrack tutorial for rendering them. [Methods paper](https://pmc.ncbi.nlm.nih.gov/articles/PMC12283970/) · [AnDi generator](https://github.com/AnDiChallenge/andi_datasets) · [Video tutorial](https://andichallenge.github.io/andi_datasets/tutorials/creating_videos_phenom.html)

Python callers can use `sdk.load_preset("particle_tracking/small")`, `sdk.preview_animation(design)` and `sdk.generate(design, output_dir)`. The HTTP equivalents are `GET /generators/particle_tracking/presets/small`, `POST /preview/animation` and `POST /runs`. For each POST, put the design object in the JSON field `design`. Poll `GET /runs/{id}` and download the listed files when the status is `succeeded`.
