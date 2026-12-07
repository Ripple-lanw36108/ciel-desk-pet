"""Slice the hand-drawn expression sheet into one transparent PNG per emotion.

The sheet has a transparent background but the panels are packed tightly, so a
plain grid crop drags fragments of neighbouring panels along. Instead we label
the artwork into connected components and hand each component to the grid cell
whose centre is nearest its centroid - the character plus its own bubbles/zzz
land in one cell, the neighbour's fragments stay out.
"""

from __future__ import annotations

import os
import sys

import numpy as np
import io as _io

from PIL import Image
from scipy import ndimage

OUT_SIZE = 360
MARGIN = 8
COLS, ROWS = 5, 4

PANELS = [
    ("neutral", "平常"), ("sleepy", "困"), ("embarrassed", "害羞"),
    ("surprised", "惊讶"), ("confused", "疑惑"),
    ("silly", "晕"), ("thinking", "思考"), ("laughing", "大笑"),
    ("relaxed", "放松"), ("shocked", "冒汗"),
    ("cool", "无语"), ("angry", "生气"), ("funny", "激动"),
    ("crying", "哭"), ("confident", "得意"),
    ("bored", "无聊"), ("pout", "鼓脸"), ("delicious", "撇嘴"),
    ("loving", "爱心"), ("sleeping", "睡觉"),
]


def save_paletted(img: Image.Image, path: str) -> None:
    """PNG8 + tRNS: ~4x smaller than RGBA, which matters for the 8 MB assets partition."""
    alpha = img.getchannel("A").point(lambda a: 255 if a >= 128 else 0)
    p = img.convert("RGB").quantize(colors=255, method=Image.MEDIANCUT, dither=Image.NONE)
    pal = p.getpalette()[: 255 * 3]
    p.putpalette(pal + [0, 0, 0])
    p.paste(255, mask=alpha.point(lambda a: 255 if a == 0 else 0))
    p.save(path, "PNG", optimize=True, transparency=255)


def normalise(cell: Image.Image, scale: float) -> Image.Image:
    canvas = Image.new("RGBA", (OUT_SIZE, OUT_SIZE), (0, 0, 0, 0))
    w = max(1, int(cell.width * scale))
    h = max(1, int(cell.height * scale))
    resized = cell.resize((w, h), Image.LANCZOS)
    canvas.alpha_composite(resized, ((OUT_SIZE - w) // 2, OUT_SIZE - MARGIN - h))
    return canvas


def main(src: str, out_dir: str) -> None:
    im = Image.open(src).convert("RGBA")
    arr = np.array(im)
    alpha = arr[:, :, 3]
    mask = alpha > 8

    labels, count = ndimage.label(mask, structure=np.ones((3, 3), dtype=int))
    print(f"components: {count}")

    H, W = mask.shape
    cw, ch = W / COLS, H / ROWS

    cells: dict[int, np.ndarray] = {i: np.zeros_like(mask) for i in range(COLS * ROWS)}
    sizes = ndimage.sum(mask, labels, range(1, count + 1))
    centers = ndimage.center_of_mass(mask, labels, range(1, count + 1))

    for label_id, (cy, cx) in enumerate(centers, start=1):
        if sizes[label_id - 1] < 40:      # dust / anti-alias specks
            continue
        col = min(COLS - 1, max(0, int(cx // cw)))
        row = min(ROWS - 1, max(0, int(cy // ch)))
        cells[row * COLS + col] |= labels == label_id

    # drop specks that landed outside the main blob of their cell
    for idx in cells:
        lab, n = ndimage.label(cells[idx], structure=np.ones((3, 3), dtype=int))
        if n <= 1:
            continue
        areas = ndimage.sum(cells[idx], lab, range(1, n + 1))
        main_id = int(np.argmax(areas)) + 1
        ys, xs = np.nonzero(lab == main_id)
        x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
        keep = np.zeros_like(cells[idx])
        keep |= lab == main_id
        for cid in range(1, n + 1):
            if cid == main_id:
                continue
            cy, cx = ndimage.center_of_mass(cells[idx], lab, cid)
            inside = (x0 - 8 <= cx <= x1 + 8) and (y0 - 8 <= cy <= y1 + 8)
            if areas[cid - 1] >= 120 or inside:
                keep |= lab == cid
        cells[idx] = keep

    os.makedirs(out_dir, exist_ok=True)
    heights = []
    crops: list[tuple[str, str, Image.Image]] = []
    for idx, (name, label) in enumerate(PANELS):
        cell_mask = cells[idx]
        ys, xs = np.nonzero(cell_mask)
        if len(xs) == 0:
            print(f"!! cell {idx + 1} empty")
            continue
        x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
        rgba = arr.copy()
        rgba[:, :, 3] = np.where(cell_mask, alpha, 0)
        crop = Image.fromarray(rgba, "RGBA").crop((x0, y0, x1, y1))
        heights.append(crop.height)
        crops.append((name, label, crop))
        print(f"   {idx + 1:02d} {name:<12} {label:<4} {crop.width}x{crop.height}")

    # one common scale keeps the characters the same size relative to each other
    ref_h = float(np.median(heights))
    scale = (OUT_SIZE - 2 * MARGIN) / ref_h
    print(f"reference height {ref_h:.0f}px -> scale {scale:.3f}")
    for name, label, crop in crops:
        out = normalise(crop, scale)
        if out.getbbox() is None:
            print("!! empty after normalise", name)
        save_paletted(out, os.path.join(out_dir, f"{name}.png"))
    print("cells:", len(crops))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "art/sheet/cells")
