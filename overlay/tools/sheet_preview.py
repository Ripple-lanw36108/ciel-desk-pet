"""Compose a labelled contact sheet from the sliced emotion PNGs."""

from __future__ import annotations

import os
import sys

from PIL import Image, ImageDraw, ImageFont

LABELS = {
    "neutral": "平常", "sleepy": "困", "embarrassed": "害羞", "surprised": "惊讶",
    "confused": "疑惑", "silly": "晕", "thinking": "思考", "laughing": "大笑",
    "relaxed": "放松", "shocked": "冒汗", "cool": "无语", "angry": "生气",
    "funny": "激动", "crying": "哭", "confident": "得意", "bored": "无聊",
    "pout": "鼓脸", "delicious": "撇嘴", "loving": "爱心", "sleeping": "睡觉",
}
FONTS = [r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\simhei.ttf"]


def load_font(size):
    for f in FONTS:
        if os.path.exists(f):
            return ImageFont.truetype(f, size)
    return ImageFont.load_default()


def main(folder: str, out_path: str, cols: int = 5) -> None:
    names = [n for n in LABELS if os.path.exists(os.path.join(folder, f"{n}.png"))]
    cell, pad, label_h = 260, 10, 26
    rows = (len(names) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * (cell + pad) + pad, rows * (cell + pad + label_h) + pad),
                      (30, 32, 40))
    d = ImageDraw.Draw(sheet)
    font = load_font(18)
    for i, name in enumerate(names):
        r, c = divmod(i, cols)
        x = pad + c * (cell + pad)
        y = pad + r * (cell + pad + label_h)
        im = Image.open(os.path.join(folder, f"{name}.png")).convert("RGBA")
        im.thumbnail((cell, cell), Image.LANCZOS)
        sheet.paste(im, (x + (cell - im.width) // 2, y + label_h + (cell - im.height)), im)
        text = f"{name} {LABELS[name]}"
        tw = d.textlength(text, font=font)
        d.text((x + (cell - tw) / 2, y + 2), text, font=font, fill=(210, 214, 226))
    sheet.save(out_path, "PNG", optimize=True)
    print("wrote", out_path, sheet.size)


if __name__ == "__main__":
    src = sys.argv[1] if len(sys.argv) > 1 else "art/sheet/cells"
    dst = sys.argv[2] if len(sys.argv) > 2 else "art/sheet/preview.png"
    main(src, dst)
