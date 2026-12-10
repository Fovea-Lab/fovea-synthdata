"""Check a built gallery, then reproduce the downloaded particle example with the CLI."""

import argparse
import json
import subprocess
import tempfile
from pathlib import Path
from zipfile import ZipFile

from synthdata import sdk
from synthdata.core.provenance import sha256_bytes, sha256_file


ROOT = Path(__file__).resolve().parents[1]


def read_checksums(path):
    return {name: digest for digest, name in (line.split("  ", 1) for line in path.read_text().splitlines())}


def check_tree(root, expected):
    for name, digest in expected.items():
        if sha256_file(root / name) != digest:
            raise ValueError(f"hash mismatch for {root / name}")


def check_gallery(root, cli):
    hashes = read_checksums(root / "SHA256SUMS")
    names = {path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_file()}
    if hashes.keys() != names - {"SHA256SUMS"}:
        raise ValueError("gallery file list differs from SHA256SUMS")
    check_tree(root, hashes)

    index = json.loads((root / "demos/index.json").read_text(encoding="utf-8"))
    if index["catalog"] != sdk.catalog() or index["demos"].keys() != {row["name"] for row in sdk.catalog()}:
        raise ValueError("gallery differs from the generator registry")

    for name, demo in index["demos"].items():
        folder = root / "demos" / name
        archive = folder / demo["archive"]
        if archive.stat().st_size != demo["archiveBytes"]:
            raise ValueError(f"{name}: example size differs from the catalog")
        check_tree(folder, read_checksums(folder / "SHA256SUMS"))
        manifest_bytes = (folder / "manifest.json").read_bytes()
        manifest = json.loads(manifest_bytes)
        if (manifest["generator"], manifest["writer"], manifest["synthdata_version"]) != (
            name, demo["writer"], index["build"]["version"]
        ):
            raise ValueError(f"{name}: manifest uses another generator, writer, or package version")
        with ZipFile(archive) as bundle:
            if sorted(bundle.namelist()) != sorted(["manifest.json", *manifest["files"]]):
                raise ValueError(f"{name}: archive differs from the manifest")
            if bundle.read("manifest.json") != manifest_bytes:
                raise ValueError(f"{name}: archive manifest differs from the standalone copy")
            if sha256_bytes(bundle.read("design.yaml")) != manifest["design_sha256"]:
                raise ValueError(f"{name}: design hash mismatch")
            for member, digest in manifest["files"].items():
                if sha256_bytes(bundle.read(member)) != digest:
                    raise ValueError(f"{name}: {member} hash mismatch")
        print(f"{name}: verified {len(manifest['files'])} archived files", flush=True)

    demo = index["demos"]["particle_plate"]
    folder = root / "demos/particle_plate"
    expected = json.loads((folder / "manifest.json").read_bytes())
    with tempfile.TemporaryDirectory(prefix="synthdata-gallery-check-") as scratch:
        generated = Path(scratch) / "dataset"
        subprocess.run([cli, "generate", str(folder / demo["design"]), "-o", str(generated),
                        "--writer", demo["writer"], "--workers", "1"], check=True)
        actual = json.loads((generated / "manifest.json").read_bytes())
        for key in ("design_sha256", "files"):
            if actual[key] != expected[key]:
                raise ValueError(f"reproduced dataset differs in {key}")
        subprocess.run([cli, "check", str(generated)], check=True)
    print("Particle plate: reproduced the design and every dataset file through the CLI.", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gallery", type=Path, default=ROOT / "web/dist-gallery")
    parser.add_argument("--cli", default="synthdata")
    args = parser.parse_args()
    check_gallery(args.gallery.resolve(), args.cli)


if __name__ == "__main__":
    main()
