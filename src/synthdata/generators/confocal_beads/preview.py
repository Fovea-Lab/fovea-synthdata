"""Show the three maximum-intensity projections with a shared physical scale."""

import numpy as np
from PIL import Image, ImageDraw


def contact_sheet(image, design, tile):
    black = np.percentile(image, 90)
    contrast = max(1, image.max() - black)
    pixels = ((image.astype(float) - black) * (255 / contrast)).clip(0, 255).astype(np.uint8)

    lateral = design.pixel_size_um
    axial = design.z_step_um
    size_z, size_y, size_x = image.shape
    margin = max(4, tile // 32)
    scale = (tile - 2 * margin) / max(size_z * axial, size_y * lateral, size_x * lateral)
    panels = (
        ("XY", pixels.max(axis=0), lateral, lateral),
        ("XZ", pixels.max(axis=1), lateral, axial),
        ("YZ", pixels.max(axis=2), lateral, axial),
    )
    header = 18
    sheet = Image.new("L", (3 * tile, tile + 2 * header), 16)
    ink = ImageDraw.Draw(sheet)
    for index, (name, projection, pitch_x, pitch_y) in enumerate(panels):
        height, width = projection.shape
        panel = Image.fromarray(projection).resize(
            (round(width * pitch_x * scale), round(height * pitch_y * scale)),
            Image.Resampling.BILINEAR,
        )
        left = index * tile + (tile - panel.width) // 2
        top = header + (tile - panel.height) // 2
        sheet.paste(panel, (left, top))
        ink.text((index * tile + margin, 3), name, fill=255)
    y = tile + header + 6
    ink.line((margin, y, margin + round(scale), y), fill=255, width=2)
    ink.text((margin + round(scale) + 5, y - 6), "1 um", fill=255)
    return sheet
