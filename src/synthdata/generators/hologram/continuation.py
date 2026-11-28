"""Resolve and publish longer hologram recordings without changing their source."""

from pathlib import Path
from tempfile import TemporaryDirectory

from synthdata.core import registry
from synthdata.core.provenance import MANIFEST_NAME, read_manifest, sha256_file


def extension_design(dataset: Path, target_frames: int):
    """Derive every setting except duration from the completed parent recording."""
    if type(target_frames) is not int:
        raise ValueError("target_frames must be an integer")
    manifest = read_manifest(dataset)
    if manifest.generator != "hologram":
        raise ValueError("only a hologram recording can be extended")
    settings = dataset / "design.yaml"
    if sha256_file(settings) != manifest.design_sha256:
        raise ValueError("saved hologram design differs from its manifest")
    generator = registry.get("hologram")
    parent_design = generator.load_design(settings)
    if parent_design.trajectories:
        raise ValueError("a recording with supplied trajectories needs additional trajectory rows to extend")
    if target_frames <= parent_design.frames:
        raise ValueError(f"target_frames must exceed the parent's {parent_design.frames} frames")
    return generator.load_design({**parent_design.model_dump(mode="json"), "frames": target_frames})


def publish_extension(dataset, target_frames, out, *, workers=1, progress=None):
    from filelock import FileLock

    parent = Path(dataset).resolve()
    dest = Path(out).resolve()
    if dest.is_relative_to(parent) or parent.is_relative_to(dest):
        raise ValueError("the parent and output must have separate, non-overlapping folders")
    if workers < 1:
        raise ValueError("workers must be at least 1")
    design = extension_design(parent, target_frames)
    wanted_parent = sha256_file(parent / MANIFEST_NAME)
    generator = registry.get("hologram")
    dest.parent.mkdir(parents=True, exist_ok=True)
    # Keep this lock beside the dataset. Replacing or deleting a lock in use
    # would let a third concurrent caller enter the critical section.
    with FileLock(dest.with_name(f".{dest.name}.extend.lock")):
        if (dest / MANIFEST_NAME).is_file():
            existing = read_manifest(dest)
            if (existing.generator == "hologram" and existing.extra.get("parent_manifest_sha256") == wanted_parent
                    and sha256_file(dest / "design.yaml") == existing.design_sha256
                    and generator.load_design(dest / "design.yaml") == design):
                return existing
            raise ValueError("the destination contains a different completed dataset")
        if dest.exists() and (not dest.is_dir() or any(dest.iterdir())):
            raise ValueError("the continuation output must be empty or a matching completed extension")
        with TemporaryDirectory(dir=dest.parent, prefix=f".{dest.name}-extension-") as temp:
            staged = Path(temp) / "dataset"
            manifest = generator.generate(design, staged, workers=workers, progress=progress, parent=parent)
            if manifest.extra.get("parent_manifest_sha256") != wanted_parent:
                raise ValueError("the source hologram changed while extending its recording")
            staged.replace(dest)
            return manifest
