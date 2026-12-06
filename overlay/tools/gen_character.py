"""Generate the chibi "Ciel / 閸熺敻鍙? desk-pet expression set.

Everything is drawn programmatically so the repo stays licence-clean and the
character can be re-skinned by editing this one file.  Output: one transparent
PNG per emotion plus a contact sheet for review.

Style target: flat "kawaii chibi" bust - big head, one visible steel-blue eye,
black eyepatch with strap, blue-black fringe, Victorian collar + cravat,
small top hat tilted on the side.
"""

from __future__ import annotations

import math
import os
import sys

from PIL import Image, ImageDraw, ImageFilter

# Canvas is rendered at SS times the final size, then downsampled for clean edges.
# Design coordinates use a 512x512 grid; output is FINAL px square.
DESIGN = 512
FINAL = 360
SS = 4
W = FINAL * SS

# ---------------------------------------------------------------- palette ----
HAIR_DK = (26, 31, 47, 255)
HAIR_MD = (38, 46, 68, 255)
HAIR_HI = (74, 88, 126, 255)
SKIN = (250, 226, 212, 255)
SKIN_SH = (232, 194, 176, 255)
SKIN_LN = (196, 150, 133, 255)
EYE_IRIS = (96, 132, 172, 255)
EYE_IRIS_DK = (52, 74, 104, 255)
EYE_PUPIL = (24, 30, 44, 255)
EYE_WHITE = (252, 250, 250, 255)
BROW = (30, 34, 48, 255)
MOUTH = (150, 74, 78, 255)
TONGUE = (214, 118, 122, 255)
COAT = (24, 26, 36, 255)
COAT_HI = (44, 48, 66, 255)
SHIRT = (244, 246, 250, 255)
CRAVAT = (34, 38, 56, 255)
PATCH = (18, 18, 22, 255)
GOLD = (214, 178, 106, 255)
BLUSH = (240, 150, 150, 110)
HAT = (20, 20, 27, 255)
HAT_BAND = (176, 62, 74, 255)


def s(v: float) -> float:
    """Scale a design-space coordinate into the supersampled canvas."""
    return v * (FINAL / DESIGN) * SS


def P(pts):
    return [(s(x), s(y)) for x, y in pts]


class Canvas:
    def __init__(self):
        self.img = Image.new("RGBA", (W, W), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.img)

    # ---- primitives -----------------------------------------------------
    def ellipse(self, cx, cy, rx, ry, fill, outline=None, width=0):
        self.d.ellipse(
            [s(cx - rx), s(cy - ry), s(cx + rx), s(cy + ry)],
            fill=fill,
            outline=outline,
            width=int(s(width)) if width else 0,
        )

    def poly(self, pts, fill, outline=None, width=0):
        self.d.polygon(P(pts), fill=fill)
        if outline:
            self.d.line(P(pts + [pts[0]]), fill=outline, width=int(s(width)), joint="curve")

    def line(self, pts, fill, width):
        self.d.line(P(pts), fill=fill, width=int(s(width)), joint="curve")

    def arc(self, box, start, end, fill, width):
        x0, y0, x1, y1 = box
        self.d.arc(
            [s(x0), s(y0), s(x1), s(y1)],
            start=start,
            end=end,
            fill=fill,
            width=int(s(width)),
        )

    def pieslice(self, box, start, end, fill):
        x0, y0, x1, y1 = box
        self.d.pieslice([s(x0), s(y0), s(x1), s(y1)], start, end, fill=fill)

    def save(self, path):
        out = self.img.resize((FINAL, FINAL), Image.LANCZOS)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        out.save(path, "PNG", optimize=True)
        return out


# ---------------------------------------------------------------- pieces ----
def draw_hair_back(c: Canvas):
    """Silhouette behind the head: gives the fringe depth."""
    c.ellipse(256, 224, 132, 140, HAIR_DK)
    # side locks
    c.poly([(126, 210), (150, 300), (168, 360), (176, 300), (166, 214)], HAIR_DK)
    c.poly([(386, 210), (362, 300), (344, 360), (336, 300), (346, 214)], HAIR_DK)


def draw_face(c: Canvas):
    c.ellipse(256, 264, 116, 128, SKIN)
    # jaw / cheek shading
    c.ellipse(256, 322, 88, 72, SKIN_SH)
    c.ellipse(256, 312, 82, 66, SKIN)
    # fringe shadow on the forehead
    c.ellipse(256, 192, 98, 30, (238, 202, 186, 255))


def draw_hair_front(c: Canvas):
    """Fringe sits high enough to leave the eyes clear."""
    # top cap of hair
    c.pieslice([(126), (98), (386), (250)], 180, 360, HAIR_MD)
    c.ellipse(256, 164, 130, 72, HAIR_MD)

    # fringe strands: short and pointed, ending above the eyes
    c.poly([(132, 168), (168, 236), (196, 214), (192, 160)], HAIR_MD)
    c.poly([(180, 154), (206, 226), (238, 204), (236, 150)], HAIR_MD)
    c.poly([(236, 148), (256, 214), (288, 196), (292, 146)], HAIR_MD)
    c.poly([(292, 148), (312, 210), (344, 192), (344, 146)], HAIR_MD)
    c.poly([(342, 154), (364, 222), (386, 182), (384, 152)], HAIR_MD)

    # highlight band along the crown
    c.arc([(150), (106), (362), (226)], 200, 340, HAIR_HI, 9)
    c.arc([(176), (122), (336), (222)], 205, 335, HAIR_HI, 5)

    # long side locks framing the cheeks
    c.poly([(136, 186), (144, 286), (166, 330), (176, 258), (172, 188)], HAIR_MD)
    c.poly([(136, 186), (141, 258), (150, 288), (156, 234)], HAIR_HI)
    c.poly([(368, 194), (364, 288), (344, 330), (338, 258), (342, 196)], HAIR_MD)





def draw_eyepatch(c: Canvas):
    """Black eyepatch; the strap only shows on the bare temple side."""
    c.line([(150, 214), (176, 242), (194, 260)], PATCH, 8)
    c.ellipse(208, 274, 40, 38, (24, 24, 30, 255))
    c.ellipse(208, 274, 37, 35, PATCH)
    c.arc([(171), (239), (245), (309)], 150, 265, (64, 68, 84, 255), 3)
    for a in (200, 220, 240):
        c.ellipse(208 + math.cos(math.radians(a)) * 31, 274 + math.sin(math.radians(a)) * 29,
                  2.0, 2.0, (98, 102, 118, 255))


def draw_eye(c: Canvas, cx, cy, state="open", flip=False):
    """state: open | half | closed | happy | wide | teary | wink"""
    if state in ("closed", "happy"):
        if state == "happy":
            c.arc([(cx - 34), (cy - 12), (cx + 34), (cy + 30)], 200, 340, EYE_PUPIL, 7)
            c.arc([(cx - 30), (cy + 2), (cx + 30), (cy + 34)], 200, 340, EYE_PUPIL, 5)
        else:
            c.arc([(cx - 32), (cy - 8), (cx + 32), (cy + 26)], 200, 340, EYE_PUPIL, 6)
        # lashes
        c.line([(cx - 30, cy + 4), (cx - 18, cy - 6)], EYE_PUPIL, 4)
        return

    rx, ry = 32, 40
    if state == "half":
        ry = 26
    if state == "wide":
        rx, ry = 34, 45
    if state == "wink":
        # closed eye with a cheerful sweep
        c.arc([(cx - 30), (cy - 10), (cx + 30), (cy + 32)], 200, 340, EYE_PUPIL, 6)
        c.line([(cx - 26, cy + 10), (cx - 12, cy + 2)], EYE_PUPIL, 4)
        return

    # sclera
    c.ellipse(cx, cy, rx, ry, EYE_WHITE)
    # iris
    c.ellipse(cx, cy + 2, rx - 4, ry - 4, EYE_IRIS)
    c.ellipse(cx, cy + 6, rx - 10, ry - 10, EYE_IRIS_DK)
    # pupil
    c.ellipse(cx, cy + 4, 10, 14, EYE_PUPIL)
    # highlights
    c.ellipse(cx - 10, cy - 14, 8, 9, (255, 255, 255, 235))
    c.ellipse(cx + 10, cy + 12, 4, 4, (255, 255, 255, 180))
    if state == "teary":
        c.ellipse(cx + 2, cy + 20, rx - 6, 7, (200, 226, 246, 200))
    # upper lash line
    c.arc([(cx - rx), (cy - ry - 2), (cx + rx), (cy + ry - 2)], 195, 345, EYE_PUPIL, 6)
    # lash flick
    f = -1 if flip else 1
    c.line([(cx + f * (rx - 2), cy - ry + 6), (cx + f * (rx + 10), cy - ry - 2)], EYE_PUPIL, 4)


def draw_brows(c: Canvas, mood="neutral"):
    if mood == "angry":
        c.line([(282, 222), (338, 210)], BROW, 7)
    elif mood == "sad":
        c.line([(284, 214), (338, 226)], BROW, 7)
    elif mood == "up":
        c.line([(284, 210), (338, 204)], BROW, 7)
    else:
        c.arc([(282), (206), (340), (236)], 200, 340, BROW, 6)


def draw_mouth(c: Canvas, kind="neutral"):
    if kind == "smile":
        c.arc([(232), (294), (282), (328)], 20, 160, MOUTH, 6)
    elif kind == "grin":
        c.pieslice([(228), (292), (286), (334)], 0, 180, MOUTH)
        c.pieslice([(240), (310), (276), (332)], 0, 180, TONGUE)
    elif kind == "open":
        c.ellipse(256, 314, 17, 21, MOUTH)
        c.ellipse(256, 322, 12, 10, TONGUE)
    elif kind == "frown":
        c.arc([(232), (310), (282), (338)], 200, 340, MOUTH, 6)
    elif kind == "pout":
        c.ellipse(256, 316, 12, 9, MOUTH)
    elif kind == "smirk":
        c.arc([(234), (300), (288), (328)], 10, 120, MOUTH, 6)
        c.line([(288, 308), (294, 302)], MOUTH, 4)
    elif kind == "wave":
        pts = [(238, 316), (246, 308), (256, 316), (266, 308), (276, 316)]
        c.line(pts, MOUTH, 5)
    else:
        c.arc([(244), (322), (270), (336)], 20, 160, MOUTH, 5)


def draw_blush(c: Canvas, strength=1.0):
    a = max(20, min(90, int(72 * strength)))
    col = (246, 158, 160, a)
    c.ellipse(182, 314, 20, 12, col)
    c.ellipse(340, 312, 27, 15, col)


def draw_body(c: Canvas):
    # coat / shoulders
    c.poly(
        [
            (78, 512),
            (96, 424),
            (156, 380),
            (204, 394),
            (256, 406),
            (308, 394),
            (356, 380),
            (416, 424),
            (434, 512),
        ],
        (42, 46, 64, 255),
    )
    # rim light along the shoulders so the silhouette reads on a dark screen
    c.line([(112, 486), (126, 440), (164, 410)], (70, 78, 104, 255), 5)
    c.line([(400, 486), (386, 440), (348, 410)], (70, 78, 104, 255), 5)
    # coat fold shading
    c.line([(150, 430), (196, 402)], (30, 32, 46, 255), 10)
    c.line([(362, 430), (316, 402)], (30, 32, 46, 255), 10)

    # neck
    c.poly([(234, 356), (278, 356), (284, 404), (228, 404)], SKIN_SH)
    c.ellipse(256, 398, 32, 18, SKIN_SH)

    # high stand-up collar behind the neck
    c.poly([(202, 412), (200, 366), (240, 358), (252, 398)], (58, 62, 84, 255))
    c.poly([(310, 412), (312, 366), (272, 358), (260, 398)], (58, 62, 84, 255))
    c.line([(206, 372), (242, 362)], SHIRT, 6)
    c.line([(306, 372), (270, 362)], SHIRT, 6)

    # white shirt front

    # cravat knot + two short tails
    c.poly([(236, 406), (276, 406), (274, 422), (256, 430), (238, 422)], CRAVAT)
    c.ellipse(256, 417, 8, 7, (66, 72, 104, 255))
    c.poly([(240, 430), (226, 470), (246, 458), (256, 434)], CRAVAT)
    c.poly([(272, 430), (286, 470), (266, 458), (256, 434)], CRAVAT)

    # lapels + gold buttons
    c.poly([(204, 396), (232, 394), (210, 482), (180, 456)], (62, 68, 92, 255))
    c.poly([(308, 396), (280, 394), (302, 482), (332, 456)], (62, 68, 92, 255))
    c.ellipse(210, 440, 4, 4, GOLD)
    c.ellipse(302, 440, 4, 4, GOLD)


def draw_hat(c: Canvas):
    """Small top hat sitting on the head, tilted; the fringe overlaps its brim."""
    # brim sits on the skull, mostly hidden by the fringe afterwards
    c.ellipse(206, 138, 108, 19, HAT)
    c.ellipse(206, 133, 104, 15, (36, 36, 46, 255))

    # crown, tilted: right side sits higher
    c.poly([(120, 132), (136, 44), (272, 34), (292, 122)], HAT)
    c.poly([(132, 124), (146, 56), (262, 48), (278, 114)], (38, 38, 50, 255))

    # band
    c.poly([(126, 116), (140, 96), (280, 86), (288, 104)], HAT_BAND)

    # crown highlight
    c.line([(152, 54), (196, 48)], (100, 106, 134, 255), 4)


def draw_zzz(c: Canvas):
    for i, (x, y, sz) in enumerate([(360, 150, 18), (388, 118, 14), (410, 92, 11)]):
        c.line([(x, y), (x + sz, y)], (120, 140, 180, 230), 4)
        c.line([(x + sz, y), (x, y + sz)], (120, 140, 180, 230), 4)
        c.line([(x, y + sz), (x + sz, y + sz)], (120, 140, 180, 230), 4)


def draw_sweat(c: Canvas):
    c.poly([(356, 176), (368, 206), (356, 214), (344, 206)], (150, 200, 240, 235))
    c.ellipse(356, 204, 6, 6, (150, 200, 240, 235))


def draw_tear(c: Canvas, x=300):
    c.poly([(x, 268), (x + 9, 292), (x, 298), (x - 9, 292)], (140, 196, 244, 230))


def draw_sparkles(c: Canvas, pts):
    for (x, y, r) in pts:
        c.poly([(x, y - r), (x + r * 0.28, y - r * 0.28), (x + r, y),
                (x + r * 0.28, y + r * 0.28), (x, y + r),
                (x - r * 0.28, y + r * 0.28), (x - r, y),
                (x - r * 0.28, y - r * 0.28)], (255, 236, 168, 235))


def draw_hearts(c: Canvas):
    for x, y, r in [(372, 250, 13), (398, 210, 9)]:
        c.ellipse(x - r * 0.55, y - r * 0.45, r * 0.55, r * 0.55, (232, 96, 112, 220))
        c.ellipse(x + r * 0.55, y - r * 0.45, r * 0.55, r * 0.55, (232, 96, 112, 220))
        c.poly([(x - r * 1.05, y - r * 0.2), (x + r * 1.05, y - r * 0.2), (x, y + r)], (232, 96, 112, 220))


def draw_anger(c: Canvas):
    c.line([(352, 168), (372, 188)], (212, 74, 74, 235), 6)
    c.line([(372, 168), (352, 188)], (212, 74, 74, 235), 6)
    c.line([(362, 160), (362, 196)], (212, 74, 74, 235), 5)


def draw_question(c: Canvas):
    c.arc([(352), (150), (392), (196)], 160, 420, (150, 160, 200, 235), 7)
    c.line([(372, 196), (372, 212)], (150, 160, 200, 235), 7)
    c.ellipse(372, 226, 4, 4, (150, 160, 200, 235))


# ------------------------------------------------------------ composition --
def render(name: str, spec: dict) -> Image.Image:
    c = Canvas()
    draw_hair_back(c)
    draw_face(c)
    if spec.get("hat", True):
        draw_hat(c)
    draw_hair_front(c)
    draw_eyepatch(c)
    draw_brows(c, spec.get("brow", "neutral"))
    draw_eye(c, 302, 272, spec.get("eye_r", "open"), flip=True)
    draw_mouth(c, spec.get("mouth", "neutral"))
    if spec.get("blush"):
        draw_blush(c, spec["blush"])
    draw_body(c)
    for extra in spec.get("extras", []):
        extra(c)
    return c.save(os.path.join(OUT, f"{name}.png"))


EMOTIONS = {
    "neutral":    dict(eye_r="open", eye_l="open", mouth="neutral"),
    "happy":      dict(eye_r="happy", eye_l="happy", mouth="grin", blush=1.0,
                       extras=[lambda c: draw_sparkles(c, [(370, 130, 14), (120, 160, 10)])]),
    "laughing":   dict(eye_r="happy", eye_l="happy", mouth="open", blush=0.9,
                       extras=[lambda c: draw_sparkles(c, [(380, 150, 16), (110, 140, 12)])]),
    "funny":      dict(eye_r="happy", eye_l="wink", mouth="grin", blush=0.7),
    "winking":    dict(eye_r="open", eye_l="wink", mouth="smirk", blush=0.5),
    "sad":        dict(eye_r="open", eye_l="open", brow="sad", mouth="frown",
                       extras=[lambda c: draw_tear(c, 300)]),
    "crying":     dict(eye_r="teary", eye_l="teary", brow="sad", mouth="open", blush=0.6,
                       extras=[lambda c: (draw_tear(c, 296), draw_tear(c, 214))]),
    "angry":      dict(eye_r="open", eye_l="open", brow="angry", mouth="pout",
                       extras=[draw_anger]),
    "surprised":  dict(eye_r="wide", eye_l="wide", brow="up", mouth="open"),
    "shocked":    dict(eye_r="wide", eye_l="wide", brow="up", mouth="open",
                       extras=[draw_sweat]),
    "thinking":   dict(eye_r="half", eye_l="open", brow="up", mouth="smirk",
                       extras=[draw_question]),
    "cool":       dict(eye_r="half", eye_l="half", brow="angry", mouth="smirk"),
    "relaxed":    dict(eye_r="closed", eye_l="closed", mouth="smile", blush=0.7),
    "sleepy":     dict(eye_r="closed", eye_l="closed", mouth="wave",
                       extras=[draw_zzz]),
    "silly":      dict(eye_r="happy", eye_l="wink", mouth="wave", blush=0.8),
    "confused":   dict(eye_r="open", eye_l="half", brow="up", mouth="wave",
                       extras=[draw_question]),
    "loving":     dict(eye_r="happy", eye_l="happy", mouth="smile", blush=1.0,
                       extras=[draw_hearts]),
    "embarrassed": dict(eye_r="half", eye_l="half", brow="sad", mouth="pout", blush=1.0,
                        extras=[draw_sweat]),
    "confident":  dict(eye_r="open", eye_l="half", brow="angry", mouth="smirk",
                       extras=[lambda c: draw_sparkles(c, [(380, 160, 12)])]),
    "delicious":  dict(eye_r="happy", eye_l="happy", mouth="open", blush=1.0,
                       extras=[lambda c: draw_sparkles(c, [(360, 180, 10)])]),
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
    print("done ->", os.path.dirname(OUT))


