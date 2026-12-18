> **AI authorship:** Created by OpenAI Codex. **Model:** the exact runtime model identifier was not exposed to the assistant.

# Holographic microscopy

Test 3D localization and tracking on simulated inline holograms. Each recording pairs a camera movie and calibration with known particle positions, sizes and materials.

![Interference fringes from silicone oil and protein aggregate models in a simulated hologram](../../web/public/gallery/hologram.png)

## Generate and inspect

```sh
python -m pip install 'fovea-synthdata[hologram]'
synthdata preset export hologram/small -o hologram.yaml
synthdata generate hologram.yaml -o out/hologram
```

The small preset produces three 96 × 96 frames and 12 particle observations. In [Studio](../studio.md), select **Holographic microscopy** and choose **Render time-lapse** to preview the recording.

## Read the outputs

| File | Contents |
| --- | --- |
| `movie.tif` | Raw uint16 camera values in time, row and column order. The preview rescales intensity for display. |
| `calibration.json` | Acquisition settings and the conversion from pixels to physical coordinates. |
| `truth/particles.csv` | Frame, time, track ID, material, shape, position, diameter, refractive index, angle and available motion parameters. |
| `design.yaml`, `manifest.json` | Resolved experiment, software versions, counts and checksums. |

Give the measurement pipeline only the movie and calibration. Score its predictions against `truth/particles.csv` afterward. [Example analysis plan](hologram-analysis-pipeline.md)

## Choose a design

The renderer uses PyLorenzMie for sphere scattering. The oil and aggregate presets draw on published measurements in specific formulations. The drag difference in `matched_optics` is an imposed experimental variable. [Optical solver, motion model and experimental references](../methods.md#holographic-microscopy)

| Preset | Experiment |
| --- | --- |
| `small` | A quick three-frame, four-particle run. Set Frames to 1 for a single exposure. |
| `default` | One second of mixed, size-matched silicone oil and hydrated aggregate models at 15 fps. |
| `colloids_100` | 50 oil droplets and 50 aggregate models in 400 × 400 × 200 µm, 2048 × 2048 pixels, 15 frames at 15 fps. The raw camera samples occupy 120 MiB. |
| `matched_optics` | Equally sized spheres of identical optical index. The aggregate model has an imposed 25% smaller drag radius. |
| `rotation` | A fixed sphere and a rotating two-lobe model of the same material volume and optical index. |

Set `width_px` and `height_px`, then choose a `sampling` method. The object-space pixel pitch is `field_width_um / width_px` for `field_of_view`, `pixel_size_um` for `pixel_size`, or `sensor_pixel_um / magnification` for `magnification`. Pixels are square. Frame zero is recorded at time zero. Fifteen frames at 15 fps give 14 displacement intervals.

Add populations by material. Each sets a count, volume-equivalent diameter range, optical index range, sphere or two-lobe geometry, drag radius relative to optical radius, density contrast and in-plane rotation. Brownian motion depends on the fluid temperature and viscosity. Density contrast supplies buoyant drift, with optional bulk flow along any axis. Simulated centers reflect at the chamber boundaries. Use zero populations for a background exposure. Effective aggregate index, drag ratio and geometry are scenario choices. The optical model coherently adds independently scattered Lorenz–Mie fields under plane-wave illumination. It uses instantaneous exposures and point sampling, and neglects repeated scattering, finite numerical aperture and aberrations.

## Supply measured or designed paths

Import a CSV in Studio, or supply the same rows in the design's `trajectories` array with `populations: []`. Use the same `track_id` for a particle across frames. Coordinates are in object-space micrometers. The first pixel center is half a pixel pitch from the chamber edge. Positive z points away from the detector. Use zero-based frame indices and one row per particle in each frame where it exists. Sparse frames are allowed.

```csv
frame,track_id,material,shape,x_um,y_um,z_um,diameter_um,refractive_index,angle_deg
0,1,oil,sphere,10,10,12,1.8,1.407,0
0,2,aggregate,dimer,15,12,17,1.8,1.365,0
1,1,oil,sphere,10.2,10,12.1,1.8,1.407,0
1,2,aggregate,dimer,15,12.2,17.1,1.8,1.365,10
```

## Continue an acquisition

For generated populations, choose **Extend movie** on a completed run or use the CLI. Enter the new **total** frame count.

```sh
synthdata extend-hologram out/hologram --target-frames 15 -o out/hologram-15
```

The new dataset contains all 15 frames, including the original three and their truth rows. Its manifest records the parent manifest checksum. Repeating this command reuses the completed extension. For imported trajectories, supply all required states in a new design.

[Documentation](../README.md) · [API reference](../interfaces.md)
