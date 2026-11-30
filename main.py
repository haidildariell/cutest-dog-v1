#!/usr/bin/env python3
"""Cutest Dog Picture Showdown - procedural golden puppy portrait.

Draws one cute puppy portrait, 100% self-contained: no network, no external
files, no fonts, no text. Pure PIL + numpy procedural drawing.
Writes /output/entry.png (1024x1024, PNG, under 1 MiB).
"""

import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W = H = 1024
OUT = os.environ.get("OUTPUT_PATH", "/output/entry.png")
rng = random.Random(20261201)


# ---------------------------------------------------------------- helpers
def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def vertical_gradient(w, h, top, bottom):
    """Smooth vertical RGB gradient via numpy."""
    t = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None, None]
    top_a = np.array(top, dtype=np.float32)
    bot_a = np.array(bottom, dtype=np.float32)
    arr = top_a + (bot_a - top_a) * t
    arr = np.repeat(arr, w, axis=1)
    return Image.fromarray(arr.astype(np.uint8), "RGB")


def soft_blob(size, box, color, blur):
    """A blurred solid ellipse on its own RGBA layer."""
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse(box, fill=color + (255,))
    return layer.filter(ImageFilter.GaussianBlur(blur))


def paste_soft(base, blob, alpha=255):
    if alpha < 255:
        blob = blob.copy()
        a = blob.split()[3].point(lambda v: v * alpha // 255)
        blob.putalpha(a)
    base.alpha_composite(blob)


def smooth_polygon(pts, iterations=2):
    """Round a polygon outline with Chaikin corner-cutting: each pass
    replaces every corner by two points at 1/4 and 3/4 along its edges."""
    pts = list(pts)
    for _ in range(iterations):
        out = []
        n = len(pts)
        for i in range(n):
            p, q = pts[i], pts[(i + 1) % n]
            out.append((p[0] * 0.75 + q[0] * 0.25,
                        p[1] * 0.75 + q[1] * 0.25))
            out.append((p[0] * 0.25 + q[0] * 0.75,
                        p[1] * 0.25 + q[1] * 0.75))
        pts = out
    return pts


def head_points(cx, cy, scale=1.0, n=140):
    """Head outline: a soft oval, wider at the cheeks than at the crown,
    so the head reads as a puppy face, not a perfect circle. Cheeks bulge
    around y = cy + 90, the crown narrows slightly, the chin tucks in."""
    pts = []
    for i in range(n):
        t = 2.0 * math.pi * i / n
        s, c = math.sin(t), math.cos(t)
        rx, ry = 272.0, 250.0
        cheek = math.exp(-(((s * ry) - 90.0) / 120.0) ** 2)
        rx *= 1.0 + 0.10 * cheek
        crown = math.exp(-(((s * ry) + 190.0) / 90.0) ** 2)
        rx *= 1.0 - 0.05 * crown
        chin = math.exp(-(((s * ry) - 235.0) / 60.0) ** 2)
        ry *= 1.0 - 0.04 * chin
        pts.append((cx + scale * rx * c, cy + scale * ry * s))
    return pts


# ---------------------------------------------------------------- background
def make_background():
    bg = vertical_gradient(W, H, (255, 238, 208), (206, 226, 186)).convert("RGBA")

    # warm sun glow, top-left
    glow = soft_blob((W, H), (-260, -260, 620, 620), (255, 244, 214), 180)
    bg.alpha_composite(glow)
    # second warm glow, top-right, for balance
    glow2 = soft_blob((W, H), (560, -220, 1160, 380), (255, 226, 168), 170)
    bg.alpha_composite(glow2)

    # soft autumn bokeh, blurred circles
    bokeh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bd = ImageDraw.Draw(bokeh)
    palette = [(255, 186, 92), (255, 150, 80), (242, 202, 120),
               (214, 226, 160), (255, 205, 130), (236, 170, 110)]
    for _ in range(34):
        x = rng.uniform(-40, W + 40)
        y = rng.uniform(-40, H * 0.75)
        r = rng.uniform(18, 85)
        c = rng.choice(palette)
        a = rng.randint(22, 58)
        bd.ellipse([x - r, y - r, x + r, y + r], fill=c + (a,))
    bokeh = bokeh.filter(ImageFilter.GaussianBlur(26))
    bg.alpha_composite(bokeh)

    # a few soft out-of-focus leaves drifting
    leaves = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(leaves)
    for _ in range(9):
        x = rng.uniform(40, W - 40)
        y = rng.uniform(60, H * 0.6)
        r = rng.uniform(14, 30)
        c = rng.choice([(232, 150, 60), (214, 120, 70), (240, 190, 90)])
        ld.ellipse([x - r, y - r * 0.62, x + r, y + r * 0.62],
                   fill=c + (rng.randint(36, 70),))
    leaves = leaves.filter(ImageFilter.GaussianBlur(9))
    bg.alpha_composite(leaves)

    # soft grass wash at the very bottom
    grass = soft_blob((W, H), (-80, 900, W + 80, 1180), (168, 196, 140), 60)
    bg.alpha_composite(grass)
    return bg


# ---------------------------------------------------------------- the puppy
def make_dog():
    dog = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(dog)
    cx, cy = 512, 500  # head centre (before tilt)

    # ---- floppy ears (behind the head): tapered teardrops that hug
    # the head contour, with a soft inner fold ----
    ear_dark = (146, 96, 46)
    ear_mid = (176, 124, 66)
    ear_fold = (120, 78, 40)
    # teardrop outline, dx positive = outward, dy from the ear centre
    ear_shape = [(-58, -208), (18, -220), (88, -180), (112, -90),
                 (104, 10), (78, 110), (42, 182), (6, 192),
                 (-22, 150), (-44, 70), (-52, -30), (-56, -130)]
    for side in (-1, 1):
        ex = cx + side * 228
        ecy = cy + 30
        ear = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ed = ImageDraw.Draw(ear)
        pts = smooth_polygon([(ex + side * dx, ecy + dy)
                              for dx, dy in ear_shape])
        ed.polygon(pts, fill=ear_dark + (255,))
        # inner ear, lighter, inset toward the head
        inner_pts = smooth_polygon(
            [(ex + side * ((dx - 25) * 0.62), ecy + dy * 0.78 - 8)
             for dx, dy in ear_shape])
        ed.polygon(inner_pts, fill=ear_mid + (255,))
        # soft fold crease along the inner edge
        crease = [(ex + side * -34, ecy - 120), (ex + side * -40, ecy - 10),
                  (ex + side * -30, ecy + 95)]
        ed.line(crease, fill=ear_fold + (200,), width=9, joint="curve")
        ear = ear.rotate(-side * 13, resample=Image.BICUBIC, center=(ex, ecy))
        ear = ear.filter(ImageFilter.GaussianBlur(1.2))
        dog.alpha_composite(ear)
        # soft shadow where the ear tucks behind the head
        sx0, sx1 = (ex - 78, ex + 10) if side == 1 else (ex - 10, ex + 78)
        paste_soft(dog, soft_blob((W, H), [sx0, cy - 190, sx1, cy - 60],
                                  (120, 78, 40), 22), alpha=110)

    # ---- head base: cheek-wide oval, not a perfect circle ----
    head = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    hd = ImageDraw.Draw(head)
    hd.polygon(head_points(cx, cy), fill=(214, 160, 92, 255))
    dog.alpha_composite(head)

    # head shading: darker rim at edges, lighter crown
    rim = soft_blob((W, H), [cx - 282, cy - 252, cx + 282, cy + 252],
                    (168, 112, 54), 34)
    # keep rim only near the edge: punch the middle out, following the
    # new cheek-wide head outline
    rim_mask = Image.new("L", (W, H), 0)
    rm = ImageDraw.Draw(rim_mask)
    rm.polygon(head_points(cx, cy), fill=255)
    rm.polygon(head_points(cx, cy, 0.80), fill=0)
    rim.putalpha(Image.composite(rim.split()[3], Image.new("L", (W, H), 0), rim_mask))
    dog.alpha_composite(rim)
    paste_soft(dog, soft_blob((W, H), [cx - 150, cy - 240, cx + 150, cy - 40],
                              (242, 204, 146), 46))

    # ---- forehead tuft: a few soft upright wisps ----
    tuft = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    td = ImageDraw.Draw(tuft)
    for dx, ln in ((-40, 34), (-14, 44), (12, 42), (38, 30)):
        td.line([(cx + dx, cy - 244), (cx + dx + 6, cy - 244 - ln)],
                fill=(232, 186, 122, 220), width=12)
    dog.alpha_composite(tuft.filter(ImageFilter.GaussianBlur(3)))

    # ---- muzzle / cheeks (cream) ----
    paste_soft(dog, soft_blob((W, H), [cx - 165, cy + 78, cx + 165, cy + 235],
                              (250, 232, 202), 26))
    # cheek puffs
    paste_soft(dog, soft_blob((W, H), [cx - 205, cy + 30, cx - 55, cy + 185],
                              (244, 222, 188), 30))
    paste_soft(dog, soft_blob((W, H), [cx + 55, cy + 30, cx + 205, cy + 185],
                              (244, 222, 188), 30))

    # ---- muzzle pad: a soft raised snout below the nose ----
    muzzle = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    md3 = ImageDraw.Draw(muzzle)
    md3.ellipse([cx - 140, cy + 112, cx + 140, cy + 252],
                fill=(248, 230, 198, 255))
    # gentle lower shadow so the snout lifts off the chin
    md3.arc([cx - 132, cy + 118, cx + 132, cy + 250], start=20, end=160,
            fill=(214, 182, 140, 200), width=10)
    dog.alpha_composite(muzzle.filter(ImageFilter.GaussianBlur(6)))
    # philtrum: thin line from the nose down to the smile
    d.line([(cx, cy + 158), (cx, cy + 186)], fill=(150, 100, 70, 220), width=5)

    # ---- neck: cream fur bridging chin and chest (no floating head) ----
    paste_soft(dog, soft_blob((W, H), [cx - 155, cy + 150, cx + 155, cy + 330],
                              (240, 220, 186), 30))

    # ---- fluffy chest (bottom, fills the frame, tucked under the chin) ----
    chest = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    cd = ImageDraw.Draw(chest)
    cd.ellipse([cx - 330, 700, cx + 330, 1120], fill=(240, 220, 186, 255))
    # scalloped fur edge along the top of the chest: irregular soft tufts,
    # kept inside the chest body's width at this height so none float free
    x = cx - 212
    while x < cx + 213:
        r = rng.uniform(16, 28)
        yoff = rng.uniform(-8, 8)
        cd.ellipse([x - r, 728 + yoff, x + r, 780 + yoff],
                   fill=(240, 220, 186, 255))
        x += rng.uniform(26, 44)
    chest = chest.filter(ImageFilter.GaussianBlur(1.6))
    dog.alpha_composite(chest)
    paste_soft(dog, soft_blob((W, H), [cx - 260, 730, cx + 260, 1020],
                              (214, 178, 128), 40))

    # ---- red scarf: cloth wrapped around the neck ----
    # soft shadow of the band on the chest, so the cloth sits on the fur
    paste_soft(dog, soft_blob((W, H), [cx - 290, 852, cx + 290, 922],
                              (120, 40, 30), 20), alpha=120)
    scarf = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(scarf)

    def band_y(x, base):
        # the band sags gently in the middle, rising toward the shoulders
        return base + 24 * (1.0 - ((x - cx) / 300.0) ** 2)

    # band: curved top and bottom edges (cloth, not a ruler)
    top_pts = [(x, band_y(x, 802)) for x in range(cx - 296, cx + 297, 16)]
    bot_pts = [(x, band_y(x, 880)) for x in range(cx - 296, cx + 297, 16)]
    sd.polygon(top_pts + bot_pts[::-1], fill=(198, 52, 48, 255))
    # cloth folds: short curved seams following the sag
    for fx in range(cx - 260, cx + 261, 46):
        sd.line([(fx, band_y(fx, 808)), (fx - 6, band_y(fx, 876))],
                fill=(150, 32, 32, 170), width=9)
    # top edge highlight, following the curve
    hi = [(x, band_y(x, 808)) for x in range(cx - 292, cx + 293, 16)]
    sd.line(hi, fill=(232, 96, 84, 220), width=6, joint="curve")
    # plump knot, right of centre: two lobes pinched in the middle
    sd.ellipse([cx + 138, 806, cx + 256, 888], fill=(178, 42, 40, 255))
    sd.ellipse([cx + 168, 816, cx + 204, 856], fill=(222, 88, 76, 255))
    sd.arc([cx + 150, 836, cx + 244, 892], start=20, end=160,
           fill=(140, 30, 30, 180), width=5)
    sd.line([(cx + 197, 812), (cx + 197, 882)], fill=(140, 30, 30, 200),
            width=6)
    sd.arc([cx + 150, 800, cx + 244, 890], start=200, end=340,
           fill=(238, 110, 96, 220), width=6)
    # hanging tail with a swallowtail notch and a wavy edge
    sd.polygon([(cx + 182, 878), (cx + 246, 878), (cx + 272, 952),
                (cx + 250, 982), (cx + 228, 954), (cx + 204, 980),
                (cx + 184, 948)], fill=(186, 46, 44, 255))
    sd.line([(cx + 214, 886), (cx + 232, 962)], fill=(150, 32, 32, 170),
            width=6)
    dog.alpha_composite(scarf.filter(ImageFilter.GaussianBlur(0.6)))

    # ---- eyes (big, glossy, the charm) ----
    for side in (-1, 1):
        ex = cx + side * 118
        ey = cy - 42
        # socket shadow
        paste_soft(dog, soft_blob((W, H), [ex - 78, ey - 72, ex + 78, ey + 66],
                                  (190, 134, 70), 22))
        # eyeball
        d.ellipse([ex - 58, ey - 58, ex + 58, ey + 58], fill=(44, 28, 16, 255))
        # iris ring
        d.ellipse([ex - 46, ey - 46, ex + 46, ey + 46], outline=(122, 78, 38, 255),
                  width=7)
        # pupil
        d.ellipse([ex - 27, ey - 27, ex + 27, ey + 27], fill=(12, 7, 4, 255))
        # catchlights: big upper-left + small lower-right
        d.ellipse([ex - 34, ey - 38, ex - 6, ey - 10], fill=(255, 255, 255, 255))
        d.ellipse([ex + 12, ey + 16, ex + 30, ey + 34], fill=(255, 255, 255, 235))
        # upper eyelid line
        d.arc([ex - 62, ey - 62, ex + 62, ey + 62], start=200, end=340,
              fill=(120, 78, 36, 255), width=7)
    # eyebrow patches (light, above eyes)
    paste_soft(dog, soft_blob((W, H), [cx - 178, cy - 138, cx - 62, cy - 84],
                              (240, 200, 140), 18))
    paste_soft(dog, soft_blob((W, H), [cx + 62, cy - 138, cx + 178, cy - 84],
                              (240, 200, 140), 18))

    # ---- nose (big, wet, shiny) ----
    nose = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    nd = ImageDraw.Draw(nose)
    nd.polygon([(cx - 62, cy + 96), (cx + 62, cy + 96), (cx + 34, cy + 158),
                (cx - 34, cy + 158)], fill=(28, 16, 12, 255))
    nd.ellipse([cx - 62, cy + 88, cx + 62, cy + 128], fill=(28, 16, 12, 255))
    nose = nose.filter(ImageFilter.GaussianBlur(1.0))
    dog.alpha_composite(nose)
    # nose shine: one clear highlight, one faint
    d.ellipse([cx - 40, cy + 96, cx - 8, cy + 118], fill=(255, 255, 255, 240))
    d.ellipse([cx + 10, cy + 108, cx + 24, cy + 120], fill=(255, 255, 255, 110))
    # nostrils
    d.ellipse([cx - 46, cy + 128, cx - 24, cy + 146], fill=(8, 4, 3, 255))
    d.ellipse([cx + 24, cy + 128, cx + 46, cy + 146], fill=(8, 4, 3, 255))

    # ---- mouth: gentle smile + tiny tongue ----
    d.arc([cx - 58, cy + 150, cx + 58, cy + 218], start=15, end=165,
          fill=(96, 58, 30, 255), width=6)
    tongue = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    td2 = ImageDraw.Draw(tongue)
    td2.ellipse([cx - 26, cy + 178, cx + 26, cy + 226], fill=(238, 130, 138, 255))
    td2.line([(cx, cy + 182), (cx, cy + 222)], fill=(206, 96, 104, 255), width=4)
    dog.alpha_composite(tongue.filter(ImageFilter.GaussianBlur(0.8)))

    # ---- blush ----
    paste_soft(dog, soft_blob((W, H), [cx - 218, cy + 96, cx - 128, cy + 156],
                              (244, 150, 130), 20), alpha=150)
    paste_soft(dog, soft_blob((W, H), [cx + 128, cy + 96, cx + 218, cy + 156],
                              (244, 150, 130), 20), alpha=150)

    # ---- fur texture strokes, clipped to the head ----
    mask = Image.new("L", (W, H), 0)
    md = ImageDraw.Draw(mask)
    md.polygon(head_points(cx, cy), fill=255)
    strokes = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd2 = ImageDraw.Draw(strokes)
    base = np.array([214, 160, 92], dtype=float)
    for _ in range(1700):
        x = rng.uniform(cx - 262, cx + 262)
        y = rng.uniform(cy - 246, cy + 246)
        if ((x - cx) / 292) ** 2 + ((y - cy) / 252) ** 2 > 0.92:
            continue
        # keep the cream muzzle clean: no scratch strokes there
        if ((x - cx) / 175) ** 2 + ((y - (cy + 150)) / 90) ** 2 < 1.0:
            continue
        # fur flows outward from the head centre
        ang = math.atan2(y - cy, x - cx) + rng.uniform(-0.35, 0.35)
        ln = rng.uniform(6, 14)
        dx, dy = math.cos(ang) * ln, math.sin(ang) * ln
        jit = rng.uniform(-22, 26)
        col = tuple(int(max(0, min(255, base[i] + jit))) for i in range(3))
        sd2.line([(x, y), (x + dx, y + dy)], fill=col + (rng.randint(45, 90),),
                 width=2)
    strokes.putalpha(Image.composite(strokes.split()[3], Image.new("L", (W, H), 0), mask))
    dog.alpha_composite(strokes)

    # chest fur strokes (downward)
    cstrokes = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    cd2 = ImageDraw.Draw(cstrokes)
    for _ in range(900):
        x = rng.uniform(cx - 310, cx + 310)
        y = rng.uniform(730, 1020)
        if ((x - cx) / 330) ** 2 + ((y - 910) / 210) ** 2 > 1.0:
            continue
        ln = rng.uniform(10, 22)
        jit = rng.uniform(-18, 22)
        col = tuple(int(max(0, min(255, v + jit))) for v in (240, 220, 186))
        cd2.line([(x, y), (x + rng.uniform(-4, 4), y + ln)],
                 fill=col + (rng.randint(50, 95),), width=2)
    dog.alpha_composite(cstrokes)

    # warm rim light along the top-left of the head
    rim2 = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    rd = ImageDraw.Draw(rim2)
    rd.arc([cx - 272, cy - 256, cx + 272, cy + 256], start=150, end=290,
           fill=(255, 226, 170, 200), width=10)
    dog.alpha_composite(rim2.filter(ImageFilter.GaussianBlur(4)))

    # gentle head tilt: -7 degrees around the head centre
    return dog.rotate(-7, resample=Image.BICUBIC, center=(cx, cy))


# ---------------------------------------------------------------- compose
def main():
    bg = make_background()
    dog = make_dog()
    bg.alpha_composite(dog)

    # soft vignette
    vig = Image.new("L", (W, H), 0)
    vd = ImageDraw.Draw(vig)
    vd.ellipse([-140, -140, W + 140, H + 140], fill=255)
    vig = vig.filter(ImageFilter.GaussianBlur(120))
    dark = Image.new("RGBA", (W, H), (60, 30, 10, 255))
    dark.putalpha(Image.eval(vig, lambda v: 255 - v).point(lambda v: v // 4))
    bg.alpha_composite(dark)

    img = bg.convert("RGB")
    os.makedirs(os.path.dirname(OUT) or ".", exist_ok=True)
    img.save(OUT, "PNG", optimize=True)
    print("wrote", OUT, img.size,
          os.path.getsize(OUT), "bytes")


if __name__ == "__main__":
    main()
