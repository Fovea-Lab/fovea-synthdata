> **AI authorship:** Created by OpenAI Codex. **Model:** the exact runtime model identifier was not exposed to the assistant.

# Contributing to Fovea SynthData

An example with a known answer is a good starting point for a contribution. It lets another developer reproduce a failure, decide whether a new generator is needed and test a proposed fix.

## Report a problem or propose a generator

For a bug, include the installed version, generator, preset or minimal YAML, seed, writer, exact command and the observed and expected results. For a failed recoverability check, include the relevant row of `check/report.json`. A compact synthetic example is enough.

For a new generator, describe the pipeline input, the output you want to measure, how the generator would record the correct answer, and a small case that would demonstrate recovery. If one of the current generators already supplies the right objects and truth tables, a new preset may cover the case. [Open an issue](https://github.com/Fovea-Lab/fovea-synthdata/issues/new/choose)

## Develop locally

Use Python 3.12+ and uv. From the repository root, run the default suite against the locked dependencies.

```sh
uv sync --locked --all-extras
uv run pytest -q
```

For a change that affects the full-plate renderer, the reference measurements or the offline report, run the larger fixtures too.

```sh
uv run pytest -q -m slow
```

## Add a registered generator

1. Create a module under `src/synthdata/generators/` with a Pydantic design model, a small bundled YAML preset and a generator class. Implement the generator protocol's design loading and serialization, preview, contact sheet and dataset generation. Expose the generator name, version, available writers, default writer and preset list. The built-in particle generator provides a worked example. [Generator and writer protocols](src/synthdata/core/generator.py) · [Particle generator](src/synthdata/generators/particle_plate/generator.py)
2. Add the built-in name and import target to the registry. Keep catalog discovery lightweight by loading rendering and format dependencies when their operations run. Add generator-specific dependencies to the matching optional extra and confirm that the installed wheel includes the preset. [Registry](src/synthdata/core/registry.py) · [Packaging configuration](pyproject.toml)
3. Follow the dataset contract. Use a stable seed for each generated unit, give measurements and truth a common object or field identifier, use `prepare_output` for destination handling, and write the manifest after the writers have closed. Document the inputs a measurement pipeline can consume independently of the answer key. [Manifest writer](src/synthdata/core/provenance.py)
4. Supply a known-answer test. Render the small preset twice and compare the output checksums, read back the advertised formats, and assert at least one measurable result against ground truth. Exercise `synthdata describe`, preset export and generation through the installed CLI. If the generator implements a recoverability check, exercise that operation and its failure result as well.
5. Add a catalog page with an example field, its mask or other truth artifact, the matching identifier, and a measured result. Link the page from the README. Include settings, default output format and any feature the reference pipeline leaves unmeasured.

When implementing `generate`, call its optional `progress(completed, total)` callback after each completed site or comparable unit of work. The local worker uses these checkpoints to report progress, pause, and cancel a run. Allow exceptions from the callback to leave the render loop so the service can stop and clean up.

### Describe the generator in the catalog

Place a `catalog.json` file in the generator's package. Its `applications` list names the measurements or analyses a user wants to perform. Reuse an existing label when it fits so users see the generators together. Use `tags` for topics such as `Fluorescence` and `Time series`. For example, a minimal catalog definition for the particle-tracking renderer could look like this.

```json
{
  "title": "Particle tracking",
  "description": "Track particles through binding and release in fluorescence movies.",
  "applications": ["Trajectory analysis", "Particle characterization"],
  "tags": ["Fluorescence", "Time series"],
  "editor": {
    "groups": [
      {
        "title": "Acquisition",
        "fields": [
          {"path": "frames", "label": "Frames", "quick": true},
          {"path": "frame_interval_s", "label": "Frame interval (s)"}
        ]
      }
    ]
  }
}
```

Attach the definition to the registered class with `@catalog_from_json(Path(__file__).with_name("catalog.json"))` from `synthdata.core.catalog`. Add a sample output to `web/public/gallery/` and set `thumbnail` and `thumbnail_alt` in the definition to display it. The registry supplies the catalog and application filters. Changing labels, field order or groups only requires editing the JSON and restarting the service.

Field paths refer to keys in the design, including nested keys such as `plate.sites_per_well`. Put units in labels. Studio reads types, enum choices, and numeric bounds from the generator's settings schema. The first group opens by default. Use `quick: true` to expose a numeric field through the existing `quick_settings` API. [Particle-tracking definition](src/synthdata/generators/particle_tracking/catalog.json)

A custom UI can be registered as a Studio extension and selected with `editor.extension`. Studio then uses that component for the controls. Holography uses this for its particle populations, optical calibration and trajectory CSV import. Every editor supports full design JSON. The Python generator implements the simulation and validates the submitted design. [Holography definition](src/synthdata/generators/hologram/catalog.json) · [Studio extension registration](web/src/Studio.tsx)

## Submit a pull request

Describe the pipeline case the change covers and link the issue if one exists. Include the short command that reproduces the result, the checks you ran and one expected value with its units. For changes to an existing renderer, call out any change to seeded images, exported columns, labels or file paths so users can assess the effect on their fixtures.

Fork the project, branch from `main`, and open a pull request against `Fovea-Lab/fovea-synthdata:main`. For an early discussion, use a draft. Keep proposed changes focused so reviewers can compare one simulation or interface at a time. Respond to review comments on the same branch. The project accepts contributions under the repository's Apache-2.0 license. Preserve notices and identify any third-party code, images, reference data or weights and their licenses.

## Scientific review

Explain the measurement and its units, the physical or biological assumptions and their range of validity. Cite the papers and code actually used. Describe what was implemented locally, adapted or imported. For a new generator or a material model change, update [the simulation references](docs/methods.md) and the relevant generator guide. Include an independent recovery check and a case that should fail. Compare to held-out experiments before claiming experimental calibration. Document model weights, training data provenance and redistribution rights where applicable.

## Roles and review

| Role | Responsibilities |
| --- | --- |
| Contributor | Report problems, propose designs, fork, submit pull requests and review results publicly. A fork is sufficient. |
| Triage | Reproduce reports, label and organize issues, and coordinate feedback. |
| Scientific reviewer | Review equations, units, reference data and recovery measurements. Technical review is welcome from anyone. |
| Maintainer with Write or higher | Review code, verify checks, resolve feedback with the author and merge eligible changes. |
| Repository administrator | Grant access, manage GitHub settings, and authorize releases for Fovea Lab. |

Fovea Lab grants access by responsibility. For triage or maintenance, link prior contributions and describe the scope you want to own in a project issue. The administrator reviews that request. Contributor credit and GitHub permissions are separate. The release citation names the software authors. Credit contributions in the commit history and release notes, and discuss changes to the author list in a pull request.

Before merging, confirm the `tests` and `distribution` jobs passed on the proposed revision, review the actual changes, resolve open conversations and document any compatibility impact. A maintainer reviews external contributions. For maintainer-authored work, request independent review when another eligible maintainer is available. A sole maintainer can merge a passing PR under the single-maintainer policy. Never bypass a failed required check. GitHub's branch rules determine which steps are enforced automatically.

The protection on `main` applies to administrators. It requires a pull request, successful `tests` and `distribution` checks from GitHub Actions, and resolution of all review conversations. Force pushes and branch deletion are disabled. With one maintainer, the required independent approval count is zero because [authors cannot approve their own changes](https://docs.github.com/en/pull-requests/how-tos/review-pull-requests/approving-a-pull-request-with-required-reviews). **When a second maintainer joins, the administrator must raise that count to one** and verify the rule before the next merge. Keep the other protections in place.

This policy draws on [napari's core team guide](https://napari.org/dev/developers/core_team/core_team_guide.html) and [scikit-image's review process](https://scikit-image.org/docs/stable/development/contribute.html). See [GitHub's role matrix](https://docs.github.com/en/organizations/managing-user-access-to-your-organizations-repositories/repository-roles-for-an-organization) for the exact capabilities of each access level. Report vulnerabilities through [the private reporting channel](SECURITY.md).

## Release responsibility

Only a release maintainer designated by Fovea Lab should tag a release. Start from a reviewed commit on `main`. Verify the package version, citation, method references and licenses together. Check the tag permissions for the PyPI and Pages environments before pushing the version tag. Use the [publication checklist](docs/publishing-experience.md#match-the-package-release) to verify that the wheel, examples and source agree. Document changes to seeded results in the release notes. Publish a new version to correct a released artifact and preserve the original tag.
