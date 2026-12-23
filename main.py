#!/usr/bin/env python3
"""The Halo Slipped - a wordless cat crime scene, drawn from scratch.

Pure standard library. Renders at 2x and box-downsamples to a crisp
1024x1024 PNG at /output/entry.png (or $MAKEFUN_OUTPUT_DIR/entry.png).
No caption, no lettering, no speech bubble: the gag is a proudly seated
orange tabby, bowtie straight and halo crooked, one soiled paw raised in
surrender beside the flowerpot and coffee cup it clearly just destroyed.
A trail of paw prints in soil and coffee leads from the mess to the cat.
"""
import math
import os
import struct
import zlib

S = 2                      # supersample factor
W = H = 1024 * S
buf = bytearray(W * H * 3)

INK = (74, 44, 32)         # warm dark-brown outline
CREAM = (255, 243, 214)
ORANGE = (245, 155, 60)
ORANGE_D = (214, 110, 38)
ORANGE_L = (255, 190, 105)
PINK = (244, 140, 150)
TERRA = (196, 92, 58)
TERRA_D = (158, 66, 42)
SOIL = (92, 60, 40)
SOIL_D = (70, 44, 30)
COFFEE = (96, 54, 32)
LEAF = (74, 150, 80)
LEAF_D = (52, 116, 62)
TEAL = (46, 127, 122)
TEAL_D = (34, 100, 97)
RED = (206, 58, 62)
GOLD = (250, 196, 64)
WHITE = (255, 252, 246)


def px(x, y, c):
    x, y = int(x), int(y)
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        buf[i:i + 3] = bytes(c)


def span(y, x0, x1, c):
    y = int(y)
    if not 0 <= y < H:
        return
    x0, x1 = max(0, int(x0)), min(W - 1, int(x1))
    if x1 < x0:
        return
    row = bytes(c) * (x1 - x0 + 1)
    i = (y * W + x0) * 3
    buf[i:i + len(row)] = row


def rect(x, y, w, h, c):
    for yy in range(int(y * S), int((y + h) * S)):
        span(yy, x * S, (x + w) * S, c)


def ellipse(cx, cy, rx, ry, c, rot=0.0):
    cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
    co, si = math.cos(rot), math.sin(rot)
    ext = math.hypot(rx, ry) + 2
    for yy in range(int(cy - ext), int(cy + ext) + 1):
        dy = yy - cy
        # solve the rotated-ellipse quadratic for this scanline
        a = (co / rx) ** 2 + (si / ry) ** 2
        b = 2 * dy * co * si * (1 / rx ** 2 - 1 / ry ** 2)
        cc = dy * dy * ((si / rx) ** 2 + (co / ry) ** 2) - 1
        disc = b * b - 4 * a * cc
        if disc < 0:
            continue
        root = math.sqrt(disc)
        span(yy, cx + (-b - root) / (2 * a), cx + (-b + root) / (2 * a), c)


def disc(cx, cy, r, c):
    ellipse(cx, cy, r, r, c)


def poly(pts, c):
    pts = [(x * S, y * S) for x, y in pts]
    ys = [p[1] for p in pts]
    for yy in range(int(min(ys)), int(max(ys)) + 1):
        nodes = []
        for i in range(len(pts)):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % len(pts)]
            if (y1 <= yy < y2) or (y2 <= yy < y1):
                nodes.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            span(yy, nodes[i], nodes[i + 1], c)


def capsule(x1, y1, x2, y2, r, c):
    x1, y1, x2, y2, r = x1 * S, y1 * S, x2 * S, y2 * S, r * S
    dx, dy = x2 - x1, y2 - y1
    length2 = dx * dx + dy * dy or 1.0
    for yy in range(int(min(y1, y2) - r), int(max(y1, y2) + r) + 1):
        # distance from scanline extremes: sample the row finely enough
        lo = min(x1, x2) - r
        hi = max(x1, x2) + r
        run = None
        xx = lo
        while xx <= hi:
            t = max(0.0, min(1.0, ((xx - x1) * dx + (yy - y1) * dy) / length2))
            d2 = (xx - (x1 + t * dx)) ** 2 + (yy - (y1 + t * dy)) ** 2
            inside = d2 <= r * r
            if inside and run is None:
                run = xx
            if not inside and run is not None:
                span(yy, run, xx - 1, c)
                run = None
            xx += 2
        if run is not None:
            span(yy, run, hi, c)


def curve(pts, r, c, steps=60):
    """Quadratic/cubic Bezier through control points, stroked round."""
    def at(t):
        p = list(pts)
        while len(p) > 1:
            p = [(p[i][0] + (p[i + 1][0] - p[i][0]) * t,
                  p[i][1] + (p[i + 1][1] - p[i][1]) * t)
                 for i in range(len(p) - 1)]
        return p[0]
    prev = at(0.0)
    for i in range(1, steps + 1):
        cur = at(i / steps)
        capsule(prev[0], prev[1], cur[0], cur[1], r, c)
        prev = cur


def outlined_ellipse(cx, cy, rx, ry, fill, lw=5, rot=0.0):
    ellipse(cx, cy, rx + lw, ry + lw, INK, rot)
    ellipse(cx, cy, rx, ry, fill, rot)


def outlined_poly(pts, fill, lw=5):
    poly(pts, fill)
    for i in range(len(pts)):
        capsule(*pts[i], *pts[(i + 1) % len(pts)], lw / 2, INK)


def blob(cx, cy, rx, ry, c, wobble):
    pts = []
    for i in range(28):
        a = 2 * math.pi * i / 28
        k = 1 + wobble[i % len(wobble)]
        pts.append((cx + rx * k * math.cos(a), cy + ry * k * math.sin(a)))
    poly(pts, c)


def paw_print(cx, cy, scale, rot, c):
    co, si = math.cos(rot), math.sin(rot)
    def place(dx, dy, rx, ry):
        ellipse(cx + (dx * co - dy * si) * scale,
                cy + (dx * si + dy * co) * scale,
                rx * scale, ry * scale, c, rot)
    place(0, 6, 13, 10)
    for dx, dy in ((-15, -6), (-5, -12), (6, -12), (15, -6)):
        place(dx, dy, 5.5, 7)


def leaf(cx, cy, length, rot, c):
    tip = (cx + length * math.cos(rot), cy + length * math.sin(rot))
    side = rot + math.pi / 2
    pts = [(cx, cy),
           (cx + length * 0.45 * math.cos(rot) + length * 0.22 * math.cos(side),
            cy + length * 0.45 * math.sin(rot) + length * 0.22 * math.sin(side)),
           tip,
           (cx + length * 0.45 * math.cos(rot) - length * 0.22 * math.cos(side),
            cy + length * 0.45 * math.sin(rot) - length * 0.22 * math.sin(side))]
    poly(pts, c)
    capsule(cx, cy, tip[0], tip[1], 2.5, LEAF_D)


def sparkle(cx, cy, r, c=GOLD):
    poly([(cx, cy - r), (cx + r * 0.28, cy - r * 0.28), (cx + r, cy),
          (cx + r * 0.28, cy + r * 0.28), (cx, cy + r),
          (cx - r * 0.28, cy + r * 0.28), (cx - r, cy),
          (cx - r * 0.28, cy - r * 0.28)], c)


def room():
    for y in range(1024):
        t = y / 1024
        c = tuple(int(a + (b - a) * t) for a, b in
                  zip((250, 232, 196), (243, 205, 155)))
        rect(0, y, 1024, 1, c)
    rect(0, 716, 1024, 308, (216, 154, 92))          # floor
    rect(0, 716, 1024, 10, (196, 132, 74))
    for x in range(-200, 1200, 170):                  # plank seams
        capsule(x, 726, x - 90, 1024, 3, (196, 132, 74))
    disc(392, 470, 318, (252, 240, 205))              # halo of innocence
    # crooked picture frame, top right: the second casualty
    frame = [(742, 118), (936, 158), (908, 318), (714, 278)]
    outlined_poly(frame, (250, 244, 224), 16)
    capsule(762, 232, 872, 196, 26, TEAL)             # fish silhouette
    poly([(858, 198), (898, 168), (894, 232)], TEAL)
    disc(792, 222, 6, WHITE)
    # rug the cat sits on like a throne
    outlined_ellipse(498, 852, 438, 128, TEAL, 6)
    ellipse(498, 852, 388, 100, TEAL_D)
    ellipse(498, 852, 330, 76, TEAL)


def mess():
    # soil fan bursting from the pot mouth
    blob(842, 806, 168, 62, SOIL, [0.10, -0.14, 0.06, -0.08, 0.16, -0.10])
    blob(820, 792, 118, 44, SOIL_D, [-0.08, 0.12, -0.16, 0.05, -0.04, 0.10])
    for x, y, r in [(712, 838, 13), (766, 862, 10), (902, 852, 12),
                    (958, 812, 9), (668, 812, 8), (846, 882, 9)]:
        disc(x, y, r, SOIL_D)
    # the plant, sprawled; one flower still stands in the wreckage
    curve([(800, 770), (880, 700), (950, 706), (972, 760)], 7, LEAF_D)
    curve([(796, 776), (856, 724), (910, 742)], 6, LEAF_D)
    leaf(884, 706, 74, -0.5, LEAF)
    leaf(936, 716, 68, 0.35, LEAF)
    leaf(962, 762, 58, 1.15, LEAF_D)
    leaf(866, 742, 56, 2.6, LEAF)
    capsule(742, 806, 738, 716, 6, LEAF_D)
    for a in range(6):
        ang = a * math.pi / 3
        ellipse(738 + 24 * math.cos(ang), 692 + 24 * math.sin(ang),
                20, 13, (238, 110, 140), ang)
    disc(738, 692, 15, GOLD)
    # overturned terracotta pot, mouth toward the viewer-right
    outlined_poly([(636, 700), (742, 664), (806, 806), (690, 852)], TERRA, 7)
    outlined_ellipse(774, 734, 66, 92, TERRA_D, 7, rot=0.42)
    ellipse(774, 734, 46, 70, SOIL_D, rot=0.42)
    capsule(656, 716, 706, 840, 9, TERRA_D)
    # tipped coffee cup and its spreading puddle
    blob(706, 922, 196, 46, COFFEE, [0.08, -0.12, 0.14, -0.06, 0.04, -0.14])
    blob(742, 914, 118, 30, (122, 74, 44), [-0.10, 0.06, -0.04, 0.12])
    curve([(806, 872), (862, 856), (876, 896), (838, 922)], 11, INK)
    curve([(806, 872), (862, 856), (876, 896), (838, 922)], 6, WHITE)
    outlined_poly([(716, 846), (816, 830), (842, 916), (742, 938)], WHITE, 7)
    outlined_ellipse(734, 892, 34, 50, (240, 226, 205), 6, rot=0.30)
    ellipse(734, 892, 22, 36, COFFEE, rot=0.30)
    capsule(742, 858, 826, 844, 8, RED)               # cup stripe
    for x in (640, 716):                              # steam off the puddle
        curve([(x, 884), (x - 18, 846), (x + 16, 812), (x - 6, 776)],
              6, (255, 255, 255))
    # evidence: paw prints from the wreckage straight to the suspect
    paw_print(650, 782, 1.0, -0.7, SOIL_D)
    paw_print(592, 826, 1.0, -0.4, SOIL_D)
    paw_print(624, 892, 0.95, -1.1, COFFEE)
    paw_print(548, 886, 0.95, -0.8, COFFEE)


def cat():
    # tail curled around the front, striped, tip pointing at the mess
    curve([(560, 806), (676, 856), (648, 938), (512, 952)], 34, INK)
    curve([(560, 806), (676, 856), (648, 938), (512, 952)], 27, ORANGE)
    for x, y in [(626, 852), (652, 898), (596, 938)]:
        capsule(x - 16, y - 20, x + 14, y + 18, 9, ORANGE_D)
    # seated body, chest out
    outlined_ellipse(392, 706, 206, 196, ORANGE, 7)
    ellipse(392, 736, 118, 142, CREAM)
    outlined_ellipse(224, 852, 92, 52, ORANGE, 6, rot=0.25)   # hind paws
    outlined_ellipse(560, 852, 92, 52, ORANGE, 6, rot=-0.25)
    for x in (196, 228, 528, 560):
        capsule(x, 828, x - 4, 862, 4, INK)
    # planted front leg
    capsule(322, 742, 316, 884, 40, INK)
    capsule(322, 742, 316, 884, 33, ORANGE)
    outlined_ellipse(316, 896, 52, 30, ORANGE_L, 6)
    # raised paw: surrender, with soil on the evidence
    capsule(478, 706, 572, 612, 40, INK)
    capsule(478, 706, 572, 612, 33, ORANGE)
    outlined_ellipse(592, 586, 54, 62, ORANGE_L, 6, rot=-0.4)
    ellipse(592, 606, 26, 20, PINK, rot=-0.4)                  # main pad
    for dx, dy in ((-34, -34), (-12, -46), (12, -46), (34, -32)):
        ellipse(592 + dx, 586 + dy, 11, 14, PINK, rot=-0.4)
    disc(566, 632, 13, SOIL_D)
    disc(618, 640, 9, SOIL)
    # ears
    outlined_poly([(262, 372), (238, 206), (392, 292)], ORANGE, 7)
    outlined_poly([(522, 372), (546, 206), (392, 292)], ORANGE, 7)
    poly([(282, 340), (268, 248), (356, 300)], PINK)
    poly([(502, 340), (516, 248), (428, 300)], PINK)
    # head held high
    outlined_ellipse(392, 440, 188, 172, ORANGE, 7)
    ellipse(392, 512, 104, 78, CREAM)                          # muzzle
    for x, y1, y2 in [(330, 292, 344), (392, 282, 340), (454, 292, 344)]:
        capsule(x, y1, x, y2, 10, ORANGE_D)                    # forehead stripes
    for x, y in [(232, 470), (238, 516), (552, 470), (546, 516)]:
        capsule(x - 26, y, x + 26, y + 8, 8, ORANGE_D)         # cheek stripes
    # innocent eyes, glancing away from the wreckage
    for cx in (318, 466):
        outlined_ellipse(cx, 442, 42, 50, WHITE, 5)
        disc(cx - 14, 430, 21, (52, 92, 60))
        disc(cx - 14, 430, 11, INK)
        disc(cx - 21, 420, 7, WHITE)
        curve([(cx - 40, 372), (cx, 352), (cx + 40, 372)], 7, INK)  # brows up
    poly([(372, 496), (412, 496), (392, 522)], PINK)           # nose
    curve([(392, 522), (392, 540), (366, 552), (348, 540)], 6, INK)
    curve([(392, 522), (392, 540), (418, 552), (436, 540)], 6, INK)
    disc(288, 520, 26, (250, 176, 150))                        # blush
    disc(496, 520, 26, (250, 176, 150))
    for sx, sy, ex, ey in [(300, 500, 196, 478), (302, 528, 204, 536),
                           (484, 500, 588, 478), (482, 528, 580, 536)]:
        capsule(sx, sy, ex, ey, 4, (120, 92, 74))              # whiskers
    # bowtie, perfectly straight, unlike everything else
    outlined_poly([(392, 636), (316, 600), (316, 676)], RED, 6)
    outlined_poly([(392, 636), (468, 600), (468, 676)], RED, 6)
    outlined_ellipse(392, 638, 24, 22, (176, 40, 48), 5)
    # the halo, slipped crooked
    for r_off, c in [(13, INK), (8, GOLD)]:
        pts = [(392 + 96 * math.cos(a), 212 + 30 * math.sin(a)
                + 26 * math.cos(a)) for a in
               [2 * math.pi * i / 48 for i in range(49)]]
        for i in range(len(pts) - 1):
            capsule(*pts[i], *pts[i + 1], r_off / 2, c)
    sparkle(150, 300, 26)
    sparkle(196, 640, 19)
    sparkle(636, 330, 17)


def downsample():
    out = bytearray(1024 * 1024 * 3)
    for y in range(1024):
        for x in range(1024):
            i = (y * 1024 + x) * 3
            for ch in range(3):
                total = 0
                for dy in range(S):
                    base = ((y * S + dy) * W + x * S) * 3 + ch
                    for dx in range(S):
                        total += buf[base + dx * 3]
                out[i + ch] = total // (S * S)
    return bytes(out)


def write_png(path, pixels):
    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))
    raw = b"".join(b"\x00" + pixels[y * 3072:(y + 1) * 3072]
                   for y in range(1024))
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    room()
    mess()
    cat()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    size = write_png(path, downsample())
    print(f"wrote {path} ({size} bytes, 1024x1024)")


if __name__ == "__main__":
    main()
