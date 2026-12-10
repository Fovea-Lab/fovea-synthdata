> **AI authorship:** Created by OpenAI Codex. **Model:** the exact runtime model identifier was not exposed to the assistant.

# Holographic microscopy

Open **Holographic microscopy** in the generator catalog. Pick a preset, edit the design, preview a camera exposure or time lapse, and generate. The same design runs in the browser, Python SDK, CLI, HTTP API and MCP generator tools. Each recording has an intensity movie, acquisition calibration, and a separate particle answer key.

The renderer uses PyLorenzMie for sphere scattering. The oil and aggregate presets draw on published measurements in specific formulations. The drag difference in `matched_optics` is an imposed experimental variable. [Optical solver, motion model and experimental references](../methods.md#holographic-microscopy)

| Preset | Experiment |
| --- | --- |
| `small` | A quick three-frame, four-particle run. Set Frames to 1 for a single exposure. |
| `default` | One second of mixed, size-matched silicone oil and hydrated aggregate models at 15 fps. |
| `colloids_100` | 50 oil droplets and 50 aggregate models in 400 × 400 × 200 µm, 2048 × 2048 pixels, 15 frames at 15 fps. The raw camera samples occupy 120 MiB. |
| `matched_optics` | Equally sized spheres of identical optical index. The aggregate model has an imposed 25% smaller drag radius. |
| `rotation` | A fixed sphere and a rotating two-lobe model of the same material volume and optical index. |

**Design controls.** Choose a detector width and height and one calibration method. The field-width method derives the object-space pixel pitch from horizontal field width divided by image width. The pixel-size method uses the entered object-space pitch. The magnification method divides the sensor pitch by magnification. The vertical field follows the image height and the resulting square-pixel pitch. Set the sample depth, focus below the chamber, vacuum wavelength, liquid refractive index, background photoelectrons, camera gain, offset, shot noise and read noise. Frame zero is recorded at time zero. Fifteen frames at 15 fps give 14 displacement intervals.

Add populations by material. Each sets a count, volume-equivalent diameter range, optical index range, sphere or two-lobe geometry, drag radius relative to optical radius, density contrast and in-plane rotation. Brownian motion depends on the fluid temperature and viscosity. Density contrast supplies buoyant drift, with optional bulk flow along any axis. Simulated centers reflect at the chamber boundaries. Use zero populations for a background exposure. Effective aggregate index, drag ratio and geometry are scenario choices. The optical model coherently adds independently scattered Lorenz–Mie fields under plane-wave illumination. It uses instantaneous exposures and point sampling, and neglects repeated scattering, finite numerical aperture and aberrations.

**Supply measured or designed paths.** Import a CSV in the controller, or supply the same rows in the design's `trajectories` array with `populations: []`. Use the same `track_id` for a particle across frames. Coordinates are in object-space micrometres. The first pixel center is half a pixel pitch from the chamber edge. Positive z points away from the detector. Use zero-based frame indices and one row per particle in each frame where it exists. Sparse frames are allowed.

```csv
frame,track_id,material,shape,x_um,y_um,z_um,diameter_um,refractive_index,angle_deg
0,1,oil,sphere,10,10,12,1.8,1.407,0
0,2,aggregate,dimer,15,12,17,1.8,1.365,0
1,1,oil,sphere,10.2,10,12.1,1.8,1.407,0
1,2,aggregate,dimer,15,12.2,17.1,1.8,1.365,10
```

**Continue an acquisition.** For generated populations choose **Extend movie** on a completed run and enter the new total frame count. For example, extend 15 frames to 30. The child dataset contains both seconds. Its first 15 camera frames and corresponding truth rows come from the parent, and its manifest records the parent manifest checksum. Repeated requests to extend the same parent to the same target reuse the completed child. For supplied trajectories the user defines the time series explicitly by importing all required states.

**Files.** Feed `movie.tif` (time, row, column) and `calibration.json` to the platform measurement pipeline. `truth/particles.csv` contains frame, time, track identity, material, shape, position, diameter, index, angle and available motion parameters. `design.yaml` preserves the experiment and `manifest.json` records its files, checksums, software versions and counts. The preview rescales intensity for display. The exported TIFF preserves unsigned 16-bit camera values. [Proposed platform pipeline](hologram-analysis-pipeline.md)

```sh
uv sync --extra hologram --extra api
uv run synthdata preset export hologram/small -o hologram.yaml
uv run synthdata generate hologram.yaml -o out/hologram
uv run synthdata extend-hologram out/hologram --target-frames 15 -o out/hologram-15
```
