> **AI authorship:** Created by OpenAI Codex. **Model:** the exact runtime model identifier was not exposed to the assistant.

# Confocal bead z-stack

Can a pipeline find three isolated fluorescent beads and report their centers in physical 3D coordinates? This is a baseline for testing stack ingestion, axis order, anisotropic voxel spacing and subpixel localization.

![Simulated XY, XZ and YZ maximum intensity projections on a common physical scale](../../web/public/gallery/confocal_beads.png)

## Reproduce the example

From a SynthData checkout with Python 3.12 or later:

```sh
uv sync --locked --extra confocal_beads
uv run --no-sync synthdata preset export confocal_beads/small -o beads.yaml
uv run --no-sync synthdata preview beads.yaml -o beads-preview.png
uv run --no-sync synthdata generate beads.yaml -o out/confocal
uv run --no-sync synthdata check out/confocal
```

Use `images/beads.ome.tif` as the analysis input. It is a single-channel, uint16 `ZYX` volume of 25 × 64 × 64 samples. OME metadata carries 0.08 µm lateral sampling and 0.15 µm between focal planes. XYZ coordinates start at the center of the first sample and increase right, down and along plane order. `acquisition.json` records the coordinate and intensity conventions. `truth/beads.csv` contains the answer key with the bead IDs and XYZ centers in µm. [OME-TIFF specification](https://ome-model.readthedocs.io/en/stable/ome-tiff/specification.html)

The three stationary, inert bead surrogates are infinitesimal emitters. The effective confocal point spread function (PSF) is a separable Gaussian with default lateral and axial full widths at half maximum of 0.25 and 0.68 µm. The renderer integrates it over each lateral raster pixel and evaluates it at the axial focus positions. It draws Poisson counts for the combined signal and background, adds Gaussian read noise and digitizes at one count per electron. The preset holds bead coordinates and stack dimensions fixed. Its editable settings cover sampling, PSF widths, signal, noise and seed.

The recovery check thresholds the written stack using a robust background estimate, finds connected components and measures their intensity-weighted centers using OME spacing. It then reads the truth CSV and assigns detections to beads by 3D distance. At seed 29, it found **3 of 3** within **0.15 µm**, with **0.0073 µm 3D RMSE**. Bead 2 was at `(2.657, 1.456, 1.266)` µm and recovered at approximately `(2.652, 1.459, 1.259)` µm. A five-pixel lateral shift preserved the count and failed localization. The raw pixel payload is 200 KiB. One CLI generation took about 0.4 s on the development Mac, including Python startup.

Those are simulated recovery results for three bright, isolated spots. The preset uses assumed PSF widths and a spatially uniform background. It omits finite bead diameter, pinhole effects, aberrations, and depth-dependent attenuation. A higher-fidelity follow-up can use measured confocal bead responses to fit the PSF and test it on separate experimental bead stacks, comparing lateral and axial FWHM, asymmetry and residuals across field positions and depths. [QUAREP-LiMi confocal quality-control protocol](https://eprints.gla.ac.uk/342725/) · [Ruan et al. experimental confocal and PSF files](https://datadryad.org/dataset/doi:10.5061/dryad.kh18932g4)

## Compare the next modalities

| Modality | Analysis problem and synthetic truth | Compute and storage for an illustrative uint16 case | Public experimental reference |
| --- | --- | --- | --- |
| Confocal z-stack | Recover bead count and XYZ centers from an anisotropic stack. Record exact centers, sampled spacing and the underlying PSF settings. Score detection and 3D distance. | **200 KiB**, one 25 × 64 × 64 stack. A spatially varying PSF would add rendering and calibration work. | Andor BC43 confocal measurements and a PSF folder, publicly downloadable under Dryad's data policy. Published QC observations describe bead-based lateral and axial FWHM. [Dryad data](https://datadryad.org/dataset/doi:10.5061/dryad.kh18932g4) · [Dryad reuse policy](https://datadryad.org/help/requirements/files) · [QUAREP-LiMi protocol](https://eprints.gla.ac.uk/342725/) |
| Light-sheet volume | Recover inter-bead distances across two oblique views after deskew and registration. Record exact bead centers, view transforms and their shared coordinate frame. Score registration residuals and pairwise distance error. | **1 GiB**, two 256 × 1024 × 1024 views. Rendering scales with volume and view count. Deskew, resampling and fusion add passes and intermediate buffers. | Zeiss Lattice Light Sheet 7 raw bead images and measured PSFs recorded under different optical settings. Raw acquisitions require deskew. CC BY 4.0. [EPFL Zenodo deposit](https://zenodo.org/records/14203207) · [Ruan et al. light-sheet processing study](https://www.nature.com/articles/s41592-024-02475-4) |
| 3D single-molecule localization (SMLM) | Recover individual emitter events in an astigmatic fluorescence movie. Record emitting frames, emitter IDs, XYZ and signal per event. Score detection and lateral and axial localization error across event densities. | **156 MiB**, 5,000 frames at 128 × 128 pixels. Blinking simulation and depth-dependent PSF stamping add work with each active emitter. Fitting becomes harder as spots overlap. | uiPSF publishes astigmatic bead calibration stacks and a subset of raw movie frames under CC BY 4.0. The EPFL challenge provides a separate benchmark with simulated emitter truth and experimentally derived PSFs. [uiPSF data](https://zenodo.org/records/10824517) · [Sage et al. SMLM benchmark](https://pmc.ncbi.nlm.nih.gov/articles/PMC6684258/) |

Sizes cover only raw pixels. Experimental references supply measured optical responses or observations. The confocal demonstration used no downloaded reference images.
