> **AI authorship:** Created by OpenAI Codex. **Model:** the exact runtime model identifier was not exposed to the assistant.

# Cell lineage

Generate a time series of a small bacterial microcolony. Rod-shaped cells elongate, displace their neighbors and divide into two daughters. The simulator assigns each daughter a fresh ID and records the last observation of its parent. The preview pairs phase-contrast-style imagery with colored ID masks and the growing family tree.

![A generated microcolony beside its parent–daughter branches](../../web/public/gallery/cell_lineage.png)

Start with `cell_lineage/small` and choose **Render preview**. Its bundled seed produces 16 frames, one founder and three binary divisions. Four cells remain at the end. The truth files contain seven distinct IDs and 35 observations. Increasing camera noise changes the apparent cell boundaries while preserving the lineage.

| File | Contents |
| --- | --- |
| `images/phase_contrast.tif` | 8-bit intensity movie with time, row and column axes |
| `truth/labels.tif` | 16-bit mask on the same grid, zero for background and a persistent track ID for each cell |
| `truth/tracks.csv` | One row per observed cell and frame, including ID, parent, x/y, elapsed seconds, generation, length, width and angle |
| `truth/lineage.csv` | One row per track, with its parent and inclusive first and last frames. A founder's parent is empty. |
| `acquisition.json`, `design.yaml`, `manifest.json` | Pixel spacing, frame interval, model reference, settings and file checksums |

The native Python model is inspired by CellSium's agent-based microcolony approach. It uses local contact repulsion, capsule-shaped cells and a dark interior with a bright halo. The phase-contrast approximation is intended for tracking experiments. CellSium itself has additional physics backends, optical renderers and export formats. [CellSium methods paper](https://pmc.ncbi.nlm.nih.gov/articles/PMC9710621/) · [Upstream code](https://github.com/modsim/CellSium)

The SDK accepts `sdk.load_preset("cell_lineage/small")`. For HTTP, fetch `GET /generators/cell_lineage/presets/small`, then send the design under the JSON key `design` to `POST /preview/animation` or `POST /runs`. Feed the phase-contrast movie and calibration to a tracker, then use the masks and lineage table to score its predictions.
