#!/usr/bin/env python3
"""One Image: The Fridge at 3 A.M. — deterministic Pillow drawing.

Draws the inside of an open fridge at 3 a.m. where the food is living its
secret night life: a wedge-bitten cake pretending nothing happened, three
pickles deep in a poker game, the milk carton standing guard, a pizza box
two slices short, and a cat silhouette stalking the glow. Everything is
drawn at 2048x2048 and downscaled to 1024x1024 with LANCZOS. No randomness:
two runs produce byte-identical PNGs.
"""
import math
import os

from PIL import Image, ImageDraw

SS = 2048  # supersampled canvas
OUT = "/output/entry.png"


# ---------------------------------------------------------------- helpers
def ellipse(d, box, **kw):
    d.ellipse(box, **kw)


def rounded(d, box, r, **kw):
    d.rounded_rectangle(box, radius=r, **kw)


def polygon(d, pts, **kw):
    d.polygon(pts, **kw)


def glow_pass(base, cx, cy, r0, r1, color, steps=36):
    """Deterministic soft radial glow: alpha-faded ellipses on an RGBA
    overlay, composited additively-onto the base image (lightens)."""
    overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    for i in range(steps):
        t = i / (steps - 1)
        r = r0 + (r1 - r0) * t
        a = int(150 * (1.0 - t) ** 1.5)
        od.ellipse([cx - r, cy - r, cx + r, cy + r],
                   fill=(color[0], color[1], color[2], a))
    return Image.alpha_composite(base.convert("RGBA"), overlay).convert("RGB")


def eye(d, cx, cy, w, h, look_dx=0, look_dy=0):
    """White eye with a pupil offset toward look_dx/dy."""
    ellipse(d, [cx - w, cy - h, cx + w, cy + h], fill="#ffffff")
    pr = min(w, h) * 0.55
    ellipse(d,
            [cx + look_dx - pr, cy + look_dy - pr,
             cx + look_dx + pr, cy + look_dy + pr],
            fill="#1c1c24")
    hl = pr * 0.35
    ellipse(d, [cx + look_dx - pr * 0.3, cy + look_dy - pr * 0.55,
                cx + look_dx - pr * 0.3 + hl, cy + look_dy - pr * 0.55 + hl],
            fill="#ffffff")


# ---------------------------------------------------------------- scene
img = Image.new("RGB", (SS, SS), "#0a0f1e")
d = ImageDraw.Draw(img)

# dark kitchen: wall / floor split
d.rectangle([0, 0, SS, 1690], fill="#0a0f1e")
d.rectangle([0, 1690, SS, SS], fill="#11182b")

# faint wall tiles
for gx in range(0, SS, 170):
    d.line([gx, 60, gx, 1680], fill="#0e1526", width=3)
for gy in range(120, 1690, 170):
    d.line([0, gy, SS, gy], fill="#0e1526", width=3)

# wall clock reading 3:00
clock_c, clock_r = (330, 430), 120
ellipse(d, [clock_c[0] - clock_r, clock_c[1] - clock_r,
            clock_c[0] + clock_r, clock_c[1] + clock_r], fill="#1a2338")
ellipse(d, [clock_c[0] - clock_r + 14, clock_c[1] - clock_r + 14,
            clock_c[0] + clock_r - 14, clock_c[1] + clock_r - 14],
        fill="#25304d")
for ang in range(0, 360, 90):
    a = math.radians(ang)
    x1 = clock_c[0] + math.sin(a) * (clock_r - 34)
    y1 = clock_c[1] - math.cos(a) * (clock_r - 34)
    x2 = clock_c[0] + math.sin(a) * (clock_r - 50)
    y2 = clock_c[1] - math.cos(a) * (clock_r - 50)
    d.line([x1, y1, x2, y2], fill="#8fa3c8", width=8)
# minute hand up (12), hour hand right (3)
d.line([clock_c[0], clock_c[1], clock_c[0], clock_c[1] - 66],
       fill="#dfe8f8", width=10)
d.line([clock_c[0], clock_c[1], clock_c[0] + 52, clock_c[1]],
       fill="#dfe8f8", width=12)
ellipse(d, [clock_c[0] - 8, clock_c[1] - 8, clock_c[0] + 8, clock_c[1] + 8],
        fill="#dfe8f8")

# counter silhouette far left
rounded(d, [0, 1450, 420, 1530], 18, fill="#1a2237")
d.rectangle([0, 1530, 420, 1690], fill="#141c31")
rounded(d, [60, 1290, 200, 1450], 16, fill="#202a44")  # kettle-ish block

# warm light spilling out of the fridge onto the floor (drawn first, under)
img = glow_pass(img, 1180, 1700, 0, 560, (255, 214, 130))
img = glow_pass(img, 1450, 900, 60, 760, (255, 226, 160))
d = ImageDraw.Draw(img)

# ---------------- fridge cabinet (door open toward the light) -----------
# swung-open door panel on the left, inner face lit by the glow
polygon(d, [(700, 330), (1150, 300), (1150, 1700), (700, 1730)],
        fill="#c7cedb")
d.polygon([(760, 400), (1100, 370), (1100, 1630), (760, 1660)],
          fill="#b3bccb")
# door shelves
for sy in (640, 960, 1280):
    rounded(d, [790, sy, 1080, sy + 46], 12, fill="#9fabc0")
# jar of pickles alone on the middle door shelf (the lonely pickle)
jar_x, jar_y = 880, 960 - 170
rounded(d, [jar_x - 90, jar_y, jar_x + 90, jar_y + 160], 20, fill="#3e6e3a")
rounded(d, [jar_x - 90, jar_y, jar_x + 90, jar_y + 34], 20, fill="#2a4d28")
for px, pw in ((-46, 44), (2, 50)):
    ellipse(d, [jar_x + px, jar_y + 70, jar_x + px + pw, jar_y + 140],
            fill="#6f9a52")
# ketchup bottle silhouette on the top door shelf
rounded(d, [880, 640 - 150, 950, 640 - 10], 14, fill="#8c2f36")
d.rectangle([903, 640 - 190, 927, 640 - 148], fill="#8c2f36")

# cabinet body
rounded(d, [1130, 280, 1830, 1720], 30, fill="#dde3ec")
# freezer divider strip
d.rectangle([1130, 300, 1830, 330], fill="#c3cbd9")
# interior cavity
rounded(d, [1180, 340, 1780, 1660], 24, fill="#ffdf9e")
# inner shading: darker toward the cavity edges (deterministic loop)
for i in range(24):
    t = i / 23
    a = int(90 * (1 - t))
    col = (255 - a, 223 - a, 158 - a)
    d.rounded_rectangle([1180 + i * 1.5, 340 + i * 1.5,
                         1780 - i * 1.5, 1660 - i * 1.5],
                        radius=24, outline=col, width=2)
# bulb at the top of the cavity with a strong glow
img = glow_pass(img, 1480, 400, 20, 330, (255, 244, 200), steps=26)
d = ImageDraw.Draw(img)
ellipse(d, [1440, 372, 1520, 428], fill="#fff6d8")
d.rectangle([1455, 355, 1505, 375], fill="#c9b98a")

# glass shelves
for sy in (760, 1090, 1400):
    d.rectangle([1180, sy, 1780, sy + 16], fill="#eadfb9")
    d.rectangle([1180, sy + 16, 1780, sy + 22], fill="#d8c793")

# ---------------- contents ---------------------------------------------
# TOP SHELF: the touched cake pretending it was never touched
cake_cx, cake_cy, cake_r = 1400, 660, 150
ellipse(d, [cake_cx - cake_r, cake_cy - cake_r * 0.62,
            cake_cx + cake_r, cake_cy + cake_r * 0.62], fill="#f6a8c5")
ellipse(d, [cake_cx - cake_r, cake_cy - cake_r * 0.62,
            cake_cx + cake_r, cake_cy + cake_r * 0.34], fill="#fde3ee")
# a big chunk bitten out of the top-right rim (interior-colored bite)
bite_cx, bite_cy = cake_cx + cake_r - 55, cake_cy - cake_r * 0.42
ellipse(d, [bite_cx - 92, bite_cy - 92, bite_cx + 92, bite_cy + 92],
        fill="#ffdf9e")
# bite-mark scallops around the chunk
for bx, by, br in ((bite_cx - 60, bite_cy + 60, 26),
                   (bite_cx + 58, bite_cy - 58, 22),
                   (bite_cx + 62, bite_cy + 34, 18)):
    ellipse(d, [bx - br, by - br, bx + br, by + br], fill="#ffdf9e")
# crumbs near the bite
for crumb in ((1590, 500, 16), (1625, 545, 12), (1565, 470, 11)):
    ellipse(d, [crumb[0] - crumb[2], crumb[1] - crumb[2],
                crumb[0] + crumb[2], crumb[1] + crumb[2]], fill="#f2b9d0")
# sprinkles
for sx, sy in ((1330, 590), (1370, 560), (1430, 575), (1470, 605),
               (1300, 630), (1480, 545)):
    d.rectangle([sx, sy, sx + 16, sy + 7], fill="#7f5fb0")
# innocent side-glancing eyes + straight mouth (shifted left of the bite)
eye(d, cake_cx - 58, cake_cy - 30, 26, 30, look_dx=10, look_dy=6)
eye(d, cake_cx + 8, cake_cy - 30, 26, 30, look_dx=10, look_dy=6)
d.line([cake_cx - 38, cake_cy + 52, cake_cx + 14, cake_cy + 52],
       fill="#a8476e", width=8)
# cherry on top, leaning like nothing happened
ellipse(d, [cake_cx - 60, cake_cy - cake_r * 0.62 - 44,
            cake_cx - 24, cake_cy - cake_r * 0.62 - 8], fill="#c22e54")
d.line([cake_cx - 42, cake_cy - cake_r * 0.62 - 44,
        cake_cx - 28, cake_cy - cake_r * 0.62 - 84], fill="#4a7a3a", width=7)

# MIDDLE SHELF: the pickles' poker game
pickle_y = 1045
pots = [(1320, -14), (1480, 0), (1630, 12)]
for i, (px, tilt) in enumerate(pots):
    body_box = [px - 44, pickle_y - 155, px + 44, pickle_y + 30]
    ellipse(d, body_box, fill="#5d8a3f")
    ellipse(d, [px - 28, pickle_y - 148, px + 28, pickle_y - 105],
            fill="#79a95a")
    # bumpy pickle texture: speckles down the body
    for bx, by in ((-20, -60), (8, -40), (-6, -18), (20, -2), (-24, -2)):
        ellipse(d, [px + bx, pickle_y + by, px + bx + 10, pickle_y + by + 8],
                fill="#48702e")
    eye(d, px - 16, pickle_y - 92, 11, 13, look_dx=4, look_dy=2)
    eye(d, px + 16, pickle_y - 92, 11, 13, look_dx=4, look_dy=2)
    # tiny arms holding cards
    d.line([px + 44, pickle_y - 60, px + 76, pickle_y - 90 + tilt],
           fill="#5d8a3f", width=12)
# the cards fanned on the shelf between them
cards = [(1408, -18), (1448, -6), (1488, 6), (1528, 16)]
for i, (cx, lift) in enumerate(cards):
    polygon(d, [(cx, pickle_y + 18 + lift),
                (cx + 56, pickle_y + 4 + lift),
                (cx + 66, pickle_y + 44 + lift),
                (cx + 10, pickle_y + 58 + lift)], fill="#f7f4ea")
    # small red heart pip on each card
    hx, hy = cx + 34, pickle_y + 32 + lift
    ellipse(d, [hx - 10, hy - 10, hx, hy], fill="#c23b3b")
    ellipse(d, [hx, hy - 10, hx + 10, hy], fill="#c23b3b")
    polygon(d, [(hx - 10, hy - 3), (hx + 10, hy - 3),
                (hx, hy + 12)], fill="#c23b3b")
# poker chips stack
for ci in range(4):
    ellipse(d, [1690, 1040 - ci * 12 - 14, 1750, 1040 - ci * 12 + 14],
            fill="#d9d2c0" if ci % 2 else "#b64a4a")

# LOWER SHELF: pizza box, two slices gone, and the milk standing guard
pizza_cx, pizza_cy = 1345, 1310
rounded(d, [pizza_cx - 200, pizza_cy - 120, pizza_cx + 160, pizza_cy + 100],
        16, fill="#c98d4e")
rounded(d, [pizza_cx - 186, pizza_cy - 108, pizza_cx + 146, pizza_cy + 88],
        12, fill="#e8b877")
ellipse(d, [pizza_cx - 160, pizza_cy - 90, pizza_cx + 110, pizza_cy + 70],
        fill="#f0c268")
# two missing slices: wedge notches in crust color of the box interior
polygon(d, [(pizza_cx - 25, pizza_cy - 10), (pizza_cx + 60, pizza_cy - 120),
            (pizza_cx + 95, pizza_cy - 30)], fill="#e8b877")
polygon(d, [(pizza_cx - 40, pizza_cy + 10), (pizza_cx + 40, pizza_cy + 110),
            (pizza_cx - 90, pizza_cy + 90)], fill="#e8b877")
# pepperoni on the remaining slices
for pr, prc in ((-120, -55), (-60, 20), (-130, 35), (-40, -70)):
    ellipse(d, [pizza_cx + pr - 18, pizza_cy + prc - 18,
                pizza_cx + pr + 18, pizza_cy + prc + 18], fill="#b5443c")
# steam curling off it (deterministic arcs)
for s_i, s_x in enumerate((1330, 1390)):
    d.arc([s_x, 1130, s_x + 60, 1210], start=270 + s_i * 20,
          end=450 + s_i * 20, fill="#ffe9b8", width=8)

milk_x, milk_y = 1620, 1340
# milk carton: body, gable roof, determined eyes
rounded(d, [milk_x - 85, milk_y - 110, milk_x + 85, milk_y + 90], 12,
        fill="#f5f7fa")
polygon(d, [(milk_x - 85, milk_y - 110), (milk_x - 60, milk_y - 190),
            (milk_x + 60, milk_y - 190), (milk_x + 85, milk_y - 110)],
        fill="#3e6fb0")
d.rectangle([milk_x - 22, milk_y - 196, milk_x + 22, milk_y - 170],
            fill="#3e6fb0")
d.rectangle([milk_x - 60, milk_y - 40, milk_x + 60, milk_y + 20],
            fill="#dfe8f5")
# guard eyes scanning the dark kitchen to the left
eye(d, milk_x - 30, milk_y - 62, 16, 19, look_dx=-7, look_dy=0)
eye(d, milk_x + 30, milk_y - 62, 16, 19, look_dx=-7, look_dy=0)
d.line([milk_x - 18, milk_y - 18, milk_x + 18, milk_y - 18],
       fill="#3e6fb0", width=6)
# tiny sentry shadow under the carton
ellipse(d, [milk_x - 95, milk_y + 76, milk_x + 95, milk_y + 104],
        fill="#d9b470")

# BOTTOM OF CAVITY: cat silhouette stalking the glow
cat_y = 1590
ellipse(d, [1240, cat_y, 1560, cat_y + 66], fill="#0c0f16")  # body
ellipse(d, [1500, cat_y - 66, 1630, cat_y + 6], fill="#0c0f16")  # head
polygon(d, [(1516, cat_y - 62), (1530, cat_y - 108), (1556, cat_y - 66)],
        fill="#0c0f16")  # ear
polygon(d, [(1568, cat_y - 66), (1592, cat_y - 104), (1604, cat_y - 60)],
        fill="#0c0f16")  # ear
d.line([1245, cat_y + 30, 1180, cat_y + 8], fill="#0c0f16", width=14)  # tail
# glowing eyes looking up at the bulb
ellipse(d, [1532, cat_y - 40, 1556, cat_y - 22], fill="#f4d34f")
ellipse(d, [1576, cat_y - 40, 1600, cat_y - 22], fill="#f4d34f")
ellipse(d, [1540, cat_y - 36, 1548, cat_y - 28], fill="#141414")
ellipse(d, [1584, cat_y - 36, 1592, cat_y - 28], fill="#141414")
# whiskers
d.line([1604, cat_y - 30, 1648, cat_y - 38], fill="#3a4356", width=4)
d.line([1604, cat_y - 24, 1648, cat_y - 16], fill="#3a4356", width=4)

# ---------------- render + determinism ---------------------------------
os.makedirs("/output", exist_ok=True)
out = img.resize((1024, 1024), Image.LANCZOS)
out.save(OUT, "PNG", optimize=True)
print("wrote", OUT, os.path.getsize(OUT), "bytes")
