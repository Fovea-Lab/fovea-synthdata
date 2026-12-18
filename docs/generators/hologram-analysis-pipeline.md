> **AI authorship:** Created by OpenAI Codex. **Model:** the exact runtime model identifier was not exposed to the assistant.

# Analysis plan for simulated holograms

This design note describes a proposed analysis workflow for [holographic microscopy](hologram.md). SynthData provides the recording, calibration and ground truth. Detection, tracking and evaluation run in a separate analysis pipeline.

Build an offline analysis pipeline that takes a generated camera recording and its public calibration. It should work on a single exposure and on a movie. A second, optional evaluation pipeline compares the saved estimates with the simulator's particle states. The same measurement pipeline can later accept a calibrated microscope recording.

## Wire the generator to two jobs

| Job | Declared data inputs | Outputs to retain |
|---|---|---|
| Measure | `movie.tif`, `calibration.json` | Detection observations, linked positions, per-track measurements and review overlays. |
| Evaluate | Frozen measurement outputs, `truth/particles.csv` | Matches, misses, extra detections, identity errors and aggregate scores. |

Keep `manifest.json` and `design.yaml` with the generated dataset for provenance and replay. The measurement job should receive file references to its two acquisition inputs. Granting it a reference to the whole generator folder would also expose the trajectory design and answer key.

A TIFF plane records intensity at the camera. Its two axes are image row and column. A stack's leading axis is time. Use the calibration to convert pixels to object-space µm and seconds, and to translate fitted optical defocus into the generator's chamber z coordinate before matching. An estimated track ID is local to its recording. Externally supplied trajectories may have positions and sizes with no underlying physical diffusion coefficient.

An extended run contains the **entire recording** in its child `movie.tif` and the entire reference table in `truth/particles.csv`. Analyze that child once. An incremental implementation can reuse verified parent results, carry track history across the boundary, and start at the old frame count. Concatenating the two complete TIFFs would count the parent frames twice.

## Proposed stages

| Stage | Consumes | Produces |
|---|---|---|
| Check the recording | Camera pixels and calibration | Validated frame order, acquisition times, image dimensions, object-plane pixel scale, wavelength, medium index, camera normalization and focus convention. Detect missing, duplicated or out-of-order frames before linking. |
| Detect and fit each exposure | One frame and calibration | One row per detected particle with frame, time in s, detection ID, x/y/z in µm, fitted diameter in µm, apparent refractive index and fit quality. Retain rejected candidates as a QC table. |
| Link detections in 3D | Detection table in frame order | Persistent **estimated** track IDs, constituent detections and gaps. Use one-to-one spatial assignment with a motion gate. Preserve track history across consecutive movie segments. |
| Measure each track | Linked detections and acquisition times | Optical-size and index summaries, number of valid steps, apparent lateral diffusion in µm²/s and signed vertical drift in µm/s. Use consecutive observed increments and keep insufficient estimates empty. A one-frame run ends with optical measurements. |
| Review material calls | Frozen model and fitted measurements | Oil, aggregate or unresolved calls where the formulation and fit support classification, alongside size distributions, counts, overlays and fit diagnostics. Retain the optical-only result to test whether motion adds information. |

For non-spherical particles, record that a spherical fit returns an effective diameter and index. Retain the residual image or summary so a later model can measure asymmetry, and test whether shape changes persist after accounting for translation and defocus. A geometric shape recovered from a single view can be ambiguous. In tightly overlapping fringes, retain the detection uncertainty for review.

## Blind benchmark

Give the measurement jobs access only to camera pixels and public calibration. The design, random seed, supplied trajectories, species, counts, particle IDs and simulated physical parameters belong on the generation/evaluation side. Save the run version and fitted outputs before providing either to the scorer. A simple integration test removes the answer key and repeats measurement, then changes only the answer key and repeats scoring. The fitted results must stay identical in both cases.

The scorer pairs estimated and simulated positions one-to-one within each frame using a declared 3D distance gate in µm. It writes a correspondence table with both IDs. Report four kinds of error.

- Detection precision and recall by material, diameter and depth, including false detections, misses and unresolved material calls. Report xy and axial errors, diameter error and index error on the matched population.
- Track identity switches, fragmentation and recovered adjacent links, including links across a segment boundary. A detector's track IDs are independent of the simulator's particle IDs.
- For Brownian populations, compare estimated diffusion and drift with generating parameters when present, and with the estimates obtained from the exact same sampled truth positions. The latter quantifies the localization and linking contribution to error at a fixed track length. Random walks have sampling variation even with perfect positions.
- For mixtures, report the difference in component fraction as well as particle-level errors. In the 100-particle synthetic pilot, the estimated oil fraction was 49.1% versus a true 50%, while ten true aggregates were missed and fourteen extra detections were called aggregate.

## What to implement on the platform

The separate hologram research checkout contains four reference implementations under `src/synthdata/generators/hologram/`. These are candidates for versioned platform modules.

| Implementation | Scope to adapt |
|---|---|
| `two_colloid_mixed.detect_mixed` | Fits each crowded exposure. Translate camera calibration fields and replace the pilot's fixed index cutoff with independently calibrated material calls. |
| `bead_movie_analysis._link` | Associates an unknown number of detected centers in 3D. Adapt the detection schema and preserve history across TIFF boundaries. |
| `two_colloid_analysis._motion` | Estimates diffusion and vertical drift on a regular time grid. Adapt it to linked full-field tracks, preserving gaps. |
| `frame_score.score_frame` | Matches positions and reports detection and size errors. Extend scoring across time and add material and shape columns when available. |

The research detector and linker have read an actual export of `hologram/default` with five frames, eight particles and a 48 × 48 × 50 µm chamber. Using only the movie and calibration, they produced 40 fitted observations. The separate scorer matched 35 of 40 reference observations within 3 µm, with five misses and five extra detections. It found 28 of 32 adjacent links and zero identity switches among matched observations. Matched axial RMSE was 0.37 µm and diameter mean absolute error was 0.082 µm. The two-command example is `docs/research/figures/measure-catalog-hologram.py` in the research checkout. This is a local file-interoperability result.

Publish and exercise the proposed modules on a single still, a short moving mixed field, and the same field divided across a segment boundary. Use a blank to verify empty outputs, and use known crossings to expose ID switches. A first release can serve optical and motion measurements while calibration data for material calls are collected.

## Behaviors this screen assumes

- The pipeline version declares its input ports and their types (platform inputs behavior model, entries 1 and 4).
- If a run uses a sample set, sample keys arrive with the evidence (entry 3). A saved dataset is reused by exact revision (entry 9).
- Launch uses a sealed answer revision and each job rechecks its consumed files (entries 12 and 13).
