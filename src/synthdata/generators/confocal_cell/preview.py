"""Microscopy previews made directly from the simulated image planes."""

import numpy as np
from PIL import Image, ImageDraw

from .scene import SPACING_XYZ_UM


def _contrast(projection, low, high):
    return np.sqrt(((projection.astype(np.float32) - low) / max(1, high - low)).clip(0, 1))


def _rgb(actin, myosin):
    rgb = np.stack((0.98 * myosin + 0.16 * actin,
                    0.91 * actin + 0.14 * myosin,
                    0.88 * myosin + 0.32 * actin), axis=-1)
    return Image.fromarray((255 * rgb.clip(0, 1)).astype(np.uint8))


def contact_sheet(image, tile):
    actin, myosin = image.max(axis=1)
    actin_limits = np.percentile(actin, [34, 99.5])
    myosin_limits = np.percentile(myosin, [95, 99.985])
    actin_xy = _contrast(actin, *actin_limits)
    myosin_xy = _contrast(myosin, *myosin_limits)
    actin_side = image[0].max(axis=1)[::-1]
    myosin_side = image[1].max(axis=1)[::-1]
    # XZ collapses many more voxels than XY, so compensate for its brighter background.
    actin_xz = _contrast(actin_side, np.percentile(actin_side, 34), actin_limits[1])
    myosin_xz = _contrast(myosin_side, np.percentile(myosin_side, 95), myosin_limits[1])

    header = 22
    foot = 20
    margin = max(2, tile // 40)
    edge = tile - 2 * margin
    side_height = round(edge * image.shape[1] * SPACING_XYZ_UM[2] / (image.shape[3] * SPACING_XYZ_UM[0]))
    sheet = Image.new("RGB", (3 * tile, tile + side_height + 2 * header + foot), (13, 16, 20))
    ink = ImageDraw.Draw(sheet)
    panels = (
        ("F-actin", actin_xy, np.zeros_like(myosin_xy), actin_xz, np.zeros_like(myosin_xz)),
        ("Myosin II", np.zeros_like(actin_xy), myosin_xy, np.zeros_like(actin_xz), myosin_xz),
        ("Merge", actin_xy, myosin_xy, actin_xz, myosin_xz),
    )
    for index, (title, ax, mx, az, mz) in enumerate(panels):
        left = index * tile + margin
        ink.text((left, 4), f"{title} · XY", fill=(222, 227, 235))
        sheet.paste(_rgb(ax, mx).resize((edge, edge), Image.Resampling.LANCZOS), (left, header + margin))
        ink.text((left, header + tile + 3), f"{title} · XZ", fill=(222, 227, 235))
        sheet.paste(_rgb(az, mz).resize((edge, side_height), Image.Resampling.LANCZOS),
                    (left, 2 * header + tile))
    bar_px = round(5 * edge / (image.shape[3] * SPACING_XYZ_UM[0]))
    y = sheet.height - 10
    ink.line((margin, y, margin + bar_px, y), fill=(240, 242, 246), width=2)
    ink.text((margin + bar_px + 5, y - 7), "5 µm", fill=(222, 227, 235))
    return sheet
