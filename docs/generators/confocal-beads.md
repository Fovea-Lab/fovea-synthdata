> **AI authorship:** Created by OpenAI Codex. **Model:** the exact runtime model identifier was not exposed to the assistant.

# Confocal bead z-stack

Locate three isolated fluorescent beads in a z-stack. Use their known 3D coordinates to test axis order, unequal voxel spacing and subpixel localization.

![Simulated XY, XZ and YZ maximum intensity projections on a common physical scale](../../web/public/gallery/confocal_beads.png)

## Reproduce the example

```sh
python -m pip install 'fovea-synthdata[confocal_beads]'
synthdata preset export confocal_beads/small -o beads.yaml
synthdata preview beads.yaml -o beads-preview.png
synthdata generate beads.yaml -o out/confocal
synthdata check out/confocal
```

In `beads.yaml`, adjust `pixel_size_um` and `z_step_um` to change sampling. Change `lateral_fwhm_um` and `axial_fwhm_um` to vary the blur. The bead centers and array dimensions stay fixed.

## Read the outputs

| File | Contents |
| --- | --- |
| `images/beads.ome.tif` | One uint16 `ZYX` volume of 25 × 64 × 64 samples. The preset uses 0.08 µm lateral sampling and 0.15 µm between focal planes. |
| `truth/beads.csv` | Bead IDs and XYZ centers in µm. |
| `acquisition.json`, `design.yaml`, `manifest.json` | Coordinate and intensity conventions, resolved settings and checksums. |

Use the [OME-TIFF](https://ome-model.readthedocs.io/en/stable/ome-tiff/specification.html) as the analysis input. XYZ starts at the center of the first sample and increases right, down and along plane order.

## Interpret the check

The reference check thresholds the stack, finds connected components and measures their intensity-weighted centers using OME spacing. It then matches detections to the truth CSV by 3D distance. With seed 29, it found **3 of 3** beads within **0.15 µm**, with **0.0073 µm 3D RMSE**. It recovered bead 2 at approximately `(2.652, 1.459, 1.259)` µm against a true center of `(2.657, 1.456, 1.266)` µm. A five-pixel lateral shift preserved the count and failed localization.

## Model assumptions

The three beads are stationary point emitters. The effective confocal point spread function (PSF) is a separable Gaussian with default lateral and axial full widths at half maximum of 0.25 and 0.68 µm. The renderer integrates it over each lateral raster pixel and evaluates it at the focal planes. It draws Poisson counts for the combined signal and background, adds Gaussian read noise and digitizes at one count per electron.

The preset assumes a uniform background and omits finite bead diameter, pinhole effects, aberrations and depth-dependent attenuation. For experimental calibration, fit the PSF to measured bead responses and compare widths, asymmetry and residuals on separate stacks across the field and at different depths. [QUAREP-LiMi confocal quality-control protocol](https://eprints.gla.ac.uk/342725/) · [Ruan et al. experimental confocal and PSF files](https://datadryad.org/dataset/doi:10.5061/dryad.kh18932g4)

<a name="compare-the-next-modalities"></a>
<details>
<summary>Compare storage needs and experimental references for other imaging methods</summary>

This generator produces confocal stacks. Light-sheet and single-molecule examples below are comparisons only.

| Modality | Analysis problem and synthetic truth | Compute and storage for an illustrative uint16 case | Public experimental reference |
| --- | --- | --- | --- |
| Confocal z-stack | Recover bead count and XYZ centers from an anisotropic stack. Record exact centers, sampled spacing and the underlying PSF settings. Score detection and 3D distance. | **200 KiB**, one 25 × 64 × 64 stack. A spatially varying PSF would add rendering and calibration work. | Andor BC43 confocal measurements and a PSF folder, publicly downloadable under Dryad's data policy. Published QC observations describe bead-based lateral and axial FWHM. [Dryad data](https://datadryad.org/dataset/doi:10.5061/dryad.kh18932g4) · [Dryad reuse policy](https://datadryad.org/help/requirements/files) · [QUAREP-LiMi protocol](https://eprints.gla.ac.uk/342725/) |
| Light-sheet volume | Recover inter-bead distances across two oblique views after deskew and registration. Record exact bead centers, view transforms and their shared coordinate frame. Score registration residuals and pairwise distance error. | **1 GiB**, two 256 × 1024 × 1024 views. Rendering scales with volume and view count. Deskew, resampling and fusion add passes and intermediate buffers. | Zeiss Lattice Light Sheet 7 raw bead images and measured PSFs recorded under different optical settings. Raw acquisitions require deskew. CC BY 4.0. [EPFL Zenodo deposit](https://zenodo.org/records/14203207) · [Ruan et al. light-sheet processing study](https://www.nature.com/articles/s41592-024-02475-4) |
| 3D single-molecule localization (SMLM) | Recover individual emitter events in an astigmatic fluorescence movie. Record emitting frames, emitter IDs, XYZ and signal per event. Score detection and lateral and axial localization error across event densities. | **156 MiB**, 5,000 frames at 128 × 128 pixels. Blinking simulation and depth-dependent PSF stamping add work with each active emitter. Fitting becomes harder as spots overlap. | uiPSF publishes astigmatic bead calibration stacks and a subset of raw movie frames under CC BY 4.0. The EPFL challenge provides a separate benchmark with simulated emitter truth and experimentally derived PSFs. [uiPSF data](https://zenodo.org/records/10824517) · [Sage et al. SMLM benchmark](https://pmc.ncbi.nlm.nih.gov/articles/PMC6684258/) |

Sizes cover only raw pixels. Experimental references supply measured optical responses or observations. The confocal demonstration used no downloaded reference images.

</details>

[Documentation](../README.md) · [API reference](../interfaces.md)
