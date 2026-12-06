"""Generate the chibi "啵酱 / Ciel" desk-pet expression set (v3).

Big-head / small-body sticker style:
  * head ~240 px wide on a 360 px canvas, body about 0.7 head tall
  * slate grey-blue hair with a soft wavy fringe and one long side lock
  * solid black eyepatch, one large lavender-blue eye with a heavy lash
  * black tailcoat, cream waistcoat, black bow tie with a green gem,
    black shorts, white socks, laced boots
"""

from __future__ import annotations

import math
import os
import sys

from PIL import Image, ImageDraw

DESIGN = 512
FINAL = 360
SS = 4
W = FINAL * SS

# ---------------------------------------------------------------- palette ----
LINE = (48, 50, 64, 255)
HAIR = (150, 156, 178, 255)
HAIR_DK = (128, 134, 158, 255)
HAIR_HI = (206, 210, 224, 255)
SKIN = (254, 249, 248, 255)
SKIN_SH = (242, 228, 228, 255)
BLUSH_COL = (247, 166, 174, 255)
EYE_WHITE = (255, 255, 255, 255)
IRIS = (126, 130, 182, 255)
IRIS_DK = (92, 96, 146, 255)
IRIS_HI = (190, 194, 230, 255)
PUPIL = (46, 48, 72, 255)
PATCH = (20, 20, 26, 255)
COAT = (28, 28, 36, 255)
COAT_HI = (56, 57, 72, 255)
VEST = (244, 233, 209, 255)
VEST_SH = (223, 206, 176, 255)
SHIRT = (255, 255, 255, 255)
BOW = (18, 18, 24, 255)
GEM = (58, 126, 110, 255)
BOOT = (26, 26, 34, 255)
MOUTH = (170, 98, 104, 255)
TONGUE = (224, 132, 138, 255)
HAT = (26, 26, 34, 255)
HAT_BAND = (248, 248, 252, 255)

# ------------------------------------------------------------------ geometry -
HEAD_CX, HEAD_CY = 256, 198
HEAD_RX, HEAD_RY = 120, 122          # head spans y 76..320
EYE_CX, EYE_CY = 304, 234
PATCH_CX, PATCH_CY = 196, 230
MOUTH_CX, MOUTH_CY = 262, 292


def s(v: float) -> float:
    return v * (FINAL / DESIGN) * SS


def P(pts):
    return [(s(x), s(y)) for x, y in pts]


class Canvas:
    def __init__(self):
        self.img = Image.new("RGBA", (W, W), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.img)

    def ellipse(self, cx, cy, rx, ry, fill, outline=None, width=0):
        self.d.ellipse([s(cx - rx), s(cy - ry), s(cx + rx), s(cy + ry)],
                       fill=fill, outline=outline, width=int(s(width)) if width else 0)

    def poly(self, pts, fill, outline=None, width=0):
        self.d.polygon(P(pts), fill=fill)
        if outline and width:
            self.d.line(P(pts + [pts[0]]), fill=outline, width=int(s(width)), joint="curve")

    def line(self, pts, fill, width):
        self.d.line(P(pts), fill=fill, width=int(s(width)), joint="curve")

    def arc(self, box, start, end, fill, width):
        x0, y0, x1, y1 = box
        self.d.arc([s(x0), s(y0), s(x1), s(y1)], start=start, end=end,
                   fill=fill, width=int(s(width)))

    def pieslice(self, box, start, end, fill, outline=None, width=0):
        x0, y0, x1, y1 = box
        self.d.pieslice([s(x0), s(y0), s(x1), s(y1)], start, end, fill=fill,
                        outline=outline, width=int(s(width)) if width else 0)

    def blend_ellipse(self, cx, cy, rx, ry, fill):
        layer = Image.new("RGBA", (W, W), (0, 0, 0, 0))
        ImageDraw.Draw(layer).ellipse(
            [s(cx - rx), s(cy - ry), s(cx + rx), s(cy + ry)], fill=fill)
        self.img = Image.alpha_composite(self.img, layer)
        self.d = ImageDraw.Draw(self.img)

    def save(self, path):
        out = self.img.resize((FINAL, FINAL), Image.LANCZOS)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        out.save(path, "PNG", optimize=True)
        return out


def head_top_y(x: float) -> float:
    """y of the skull outline at x (upper half of the head ellipse)."""
    dx = (x - HEAD_CX) / HEAD_RX
    if abs(dx) >= 1:
        return HEAD_CY
    return HEAD_CY - HEAD_RY * math.sqrt(1 - dx * dx)


# --------------------------------------------------------------------- hair --
def draw_hair_back(c: Canvas):
    c.ellipse(HEAD_CX, HEAD_CY - 4, HEAD_RX + 6, HEAD_RY + 4, HAIR, LINE, 6)


def draw_side_locks(c: Canvas):
    """Two long locks hanging over the cheeks, on top of the face edge."""
    c.poly([(148, 146), (134, 232), (140, 300), (160, 322), (176, 300), (172, 224),
            (166, 152)], HAIR, LINE, 5)
    c.poly([(364, 146), (378, 232), (372, 300), (352, 322), (336, 300), (340, 224),
            (346, 152)], HAIR, LINE, 5)


def draw_hair_front(c: Canvas):
    """One authored silhouette: smooth crown, four pointed locks, cheek curtains.

    Drawing it as a single filled path keeps the outline clean (no seams between
    separate strand shapes) which is what makes the sticker look tidy.
    """
    path = [
        # left cheek curtain, up the outer edge
        (146, 306), (132, 262), (126, 208), (128, 168),
        # crown
        (140, 128), (164, 96), (198, 78), (240, 70), (282, 72), (318, 82),
        (348, 100), (368, 128), (380, 164),
        # right cheek curtain, down the outer edge
        (382, 212), (378, 262), (366, 306),
        # inner edge: right curtain up, then the four locks
        (352, 288), (342, 238), (334, 202),
        (318, 190), (306, 216),
        (290, 198), (276, 166), (260, 204),
        (242, 170), (228, 206),
        (210, 176), (194, 220),
        (176, 196), (162, 244), (156, 288),
    ]
    c.poly(path, HAIR, LINE, 6)
    # soft shadow the fringe casts on the forehead
    c.blend_ellipse(HEAD_CX, 214, 92, 16, (226, 210, 212, 90))

    # strand separations inside the cap
    for x1, y1, x2, y2 in [(196, 118, 204, 186), (246, 108, 254, 176),
                           (296, 116, 292, 180), (336, 134, 326, 190)]:
        c.line([(x1, y1), (x2, y2)], HAIR_DK, 3)
    for x1, y1, x2, y2 in [(168, 124, 204, 112), (222, 106, 262, 102),
                           (276, 106, 314, 114), (330, 126, 356, 140)]:
        c.line([(x1, y1), (x2, y2)], HAIR_HI, 4)


# --------------------------------------------------------------------- face --
def draw_head(c: Canvas):
    c.ellipse(HEAD_CX - HEAD_RX + 8, 226, 15, 22, SKIN, LINE, 4)
    c.ellipse(HEAD_CX + HEAD_RX - 8, 226, 15, 22, SKIN, LINE, 4)
    c.ellipse(HEAD_CX, HEAD_CY, HEAD_RX, HEAD_RY, SKIN, LINE, 6)
    c.ellipse(HEAD_CX, 272, 92, 46, SKIN_SH)
    c.ellipse(HEAD_CX, 262, 84, 40, SKIN)


def draw_eyepatch(c: Canvas):
    c.ellipse(PATCH_CX, PATCH_CY, 46, 50, PATCH, LINE, 4)
    c.ellipse(PATCH_CX - 5, PATCH_CY - 6, 35, 38, (32, 32, 40, 255))
    # straps disappear under the fringe
    c.line([(PATCH_CX - 44, PATCH_CY - 18), (PATCH_CX - 70, PATCH_CY - 42)], PATCH, 8)
    c.line([(PATCH_CX + 44, PATCH_CY - 22), (PATCH_CX + 72, PATCH_CY - 46)], PATCH, 8)


def draw_eye(c: Canvas, state="open"):
    cx, cy = EYE_CX, EYE_CY
    rx, ry = 34, 40
    if state == "half":
        ry = 28
    if state == "wide":
        rx, ry = 36, 44

    if state in ("closed", "happy", "wink"):
        if state == "happy":
            c.arc([cx - 32, cy - 16, cx + 32, cy + 26], 200, 340, LINE, 8)
        else:
            c.arc([cx - 32, cy - 10, cx + 32, cy + 24], 200, 340, LINE, 8)
        c.line([(cx - 30, cy + 4), (cx - 16, cy - 6)], LINE, 5)
        return

    c.ellipse(cx, cy, rx, ry, EYE_WHITE, LINE, 4)
    c.ellipse(cx, cy + 3, rx - 4, ry - 4, IRIS)
    c.ellipse(cx, cy + 6, rx - 11, ry - 11, IRIS_DK)
    c.ellipse(cx - 2, cy - 1, rx - 15, ry - 15, IRIS_HI)
    c.ellipse(cx, cy + 2, 10, 13, PUPIL)
    c.ellipse(cx - 13, cy - 16, 9, 10, (255, 255, 255, 252))
    c.ellipse(cx + 13, cy + 15, 5, 5, (255, 255, 255, 215))
    if state == "teary":
        c.ellipse(cx, cy + 20, rx - 7, 9, (216, 234, 250, 225))
    c.arc([cx - rx - 2, cy - ry - 4, cx + rx + 2, cy + ry - 4], 190, 350, LINE, 10)
    c.line([(cx + rx - 2, cy - ry + 10), (cx + rx + 16, cy - ry - 2)], LINE, 6)


def draw_brow(c: Canvas, mood="neutral"):
    if mood == "angry":
        c.line([(288, 176), (352, 168)], (92, 96, 118, 255), 7)
    elif mood == "sad":
        c.line([(290, 170), (352, 182)], (92, 96, 118, 255), 7)
    elif mood == "up":
        c.line([(290, 166), (352, 160)], (92, 96, 118, 255), 7)
    else:
        c.arc([286, 164, 354, 194], 200, 340, (92, 96, 118, 255), 6)


def draw_nose(c: Canvas):
    c.line([(MOUTH_CX - 4, MOUTH_CY - 22), (MOUTH_CX + 4, MOUTH_CY - 22)],
           (226, 198, 198, 255), 4)


def draw_mouth(c: Canvas, kind="neutral"):
    x, y = MOUTH_CX, MOUTH_CY
    if kind == "smile":
        c.arc([x - 18, y - 12, x + 18, y + 12], 20, 160, MOUTH, 6)
    elif kind == "grin":
        c.pieslice([x - 20, y - 10, x + 20, y + 24], 0, 180, MOUTH, LINE, 4)
    elif kind == "open":
        c.ellipse(x, y + 2, 13, 17, MOUTH, LINE, 4)
        c.ellipse(x, y + 10, 8, 7, TONGUE)
    elif kind == "frown":
        c.arc([x - 16, y + 2, x + 16, y + 22], 200, 340, MOUTH, 6)
    elif kind == "pout":
        c.ellipse(x, y, 9, 5, MOUTH)
    elif kind == "smirk":
        c.arc([x - 16, y - 6, x + 18, y + 12], 10, 120, MOUTH, 6)
    elif kind == "wave":
        c.line([(x - 15, y + 2), (x - 7, y - 6), (x, y + 2), (x + 7, y - 6), (x + 15, y + 2)],
               MOUTH, 6)
    else:
        c.ellipse(x, y, 7, 4, MOUTH)


def draw_blush(c: Canvas, strength=1.0):
    a = max(20, min(95, int(72 * strength)))
    col = (247, 166, 174, a)
    c.blend_ellipse(160, 268, 27, 13, col)
    c.blend_ellipse(350, 264, 30, 14, col)


# --------------------------------------------------------------------- body --
def draw_body(c: Canvas):
    # --- arms ---------------------------------------------------------------
    c.poly([(196, 342), (176, 400), (188, 424), (206, 402), (212, 356)], COAT, LINE, 5)
    c.poly([(316, 342), (336, 400), (324, 424), (306, 402), (300, 356)], COAT, LINE, 5)
    c.ellipse(182, 420, 17, 11, SHIRT, LINE, 4)
    c.ellipse(330, 420, 17, 11, SHIRT, LINE, 4)

    # --- coat tails behind ---------------------------------------------------
    c.poly([(206, 396), (232, 392), (228, 476), (186, 494), (196, 440)], COAT, LINE, 5)
    c.poly([(306, 396), (280, 392), (284, 476), (326, 494), (316, 440)], COAT, LINE, 5)

    # --- legs: socks + boots -------------------------------------------------
    for x0 in (222, 266):
        c.poly([(x0, 430), (x0 + 24, 430), (x0 + 24, 466), (x0, 466)], (252, 252, 254, 255), LINE, 4)
    for x0 in (216, 268):
        c.poly([(x0, 462), (x0 + 28, 462), (x0 + 30, 500), (x0 - 2, 500)], BOOT, LINE, 4)
        c.line([(x0 + 5, 472), (x0 + 23, 472)], (206, 208, 222, 255), 3)
        c.line([(x0 + 5, 482), (x0 + 23, 482)], (206, 208, 222, 255), 3)

    # --- shorts --------------------------------------------------------------
    c.poly([(212, 402), (300, 402), (298, 438), (212, 438)], (32, 32, 40, 255), LINE, 4)
    c.line([(256, 406), (256, 436)], LINE, 3)

    # --- shirt + waistcoat ---------------------------------------------------
    c.poly([(224, 330), (288, 330), (286, 360), (226, 360)], SHIRT, LINE, 4)
    c.poly([(228, 352), (284, 352), (280, 436), (256, 448), (232, 436)], VEST, LINE, 5)
    c.line([(256, 360), (256, 432)], VEST_SH, 4)
    for y in (372, 392, 412):
        c.ellipse(256, y, 4, 4, (202, 178, 136, 255))

    # --- tailcoat front panels ----------------------------------------------
    c.poly([(190, 344), (226, 330), (228, 408), (200, 448), (186, 400)], COAT, LINE, 5)
    c.poly([(322, 344), (286, 330), (284, 408), (312, 448), (326, 400)], COAT, LINE, 5)
    c.line([(198, 356), (206, 404)], COAT_HI, 5)
    c.line([(314, 356), (306, 404)], COAT_HI, 5)

    # --- collar + bow --------------------------------------------------------
    c.poly([(238, 322), (274, 322), (270, 348), (242, 348)], SHIRT, LINE, 4)
    c.poly([(238, 322), (220, 340), (250, 350), (250, 330)], SHIRT, LINE, 4)
    c.poly([(274, 322), (292, 340), (262, 350), (262, 330)], SHIRT, LINE, 4)
    c.poly([(230, 336), (254, 344), (252, 360), (228, 352)], BOW, LINE, 4)
    c.poly([(282, 336), (258, 344), (260, 360), (284, 352)], BOW, LINE, 4)
    c.ellipse(256, 348, 9, 10, BOW, LINE, 4)
    c.ellipse(256, 348, 4, 4, GEM)


def draw_hat(c: Canvas):
    """Big top hat worn on top of the hair (drawn after the fringe)."""
    # crown
    c.poly([(146, 118), (168, 34), (340, 26), (362, 110)], HAT, LINE, 6)
    c.poly([(160, 110), (178, 48), (330, 40), (344, 104)], (42, 42, 54, 255))
    # white band
    c.poly([(150, 108), (172, 82), (356, 74), (362, 96)], HAT_BAND)
    # brim
    c.ellipse(254, 124, 158, 24, HAT, LINE, 6)
    c.ellipse(254, 118, 150, 18, (44, 44, 58, 255))
    # highlight
    c.line([(186, 52), (238, 46)], (96, 100, 128, 255), 4)


# --------------------------------------------------------------------- fx ----
def draw_zzz(c: Canvas):
    for x, y, sz in [(396, 168, 20), (420, 132, 15), (440, 102, 11)]:
        c.line([(x, y), (x + sz, y)], (120, 140, 180, 235), 5)
        c.line([(x + sz, y), (x, y + sz)], (120, 140, 180, 235), 5)
        c.line([(x, y + sz), (x + sz, y + sz)], (120, 140, 180, 235), 5)


def draw_sweat(c: Canvas):
    c.poly([(388, 168), (400, 202), (388, 212), (376, 202)], (150, 200, 240, 240), LINE, 3)


def draw_tear(c: Canvas, x=346):
    c.poly([(x, 252), (x + 9, 282), (x, 290), (x - 9, 282)], (140, 196, 244, 235), LINE, 3)


def draw_sparkles(c: Canvas, pts):
    for x, y, r in pts:
        c.poly([(x, y - r), (x + r * 0.28, y - r * 0.28), (x + r, y),
                (x + r * 0.28, y + r * 0.28), (x, y + r),
                (x - r * 0.28, y + r * 0.28), (x - r, y),
                (x - r * 0.28, y - r * 0.28)], (255, 232, 150, 240))


def draw_hearts(c: Canvas):
    for x, y, r in [(402, 250, 14), (426, 208, 10)]:
        c.ellipse(x - r * 0.5, y - r * 0.42, r * 0.5, r * 0.5, (232, 96, 112, 225))
        c.ellipse(x + r * 0.5, y - r * 0.42, r * 0.5, r * 0.5, (232, 96, 112, 225))
        c.poly([(x - r, y - r * 0.2), (x + r, y - r * 0.2), (x, y + r)], (232, 96, 112, 225))


def draw_anger(c: Canvas):
    c.line([(384, 166), (406, 188)], (212, 74, 74, 235), 6)
    c.line([(406, 166), (384, 188)], (212, 74, 74, 235), 6)
    c.line([(395, 158), (395, 196)], (212, 74, 74, 235), 5)


def draw_question(c: Canvas):
    c.arc([382, 146, 420, 190], 160, 420, (150, 160, 200, 240), 7)
    c.line([(402, 190), (402, 206)], (150, 160, 200, 240), 7)
    c.ellipse(402, 218, 4, 4, (150, 160, 200, 240))


# --------------------------------------------------------------- composition -
def render(name: str, spec: dict) -> Image.Image:
    c = Canvas()
    draw_hair_back(c)
    draw_body(c)
    draw_head(c)
    draw_hair_front(c)
    draw_eyepatch(c)
    if spec.get("hat"):
        draw_hat(c)
    draw_brow(c, spec.get("brow", "neutral"))
    draw_eye(c, spec.get("eye", "open"))
    draw_nose(c)
    draw_mouth(c, spec.get("mouth", "neutral"))
    if spec.get("blush"):
        draw_blush(c, spec["blush"])
    for extra in spec.get("extras", []):
        extra(c)
    return c.save(os.path.join(OUT, f"{name}.png"))


EMOTIONS = {
    "neutral":     dict(eye="open", mouth="neutral"),
    "happy":       dict(eye="happy", mouth="grin", blush=1.0,
                        extras=[lambda c: draw_sparkles(c, [(400, 150, 14), (112, 168, 10)])]),
    "laughing":    dict(eye="happy", mouth="open", blush=0.9,
                        extras=[lambda c: draw_sparkles(c, [(408, 168, 16), (104, 158, 12)])]),
    "funny":       dict(eye="wink", mouth="grin", blush=0.7),
    "winking":     dict(eye="wink", mouth="smirk", blush=0.5),
    "sad":         dict(eye="open", brow="sad", mouth="frown",
                        extras=[lambda c: draw_tear(c, 340)]),
    "crying":      dict(eye="teary", brow="sad", mouth="open", blush=0.6,
                        extras=[lambda c: draw_tear(c, 336)]),
    "angry":       dict(eye="open", brow="angry", mouth="pout", extras=[draw_anger]),
    "surprised":   dict(eye="wide", brow="up", mouth="open"),
    "shocked":     dict(eye="wide", brow="up", mouth="open", extras=[draw_sweat]),
    "thinking":    dict(eye="half", brow="up", mouth="smirk", extras=[draw_question]),
    "cool":        dict(eye="half", brow="angry", mouth="smirk", hat=True),
    "relaxed":     dict(eye="closed", mouth="smile", blush=0.7),
    "sleepy":      dict(eye="closed", mouth="wave", extras=[draw_zzz]),
    "silly":       dict(eye="wink", mouth="wave", blush=0.8),
    "confused":    dict(eye="open", brow="up", mouth="wave", extras=[draw_question]),
    "loving":      dict(eye="happy", mouth="smile", blush=1.0, extras=[draw_hearts]),
    "embarrassed": dict(eye="half", brow="sad", mouth="pout", blush=1.0,
                        extras=[draw_sweat]),
    "confident":   dict(eye="open", brow="angry", mouth="smirk", hat=True,
                        extras=[lambda c: draw_sparkles(c, [(406, 178, 12)])]),
    "delicious":   dict(eye="happy", mouth="open", blush=1.0,
                        extras=[lambda c: draw_sparkles(c, [(392, 196, 10)])]),
}


def contact_sheet(images, out_path, cols=5, pad=8):
    n = len(images)
    rows = math.ceil(n / cols)
    cell = FINAL // 2
    sheet = Image.new("RGBA", (cols * (cell + pad) + pad, rows * (cell + pad) + pad),
                      (32, 34, 44, 255))
    for i, im in enumerate(images):
        r, col = divmod(i, cols)
        thumb = im.resize((cell, cell), Image.LANCZOS)
        sheet.alpha_composite(thumb, (pad + col * (cell + pad), pad + r * (cell + pad)))
    sheet.convert("RGB").save(out_path, "PNG", optimize=True)


if __name__ == "__main__":
    OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        os.path.dirname(__file__), "..", "main", "assets", "character", "emoji")
    os.makedirs(OUT, exist_ok=True)
    imgs = []
    for name, spec in EMOTIONS.items():
        imgs.append(render(name, spec))
        print("rendered", name)
    contact_sheet(imgs, os.path.join(os.path.dirname(OUT), "preview.png"))
    print("done ->", OUT)
