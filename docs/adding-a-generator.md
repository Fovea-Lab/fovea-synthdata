> **AI authorship:** Created by OpenAI Codex. **Model:** the exact runtime model identifier was not exposed to the assistant.

# Add a generator

Start with the smallest example that lets someone test a specific measurement. Check the [existing generators](README.md#generator-guides) first. A new preset may cover the case.

## Implement the generator

1. Create a module under `src/synthdata/generators/` with a Pydantic design model, a small bundled YAML preset and a generator class. Implement the generator protocol's design loading and serialization, preview, contact sheet and dataset generation. Expose the generator name, version, available writers, default writer and preset list. The built-in particle generator provides a worked example. [Generator and writer protocols](../src/synthdata/core/generator.py) · [Particle generator](../src/synthdata/generators/particle_plate/generator.py)
2. Add the built-in name and import target to the registry. Keep catalog discovery lightweight by loading rendering and format dependencies when their operations run. Add generator-specific dependencies to the matching optional extra and confirm that the installed wheel includes the preset. [Registry](../src/synthdata/core/registry.py) · [Packaging configuration](../pyproject.toml)
3. Follow the dataset contract. Use a stable seed for each generated unit, give measurements and truth a common object or field identifier, use `prepare_output` for destination handling, and write the manifest after the writers have closed. Document the inputs a measurement pipeline can consume independently of the answer key. [Manifest writer](../src/synthdata/core/provenance.py)
4. Supply a known-answer test. Render the small preset twice and compare the output checksums, read back the advertised formats, and assert at least one measurable result against ground truth. Exercise `synthdata describe`, preset export and generation through the installed CLI. If the generator implements a recoverability check, exercise that operation and its failure result as well.
5. Write a guide in `docs/generators/` and add it to the [generator table](README.md#generator-guides). Include the install command, a runnable small preset, key settings, the default output format and an example measurement. Explain how to match an image or object to its ground truth and which features the reference pipeline leaves unmeasured.

When implementing `generate`, call its optional `progress(completed, total)` callback after each completed site or comparable unit of work. The local worker uses these checkpoints to report progress, pause, and cancel a run. Allow exceptions from the callback to leave the render loop so the service can stop and clean up.

## Describe the generator in the catalog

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

Field paths refer to keys in the design, including nested keys such as `plate.sites_per_well`. Put units in labels. Studio reads types, enum choices, and numeric bounds from the generator's settings schema. The first group opens by default. Use `quick: true` to expose a numeric field through the existing `quick_settings` API. [Particle-tracking definition](../src/synthdata/generators/particle_tracking/catalog.json)

A custom UI can be registered as a Studio extension and selected with `editor.extension`. Studio then uses that component for the controls. Holography uses this for its particle populations, optical calibration and trajectory CSV import. Every editor supports full design JSON. The Python generator implements the simulation and validates the submitted design. [Holography definition](../src/synthdata/generators/hologram/catalog.json) · [Studio extension registration](../web/src/Studio.tsx)

See [Studio setup](studio.md#run-from-source) to test the editor and [gallery requirements](publishing-experience.md#add-a-registry-entry) to include a downloadable example. Follow the [contribution guide](../CONTRIBUTING.md#submit-a-pull-request) for scientific review and submission.
