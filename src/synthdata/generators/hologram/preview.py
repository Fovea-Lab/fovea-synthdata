"""Render native camera exposures and downsample for display with a common contrast scale."""

from io import BytesIO

import numpy as np
from PIL import Image, ImageDraw

from .render import iter_frames


def samples(design, count):
    count = min(design.frames, count, 12)
    if design.width_px * design.height_px > 512**2:
        count = min(count, 3)
    indices = np.linspace(0, design.frames-1, count, dtype=int)
    frames = []
    for idx in indices:
        images, _ = next(iter_frames(design, start_frame=int(idx), stop_frame=int(idx)+1))
        image = Image.fromarray(images["hologram"]).convert("F")
        image.thumbnail((512, 512), Image.Resampling.BOX)
        frames.append((int(idx), np.asarray(image)))
    return design.fps, frames


def _panels(preview, tile):
    fps, frames = preview
    values = np.stack([im for _, im in frames])
    low, high = np.percentile(values, [1, 99])
    for idx, raw in frames:
        gray = np.clip((raw-low) * 255 / max(high-low, 1), 0, 255).astype(np.uint8)
        image = Image.fromarray(gray)
        scale = tile / max(image.size)
        size = tuple(max(1, round(v*scale)) for v in image.size)
        output = Image.new("RGB", (size[0], size[1]+26), "#172025")
        output.paste(image.resize(size, Image.Resampling.BILINEAR), (0, 0))
        ImageDraw.Draw(output).text((5, size[1]+5), f"Frame {idx+1}   {idx/fps:.3g} s", fill="white")
        yield output


def sheet(preview, tile):
    panels = list(_panels(preview, tile))
    width, height = panels[0].size
    result = Image.new("RGB", (width*len(panels), height))
    for i, panel in enumerate(panels):
        result.paste(panel, (width*i, 0))
    return result


def animation(preview, tile):
    frames = list(_panels(preview, tile))
    with BytesIO() as buf:
        frames[0].save(buf, format="GIF", save_all=True, append_images=frames[1:], duration=180, loop=0)
        return buf.getvalue()
