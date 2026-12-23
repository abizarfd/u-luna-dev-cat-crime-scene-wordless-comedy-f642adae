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
    ellipse(806, 216, 62, 30, TEAL, rot=-0.18)        # fish silhouette
    poly([(858, 204), (900, 172), (898, 238)], TEAL)
    disc(776, 208, 6, WHITE)
    curve([(800, 192), (788, 216), (800, 240)], 4, TEAL_D)
    # rug the cat sits on like a throne
    outlined_ellipse(498, 852, 438, 128, TEAL, 6)
    ellipse(498, 852, 388, 100, TEAL_D)
    ellipse(498, 852, 330, 76, TEAL)


def mess():
    # soil fan bursting from the pot mouth, soft-edged
    blob(856, 818, 150, 52, SOIL, [0.04, -0.05, 0.03, -0.03, 0.05, -0.04])
    blob(836, 806, 104, 38, SOIL_D, [-0.03, 0.04, -0.05, 0.02, -0.02, 0.03])
    for x, y, r in [(726, 852, 12), (786, 872, 9), (916, 856, 11),
                    (962, 820, 8), (846, 884, 8)]:
        disc(x, y, r, SOIL_D)
    # the plant, sprawled out of the pot; one flower still stands
    curve([(818, 756), (888, 676), (952, 682), (974, 742)], 7, LEAF_D)
    curve([(812, 766), (868, 706), (922, 728)], 6, LEAF_D)
    leaf(892, 684, 82, -0.55, LEAF)
    leaf(944, 694, 74, 0.30, LEAF)
    leaf(966, 748, 62, 1.20, LEAF_D)
    leaf(874, 724, 60, 2.65, LEAF)
    capsule(908, 848, 900, 748, 6, LEAF_D)
    leaf(904, 800, 52, 2.90, LEAF)
    for a in range(6):
        ang = a * math.pi / 3
        ellipse(898 + 26 * math.cos(ang), 720 + 26 * math.sin(ang),
                22, 14, (238, 110, 140), ang)
    disc(898, 720, 16, GOLD)
    # overturned terracotta pot on its side, mouth to the right
    outlined_poly([(622, 690), (764, 656), (822, 796), (676, 842)], TERRA, 7)
    capsule(646, 700, 700, 832, 10, TERRA_D)          # pot base band
    capsule(676, 686, 726, 824, 6, TERRA_D)
    outlined_ellipse(792, 726, 52, 76, TERRA_D, 7, rot=0.40)
    ellipse(792, 726, 34, 56, SOIL_D, rot=0.40)
    # tipped coffee cup, big in the foreground, puddle reaching the cat
    blob(664, 934, 210, 42, COFFEE, [0.03, -0.04, 0.05, -0.02, 0.02, -0.05])
    blob(700, 926, 126, 27, (122, 74, 44), [-0.04, 0.03, -0.02, 0.04])
    curve([(788, 876), (852, 858), (868, 904), (824, 934)], 12, INK)
    curve([(788, 876), (852, 858), (868, 904), (824, 934)], 7, WHITE)
    outlined_poly([(682, 842), (798, 824), (828, 924), (712, 948)], WHITE, 7)
    outlined_ellipse(700, 896, 38, 56, (240, 226, 205), 6, rot=0.28)
    ellipse(700, 896, 25, 41, COFFEE, rot=0.28)
    capsule(712, 856, 808, 840, 9, RED)               # cup stripe
    for x in (560, 624):                              # steam off the puddle
        curve([(x, 906), (x - 14, 872), (x + 12, 842), (x - 4, 812)],
              4, (238, 242, 246))
    # evidence: paw prints from the wreckage straight to the suspect
    paw_print(618, 776, 1.05, -0.7, SOIL_D)
    paw_print(452, 956, 1.0, -1.15, SOIL_D)
    paw_print(336, 972, 1.0, -0.75, SOIL_D)


def cat():
    # tail curled around the clean side, striped, tip tucked by the paw
    curve([(238, 790), (128, 846), (150, 936), (300, 956)], 32, INK)
    curve([(238, 790), (128, 846), (150, 936), (300, 956)], 25, ORANGE)
    for x, y in [(150, 862), (168, 916), (228, 946)]:
        capsule(x - 18, y - 14, x + 16, y + 16, 8, ORANGE_D)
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


def audit_scene(path):
    """Gate self-check: whole PNG, 1024x1024, under the 1 MiB cap."""
    with open(path, "rb") as fh:
        head = fh.read(24)
    assert head[:8] == b"\x89PNG\r\n\x1a\n", "not a PNG"
    width, height = struct.unpack(">II", head[16:24])
    size = os.path.getsize(path)
    assert (width, height) == (1024, 1024), (width, height)
    assert size <= 1024 * 1024, size
    print(f"audit ok: {width}x{height}, {size} bytes, wordless by design")
    return True


def main():
    room()
    mess()
    cat()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    size = write_png(path, downsample())
    print(f"wrote {path} ({size} bytes, 1024x1024)")
    audit_scene(path)


if __name__ == "__main__":
    main()
