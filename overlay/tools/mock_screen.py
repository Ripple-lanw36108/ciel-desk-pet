"""Compose a 480x480 mock of the desk pet screen for previews and the README."""

from __future__ import annotations

import os
import sys

from PIL import Image, ImageDraw, ImageFont

W = H = 480
BG = (9, 10, 15)
RADIUS = 48
FONT_CANDIDATES = [
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
    "/System/Library/Fonts/PingFang.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
]


def load_font(size: int):
    for path in FONT_CANDIDATES:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def main(emoji_dir: str, out_path: str, text: str) -> None:
    canvas = Image.new("RGB", (W, H), BG)
    # soft gradient so the AMOLED black does not look flat
    grad = Image.new("RGB", (W, H), BG)
    gd = ImageDraw.Draw(grad)
    for y in range(H):
        t = y / H
        gd.line([(0, y), (W, y)], fill=(int(9 + 6 * t), int(10 + 7 * t), int(16 + 12 * t)))
    canvas.paste(grad)

    face = Image.open(os.path.join(emoji_dir, "happy.png")).convert("RGBA")
    face = face.resize((360, 360), Image.LANCZOS)
    canvas.paste(face, ((W - 360) // 2, 26), face)

    d = ImageDraw.Draw(canvas)
    font = load_font(26)
    # bottom caption bar, like the firmware's chat line
    bar = Image.new("RGBA", (W, 92), (0, 0, 0, 0))
    bd = ImageDraw.Draw(bar)
    bd.rectangle([28, 18, W - 28, 86], fill=(18, 20, 28, 210), outline=(70, 76, 98, 140), width=2)
    canvas.paste(bar, (0, H - 92), bar)
    tw = d.textlength(text, font=font)
    d.text(((W - tw) / 2, H - 92 + 36), text, font=font, fill=(226, 230, 240))

    # top status row
    small = load_font(18)
    d.text((54, 26), "Wi-Fi", font=small, fill=(120, 130, 160))
    d.text((W - 110, 26), "82%", font=small, fill=(120, 130, 160))

    # rounded screen mask + bezel
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, W - 1, H - 1], radius=RADIUS, fill=255)
    out = Image.new("RGB", (W, H), (0, 0, 0))
    out.paste(canvas, (0, 0), mask)
    out.save(out_path, "PNG")
    print("wrote", out_path)


if __name__ == "__main__":
    emoji_dir = sys.argv[1] if len(sys.argv) > 1 else os.path.join("art", "emoji")
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join("art", "mock_screen.png")
    sentence = sys.argv[3] if len(sys.argv) > 3 else "哼，总算想起我了？庶民。"
    main(emoji_dir, out, sentence)
