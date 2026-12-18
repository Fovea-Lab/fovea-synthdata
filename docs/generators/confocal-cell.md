> **AI authorship:** Created by OpenAI Codex. **Model:** the exact runtime model identifier was not exposed to the assistant.

# Confocal single cell

Trace F-actin bundles in one spread cell and assign myosin II foci to the correct bundles in 3D. One bundle crosses the basal network in an XY projection. Two myosin foci at that crossing are about 0.012 µm apart in XY and 3.44 µm apart in Z.

![Simulated green F-actin, magenta myosin II and merged projections in XY and XZ](../../web/public/gallery/confocal_cell.png)

The preview shows maximum-intensity projections with display contrast applied. The XZ views show height increasing up. Use the full stack for analysis.

## Reproduce the example

```sh
python -m pip install 'fovea-synthdata[confocal_cell]'
synthdata preset export confocal_cell/small -o cell.yaml
synthdata preview cell.yaml -o cell-preview.png
synthdata generate cell.yaml -o out/confocal-cell
synthdata check out/confocal-cell
```

In `cell.yaml`, lower `myosin_electrons_per_focus` to make foci dimmer or increase `myosin_axial_fwhm_um` to blur them in Z. Write each run to a new directory and compare the association scores.

## Read the outputs

| File | Contents |
| --- | --- |
| `images/cell.ome.tif` | Two-channel uint16 stack in `CZYX` order, with 41 × 400 × 400 samples per channel, 0.10 µm XY pitch and 0.20 µm Z spacing. The channels are F-actin and Myosin II. |
| `truth/labels.ome.tif` | Four co-registered 3D label channels for the cell, cortical actin, actin bundle ID, and myosin focus ID. The first two are binary. Myosin focus labels are reference spheres of radius 0.16 µm around the modeled points. The spheres mark identities for scoring, and their size is a display and rasterization choice. |
| `truth/actin_centerlines.csv` | Ordered, unblurred 3D points and modeled radius in µm for each bundle ID. |
| `truth/myosin_foci.csv` | The unblurred XYZ center in µm for each focus ID, with the associated bundle ID when present. A blank ID marks an intentionally unassigned focus. |
| `acquisition.json`, `design.yaml`, `manifest.json` | Imaging and coordinate conventions, resolved settings, and reproducibility hashes. XYZ begins at the center of the first voxel. |

The field is approximately 40 × 40 × 8 µm. The two raw image channels occupy 25 MiB before compression. The seed-37 dataset used about 9.5 MiB on disk before running the check. [OME-TIFF specification](https://ome-model.readthedocs.io/en/stable/ome-tiff/specification.html)

## Independent recovery

The reference check opens only the TIFF for prediction. It estimates background and noise, thresholds each channel in 3D, and finds 26-connected components. For F-actin it thins components to centerlines using Lee's 3D skeletonization. For myosin it measures intensity-weighted centroids, then associates each focus with its closest recovered trace within 0.55 µm. The checker reads the CSV truth afterward and matches recovered traces and spots one-to-one. It checks bundles in both directions so a fragment cannot stand in for a full bundle. [Lee, Kashyap and Chu, 1994](https://doi.org/10.1006/cgip.1994.1042) · [scikit-image 3D skeletonization](https://scikit-image.org/docs/stable/auto_examples/edges/plot_skeleton.html)

| Seed-37 result | Simulated recovery |
| --- | --- |
| Actin bundles | 6/6. Each recovered trace had at least 90% coverage in both directions within 0.35 µm. The lowest measured coverage was about 94%. |
| Myosin foci | 23/23 within 0.28 µm, with 0.020 µm 3D RMSE. |
| Myosin-to-actin associations | 20/20 assigned to the correct bundle and 3/3 correctly left unassigned. Both foci at the XY crossing were assigned to the correct depth. |

A 1 µm Z shift of the myosin channel preserved the count of 23 foci and failed localization. Swapping the expected bundle IDs for the crossing pair preserved both tracing and localization, and the association score dropped to 21/23.

## Model assumptions and sources

**Biology.** The reference features are basal stress fibers, a higher actin bundle, a faint cortical component, and myosin signal on a subset of bundles. The cell boundary, six rounded tubes, their depths, and the 23 myosin locations are original analytic geometry. The three unassigned foci and the aligned pair deliberately exercise the scoring. The example is static and omits filament turnover, contractility, branching and heterogeneous labeling. Counts, positions, bundle radii and occupancies are chosen for the benchmark and have no experimental fit. The paper and Allen observations informed the choice of structures and their approximate organization. [Yamamoto, Ishibashi et al., 2025, Figure 3 and Video 4](https://pmc.ncbi.nlm.nih.gov/articles/PMC12387757/) · [Allen Cell Explorer actin and myosin observations](https://www.allencell.org/cell-observations/category/z-stack)

**Optics.** Each fluorophore distribution is rasterized onto the output voxel grid and convolved with a separable, shift-invariant Gaussian. Assumed lateral and axial FWHM values are 0.24 and 0.57 µm for actin, and 0.29 and 0.69 µm for myosin. The model uses one count per electron, uniform background, Poisson shot noise and additive Gaussian read noise. Channel alignment is ideal. The Gaussian approximates an effective system response and omits a physical pinhole, diffraction side lobes, depth-dependent aberrations, spectral crosstalk, and bleaching. The model extends the Gaussian convention and random-stream pattern from the SynthData bead demo to extended sources. The microscopy references describe empirical PSF measurement and Gaussian approximation. No measured PSF was imported. [SynthData bead model](confocal-beads.md) · [Cole, Jinadasa and Brown, 2011](https://doi.org/10.1038/nprot.2011.407) · [Experimental anisotropic Gaussian PSF approximation](https://pmc.ncbi.nlm.nih.gov/articles/PMC4387076/)

**Code provenance.** The geometry, acquisition and scoring code were written for this generator. The `microsim` two-color single-cell tutorial informed the choice to keep fluorophore geometry separate from optical image formation. No `microsim` code or data was copied, run or bundled. The implementation calls NumPy for arrays and random sampling, SciPy for filtering, connected components, spatial distances and assignment, scikit-image for Lee thinning, tifffile for OME-TIFF, and Pillow for the preview. Settings and presets use the existing SynthData Pydantic and PyYAML interfaces. [microsim tutorial](https://talleylambert.com/microsim/tutorials/two-color-cell/) · [NumPy](https://numpy.org/) · [SciPy](https://scipy.org/) · [scikit-image](https://scikit-image.org/) · [tifffile](https://github.com/cgohlke/tifffile) · [Pillow](https://python-pillow.org/) · [Pydantic](https://docs.pydantic.dev/) · [PyYAML](https://pyyaml.org/)

## Experimental validation still needed

Measure the per-channel PSF across depth using dual-color fiducials, as well as channel registration, background, noise, and bleed-through on the target microscope. For biological validation, compare bundle lengths and orientations, focus density, and the distribution of focus-to-bundle distances in held-out, same-cell two-color stacks. The Allen stacks document structure appearance. A paired acquisition is needed to validate the associations. The reported errors above describe recovery from this simulated preset. [Confocal PSF quality-control protocol](https://doi.org/10.1038/nprot.2011.407) · [Same-cell reference images](https://pmc.ncbi.nlm.nih.gov/articles/PMC12387757/) · [Allen Cell downloads](https://www.allencell.org/data-downloading.html)

[Documentation](../README.md) · [API reference](../interfaces.md)
