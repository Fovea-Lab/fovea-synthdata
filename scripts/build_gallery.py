"""Build a self-contained static gallery and example downloads from the SynthData SDK."""

import argparse
import io
import json
import os
import re
import shutil
import subprocess
import tempfile
import tomllib
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import numpy as np
import tifffile
from PIL import Image

from synthdata import __version__, sdk
from synthdata.core.provenance import sha256_file


ROOT = Path(__file__).resolve().parents[1]


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def demo_design(name, preset):
    design = sdk.load_preset(preset)
    if name == "particle_plate":
        design["plate"].update(format={"rows": 2, "cols": 4}, sites_per_well=1)
        design["conditions"] = {key: design["conditions"][key] for key in ("control", "large")}
        design["conditions"]["large"]["diameter"]["mean"] = 24
        design["layout"] = {"kind": "by_row", "order": ["control", "large"]}
        design["expectations"] = {"reference": "control", "differs": {"large": ["diameter"]}}
    elif name == "cell_plate":
        design["plate"].update(format={"rows": 2, "cols": 2}, sites_per_well=1)
        design["compounds"] = {key: design["compounds"][key] for key in ("DMSO", "POS-CTRL")}
        design["layout"] = {"fixed": {"A01": "DMSO", "A02": "POS-CTRL", "B01": "DMSO", "B02": "POS-CTRL"},
                            "blanks": 0}
        del design["qc_defects"], design["expectations"]
    elif name == "hologram":
        design.update(frames=12)
    return sdk.validate_design(design)


def make_tour(recipe, dataset, target):
    source_steps = recipe["fields"]
    arrays = [tifffile.imread(dataset / step["path"]).astype(np.float32) for step in source_steps]
    shared = np.percentile(np.stack(arrays), (1, 99.8)) if recipe.get("sharedContrast") else None
    steps = []
    for index, (step, pixels) in enumerate(zip(source_steps, arrays, strict=True), 1):
        low, high = shared if shared is not None else np.percentile(pixels, (1, 99.8))
        display = np.clip((pixels - low) * (255 / max(1, high - low)), 0, 255)
        image = f"field-{index}.png"
        Image.fromarray(display.astype(np.uint8)).save(target / image)
        steps.append({key: step[key] for key in ("label", "description")} | {"image": image})
    return {"kind": "tour", "caption": recipe["caption"], "steps": steps}


def make_preview(recipe, details, design, dataset, target):
    if "fields" in recipe:
        return make_tour(recipe, dataset, target)
    if "animation" in details["capabilities"]:
        animation = sdk.preview_animation(design, tile=240)
        (target / "preview.gif").write_bytes(animation)
        with Image.open(io.BytesIO(animation)) as preview:
            poster = preview.convert("RGB")
        poster.save(target / "poster.png")
        return {"kind": "movie", "caption": recipe.get("caption", "A rendered recording from this design."),
                "poster": "poster.png", "animation": "preview.gif", "wide": poster.width > 1.5 * poster.height}
    preview = sdk.preview(design, tile=256)
    preview.save(target / "preview.png")
    return {"kind": "still", "caption": recipe.get("caption", "A rendered preview from this design."),
            "alt": recipe.get("alt", f"Generated preview of {details['title']}"),
            "image": "preview.png", "wide": preview.width > 1.5 * preview.height}


def truth_files(paths):
    """Summarize dense label folders while exposing table and calibration filenames."""
    truth = set()
    for path in paths:
        if path.startswith("masks/"):
            truth.add("masks/")
        elif path.startswith("truth/labels/"):
            truth.add("truth/labels/")
        elif path.startswith("truth/") or path in {"acquisition.json", "calibration.json", "platemap.csv"}:
            truth.add(path)
    return sorted(truth)


def write_bundle(dataset, target, manifest, archive, timestamp):
    # Gallery packaging normalizes the timestamp but preserves design and file digests.
    write_json(target / "manifest.json", asdict(manifest) | {"created_at": timestamp})
    if manifest.files.get("design.yaml") != manifest.design_sha256:
        raise ValueError("the resolved design does not match the manifest's design hash")
    with ZipFile(archive, "w") as bundle:
        paths = [(name, dataset / name, digest) for name, digest in sorted(manifest.files.items())]
        paths.append(("manifest.json", target / "manifest.json", None))
        for name, path, digest in paths:
            relative = PurePosixPath(name)
            if relative.is_absolute() or ".." in relative.parts or "\\" in name:
                raise ValueError(f"invalid dataset member {name!r}")
            if digest is not None and sha256_file(path) != digest:
                raise ValueError(f"{name} does not match its manifest hash")
            member = ZipInfo(name)  # Uses the same ZIP timestamp on every build.
            member.create_system = 3  # Unix mode bits stay stable across build hosts.
            member.external_attr = 0o100644 << 16
            member.compress_type = ZIP_DEFLATED
            member.file_size = path.stat().st_size
            with path.open("rb") as source, bundle.open(member, "w") as destination:
                shutil.copyfileobj(source, destination)


def write_checksums(root, output, names):
    output.write_text("".join(f"{sha256_file(root / name)}  {name}\n" for name in sorted(names)), encoding="utf-8")


def make_demo(entry, recipe, root, timestamp):
    name = entry["name"]
    target = root / name
    target.mkdir()
    details = sdk.describe_generator(name)
    preset = f"{name}/small"
    if preset not in details["presets"]:
        raise ValueError(f"{name}: a gallery entry needs a bounded {preset} preset")
    design = demo_design(name, preset)
    design_file = f"{name}-design.json"
    write_json(target / design_file, design.model_dump(mode="json", exclude_none=True))
    archive = target / f"{name}-example.zip"
    writer = recipe.get("writer", details["default_writer"])
    with tempfile.TemporaryDirectory(prefix="synthdata-demo-") as temporary:
        dataset = Path(temporary) / "data"
        manifest = sdk.generate(design, dataset, writer=writer, workers=1)
        truth = truth_files(manifest.files)
        if not truth or not any(path.startswith(("truth/", "masks/")) for path in manifest.files):
            raise ValueError(f"{name}: example dataset needs ground-truth files")
        preview = make_preview(recipe, details, design, dataset, target)
        write_bundle(dataset, target, manifest, archive, timestamp)
    write_checksums(target, target / "SHA256SUMS", [archive.name, design_file, "manifest.json"])
    print(f"{name}: {archive.stat().st_size:,} bytes", flush=True)
    return {
        "preview": preview, "archive": archive.name, "archiveBytes": archive.stat().st_size,
        "design": design_file, "writer": writer, "writers": details["writers"], "truth": truth,
        "seed": manifest.seed, "canCheck": "check" in details["capabilities"],
        "references": recipe.get("references", []),
    }


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def gallery_version(release):
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    if project["version"] != __version__:
        raise ValueError("package metadata and synthdata.__version__ must match")
    revision, commit_time = git("show", "-s", "--format=%H %ct", "HEAD").split()
    dirty = bool(git("status", "--porcelain"))
    if release and dirty:
        raise ValueError("build the release gallery from a clean checkout of the wheel's source revision")
    timestamp = datetime.fromtimestamp(int(os.environ.get("SOURCE_DATE_EPOCH", commit_time)), timezone.utc)
    first_author = "Mehdi Molaei"
    coauthors = [person["name"] for person in project.get("authors", [])
                 if person.get("name") and person["name"] not in {first_author, "Fovea Lab"}]
    return project, {
        "authors": [first_author, *coauthors],
        "package": project["name"], "version": __version__, "revision": revision,
        "repository": project["urls"]["Repository"], "release": release, "dirty": dirty,
        "lockSha256": sha256_file(ROOT / "uv.lock"), "timestamp": timestamp.isoformat(timespec="seconds"),
    }


def build_gallery(output, release):
    project, version = gallery_version(release)
    catalog = sdk.catalog()
    extras = [entry["name"] for entry in catalog]
    if any(not re.fullmatch(r"[a-z][a-z0-9_]*", name) for name in extras):
        raise ValueError("gallery generator names must be lowercase identifiers")
    missing = set(extras + ["api"]) - project["optional-dependencies"].keys()
    if missing:
        raise ValueError(f"missing package extras for the gallery: {', '.join(sorted(missing))}")
    recipes = json.loads((ROOT / "scripts/gallery_examples.json").read_text(encoding="utf-8"))

    if output.exists() and (not output.is_dir() or
                            (any(output.iterdir()) and not (output / "demos/index.json").is_file())):
        raise ValueError(f"{output} is not an existing gallery build or an empty directory")
    output.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix=".gallery-", dir=output.parent) as staging:
        staging = Path(staging)
        site = staging / "site"
        subprocess.run(["pnpm", "--dir", "web", "run", "build:gallery", "--outDir", str(site)],
                       cwd=ROOT, check=True)
        root = site / "demos"
        root.mkdir()
        demos = {entry["name"]: make_demo(entry, recipes.get(entry["name"], {}), root, version["timestamp"])
                 for entry in catalog}
        write_json(root / "index.json", {
            "catalog": catalog, "demos": demos, "fullExtras": extras + ["api"], "build": version,
        })
        shutil.copyfile(ROOT / "LICENSE", site / "LICENSE.txt")
        names = [path.relative_to(site).as_posix() for path in site.rglob("*") if path.is_file()]
        write_checksums(site, site / "SHA256SUMS", names)

        previous = staging / "previous"
        if output.exists():
            output.rename(previous)
        try:
            site.rename(output)
        except OSError:
            if previous.exists():
                previous.rename(output)
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "web/dist-gallery")
    parser.add_argument("--release", action="store_true", help="Show commands pinned to the package version.")
    args = parser.parse_args()
    try:
        build_gallery(args.output.resolve(), args.release)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"Gallery build failed: {exc}\n")


if __name__ == "__main__":
    main()
