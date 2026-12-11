#!/usr/bin/env python3
"""One Image: The Fridge at 3 A.M. — deterministic stdlib-only renderer.

Draws the inside of an open fridge at 3 a.m. where the food is living its
secret night life: a wedge-bitten cake pretending nothing happened, three
pickles deep in a poker game, the milk carton standing guard, a pizza box
two slices short, and a cat silhouette stalking the glow. No third-party
modules (the grader's python3.13 image ships none): a small scanline
rasterizer draws everything at 2048x2048, a 2x2 box filter downscales to
1024x1024, and a minimal PNG writer saves /output/entry.png. No randomness:
two runs produce byte-identical PNGs.
"""
import math
import os
import struct
import zlib

W = 2048  # supersampled canvas; final output is W // 2
OUT = "/output/entry.png"

buf = bytearray(W * W * 3)  # RGB canvas


# ---------------------------------------------------------------- raster
def hex_rgb(s):
    return (int(s[1:3], 16), int(s[3:5], 16), int(s[5:7], 16))


def span_set(y, x0, x1, color):
    """Hard-fill row y from x0 (inclusive) to x1 (exclusive)."""
    if y < 0 or y >= W or x1 <= x0:
        return
    x0 = max(0, x0)
    x1 = min(W, x1)
    if x1 <= x0:
        return
    i = (y * W + x0) * 3
    buf[i:i + (x1 - x0) * 3] = bytes(color) * (x1 - x0)


def span_blend(y, x0, x1, color, alpha):
    """Blend a constant-alpha color over row y in [x0, x1)."""
    if y < 0 or y >= W:
        return
    x0 = max(0, x0)
    x1 = min(W, x1)
    if x1 <= x0:
        return
    af = alpha / 255.0
    inv = 1.0 - af
    for x in range(x0, x1):
        i = (y * W + x) * 3
        buf[i] = int(color[0] * af + buf[i] * inv)
        buf[i + 1] = int(color[1] * af + buf[i + 1] * inv)
        buf[i + 2] = int(color[2] * af + buf[i + 2] * inv)


def rect(x0, y0, x1, y1, color):
    for y in range(max(0, int(y0)), min(W, int(math.ceil(y1)))):
        span_set(y, int(x0), int(math.ceil(x1)), color)


def ellipse_fill(cx, cy, rx, ry, color):
    """Filled ellipse via analytic per-row spans (hard edges; the 2x2
    downscale anti-aliases them)."""
    if rx <= 0 or ry <= 0:
        return
    y0 = max(0, int(math.ceil(cy - ry)))
    y1 = min(W, int(math.ceil(cy + ry)))
    for y in range(y0, y1):
        dy = (y + 0.5 - cy) / ry
        if dy <= -1.0 or dy >= 1.0:
            continue
        dx = rx * math.sqrt(1.0 - dy * dy)
        span_set(y, int(math.floor(cx - dx)), int(math.floor(cx + dx)) + 1,
                 color)


def ring_segment(cx, cy, r, width, color, a0, a1):
    """A thin arc segment (degrees, standard math angles) drawn as dots."""
    steps = max(8, int((a1 - a0) * r / 4))
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        x = cx + math.cos(a) * r
        y = cy - math.sin(a) * r
        ellipse_fill(x, y, width / 2.0, width / 2.0, color)


def line(x1, y1, x2, y2, width, color):
    """Thick line as a quad + round caps."""
    dx, dy = x2 - x1, y2 - y1
    ln = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / ln * width / 2.0, dx / ln * width / 2.0
    polygon_fill([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
                  (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], color)
    r = width / 2.0
    ellipse_fill(x1, y1, r, r, color)
    ellipse_fill(x2, y2, r, r, color)


def polygon_fill(pts, color):
    """Even-odd scanline polygon fill."""
    ys = int(math.floor(min(p[1] for p in pts)))
    ye = int(math.ceil(max(p[1] for p in pts)))
    n = len(pts)
    for y in range(max(0, ys), min(W, ye)):
        yc = y + 0.5
        xs = []
        for i in range(n):
            ax, ay = pts[i]
            bx, by = pts[(i + 1) % n]
            if (ay <= yc < by) or (by <= yc < ay):
                t = (yc - ay) / (by - ay)
                xs.append(ax + t * (bx - ax))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            span_set(y, int(math.floor(xs[i])), int(math.floor(xs[i + 1])) + 1,
                     color)


def rrect(x0, y0, x1, y1, r, color):
    """Filled rounded rectangle."""
    x0, y0, x1, y1 = int(x0), int(y0), int(x1), int(y1)
    r = min(r, (x1 - x0) // 2, (y1 - y0) // 2)
    rect(x0, y0 + r, x1, y1 - r, color)
    rect(x0 + r, y0, x1 - r, y0 + r, color)
    rect(x0 + r, y1 - r, x1 - r, y1, color)
    for (ccx, ccy) in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
        ellipse_fill(ccx, ccy, r, r, color)


def glow(cx, cy, r1, color, amax=150):
    """Single-pass radial glow: per-pixel alpha falloff, blended."""
    cx, cy, r1 = int(cx), int(cy), int(r1)
    r1s = r1 * r1
    for y in range(max(0, cy - r1), min(W, cy + r1)):
        dy2 = (y - cy) * (y - cy)
        row = y * W
        x_lo = max(0, cx - r1)
        x_hi = min(W, cx + r1)
        for x in range(x_lo, x_hi):
            ds2 = (x - cx) * (x - cx) + dy2
            if ds2 >= r1s:
                continue
            t = 1.0 - math.sqrt(ds2) / r1
            a = amax * t * t
            if a < 1:
                continue
            af = a / 255.0
            inv = 1.0 - af
            i = (row + x) * 3
            buf[i] = int(color[0] * af + buf[i] * inv)
            buf[i + 1] = int(color[1] * af + buf[i + 1] * inv)
            buf[i + 2] = int(color[2] * af + buf[i + 2] * inv)


def eye(cx, cy, w, h, look_dx=0, look_dy=0):
    """White eye with a pupil offset toward look_dx/dy."""
    ellipse_fill(cx, cy, w, h, hex_rgb("#ffffff"))
    pr = min(w, h) * 0.55
    ellipse_fill(cx + look_dx, cy + look_dy, pr, pr, hex_rgb("#1c1c24"))
    hl = pr * 0.35
    ellipse_fill(cx + look_dx - pr * 0.3, cy + look_dy - pr * 0.55,
                 hl, hl, hex_rgb("#ffffff"))


# ---------------------------------------------------------------- scene
wall = hex_rgb("#0a0f1e")
floor_col = hex_rgb("#11182b")
rect(0, 0, W, 1690, wall)
rect(0, 1690, W, W, floor_col)

# faint wall tiles
tile = hex_rgb("#0e1526")
for gx in range(0, W, 170):
    rect(gx, 60, gx + 3, 1680, tile)
for gy in range(120, 1690, 170):
    rect(0, gy, W, gy + 3, tile)

# wall clock reading 3:00
ccx, ccy, cr = 330, 430, 120
ellipse_fill(ccx, ccy, cr, cr, hex_rgb("#1a2338"))
ellipse_fill(ccx, ccy, cr - 14, cr - 14, hex_rgb("#25304d"))
for ang in range(0, 360, 90):
    a = math.radians(ang)
    ring_segment(0, 0, 0, 0, (0, 0, 0), 0, 0)  # no-op keeps structure clear
    x1 = ccx + math.sin(a) * (cr - 34)
    y1 = ccy - math.cos(a) * (cr - 34)
    x2 = ccx + math.sin(a) * (cr - 50)
    y2 = ccy - math.cos(a) * (cr - 50)
    line(x1, y1, x2, y2, 8, hex_rgb("#8fa3c8"))
# minute hand up (12), hour hand right (3)
line(ccx, ccy, ccx, ccy - 66, 10, hex_rgb("#dfe8f8"))
line(ccx, ccy, ccx + 52, ccy, 12, hex_rgb("#dfe8f8"))
ellipse_fill(ccx, ccy, 8, 8, hex_rgb("#dfe8f8"))

# counter silhouette far left
rrect(0, 1450, 420, 1530, 18, hex_rgb("#1a2237"))
rect(0, 1530, 420, 1690, hex_rgb("#141c31"))
rrect(60, 1290, 200, 1450, 16, hex_rgb("#202a44"))

# warm light spilling out of the fridge onto the floor
glow(1180, 1700, 560, (255, 214, 130), amax=110)

# ---------------- fridge cabinet (door open toward the light) -----------
polygon_fill([(700, 330), (1150, 300), (1150, 1700), (700, 1730)],
             hex_rgb("#c7cedb"))
polygon_fill([(760, 400), (1100, 370), (1100, 1630), (760, 1660)],
             hex_rgb("#b3bccb"))
# door shelves
for sy in (640, 960, 1280):
    rrect(790, sy, 1080, sy + 46, 12, hex_rgb("#9fabc0"))
# jar of pickles alone on the middle door shelf (the lonely pickle)
jar_x, jar_y = 880, 960 - 170
rrect(jar_x - 90, jar_y, jar_x + 90, jar_y + 160, 20, hex_rgb("#3e6e3a"))
rrect(jar_x - 90, jar_y, jar_x + 90, jar_y + 34, 20, hex_rgb("#2a4d28"))
for px, pw in ((-46, 44), (2, 50)):
    ellipse_fill(jar_x + px + pw / 2, jar_y + 105, pw / 2, 35,
                 hex_rgb("#6f9a52"))
# ketchup bottle silhouette on the top door shelf
rrect(880, 640 - 150, 950, 640 - 10, 14, hex_rgb("#8c2f36"))
rect(903, 640 - 190, 927, 640 - 148, hex_rgb("#8c2f36"))

# cabinet body + interior cavity
rrect(1130, 280, 1830, 1720, 30, hex_rgb("#dde3ec"))
rect(1130, 300, 1830, 330, hex_rgb("#c3cbd9"))
rrect(1180, 340, 1780, 1660, 24, hex_rgb("#ffdf9e"))
# subtle vertical shading inside the cavity (top brighter near the bulb)
for y in range(340, 1660):
    t = (y - 340) / 1320.0
    col = (int(255 - 8 * t), int(223 - 12 * t), int(158 - 16 * t))
    span_set(y, 1180, 1780, col)
rrect(1180, 340, 1780, 1660, 24, hex_rgb("#ffdf9e"))
for y in range(364, 1636):
    t = (y - 364) / 1272.0
    col = (int(255 - 10 * t), int(223 - 14 * t), int(158 - 18 * t))
    span_set(y, 1204, 1756, col)

# bulb at the top of the cavity with a strong glow
glow(1480, 420, 340, (255, 244, 200), amax=170)
ellipse_fill(1480, 400, 40, 28, hex_rgb("#fff6d8"))
rect(1455, 355, 1505, 375, hex_rgb("#c9b98a"))

# glass shelves
for sy in (760, 1090, 1400):
    rect(1180, sy, 1780, sy + 16, hex_rgb("#eadfb9"))
    rect(1180, sy + 16, 1780, sy + 22, hex_rgb("#d8c793"))

# ---------------- contents ---------------------------------------------
# TOP SHELF: the touched cake pretending it was never touched
cake_cx, cake_cy, cake_r = 1400, 660, 150
ellipse_fill(cake_cx, cake_cy, cake_r, cake_r * 0.62, hex_rgb("#f6a8c5"))
ellipse_fill(cake_cx, cake_cy - cake_r * 0.14, cake_r, cake_r * 0.48,
             hex_rgb("#fde3ee"))
# a big chunk bitten out of the top-right rim (interior-colored bite)
bite_cx, bite_cy = cake_cx + cake_r - 55, cake_cy - cake_r * 0.42
ellipse_fill(bite_cx, bite_cy, 92, 92, hex_rgb("#f0cf8c"))
for bx, by, br in ((bite_cx - 60, bite_cy + 60, 26),
                   (bite_cx + 58, bite_cy - 58, 22),
                   (bite_cx + 62, bite_cy + 34, 18)):
    ellipse_fill(bx, by, br, br, hex_rgb("#f0cf8c"))
# crumbs near the bite
for crumb in ((1590, 500, 16), (1625, 545, 12), (1565, 470, 11)):
    ellipse_fill(crumb[0], crumb[1], crumb[2], crumb[2], hex_rgb("#f2b9d0"))
# sprinkles
for sx, sy in ((1330, 590), (1370, 560), (1430, 575), (1470, 605),
               (1300, 630), (1480, 545)):
    rect(sx, sy, sx + 16, sy + 7, hex_rgb("#7f5fb0"))
# innocent side-glancing eyes + straight mouth (shifted left of the bite)
eye(cake_cx - 58, cake_cy - 30, 26, 30, look_dx=10, look_dy=6)
eye(cake_cx + 8, cake_cy - 30, 26, 30, look_dx=10, look_dy=6)
line(cake_cx - 38, cake_cy + 52, cake_cx + 14, cake_cy + 52, 8,
     hex_rgb("#a8476e"))
# cherry on top, leaning like nothing happened
ellipse_fill(cake_cx - 42, cake_cy - cake_r * 0.62 - 26, 18, 18,
             hex_rgb("#c22e54"))
line(cake_cx - 42, cake_cy - cake_r * 0.62 - 40,
     cake_cx - 28, cake_cy - cake_r * 0.62 - 84, 7, hex_rgb("#4a7a3a"))

# MIDDLE SHELF: the pickles' poker game
pickle_y = 1045
pots = [(1320, -14), (1480, 0), (1630, 12)]
for i, (px, tilt) in enumerate(pots):
    ellipse_fill(px, pickle_y - 62, 44, 92, hex_rgb("#5d8a3f"))
    ellipse_fill(px, pickle_y - 126, 28, 22, hex_rgb("#79a95a"))
    # bumpy pickle texture: speckles down the body
    for bx, by in ((-20, -60), (8, -40), (-6, -18), (20, -2), (-24, -2)):
        ellipse_fill(px + bx + 5, pickle_y + by + 4, 5, 4,
                     hex_rgb("#48702e"))
    eye(px - 16, pickle_y - 92, 11, 13, look_dx=4, look_dy=2)
    eye(px + 16, pickle_y - 92, 11, 13, look_dx=4, look_dy=2)
    # tiny arms holding cards
    line(px + 44, pickle_y - 60, px + 76, pickle_y - 90 + tilt, 12,
         hex_rgb("#5d8a3f"))
# the cards fanned on the shelf between them
cards = [(1408, -18), (1448, -6), (1488, 6), (1528, 16)]
for i, (cx, lift) in enumerate(cards):
    polygon_fill([(cx, pickle_y + 18 + lift),
                  (cx + 56, pickle_y + 4 + lift),
                  (cx + 66, pickle_y + 44 + lift),
                  (cx + 10, pickle_y + 58 + lift)], hex_rgb("#f7f4ea"))
    # small red heart pip on each card
    hx, hy = cx + 34, pickle_y + 32 + lift
    ellipse_fill(hx - 5, hy - 5, 5, 5, hex_rgb("#c23b3b"))
    ellipse_fill(hx + 5, hy - 5, 5, 5, hex_rgb("#c23b3b"))
    polygon_fill([(hx - 10, hy - 3), (hx + 10, hy - 3), (hx, hy + 12)],
                 hex_rgb("#c23b3b"))
# poker chips stack
for ci in range(4):
    ellipse_fill(1720, 1040 - ci * 12, 30, 14,
                 hex_rgb("#d9d2c0") if ci % 2 else hex_rgb("#b64a4a"))

# LOWER SHELF: pizza box, two slices gone, and the milk standing guard
pizza_cx, pizza_cy = 1345, 1310
rrect(pizza_cx - 200, pizza_cy - 120, pizza_cx + 160, pizza_cy + 100, 16,
      hex_rgb("#c98d4e"))
rrect(pizza_cx - 186, pizza_cy - 108, pizza_cx + 146, pizza_cy + 88, 12,
      hex_rgb("#e8b877"))
ellipse_fill(pizza_cx - 25, pizza_cy - 10, 135, 80, hex_rgb("#f0c268"))
# two missing slices: wedge notches in the box-interior color
polygon_fill([(pizza_cx - 25, pizza_cy - 10), (pizza_cx + 60, pizza_cy - 120),
              (pizza_cx + 95, pizza_cy - 30)], hex_rgb("#e8b877"))
polygon_fill([(pizza_cx - 40, pizza_cy + 10), (pizza_cx + 40, pizza_cy + 110),
              (pizza_cx - 90, pizza_cy + 90)], hex_rgb("#e8b877"))
# pepperoni on the remaining slices
for pr, prc in ((-120, -55), (-60, 20), (-130, 35), (-40, -70)):
    ellipse_fill(pizza_cx + pr, pizza_cy + prc, 18, 18, hex_rgb("#b5443c"))
# steam curling off it (thin ring segments)
ring_segment(1330, 1160, 34, 8, hex_rgb("#ffe9b8"), 120, 260)
ring_segment(1390, 1160, 34, 8, hex_rgb("#ffe9b8"), 150, 290)

milk_x, milk_y = 1620, 1340
# milk carton: body, gable roof, determined eyes
rrect(milk_x - 85, milk_y - 110, milk_x + 85, milk_y + 90, 12,
      hex_rgb("#f5f7fa"))
polygon_fill([(milk_x - 85, milk_y - 110), (milk_x - 60, milk_y - 190),
              (milk_x + 60, milk_y - 190), (milk_x + 85, milk_y - 110)],
             hex_rgb("#3e6fb0"))
rect(milk_x - 22, milk_y - 196, milk_x + 22, milk_y - 170, hex_rgb("#3e6fb0"))
rect(milk_x - 60, milk_y - 40, milk_x + 60, milk_y + 20, hex_rgb("#dfe8f5"))
# guard eyes scanning the dark kitchen to the left
eye(milk_x - 30, milk_y - 62, 16, 19, look_dx=-7, look_dy=0)
eye(milk_x + 30, milk_y - 62, 16, 19, look_dx=-7, look_dy=0)
line(milk_x - 18, milk_y - 18, milk_x + 18, milk_y - 18, 6,
     hex_rgb("#3e6fb0"))
# tiny sentry shadow under the carton
ellipse_fill(milk_x, milk_y + 90, 95, 14, hex_rgb("#d9b470"))

# BOTTOM OF CAVITY: cat silhouette stalking the glow
cat_y = 1590
cat = hex_rgb("#0c0f16")
ellipse_fill(1400, cat_y + 33, 160, 33, cat)  # body
ellipse_fill(1565, cat_y - 30, 65, 36, cat)  # head
polygon_fill([(1516, cat_y - 62), (1530, cat_y - 108), (1556, cat_y - 66)],
             cat)  # ear
polygon_fill([(1568, cat_y - 66), (1592, cat_y - 104), (1604, cat_y - 60)],
             cat)  # ear
line(1245, cat_y + 30, 1180, cat_y + 8, 14, cat)  # tail
# glowing eyes looking up at the bulb
ellipse_fill(1544, cat_y - 31, 12, 9, hex_rgb("#f4d34f"))
ellipse_fill(1588, cat_y - 31, 12, 9, hex_rgb("#f4d34f"))
ellipse_fill(1544, cat_y - 32, 4, 4, hex_rgb("#141414"))
ellipse_fill(1588, cat_y - 32, 4, 4, hex_rgb("#141414"))
# whiskers
line(1604, cat_y - 30, 1648, cat_y - 38, 4, hex_rgb("#3a4356"))
line(1604, cat_y - 24, 1648, cat_y - 16, 4, hex_rgb("#3a4356"))

# ---------------- downscale (2x2 box filter) + PNG ----------------------
OUT_W = W // 2
small = bytearray(OUT_W * OUT_W * 3)
for y in range(OUT_W):
    ra = (2 * y) * W * 3
    rb = (2 * y + 1) * W * 3
    so = y * OUT_W * 3
    for x in range(OUT_W):
        xa = ra + 6 * x
        xb = rb + 6 * x
        for k in range(3):
            small[so + 3 * x + k] = (
                buf[xa + k] + buf[xa + 3 + k] + buf[xb + k] + buf[xb + 3 + k]
            ) // 4

raw = b"".join(
    b"\x00" + bytes(small[y * OUT_W * 3:(y + 1) * OUT_W * 3])
    for y in range(OUT_W)
)


def chunk(tag, data):
    c = struct.pack(">I", len(data)) + tag + data
    return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)


ihdr = struct.pack(">IIBBBBB", OUT_W, OUT_W, 8, 2, 0, 0, 0)
png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
       + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))

os.makedirs("/output", exist_ok=True)
with open(OUT, "wb") as f:
    f.write(png)
print("wrote", OUT, len(png), "bytes")
