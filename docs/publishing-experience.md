> **AI authorship:** Created by OpenAI Codex. **Model:** the exact runtime model identifier was not exposed to the assistant.

# Publish the SynthData gallery

The [public gallery](https://fovea-lab.github.io/fovea-synthdata/) serves static files on GitHub Pages. Every generator has a shareable preview, a small dataset with ground truth, and the design JSON used to build it. Visitors can reproduce or edit that design in the CLI, Python SDK, or installed browser app. Cite Fovea SynthData with Mehdi Molaei as first author and include the gallery’s package version and source revision.

| Generator | Browser preview | Example files |
| --- | --- | --- |
| Particle plate | Tour a control and a larger-particle field at the same contrast. | Eight-well TIFF plate, instance masks, plate map CSV, and Parquet truth |
| Cell Painting plate | Switch between DNA and AGP in the same field. | Four wells of channel TIFFs, nucleus and cell masks, plate and acquisition metadata, and Parquet truth |
| Particle tracking | Compare bright and dim views of the same particles and their true paths. | Bright and dim TYX TIFF stacks, track and binding truth CSV, and acquisition JSON |
| Cell lineage | Watch phase contrast beside track-ID labels and a parent–daughter tree. | Phase-contrast TYX TIFF, label TIFF, observation and lineage CSVs, and acquisition JSON |
| Confocal bead z-stack | Compare three projections on a common physical scale. | ZYX OME-TIFF, acquisition metadata and bead positions in micrometers |
| Confocal single cell | Inspect F-actin and myosin II in XY and XZ. | Two-channel CZYX OME-TIFF, 3D labels, bundle centerlines and focus coordinates |
| Holographic microscopy | Play short excerpts of the rendered inline hologram. | Raw uint16 TYX TIFF, calibration JSON, and per-frame 3D particle states CSV |

The installed app and static build share a React catalog and the same Python registry. The build calls `sdk.catalog()`, reads writers and capabilities from `sdk.describe_generator()`, validates the same design JSON the CLI and API accept, and generates examples with the SDK. Plate tours show TIFFs already in their example. The movie renderers and static contact sheets use the example designs.

## Build and review

Use Python 3.12 or later, Node.js 22.12 or later, and the pnpm version recorded in `web/package.json`. Run these commands from the checkout root.

```sh
pnpm --dir web install --frozen-lockfile
uv sync --locked --all-extras
uv run --no-sync python scripts/build_gallery.py
uv run --no-sync python scripts/check_gallery.py
pnpm --dir web exec playwright install chromium
uv run --no-sync pnpm --dir web run test:gallery
uv run --no-sync python -m http.server 18873 --bind 127.0.0.1 --directory web/dist-gallery
```

Open the [local gallery](http://127.0.0.1:18873/), [particle plate example](http://127.0.0.1:18873/#/generators/particle_plate), or [install instructions](http://127.0.0.1:18873/#/install). `web/dist-gallery/` is the complete static site. It has relative assets and hash routes for hosting under a project subpath. The installed app’s independent build still goes in `web/dist/`, which Hatch includes in the wheel.

The static build stages output before replacing the prior gallery. It records the source commit and UV lockfile SHA-256 in `demos/index.json`. ZIP members are sorted, ZIP timestamps are fixed, and the example manifest uses the Git commit time in UTC, with `SOURCE_DATE_EPOCH` available to set the same release timestamp in CI. Repeat builds with the same revision, dependencies, interpreter, and platform produce the same files. Record the build environment for cross-platform hash comparisons.

### Add a registry entry

A registered generator needs a same-named package extra, a bounded `small` preset, an SDK preview, a default writer, and ground truth under `truth/` or `masks/`. The gallery derives its card, install instructions, ZIP, available writers, and advertised truth files. An animation capability enables a click-to-play movie. Other entries get the SDK’s static contact sheet unless they have a curated field or channel tour. An optional entry in `scripts/gallery_examples.json` adds a preview description, alternate text, a writer override, and attribution. Put referenced thumbnails in `web/public` at the catalog paths.

The [confocal bead generator](generators/confocal-beads.md) uses this path for its projection preview, OME-TIFF ZIP with XYZ truth and `confocal_beads` install extra.

### Check the site and downloads

The Python check verifies the complete static file list, checksums, manifest metadata, ZIP contents, and a reproduction of the particle-plate design through the CLI. It accepts `--gallery` and `--cli` to exercise another build or candidate wheel. The browser check serves the files under a subpath and covers keyboard navigation, copy link, downloads, versioned or local install commands, motion controls, and all generator previews at 320 px. It uses [Playwright](https://github.com/microsoft/playwright) and [Deque axe-core for Playwright](https://github.com/dequelabs/axe-core-npm/tree/develop/packages/playwright) for automated WCAG A/AA checks.

Each example includes a downloadable SHA-256 list for its ZIP, JSON design, and manifest. Save all four files together and run `shasum -a 256 -c SHA256SUMS`. On Windows use `Get-FileHash -Algorithm SHA256` and compare the listed values. Inside the ZIP, `manifest.json` records the version, writer, seed, resolved design hash, and hashes of all dataset files. The gallery root also has a complete `SHA256SUMS` file for publication checks.

## Match the package release

The [0.1.0 wheel](https://pypi.org/project/fovea-synthdata/0.1.0/#files) contains the two plate generators. Version 0.2.0 includes all seven generators and the local Studio. The [public gallery](https://fovea-lab.github.io/fovea-synthdata/) serves the latest deployed release.

The integration checkout coordinates package version, authorship metadata, CI, and release. Build and verify the wheel and gallery from the same clean revision and lockfile. The release build reads the matched version from package metadata and displays `fovea-synthdata[EXTRA]==VERSION` commands, a link to that PyPI release, and the source revision.

```sh
pnpm --dir web install --frozen-lockfile
pnpm --dir web run build
uv build
uv sync --locked --all-extras
uv run --no-sync python scripts/build_gallery.py --release
uv run --no-sync python scripts/check_gallery.py
uv run --no-sync pnpm --dir web run test:gallery
```

1. Check that the tagged version matches `pyproject.toml`, `synthdata.__version__`, `CITATION.cff` and the [software citation](README.md#methods-and-citation). Verify the [README quickstart](../README.md#quickstart) with the built wheel. Review the authors, upstream notices and method citations. Document any changed seeds, image outputs, dimensions and schemas.
2. Run the installed-release check outside the checkout. CI constrains the wheel environment with `uv export --locked`, builds the gallery with that wheel, checks all archives, and reproduces the particle example with the installed CLI. Both required jobs must pass on the reviewed revision.
3. Verify that the release tag can deploy to the `pypi` and `github-pages` environments. Review credentials, trusted publisher scope and repository access before granting anyone release responsibility. Create an annotated version tag on the merged commit. Never move an existing release tag.
4. The tag workflow repeats the checks, verifies the wheel version, publishes the tested distributions to PyPI, then deploys the tested gallery through GitHub Pages. Check the PyPI metadata and compare the live gallery’s version, source commit and file hashes with the release. If hosting fails after package upload, retry the failed deployment job and leave the published package intact.

[Distribution checks](../.github/workflows/check.yml) · [Publish workflow](../.github/workflows/publish.yml)

The gallery’s install page gives both per-generator and complete wheel commands. The wheel build includes React, so users can start the installed app with `synthdata-api --host 127.0.0.1 --port 8000`. Import the downloaded JSON in its generator studio, or use `synthdata generate DESIGN.json -o OUTPUT --writer WRITER --workers 1`. The demo page displays the exact design filename and writer and includes a Python `sdk.generate` example. For an exact replay with the release lock, get the linked source revision and run `uv sync --locked --extra GENERATOR`. Compare `design_sha256` and the `files` map with the reference manifest. [Interface reference](interfaces.md)

## Scientific and code attribution

Generator pages distinguish methods and assay conventions, upstream projects that inspired native implementations, and library code invoked by the generator. Their sources are maintained in [gallery examples metadata](../scripts/gallery_examples.json). The Cell Painting and CPJUMP1 references describe staining and metadata conventions. The examples use synthetic imagery. CellSium and AnDi inspired the native lineage and tracking simulators. The hologram renderer calls the installed `pylorenzmie` dependency to compute the scattering fields. Its 3.4.0 package metadata declares GPL-3.0-or-later. The static site contains generated images and datasets, and the publication check should retain third-party notices and include the integration licensing review of runtime dependencies.

Shared scientific and data code is used through dependency APIs. The build and generators use [NumPy](https://github.com/numpy/numpy), [SciPy](https://github.com/scipy/scipy), [scikit-image](https://github.com/scikit-image/scikit-image), [Pillow](https://github.com/python-pillow/Pillow), [tifffile](https://github.com/cgohlke/tifffile), and [Apache Arrow](https://github.com/apache/arrow). The plate writers and local checks also use [pandas](https://github.com/pandas-dev/pandas), [scikit-learn](https://github.com/scikit-learn/scikit-learn), [Zarr](https://github.com/zarr-developers/zarr-python), [ome-zarr-py](https://github.com/ome/ome-zarr-py), and [ome-zarr-models](https://github.com/ome-zarr-models/ome-zarr-models-py). The build ships the project license and generated [Vite](https://github.com/vitejs/vite) browser bundle notices, including [React](https://github.com/facebook/react).

## Static hosting and a later hosted pilot

| | Static gallery | On-demand generation |
| --- | --- | --- |
| User flow | Browse, preview, download, and reproduce locally | Submit an allowed design, follow its job, and download a custom dataset |
| Runtime | Build examples once per release, then serve files | Authenticated API, durable bounded queue and isolated versioned Python workers |
| Storage | Cache versioned public assets and archives | Bounded scratch space, private object storage, signed downloads and expiration |
| Usage limits | Build-time size checks and delivery bandwidth | Per-user quotas, global concurrency and spend caps, request and output limits, job timeouts and retention |

Check the GitHub Pages size and bandwidth limits before adding large examples. Move larger archives to a dedicated download origin if needed. [GitHub Pages limits](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits)

FastAPI’s current process uses a local output root, an in-memory queue, and one rendering thread. A hosted pilot would enforce owner access to status and downloads, restrict admission to small presets, budget work from combined design dimensions, and use expiring object storage. Measure render time, peak memory, and output size to set quotas. [Signed download example](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html) · [Lifecycle example](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lifecycle-mgmt.html)
