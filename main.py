#!/usr/bin/env python3
"""A tiny robot proudly hoists a hilariously lopsided sourdough loaf.

Iteration v2 design, built around one thumbnail-readable gag:
  * bold complementary palette -- deep indigo stage, teal robot,
    golden-orange loaf, coral accents, cream flour;
  * robot + loaf fill ~75% of the frame on a near-empty background;
  * huge proud eyes gazing up, a flour burst, and a loaf whose right
    side droops and drips, with steam curling into hearts.
Pure standard library: shapes are rasterised on a 2x supersampled
canvas, box-downsampled for anti-aliasing, and written as a PNG.
"""
import math
import os
import struct
import zlib

SS = 2                 # supersampling factor
W = H = 1024           # final image size
CW, CH = W * SS, H * SS

# ---- palette -------------------------------------------------------------
INK = (10, 16, 38)          # outlines / deepest navy
BG_TOP = (27, 38, 84)       # indigo stage
BG_BOT = (9, 13, 34)
HALO = (255, 166, 66)       # warm spotlight
TEAL = (23, 184, 178)       # robot shell
TEAL_DK = (10, 122, 128)
TEAL_LT = (110, 231, 220)
SCREEN = (16, 28, 58)       # face screen
CREAM = (255, 244, 214)     # flour
CRUST = (217, 130, 44)      # loaf
CRUST_DK = (166, 84, 26)
CRUST_LT = (246, 184, 96)
CORAL = (255, 107, 107)
CORAL_DK = (226, 70, 84)
WHITE = (255, 255, 255)

_BLEND_CACHE = {}


class Canvas:
    def __init__(self):
        self.px = bytearray(CW * CH * 3)

    def _span(self, y, x0, x1, col, alpha):
        if y < 0 or y >= CH:
            return
        x0 = max(0, x0)
        x1 = min(CW - 1, x1)
        if x1 < x0:
            return
        row = y * CW * 3
        r, g, b = col
        if alpha >= 255:
            seg = bytes((r, g, b)) * (x1 - x0 + 1)
            self.px[row + x0 * 3: row + (x1 + 1) * 3] = seg
        else:
            # per-channel blend via cached 256-entry translation tables
            tables = _BLEND_CACHE.get((col, alpha))
            if tables is None:
                a = alpha / 255.0
                tables = tuple(bytes(int(c * a + v * (1 - a)) for v in range(256))
                               for c in col)
                _BLEND_CACHE[(col, alpha)] = tables
            start = row + x0 * 3
            end = row + (x1 + 1) * 3
            for c in range(3):
                self.px[start + c:end:3] = \
                    bytes(self.px[start + c:end:3]).translate(tables[c])

    def rect(self, x, y, w, h, col, alpha=255):
        for yy in range(int(y * SS), int((y + h) * SS)):
            self._span(yy, int(x * SS), int((x + w) * SS) - 1, col, alpha)

    def ellipse(self, cx, cy, rx, ry, col, alpha=255):
        y0, y1 = int((cy - ry) * SS), int((cy + ry) * SS)
        for yy in range(y0, y1 + 1):
            t = ((yy / SS) - cy) / ry
            if abs(t) >= 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self._span(yy, int((cx - dx) * SS), int((cx + dx) * SS), col, alpha)

    def poly(self, pts, col, alpha=255):
        ys = [p[1] for p in pts]
        y0, y1 = int(min(ys) * SS), int(max(ys) * SS)
        n = len(pts)
        for yy in range(y0, y1 + 1):
            y = yy / SS
            xs = []
            for i in range(n):
                x1, yy1 = pts[i]
                x2, yy2 = pts[(i + 1) % n]
                if (yy1 <= y < yy2) or (yy2 <= y < yy1):
                    xs.append(x1 + (y - yy1) * (x2 - x1) / (yy2 - yy1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self._span(yy, int(xs[i] * SS), int(xs[i + 1] * SS), col, alpha)

    def capsule(self, x1, y1, x2, y2, r, col, alpha=255):
        steps = max(2, int(math.hypot(x2 - x1, y2 - y1) / (r * 0.35)))
        for i in range(steps + 1):
            t = i / steps
            self.ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, r, col, alpha)

    def arc(self, cx, cy, rx, ry, a0, a1, r, col, alpha=255):
        steps = max(4, int(abs(a1 - a0) * max(rx, ry) / (r * 0.4)))
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            self.ellipse(cx + rx * math.cos(a), cy + ry * math.sin(a), r, r, col, alpha)

    def rrect(self, x, y, w, h, rad, col, alpha=255):
        self.rect(x + rad, y, w - 2 * rad, h, col, alpha)
        self.rect(x, y + rad, w, h - 2 * rad, col, alpha)
        for cx, cy in ((x + rad, y + rad), (x + w - rad, y + rad),
                       (x + rad, y + h - rad), (x + w - rad, y + h - rad)):
            self.ellipse(cx, cy, rad, rad, col, alpha)


def heart(cv, cx, cy, s, col, alpha=255):
    pts = []
    for i in range(41):
        t = i / 40 * 2 * math.pi
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        pts.append((cx + x * s / 16, cy - y * s / 16))
    cv.poly(pts, col, alpha)


def sparkle(cv, cx, cy, s, col, alpha=255):
    pts = []
    for i in range(8):
        a = i * math.pi / 4
        r = s if i % 2 == 0 else s * 0.28
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    cv.poly(pts, col, alpha)


def splat(cv, cx, cy, r, seed, col, alpha=255):
    pts = []
    for i in range(28):
        a = i / 28 * 2 * math.pi
        wob = 0.78 + 0.22 * abs(math.sin(seed + i * 2.399963))
        pts.append((cx + r * wob * math.cos(a), cy + r * 0.8 * wob * math.sin(a)))
    cv.poly(pts, col, alpha)


def handprint(cv, cx, cy, s, col, alpha=200):
    cv.ellipse(cx, cy, s * 0.55, s * 0.62, col, alpha)
    for dx, dy, ln in ((-0.62, -0.75, 0.75), (-0.22, -0.95, 0.95),
                       (0.2, -0.95, 0.9), (0.6, -0.7, 0.68)):
        cv.capsule(cx + dx * s, cy + dy * s * 0.4,
                   cx + dx * s * 1.15, cy - ln * s, s * 0.16, col, alpha)
    cv.capsule(cx + s * 0.45, cy + s * 0.15, cx + s * 0.95, cy - s * 0.25,
               s * 0.16, col, alpha)


def loaf_outline(scale=1.0, cx=512, cy=318):
    """Lopsided loaf: proud dome on the left, right side sagging down."""
    pts = []
    for i in range(72):
        a = i / 72 * 2 * math.pi
        ca, sa = math.cos(a), math.sin(a)
        rx = 348 if ca < 0 else 330
        ry = 178 if sa < 0 else 128
        x = cx + rx * ca
        y = cy + ry * sa
        if ca > 0:                      # the droop: right flank melts down
            y += 118 * ca ** 3
            x -= 26 * ca ** 2 * max(0.0, sa)
        if sa > 0:                      # flatten the base a little
            y -= 26 * sa ** 2 * (1 - abs(ca))
        pts.append((cx + (x - cx) * scale, cy + (y - cy) * scale))
    return pts


def draw():
    cv = Canvas()
    # --- stage: indigo gradient, warm halo, floor -------------------------
    for y in range(H):
        t = y / H
        col = tuple(int(BG_TOP[i] + (BG_BOT[i] - BG_TOP[i]) * t) for i in range(3))
        cv.rect(0, y, W, 1, col)
    for i in range(14):
        r = 486 - i * 15
        cv.ellipse(512, 500, r, r * 0.96, HALO, 13)
    cv.poly([(330, 0), (694, 0), (900, 1024), (124, 1024)], CREAM, 14)
    cv.ellipse(512, 962, 400, 58, INK, 150)
    cv.ellipse(512, 950, 330, 44, HALO, 40)
    for x, y, s in ((120, 150, 16), (905, 120, 20), (860, 830, 14),
                    (140, 760, 12), (940, 470, 12), (84, 430, 14)):
        sparkle(cv, x, y, s, CREAM, 170)

    # --- flour burst behind the loaf --------------------------------------
    for x, y, r, seed in ((205, 250, 74, 1.3), (825, 210, 64, 4.1),
                          (160, 430, 52, 2.6), (872, 470, 58, 5.9),
                          (330, 128, 46, 0.7), (700, 112, 42, 3.3)):
        splat(cv, x, y, r, seed, CREAM, 235)
    for i in range(46):
        a = i * 2.399963
        rad = 330 + (i * 53) % 150
        x = 512 + rad * math.cos(a) * 1.12
        y = 430 + rad * math.sin(a) * 0.92
        if 30 < x < 994 and 30 < y < 900:
            cv.ellipse(x, y, 4 + (i * 7) % 9, 4 + (i * 7) % 9, CREAM, 200)

    # --- arms (behind head and loaf), raised in triumph -------------------
    for sx, hx in ((356, 268), (668, 756)):
        cv.capsule(sx, 800, hx, 500, 47, INK)
        cv.capsule(sx, 800, hx, 500, 37, TEAL_DK)
        cv.capsule(sx - 8, 790, hx - 6, 520, 13, TEAL_LT, 150)

    # --- body --------------------------------------------------------------
    cv.poly([(372, 800), (652, 800), (700, 968), (324, 968)], INK)
    cv.poly([(384, 806), (640, 806), (684, 956), (340, 956)], TEAL)
    cv.rrect(442, 846, 140, 86, 26, SCREEN)
    heart(cv, 512, 888, 30, CORAL)
    cv.ellipse(512, 888, 34, 34, CORAL, 60)
    handprint(cv, 408, 896, 34, CREAM, 215)
    splat(cv, 626, 928, 30, 2.2, CREAM, 200)
    # scarf / bow tie
    cv.poly([(512, 836), (436, 806), (436, 866)], CORAL_DK)
    cv.poly([(512, 836), (588, 806), (588, 866)], CORAL_DK)
    cv.ellipse(512, 836, 24, 24, CORAL)
    # feet
    cv.rrect(356, 950, 128, 44, 22, INK)
    cv.rrect(540, 950, 128, 44, 22, INK)
    cv.rrect(366, 954, 108, 30, 15, CORAL_DK)
    cv.rrect(550, 954, 108, 30, 15, CORAL_DK)

    # --- head --------------------------------------------------------------
    cv.rrect(288, 478, 448, 352, 118, INK)
    cv.rrect(300, 490, 424, 328, 108, TEAL)
    cv.ellipse(408, 548, 150, 52, TEAL_LT, 120)          # shell sheen
    cv.ellipse(300, 652, 30, 58, TEAL_DK)                # ear caps
    cv.ellipse(724, 652, 30, 58, TEAL_DK)
    cv.ellipse(300, 652, 15, 32, CORAL)
    cv.ellipse(724, 652, 15, 32, CORAL)
    cv.rrect(340, 528, 344, 252, 84, SCREEN)             # face screen
    cv.ellipse(448, 566, 128, 34, WHITE, 26)             # screen gloss
    # huge proud eyes, gazing up at the loaf
    for ex in (436, 588):
        cv.ellipse(ex, 636, 57, 68, WHITE)
        cv.ellipse(ex, 616, 31, 38, INK)                 # pupil, raised
        cv.ellipse(ex - 11, 600, 12, 12, WHITE)
        cv.ellipse(ex + 13, 632, 6, 6, WHITE, 220)
        cv.arc(ex, 574, 52, 26, math.pi * 1.12, math.pi * 1.88, 9, TEAL_LT)
    # cheeks, open delighted smile, tongue
    cv.ellipse(392, 712, 34, 20, CORAL, 190)
    cv.ellipse(632, 712, 34, 20, CORAL, 190)
    cv.arc(512, 690, 62, 52, math.pi * 0.08, math.pi * 0.92, 13, CREAM)
    cv.ellipse(512, 736, 34, 17, CORAL)
    handprint(cv, 664, 556, 26, CREAM, 200)              # floury handprint
    splat(cv, 356, 760, 26, 4.4, CREAM, 190)

    # --- the loaf: hoisted overhead, right side drooping ------------------
    cv.poly(loaf_outline(1.045), INK)
    cv.poly(loaf_outline(1.0), CRUST)
    cv.ellipse(430, 252, 250, 104, CRUST_LT, 110)        # baked sheen
    cv.arc(512, 330, 322, 128, math.pi * 0.12, math.pi * 0.88, 26, CRUST_DK, 120)
    cv.capsule(806, 452, 820, 540, 30, CRUST)            # melting drip
    cv.ellipse(822, 552, 26, 32, CRUST)
    cv.capsule(812, 470, 824, 536, 11, CRUST_LT, 160)
    # flour dusting on top: soft, broken patches, not solid ovals
    for x, y, r, seed in ((380, 212, 92, 1.1), (566, 192, 80, 3.7),
                          (696, 244, 58, 5.2), (276, 272, 48, 2.4)):
        splat(cv, x, y, r, seed, CREAM, 120)
    # three tapered diagonal scoring slashes (opened crumb)
    for x, y in ((330, 322), (500, 290), (662, 324)):
        for layer, col, dy, rmax in ((0, CRUST_DK, 9, 15), (1, CREAM, 0, 12)):
            for i in range(17):
                t = i / 16
                px = x - 54 + 108 * t
                py = y + 26 - 56 * t - 14 * math.sin(t * math.pi) + dy
                r = 3 + rmax * math.sin(t * math.pi) ** 0.7
                cv.ellipse(px, py, r, r * 0.82, col, 235 if layer else 200)
    # chef hat knocked askew, squashed between loaf and head on the left
    for hx, hy, hr in ((248, 478, 58), (322, 450, 66), (392, 468, 50)):
        cv.ellipse(hx, hy, hr, hr * 0.8, INK)
    for hx, hy, hr in ((248, 474, 52), (322, 446, 60), (392, 464, 44)):
        cv.ellipse(hx, hy, hr, hr * 0.8, CREAM)
    cv.poly([(212, 528), (424, 496), (418, 456), (222, 486)], WHITE)
    cv.poly([(212, 528), (424, 496), (422, 476), (216, 506)], (214, 224, 240))
    splat(cv, 322, 450, 30, 1.9, (255, 226, 170), 150)
    # hands gripping the base, fingers wrapping the front edge
    for hx in (272, 752):
        cv.ellipse(hx, 478, 52, 42, INK)
        cv.ellipse(hx, 474, 44, 35, TEAL)
        for fx in (-26, 0, 26):
            cv.capsule(hx + fx, 470, hx + fx * 1.1, 424, 13, TEAL)
        handprint(cv, hx, 478, 22, CREAM, 190)

    # --- steam hearts + final sparkle -------------------------------------
    for x, y, s, col in ((398, 96, 34, CORAL), (528, 66, 44, CORAL),
                         (656, 104, 30, CREAM)):
        heart(cv, x, y, s, col, 240)
    for sx in (462, 596):                                # wavy steam wisps
        pts = [(sx + 15 * math.sin(t * 6.283), 172 - t * 96) for t in
               (i / 16 for i in range(17))]
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            cv.capsule(x1, y1, x2, y2, 5, CREAM, 130)
    for x, y, s in ((238, 150, 18), (792, 150, 15), (880, 640, 16), (150, 620, 15)):
        sparkle(cv, x, y, s, HALO, 230)
    return cv


def encode_png(cv):
    raw = bytearray()
    px = cv.px
    for y in range(H):
        raw.append(0)
        top = (2 * y) * CW * 3
        bot = (2 * y + 1) * CW * 3
        for x in range(W):
            i = top + 2 * x * 3
            j = bot + 2 * x * 3
            for c in range(3):
                raw.append((px[i + c] + px[i + 3 + c] +
                            px[j + c] + px[j + 3 + c] + 2) // 4)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
            chunk(b"IEND", b""))


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    data = encode_png(draw())
    assert len(data) <= 1024 * 1024, len(data)
    with open(os.path.join(out_dir, "entry.png"), "wb") as fh:
        fh.write(data)


if __name__ == "__main__":
    main()
