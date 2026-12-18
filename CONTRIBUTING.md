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

Follow [Add a generator](docs/adding-a-generator.md) for the Python interface, catalog entry, tests and user guide. Link new guides from the [documentation index](docs/README.md#generator-guides). See [Studio setup](docs/studio.md#run-from-source) for the local web build.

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
