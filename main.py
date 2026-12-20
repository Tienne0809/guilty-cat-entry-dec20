#!/usr/bin/env python3
"""Caught Red-Handed: The Guilty Cat.

Deterministic pure-stdlib scene: a dramatically guilty cat beside a
freshly knocked-over coffee mug, trying very hard to look innocent.
Wordless on purpose -- the story is told by expression and evidence.

No third-party imaging library is used (the grader sandbox has none):
this file carries its own small rasterizer -- an RGB byte buffer with
alpha blending, scanline polygon / ellipse / rounded-rect fills,
stamped-circle thick lines and arcs, 2x oversampling with a box
downsample, and a PNG encoder built on zlib + struct.
"""
import math
import os
import struct
import sys
import zlib

W = H = 1024
S = 2                # oversample factor
IW = W * S           # internal buffer size
IH = H * S

_blend_tables = {}


def _tables(r, g, b, a):
    """Per-channel lookup tables for blending one fixed RGBA colour.

    out = (src * a + dst * (255 - a)) // 255 for every dst byte value.
    bytes.translate applies a table at C speed, so alpha spans stay fast
    without any per-pixel Python loop.
    """
    key = (r, g, b, a)
    tab = _blend_tables.get(key)
    if tab is None:
        inv = 255 - a
        tab = tuple(
            bytes((src * a + v * inv) // 255 for v in range(256))
            for src in (r, g, b)
        )
        _blend_tables[key] = tab
    return tab


class Canvas:
    """RGB raster buffer at IW x IH; all drawing coords are in the
    1024x1024 scene space and scaled by S internally."""

    def __init__(self, bg=(250, 226, 190)):
        self.buf = bytearray(bytes(bg) * (IW * IH))

    # ---- low level -------------------------------------------------
    def _span(self, yi, x0, x1, color):
        """Fill internal row yi, internal x in [x0, x1), with RGBA colour."""
        if yi < 0 or yi >= IH:
            return
        if x0 < 0:
            x0 = 0
        if x1 > IW:
            x1 = IW
        if x1 <= x0:
            return
        start = (yi * IW + x0) * 3
        end = (yi * IW + x1) * 3
        a = color[3] if len(color) > 3 else 255
        if a >= 255:
            self.buf[start:end] = bytes(color[:3]) * (x1 - x0)
        elif a > 0:
            tr, tg, tb = _tables(color[0], color[1], color[2], a)
            seg = bytes(self.buf[start:end])
            out = bytearray(len(seg))
            out[0::3] = seg[0::3].translate(tr)
            out[1::3] = seg[1::3].translate(tg)
            out[2::3] = seg[2::3].translate(tb)
            self.buf[start:end] = out

    def _span_scene(self, yi, xa, xb, color):
        """Span on internal row yi between scene-space x coords xa..xb."""
        self._span(yi, int(round(xa * S)), int(round(xb * S)), color)

    # ---- filled shapes ---------------------------------------------
    def rect(self, box, fill=None, outline=None, width=1):
        x0, y0, x1, y1 = box
        if fill is not None:
            for yi in range(int(round(y0 * S)), int(round(y1 * S))):
                self._span_scene(yi, x0, x1, fill)
        if outline is not None:
            w = width
            self.rect([x0, y0, x1, y0 + w], fill=outline)
            self.rect([x0, y1 - w, x1, y1], fill=outline)
            self.rect([x0, y0, x0 + w, y1], fill=outline)
            self.rect([x1 - w, y0, x1, y1], fill=outline)

    def ellipse(self, box, fill=None, outline=None, width=1):
        x0, y0, x1, y1 = box
        cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
        rx, ry = (x1 - x0) / 2.0, (y1 - y0) / 2.0
        if rx <= 0 or ry <= 0:
            return
        irx, iry = rx - width, ry - width
        for yi in range(int(math.floor((cy - ry) * S)),
                        int(math.ceil((cy + ry) * S))):
            yc = (yi + 0.5) / S
            t = (yc - cy) / ry
            if t <= -1.0 or t >= 1.0:
                continue
            dx = rx * math.sqrt(1.0 - t * t)
            if fill is not None:
                self._span_scene(yi, cx - dx, cx + dx, fill)
            if outline is not None:
                if irx <= 0 or iry <= 0:
                    self._span_scene(yi, cx - dx, cx + dx, outline)
                    continue
                ti = (yc - cy) / iry
                if ti <= -1.0 or ti >= 1.0:
                    self._span_scene(yi, cx - dx, cx + dx, outline)
                else:
                    idx = irx * math.sqrt(1.0 - ti * ti)
                    self._span_scene(yi, cx - dx, cx - idx, outline)
                    self._span_scene(yi, cx + idx, cx + dx, outline)

    def circle(self, cx, cy, r, fill=None, outline=None, width=1):
        self.ellipse([cx - r, cy - r, cx + r, cy + r], fill, outline, width)

    def poly(self, pts, fill=None, outline=None, width=1):
        if fill is not None and len(pts) >= 3:
            self._poly_fill(pts, fill)
        if outline is not None and len(pts) >= 2:
            self.line(list(pts) + [pts[0]], outline, width)

    def _poly_fill(self, pts, color):
        """Scanline polygon fill with an active-edge table."""
        edges = []          # [y_top_i, y_bot_i, x_at_top, dx_per_row]
        n = len(pts)
        for i in range(n):
            x1, y1 = pts[i][0] * S, pts[i][1] * S
            x2, y2 = pts[(i + 1) % n][0] * S, pts[(i + 1) % n][1] * S
            if y1 == y2:
                continue
            if y1 > y2:
                x1, y1, x2, y2 = x2, y2, x1, y1
            inv = (x2 - x1) / (y2 - y1)
            y_start = int(math.ceil(y1 - 0.5))
            y_end = int(math.ceil(y2 - 0.5))   # exclusive
            if y_end <= y_start:
                continue
            x_start = x1 + (y_start + 0.5 - y1) * inv
            edges.append([y_start, y_end, x_start, inv])
        if not edges:
            return
        edges.sort(key=lambda e: e[0])
        active = []
        ei = 0
        y = edges[0][0]
        y_last = max(e[1] for e in edges)
        while y < y_last:
            while ei < len(edges) and edges[ei][0] <= y:
                active.append(edges[ei])
                ei += 1
            active = [e for e in active if e[1] > y]
            if active:
                xs = sorted(e[2] for e in active)
                for k in range(0, len(xs) - 1, 2):
                    self._span(y, int(round(xs[k])), int(round(xs[k + 1])),
                               color)
                for e in active:
                    e[2] += e[3]
            y += 1

    @staticmethod
    def _rrect_interval(box, r, yc):
        x0, y0, x1, y1 = box
        if yc < y0 or yc > y1:
            return None
        inset = 0.0
        if r > 0:
            if yc < y0 + r:
                dy = (y0 + r) - yc
                inset = r - math.sqrt(max(0.0, r * r - dy * dy))
            elif yc > y1 - r:
                dy = yc - (y1 - r)
                inset = r - math.sqrt(max(0.0, r * r - dy * dy))
        return (x0 + inset, x1 - inset)

    def rrect(self, box, r, fill=None, outline=None, width=1):
        x0, y0, x1, y1 = box
        inner = [x0 + width, y0 + width, x1 - width, y1 - width]
        ir = max(0.0, r - width)
        for yi in range(int(math.floor(y0 * S)), int(math.ceil(y1 * S))):
            yc = (yi + 0.5) / S
            outer = self._rrect_interval(box, r, yc)
            if outer is None:
                continue
            if fill is not None:
                self._span_scene(yi, outer[0], outer[1], fill)
            if outline is not None:
                inn = self._rrect_interval(inner, ir, yc)
                if inn is None:
                    self._span_scene(yi, outer[0], outer[1], outline)
                else:
                    self._span_scene(yi, outer[0], inn[0], outline)
                    self._span_scene(yi, inn[1], outer[1], outline)

    # ---- stroked shapes --------------------------------------------
    def line(self, pts, fill, width=3):
        """Thick polyline: filled circles stamped along each segment.
        Stamp spacing is a fraction of the radius, so the stroke is
        solid with round caps and joins."""
        if len(pts) < 2:
            if pts:
                self.circle(pts[0][0], pts[0][1], width / 2.0, fill=fill)
            return
        r = width / 2.0
        step = max(0.7, r * 0.55)
        for i in range(len(pts) - 1):
            x1, y1 = pts[i]
            x2, y2 = pts[i + 1]
            dist = math.hypot(x2 - x1, y2 - y1)
            steps = max(1, int(math.ceil(dist / step)))
            for k in range(steps + 1):
                if i > 0 and k == 0:
                    continue
                t = k / steps
                self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t,
                            r, fill=fill)

    def arc(self, box, start, end, fill, width=3):
        """Elliptical arc, degrees, 0 at 3 o'clock, clockwise (y down)."""
        x0, y0, x1, y1 = box
        cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
        rx, ry = (x1 - x0) / 2.0, (y1 - y0) / 2.0
        sweep = (end - start) % 360.0
        if sweep == 0:
            sweep = 360.0
        r = width / 2.0
        arc_len = math.radians(sweep) * max(rx, ry)
        steps = max(2, int(math.ceil(arc_len / max(0.7, r * 0.55))))
        pts = []
        for k in range(steps + 1):
            a = math.radians(start + sweep * k / steps)
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.line(pts, fill, width)


def bezier(p0, p1, p2, p3, n=40):
    out = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        x = u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0]
        y = u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]
        out.append((x, y))
    return out


def blob(cx, cy, rx, ry, wobble, seed_phase=0.0, n=48):
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        w = 1.0 + wobble * math.sin(3 * a + seed_phase) \
            + wobble * 0.6 * math.sin(5 * a + seed_phase * 2)
        pts.append((cx + rx * w * math.cos(a), cy + ry * w * math.sin(a)))
    return pts


# Palette
INK = (58, 36, 28, 255)
FUR = (242, 150, 62, 255)        # ginger
FUR_D = (214, 112, 38, 255)
FUR_DD = (176, 84, 26, 255)
CREAM = (255, 238, 214, 255)
PINK = (244, 150, 150, 255)
COFFEE = (74, 42, 24, 255)
COFFEE_L = (120, 74, 40, 255)
MUG = (196, 44, 52, 255)
MUG_D = (150, 28, 38, 255)


def background(c):
    # Warm wall gradient (one solid span per internal row)
    for yi in range(IH):
        t = (yi / S) / H
        col = (int(252 - 30 * t), int(231 - 42 * t), int(196 - 52 * t), 255)
        c._span(yi, 0, IW, col)
    # Sun glow top-left: layered translucent ellipses feather the edge
    for k in range(16):
        inset = k * 14
        c.ellipse([-260 + inset, -300 + inset, 620 - inset, 520 - inset],
                  fill=(255, 240, 180, 8))

    # Window (left) with daylight
    c.rrect([56, 64, 372, 470], 18, fill=(255, 252, 244, 255),
            outline=(150, 105, 70, 255), width=6)
    c.rrect([78, 86, 350, 448], 10, fill=(186, 226, 240, 255))
    # sky sun + hills + cloud
    c.circle(292, 150, 40, fill=(255, 236, 150, 255))
    c.poly([(78, 448), (78, 360), (180, 300), (268, 362), (350, 322),
            (350, 448)], fill=(150, 205, 150, 255))
    c.ellipse([104, 128, 196, 168], fill=(248, 252, 252, 255))
    c.ellipse([140, 108, 226, 152], fill=(248, 252, 252, 255))
    # window cross bars
    c.line([(214, 86), (214, 448)], fill=(255, 252, 244, 255), width=14)
    c.line([(78, 267), (350, 267)], fill=(255, 252, 244, 255), width=14)
    c.line([(214, 86), (214, 448)], fill=(150, 105, 70, 255), width=3)
    c.line([(78, 267), (350, 267)], fill=(150, 105, 70, 255), width=3)
    # sill + tiny plant
    c.rrect([40, 462, 390, 492], 8, fill=(176, 124, 82, 255),
            outline=(130, 88, 55, 255), width=4)
    c.poly([(300, 462), (352, 462), (344, 414), (308, 414)],
           fill=(196, 92, 58, 255), outline=(140, 60, 36, 255), width=4)
    for (x, y, a) in [(326, 414, -50), (326, 414, -15), (326, 414, 25),
                      (326, 414, 60)]:
        ex = x + 52 * math.sin(math.radians(a))
        ey = y - 58 * math.cos(math.radians(a))
        c.line(bezier((x, y), (x + (ex - x) * 0.3, y - 34), (ex, ey + 16),
                      (ex, ey)), fill=(74, 150, 82, 255), width=9)
        c.ellipse([ex - 15, ey - 20, ex + 15, ey + 8],
                  fill=(96, 176, 100, 255))

    # Hanging picture (right): a fish, cat's alibi decor
    c.rrect([800, 84, 966, 252], 10, fill=(255, 250, 238, 255),
            outline=(150, 105, 70, 255), width=7)
    c.ellipse([836, 140, 920, 196], fill=(120, 180, 205, 255))
    c.poly([(914, 168), (948, 140), (948, 196)], fill=(90, 150, 180, 255))
    c.circle(858, 162, 6, fill=INK)
    c.arc([836, 150, 880, 192], 300, 60, fill=(70, 120, 150, 255), width=4)

    # Tile backsplash band
    c.rect([0, 560, W, 720], fill=(238, 214, 178, 255))
    for x in range(0, W + 1, 128):
        c.line([(x, 560), (x, 720)], fill=(214, 186, 146, 255), width=4)
    c.line([(0, 640), (W, 640)], fill=(214, 186, 146, 255), width=4)
    c.line([(0, 560), (W, 560)], fill=(196, 164, 120, 255), width=5)

    # Counter top
    c.rect([0, 720, W, H], fill=(166, 112, 72, 255))
    c.rect([0, 720, W, 748], fill=(196, 140, 92, 255))
    c.line([(0, 720), (W, 720)], fill=(120, 78, 46, 255), width=6)
    # wood grain streaks (opaque tone pre-blended against the counter)
    for i, y in enumerate(range(780, 1020, 44)):
        pts = [(x, y + 7 * math.sin(x / 140.0 + i))
               for x in range(0, W + 1, 32)]
        c.line(pts, fill=(156, 103, 65, 255), width=4)


def shadow(c, cx, cy, rx, ry):
    # Layered translucent ellipses stand in for a blurred soft shadow.
    for k in range(4):
        inset = k * 7
        c.ellipse([cx - rx + inset, cy - ry + inset * 0.4,
                   cx + rx - inset, cy + ry - inset * 0.4],
                  fill=(60, 34, 18, 26))


def paw_print(c, cx, cy, s, angle_deg, fill):
    """Coffee paw print: main pad + 4 toes, rotated."""
    a = math.radians(angle_deg)
    ca, sa = math.cos(a), math.sin(a)

    def rot(x, y):
        return (cx + (x * ca - y * sa) * s, cy + (x * sa + y * ca) * s)

    pad = [rot(26 * math.cos(t), 20 * math.sin(t)) for t in
           [2 * math.pi * i / 24 for i in range(24)]]
    c.poly(pad, fill=fill)
    for (tx, ty, tr) in [(-30, -26, 10), (-11, -36, 11), (11, -36, 11),
                         (30, -26, 10)]:
        p = rot(tx, ty)
        c.circle(p[0], p[1], tr * s, fill=fill)


def coffee_spill(c):
    # Big puddle spreading toward viewer from the mug (left foreground)
    c.poly(blob(300, 888, 300, 92, 0.10, 1.2), fill=COFFEE)
    c.poly(blob(300, 884, 268, 78, 0.10, 1.2), fill=(92, 56, 32, 255))
    c.poly(blob(252, 868, 150, 40, 0.12, 3.0), fill=COFFEE_L)
    # glossy highlight streaks
    c.arc([120, 836, 420, 916], 150, 215, fill=(232, 205, 175, 255), width=7)
    c.arc([330, 856, 560, 932], 20, 95, fill=(214, 184, 150, 255), width=6)
    # satellite droplets
    for (x, y, r) in [(640, 918, 13), (688, 884, 9), (96, 806, 10),
                      (588, 958, 16), (150, 962, 12), (716, 940, 8)]:
        c.circle(x, y, r, fill=COFFEE)
        c.circle(x - r * 0.3, y - r * 0.3, r * 0.32,
                 fill=(255, 230, 200, 255))
    # Paw prints in coffee: trail from puddle straight to the cat. Evidence!
    paw_print(c, 486, 958, 0.8, -38, COFFEE)
    paw_print(c, 596, 978, 0.78, -30, (92, 56, 32, 255))
    paw_print(c, 706, 962, 0.75, -24, COFFEE)


def mug_and_saucer(c):
    shadow(c, 250, 836, 190, 34)
    # Broken saucer shards behind mug
    c.poly([(96, 812), (196, 782), (214, 820), (130, 842)],
           fill=(245, 240, 230, 255), outline=(170, 160, 145, 255), width=4)
    c.poly([(420, 806), (492, 828), (452, 856), (404, 838)],
           fill=(245, 240, 230, 255), outline=(170, 160, 145, 255), width=4)
    c.poly([(150, 848), (206, 838), (196, 866), (146, 868)],
           fill=(232, 224, 208, 255), outline=(170, 160, 145, 255), width=3)

    # Mug on its side, mouth facing viewer-left, coffee pouring out.
    # Body: tapered cylinder lying down.
    body = bezier((168, 716), (240, 692), (360, 694), (424, 724)) + \
        bezier((424, 724), (436, 768), (430, 806), (404, 832)) + \
        bezier((404, 832), (330, 856), (232, 852), (176, 830)) + \
        bezier((176, 830), (150, 792), (150, 748), (168, 716))
    c.poly(body, fill=MUG, outline=MUG_D, width=5)
    # Cream stripe + highlight
    c.poly(bezier((300, 700), (330, 702), (356, 708), (380, 718)) +
           bezier((380, 718), (390, 764), (388, 806), (376, 838)) +
           bezier((376, 838), (348, 848), (322, 850), (300, 848)) +
           bezier((300, 848), (292, 796), (292, 744), (300, 700)),
           fill=(255, 240, 220, 255))
    c.line(bezier((206, 726), (260, 712), (330, 714), (392, 732)),
           fill=(248, 196, 188, 255), width=12)
    # Handle loop sticking up from the fallen mug
    c.arc([322, 630, 440, 740], 302, 148, fill=MUG_D, width=30)
    c.arc([322, 630, 440, 740], 302, 148, fill=MUG, width=18)
    c.arc([322, 630, 440, 740], 318, 100, fill=(232, 110, 116, 255), width=6)
    # Open mouth (ellipse) with coffee surface inside
    c.ellipse([118, 700, 228, 852], fill=(255, 246, 232, 255),
              outline=MUG_D, width=6)
    c.ellipse([136, 716, 214, 836], fill=COFFEE)
    c.ellipse([150, 730, 196, 800], fill=COFFEE_L)
    c.arc([146, 724, 208, 832], 120, 230, fill=(255, 230, 200, 255), width=6)
    # Coffee stream pouring from mouth into puddle
    c.poly(bezier((150, 820), (138, 856), (140, 878), (156, 896)) +
           bezier((156, 896), (196, 902), (224, 894), (226, 878)) +
           bezier((226, 878), (204, 858), (196, 838), (196, 818)) +
           bezier((196, 818), (180, 828), (164, 826), (150, 820)),
           fill=COFFEE)
    # Spilled coffee beans
    for (x, y, a) in [(486, 884, 30), (540, 922, -20), (120, 916, 55),
                      (452, 936, 80), (612, 896, 10)]:
        ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
        pts = [(x + (17 * math.cos(t) * ca - 11 * math.sin(t) * sa),
                y + (17 * math.cos(t) * sa + 11 * math.sin(t) * ca))
               for t in [2 * math.pi * i / 24 for i in range(24)]]
        c.poly(pts, fill=(96, 58, 34, 255), outline=(64, 36, 20, 255),
               width=3)
        c.line([(x - 13 * ca, y - 13 * sa), (x, y),
                (x + 13 * ca, y + 13 * sa)], fill=(56, 32, 18, 255), width=4)
    # Fresh steam curling off the spill (pale opaque tone, soft width)
    for (sx, sy, ph) in [(210, 676, 0.0), (292, 656, 1.6)]:
        pts = [(sx + 13 * math.sin((sy - y) / 30.0 + ph), y)
               for y in range(sy, sy - 78, -8)]
        c.line(pts, fill=(243, 228, 203, 255), width=6)


def tail(c):
    # Puffed tail, spiky, curling up on the right -- pure panic
    spine = bezier((806, 800), (930, 760), (952, 600), (884, 470), 30)
    for i in range(len(spine) - 1):
        t = i / (len(spine) - 1)
        r = 34 + 30 * math.sin(math.pi * min(1.0, t * 1.15))
        x, y = spine[i]
        if i % 2 == 0:
            for k in range(5):
                a = 2 * math.pi * k / 5 + i * 0.55
                c.line([(x, y),
                        (x + (r + 8) * math.cos(a),
                         y + (r + 8) * math.sin(a))], fill=FUR, width=18)
        c.circle(x, y, r, fill=FUR)
    # stripes on tail
    for i in (6, 12, 18, 24):
        x, y = spine[i]
        c.arc([x - 38, y - 38, x + 38, y + 38], 15, 165, fill=FUR_D, width=10)
    x, y = spine[-1]
    c.circle(x, y, 40, fill=CREAM)


def cat(c):
    shadow(c, 640, 906, 270, 46)
    tail(c)

    # ---- Body: chubby, leaning AWAY from the mug (to the right) ----
    body = bezier((520, 884), (478, 740), (520, 600), (620, 548)) + \
        bezier((620, 548), (730, 512), (826, 580), (852, 700)) + \
        bezier((852, 700), (872, 806), (842, 884), (760, 902)) + \
        bezier((760, 902), (660, 918), (556, 910), (520, 884))
    c.poly(body, fill=FUR, outline=FUR_DD, width=6)
    # Belly
    belly = bezier((596, 892), (570, 760), (606, 650), (678, 622)) + \
        bezier((678, 622), (752, 640), (784, 748), (768, 862)) + \
        bezier((768, 862), (716, 902), (632, 906), (596, 892))
    c.poly(belly, fill=CREAM)
    # Body stripes (sides)
    for (x, y, a) in [(548, 660, 24), (540, 724, 18), (824, 664, -24),
                      (836, 728, -18)]:
        ex = x + 58 * math.cos(math.radians(a)) * (1 if x < 680 else -1)
        ey = y + 26
        c.line(bezier((x, y), ((x + ex) / 2, y - 8), (ex, ey - 6), (ex, ey)),
               fill=FUR_D, width=15)
    # Haunches / feet
    c.ellipse([496, 824, 640, 912], fill=FUR, outline=FUR_DD, width=5)
    c.ellipse([726, 824, 872, 912], fill=FUR, outline=FUR_DD, width=5)
    for fx in (560, 604, 788, 832):
        c.line([(fx, 884), (fx, 906)], fill=FUR_DD, width=5)
    # Coffee stain on right foot -- more evidence
    c.poly(blob(806, 878, 34, 18, 0.18, 2.0), fill=(92, 56, 32, 200))

    # ---- Left arm: stretched toward mug, paw still ON the crime scene ----
    arm = bezier((566, 640), (500, 700), (452, 756), (428, 806)) + \
        bezier((428, 806), (452, 838), (496, 830), (528, 796)) + \
        bezier((528, 796), (556, 744), (578, 692), (596, 656)) + \
        bezier((596, 656), (584, 634), (574, 632), (566, 640))
    c.poly(arm, fill=FUR, outline=FUR_DD, width=5)
    # paw at mug
    c.ellipse([396, 768, 512, 862], fill=FUR, outline=FUR_DD, width=5)
    for tx in (428, 456, 484):
        c.line([(tx, 788), (tx - 2, 818)], fill=FUR_DD, width=5)
    # coffee all over that paw
    c.poly(blob(448, 842, 46, 18, 0.2, 0.7), fill=COFFEE)
    c.circle(404, 812, 9, fill=COFFEE)
    c.circle(462, 820, 7, fill=COFFEE)

    # ---- Head: big, tilted, ears flattened sideways ----
    c.poly([(516, 306), (376, 398), (452, 478), (540, 428)], fill=FUR,
           outline=FUR_DD, width=6)
    c.poly([(508, 348), (428, 404), (468, 448), (524, 414)], fill=PINK)
    c.poly([(784, 300), (918, 386), (850, 470), (764, 420)], fill=FUR,
           outline=FUR_DD, width=6)
    c.poly([(792, 342), (872, 396), (836, 440), (778, 408)], fill=PINK)

    head = blob(650, 410, 212, 182, 0.015, 0.5, 64)
    c.poly(head, fill=FUR, outline=FUR_DD, width=6)
    # Forehead stripes
    for dx in (-64, 0, 64):
        c.line(bezier((650 + dx, 238), (650 + dx * 1.1, 272),
                      (650 + dx * 1.05, 300), (650 + dx * 0.9, 326)),
               fill=FUR_D, width=15)
    # Muzzle
    c.ellipse([556, 470, 750, 592], fill=CREAM)
    # Blush of shame
    c.ellipse([486, 470, 566, 522], fill=(244, 140, 120, 130))
    c.ellipse([742, 470, 822, 522], fill=(244, 140, 120, 130))

    # ---- Eyes: HUGE, side-eye hard to the right, away from mug ----
    for cx in (566, 736):
        c.ellipse([cx - 62, 352, cx + 62, 482], fill=(255, 255, 255, 255),
                   outline=INK, width=6)
    # irises shoved to the far right edge of each eye
    for cx in (566, 736):
        ix = cx + 34
        c.ellipse([ix - 30, 382, ix + 30, 456], fill=(70, 160, 90, 255))
        c.ellipse([ix - 11, 390, ix + 13, 450], fill=(24, 18, 16, 255))
        c.circle(ix + 8, 404, 8, fill=(255, 255, 255, 255))
        c.circle(ix - 6, 436, 4, fill=(255, 255, 255, 255))
    # upper lids half-lowered, shifty
    c.arc([504, 344, 628, 470], 185, 355, fill=INK, width=9)
    c.arc([674, 344, 798, 470], 185, 355, fill=INK, width=9)
    # Raised worried eyebrows, slanted
    c.line(bezier((500, 338), (544, 312), (596, 308), (630, 330)),
           fill=FUR_DD, width=12)
    c.line(bezier((680, 330), (716, 306), (768, 308), (802, 334)),
           fill=FUR_DD, width=12)

    # Nose + tiny guilty mouth (small wobbly "w" of denial)
    c.poly([(632, 498), (674, 498), (653, 524)], fill=(232, 110, 120, 255),
           outline=(180, 70, 84, 255), width=4)
    c.line([(653, 524), (653, 540)], fill=INK, width=5)
    c.arc([622, 528, 654, 562], 10, 160, fill=INK, width=6)
    c.arc([652, 528, 684, 562], 20, 170, fill=INK, width=6)
    # one fang peeking, nervous
    c.poly([(668, 552), (682, 552), (675, 574)], fill=(255, 255, 255, 255),
           outline=INK, width=3)
    # Coffee drip on chin -- caught literally red-handed
    c.circle(700, 576, 10, fill=COFFEE)
    c.poly([(694, 576), (706, 576), (700, 600)], fill=COFFEE)

    # Whiskers drooping
    for (sx, sy, ex, ey) in [(572, 512, 452, 496), (570, 538, 458, 548),
                             (576, 560, 478, 594), (734, 512, 850, 494),
                             (736, 538, 848, 546), (730, 560, 828, 592)]:
        mid = ((sx + ex) / 2, (sy + ey) / 2 + 16)
        c.line(bezier((sx, sy), mid, mid, (ex, ey)),
               fill=(138, 98, 72, 255), width=5)

    # Sweat drops flying off
    for (x, y, s_) in [(416, 292, 1.0), (902, 252, 1.15),
                       (462, 196, 0.8), (372, 176, 0.7)]:
        drop = bezier((x, y - 40 * s_), (x + 26 * s_, y - 2 * s_),
                      (x + 20 * s_, y + 28 * s_), (x, y + 30 * s_)) + \
            bezier((x, y + 30 * s_), (x - 20 * s_, y + 28 * s_),
                   (x - 26 * s_, y - 2 * s_), (x, y - 40 * s_))
        c.poly(drop, fill=(140, 205, 245, 255),
               outline=(90, 160, 210, 255), width=4)
        c.circle(x - 7 * s_, y + 12 * s_, 5 * s_, fill=(255, 255, 255, 255))

    # Trembling motion lines around head/body
    for (b, a0, a1) in [([420, 380, 496, 540], 125, 175),
                        ([452, 600, 528, 780], 130, 180)]:
        c.arc(b, a0, a1, fill=(150, 112, 82, 255), width=6)

    # Innocent halo, tilted crooked -- trying too hard. Rotated ellipse
    # outline stamped along its parametric curve (9 degrees, right side up).
    halo_cx, halo_cy, halo_rx, halo_ry = 654, 183, 106, 33
    tilt = math.radians(9)
    for width, col in ((13, (255, 205, 60, 255)),
                       (5, (255, 240, 170, 255))):
        pts = []
        for k in range(97):
            a = 2 * math.pi * k / 96
            dx, dy = halo_rx * math.cos(a), halo_ry * math.sin(a)
            pts.append((halo_cx + dx * math.cos(tilt) + dy * math.sin(tilt),
                        halo_cy - dx * math.sin(tilt) + dy * math.cos(tilt)))
        c.line(pts, fill=col, width=width)

    # Raised innocence paw, drawn last so it silhouettes clear of
    # head/tail: arm from right shoulder up beside the head, pink
    # pads to viewer ("who, me?").
    arm2 = bezier((806, 656), (884, 592), (920, 520), (922, 452)) + \
        bezier((922, 452), (884, 428), (842, 452), (828, 510)) + \
        bezier((828, 510), (808, 572), (784, 622), (762, 656)) + \
        bezier((762, 656), (776, 676), (798, 674), (806, 656))
    c.poly(arm2, fill=FUR, outline=FUR_DD, width=5)
    c.ellipse([748, 616, 824, 682], fill=FUR)
    c.arc([748, 616, 824, 682], 20, 170, fill=FUR_DD, width=5)
    c.ellipse([852, 322, 972, 452], fill=FUR, outline=FUR_DD, width=6)
    c.ellipse([884, 388, 942, 438], fill=PINK)
    for (tx, ty) in [(880, 362), (912, 348), (944, 364)]:
        c.ellipse([tx - 14, ty - 17, tx + 14, ty + 17], fill=PINK)
    # little wave lines by the raised paw: "nope, not me"
    for (b, a0, a1) in [([956, 300, 1010, 420], -55, 35),
                        ([940, 282, 1018, 448], -50, 30)]:
        c.arc(b, a0, a1, fill=(150, 112, 82, 255), width=6)


def vignette(c):
    # Layered translucent "outside the ellipse" bands darken the
    # corners gradually -- a soft vignette without any blur filter.
    for k in range(24):
        rx = 560 + k * 9
        ry = 545 + k * 9
        col = (80, 44, 20, 4)
        for yi in range(IH):
            yc = (yi + 0.5) / S
            t = (yc - 512) / ry
            if t <= -1.0 or t >= 1.0:
                c._span(yi, 0, IW, col)
                continue
            dx = rx * math.sqrt(1.0 - t * t)
            c._span_scene(yi, 0, 512 - dx, col)
            c._span_scene(yi, 512 + dx, W, col)


_MASK7F = int.from_bytes(b"\x7f" * (IW * 3), "little")


def _byte_avg(x, y):
    """Per-byte floor average of two packed byte strings held as ints
    (SWAR: no carries cross byte boundaries)."""
    return (x & y) + (((x ^ y) >> 1) & _MASK7F)


def downsample(buf):
    """2x box downsample IW x IH -> W x H RGB bytes."""
    row_bytes = IW * 3
    out = bytearray(W * H * 3)
    for oy in range(H):
        r0 = int.from_bytes(buf[(2 * oy) * row_bytes:(2 * oy + 1) * row_bytes],
                            "little")
        r1 = int.from_bytes(
            buf[(2 * oy + 1) * row_bytes:(2 * oy + 2) * row_bytes], "little")
        vavg = _byte_avg(r0, r1)              # vertical pair average
        havg = _byte_avg(vavg, vavg >> 24)    # horizontal: next pixel = +3B
        hb = havg.to_bytes(row_bytes, "little")
        base = oy * W * 3
        row = bytearray(W * 3)
        row[0::3] = hb[0::6]
        row[1::3] = hb[1::6]
        row[2::3] = hb[2::6]
        out[base:base + W * 3] = row
    return bytes(out)


def encode_png(rgb, w, h):
    """Minimal PNG encoder: 8-bit RGB, filter 0 rows, zlib stream."""
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
            chunk(b"IEND", b""))


def render():
    c = Canvas()
    background(c)
    coffee_spill(c)
    mug_and_saucer(c)
    cat(c)
    vignette(c)
    return encode_png(downsample(c.buf), W, H)


def main():
    png = render()
    if len(sys.argv) > 1:
        out = sys.argv[1]
        parent = os.path.dirname(os.path.abspath(out))
        os.makedirs(parent, exist_ok=True)
        with open(out, "wb") as f:
            f.write(png)
    else:
        out = "/output/entry.png"
        try:
            os.makedirs(os.path.dirname(out), exist_ok=True)
            with open(out, "wb") as f:
                f.write(png)
        except OSError:
            out = os.path.join(os.getcwd(), "entry.png")
            with open(out, "wb") as f:
                f.write(png)
    print("wrote %s %dx%d %d bytes" % (out, W, H, len(png)))


if __name__ == "__main__":
    main()
