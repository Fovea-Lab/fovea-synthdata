> **AI authorship:** Created by OpenAI Codex. **Model:** the exact runtime model identifier was not exposed to the assistant.

# Cell lineage

Generate a time series of a bacterial microcolony. Rod-shaped cells elongate and displace their neighbors. In the last 40% of its cycle, each cell gradually pinches at the midpoint and keeps its ID. At division the parent track ends and each daughter gets a new ID. The preview pairs phase-contrast-style imagery with colored ID masks and the growing family tree.

![A generated microcolony beside its parent–daughter branches](../../web/public/gallery/cell_lineage.png)

Start with `cell_lineage/small` and choose **Render time-lapse**. Its bundled seed produces 16 frames, one founder and three binary divisions. Four cells remain at the end. The truth files contain seven distinct IDs and 35 observations. Increasing camera noise changes the apparent cell boundaries while preserving the lineage.

Choose `cell_lineage/large` to follow one founder through 15 divisions to 16 cells. It captures 112 frames spaced 125 seconds apart, with a 48 µm field of view at the same pixel spacing as `small`.

| File | Contents |
| --- | --- |
| `images/phase_contrast.tif` | 8-bit intensity movie with time, row and column axes |
| `truth/labels.tif` | 16-bit mask on the same grid, zero for background and a persistent track ID for each cell |
| `truth/tracks.csv` | One row per observed cell and frame, including ID, parent, x/y, elapsed seconds, generation, length, body width and angle |
| `truth/lineage.csv` | One row per track, with its parent and inclusive first and last frames. A founder's parent is empty. |
| `acquisition.json`, `design.yaml`, `manifest.json` | Pixel spacing, frame interval, model reference, settings and file checksums |

## Biophysical model and its limits

The exported pixel spacing and frame interval define the synthetic space and time coordinates. The rod dimensions, generation clocks, contact relaxation, constriction profile, and image intensities use illustrative parameters. The masks and lineage are reference data for scoring segmentation and tracking on the synthetic movie.

- **Growth.** A rod has a fixed body width of 0.85–1.00 µm within a lineage. Its birth length is 2.1–2.4 µm and doubles linearly over its cycle. At mid-cycle it reaches 1.50 times its birth length, about 6% above exponential growth with the same endpoints. The roughly constant width agrees qualitatively with single-cell *E. coli* measurements. Those experiments reported exponential elongation and found that cells add an approximately constant size on average under a given growth condition. [Taheri-Araghi et al. (2015), Fig. 1 and Fig. 2](https://pmc.ncbi.nlm.nih.gov/articles/PMC4323405/).
- **Contact.** At each frame the solver iterates overlap-based translations and rotations using seven points along each rod's capsule spine. It uses the full capsule during constriction and clamps rods to the field boundaries. Residual overlap is possible, and the frame interval changes how often the solver relaxes the colony. Volfson and colleagues supported the role of steric contacts in colony organization using experiments and a spherocylinder model with continuous closest points, elastic interactions, and friction. Those physical laws and coefficients are outside this geometric solver. [Volfson et al. (2008), Methods](https://pmc.ncbi.nlm.nih.gov/articles/PMC2563119/).
- **Constriction.** The renderer narrows the midpoint with a Gaussian profile along the rod and a linearly increasing depth over the last 40% of the clock. The half-width floor of one pixel preserves a sampled bridge at the pinch of an isolated cell. Reshes and colleagues measured progressive constriction and fit a two-cap waist curve that closes nonlinearly. The timing, curve, and pixel floor here are choices for the synthetic images and masks. [Reshes et al. (2008), Eq. 1 and Fig. 2](https://physics.bgu.ac.il/~mario/papers/bio/PhysBiol08.pdf).
- **Division.** Each cell draws a new clock from 90–110% of the configured generation time. At expiry the two daughters inherit the founder's body width and birth length. Their birth lengths sum to the parent's nominal length at the split. Each daughter starts half a birth length plus 0.025 µm from the parent center along its axis, with independent angular noise of 0.13 rad standard deviation. The next exposure shows both daughter IDs and includes growth from the elapsed time after the split. Real divisions vary in relative septum position. The equal split preserves nominal length, while the changing caps and waist alter the projected area. [Taheri-Araghi et al. (2015), Fig. S2 and accompanying text](https://pmc.ncbi.nlm.nih.gov/articles/PMC4323405/).

CellSium inspired the agent-based ground-truth workflow. SynthData implements its own growth, contact, and image formation. Its phase-contrast-style signal uses two Gaussian blurs and additive camera-like noise. [Sachs et al. (2022), approach and methods](https://academic.oup.com/bioinformaticsadvances/article/2/1/vbac053/6654585), [CellSium upstream code](https://github.com/modsim/CellSium).

The SDK accepts `sdk.load_preset("cell_lineage/small")`. For HTTP, fetch `GET /generators/cell_lineage/presets/small`, then send the design under the JSON key `design` to `POST /preview/animation` or `POST /runs`. Feed the movie and its pixel spacing and frame interval to a tracker, then use the masks and lineage table to score its predictions.
