"""Render simulator frames alongside ID trails or the actual parent–daughter tree."""

from __future__ import annotations

import colorsys
import io
from collections import defaultdict, deque
from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageDraw


def _color(track_id):
    hue = (int(track_id) * 0.61803398875) % 1
    return tuple(round(x * 255) for x in colorsys.hsv_to_rgb(hue, 0.58, 0.98))


@dataclass
class MoviePreview:
    samples: list
    tracks: dict
    names: dict
    interval: float
    total: int
    low: float
    high: float


def sample_movie(gen, design, count):
    selected = set(np.linspace(0, design.frames - 1, min(count, design.frames), dtype=int))
    samples = []
    tracks = {}
    trails = defaultdict(lambda: deque(maxlen=12))
    levels = []
    for index, (images, rows) in enumerate(gen.frames(design)):
        for row in rows:
            obj = row["track_id"]
            if obj not in tracks:
                tracks[obj] = [row.get("parent_id"), index, index]
            tracks[obj][2] = index
            if "labels" not in images:
                trails[obj].append((row["x_px"], row["y_px"]))
        if index in selected:
            samples.append((index, images, {r["track_id"]: tuple(trails[r["track_id"]]) for r in rows
                                            if "labels" not in images}))
            # A common display window preserves the brightness difference between exposures.
            primary = next(iter(images.values()))
            levels.append(np.percentile(primary, [0.1, 99.8]))
    low = min(lo for lo, _ in levels)
    high = max(hi for _, hi in levels)
    return MoviePreview(samples, tracks, gen.display_names, design.frame_interval_s, design.frames, low, high)


def _lineage_layout(tracks):
    children = defaultdict(list)
    for obj, (parent, _, _) in tracks.items():
        children[parent].append(obj)
    y = {}
    leaf = 0

    def visit(obj):
        nonlocal leaf
        if children[obj]:
            y[obj] = np.mean([visit(child) for child in children[obj]])
        else:
            y[obj] = leaf
            leaf += 1
        return y[obj]

    for obj, (parent, _, _) in tracks.items():
        if parent not in tracks:
            visit(obj)
    return {obj: (value + 0.5) / leaf for obj, value in y.items()}


def _tree(movie, index, layout, tile):
    panel = Image.new("RGB", (tile, tile), "#182025")
    draw = ImageDraw.Draw(panel)
    def x(frame):
        return 5 + (tile - 11) * frame / (movie.total - 1)
    for obj, (parent, start, end) in movie.tracks.items():
        if start > index:
            continue
        y = layout[obj] * (tile - 1)
        if parent in layout:
            draw.line((x(movie.tracks[parent][2]), layout[parent] * (tile - 1), x(start), y), fill=_color(obj), width=2)
        draw.line((x(start), y, x(min(end, index)), y), fill=_color(obj), width=2)
        if end >= index:
            cx = x(index)
            draw.ellipse((cx-2, y-2, cx+2, y+2), fill=_color(obj))
    return panel


def _panels(movie, sample, layout, tile):
    index, arrays, trails = sample
    panels = {}
    for key, array in arrays.items():
        if key == "labels":
            colors = np.array([(0, 0, 0)] + [_color(i) for i in range(1, int(array.max()) + 1)], dtype=np.uint8)
            image = Image.fromarray(colors[array]).resize((tile, tile), Image.Resampling.NEAREST)
        else:
            g = (array.astype(float) - movie.low) * (255 / max(movie.high - movie.low, 1))
            image = Image.fromarray(np.clip(g, 0, 255).astype(np.uint8)).resize((tile, tile), Image.Resampling.BILINEAR)
        panels[movie.names[key]] = image
    if layout:
        panels["Lineage"] = _tree(movie, index, layout, tile)
    else:
        panel = list(panels.values())[-1].point(lambda p: p // 2).convert("RGB")
        draw = ImageDraw.Draw(panel)
        scale = tile / next(iter(arrays.values())).shape[0]
        for obj, trail in trails.items():
            coords = [((x + 0.5) * scale - 0.5, (y + 0.5) * scale - 0.5) for x, y in trail]
            if len(coords) > 1:
                draw.line(coords, fill=_color(obj), width=2)
            x, y = coords[-1]
            draw.ellipse((x - 2, y - 2, x + 2, y + 2), fill=_color(obj))
        panels["True paths"] = panel
    return panels


def _rows(movie, tile):
    layout = _lineage_layout(movie.tracks) if "labels" in movie.names else {}
    for sample in movie.samples:
        panels = _panels(movie, sample, layout, tile)
        row = Image.new("RGB", (len(panels) * tile, tile + 42), "#172025")
        draw = ImageDraw.Draw(row)
        draw.text((5, 3), f"Frame {sample[0] + 1}/{movie.total}   {sample[0] * movie.interval:g} s", fill="white")
        for i, (name, image) in enumerate(panels.items()):
            row.paste(image, (i * tile, 20))
            draw.text((i * tile + 4, tile + 24), name, fill="white")
        yield row


def contact_sheet(movie, tile):
    rows = list(_rows(movie, tile))
    sheet = Image.new("RGB", (rows[0].width, rows[0].height * len(rows)))
    for i, row in enumerate(rows):
        sheet.paste(row, (0, i * row.height))
    return sheet


def animation(movie, tile):
    frames = list(_rows(movie, tile))
    with io.BytesIO() as stream:
        frames[0].save(stream, format="GIF", save_all=True, append_images=frames[1:], duration=150, loop=0)
        return stream.getvalue()
