"""Sanity-check the character emoji pack before it is baked into the firmware.

Checks: PNG/RGBA, square, reasonable size, unique names, total bytes vs the
8 MB assets partition budget (font + wake-word model need room too).
"""

from __future__ import annotations

import os
import sys

from PIL import Image

EXPECTED = {
    "neutral", "happy", "laughing", "funny", "winking", "sad", "crying", "angry",
    "surprised", "shocked", "thinking", "cool", "relaxed", "sleepy", "silly",
    "confused", "loving", "embarrassed", "confident", "delicious",
}
BUDGET_BYTES = 3 * 1024 * 1024      # keep the pack well under the 8 MB partition
MAX_SIDE = 480
MIN_SIDE = 128


def main(folder: str) -> int:
    problems: list[str] = []
    total = 0
    names = set()
    files = sorted(f for f in os.listdir(folder) if f.lower().endswith((".png", ".gif")))
    if not files:
        print(f"[x] no images in {folder}")
        return 1

    for f in files:
        path = os.path.join(folder, f)
        stem = os.path.splitext(f)[0]
        names.add(stem)
        size = os.path.getsize(path)
        total += size
        if f.lower().endswith(".png"):
            with Image.open(path) as raw_im:
                im = raw_im.convert("RGBA")
                if raw_im.mode not in ("RGBA", "P"):
                    problems.append(f"{f}: mode {raw_im.mode}, expected RGBA or paletted PNG")
                if im.width != im.height:
                    problems.append(f"{f}: not square ({im.width}x{im.height})")
                if not (MIN_SIDE <= im.width <= MAX_SIDE):
                    problems.append(f"{f}: side {im.width} outside {MIN_SIDE}-{MAX_SIDE}")
                alpha = im.getchannel("A")
                if alpha.getextrema()[0] == 255:
                    problems.append(f"{f}: fully opaque, background will be a block")
        if size > 200 * 1024:
            problems.append(f"{f}: {size // 1024} KB is heavy, compress it")

    missing = EXPECTED - names
    if missing:
        problems.append(f"missing base emotions: {sorted(missing)}")
    if total > BUDGET_BYTES:
        problems.append(f"total {total / 1024 / 1024:.2f} MB exceeds pack budget")

    print(f"images: {len(files)}   total: {total / 1024:.0f} KB")
    print("names:", ", ".join(sorted(names)))
    if problems:
        print("\n[x] problems:")
        for p in problems:
            print("   -", p)
        return 1
    print("\n[ok] character pack looks good")
    return 0


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        os.path.dirname(__file__), "..", "overlay", "main", "assets", "character", "emoji"
    )
    raise SystemExit(main(os.path.abspath(target)))
