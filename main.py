#!/usr/bin/env python3
"""Caught Red-Handed: The Guilty Cat.

Deterministic Pillow-only scene: a dramatically guilty cat beside a
freshly knocked-over coffee mug, trying very hard to look innocent.
Wordless on purpose -- the story is told by expression and evidence.
Renders at 2x and downsamples for smooth edges.
"""
import math
import os

from PIL import Image, ImageDraw, ImageFilter

W = H = 1024
S = 2  # oversample factor


def sc(v):
    return v * S


class Canvas:
    def __init__(self):
        self.img = Image.new("RGB", (W * S, H * S), (250, 226, 190))
        self.d = ImageDraw.Draw(self.img, "RGBA")

    def box(self, b):
        return [sc(b[0]), sc(b[1]), sc(b[2]), sc(b[3])]

    def pts(self, p):
        return [(sc(x), sc(y)) for x, y in p]

    def ellipse(self, b, fill=None, outline=None, width=1):
        self.d.ellipse(self.box(b), fill=fill, outline=outline,
                       width=max(1, int(sc(width))))

    def circle(self, cx, cy, r, fill=None, outline=None, width=1):
        self.ellipse([cx - r, cy - r, cx + r, cy + r], fill, outline, width)

    def poly(self, p, fill=None, outline=None, width=1, joint=None):
        self.d.polygon(self.pts(p), fill=fill, outline=outline,
                       width=max(1, int(sc(width))))

    def line(self, p, fill, width=3, joint="curve"):
        self.d.line(self.pts(p), fill=fill, width=max(1, int(sc(width))),
                    joint=joint)

    def arc(self, b, start, end, fill, width=3):
        self.d.arc(self.box(b), start, end, fill=fill,
                   width=max(1, int(sc(width))))

    def rrect(self, b, r, fill=None, outline=None, width=1):
        self.d.rounded_rectangle(self.box(b), radius=sc(r), fill=fill,
                                 outline=outline, width=max(1, int(sc(width))))

    def pieslice(self, b, start, end, fill=None, outline=None, width=1):
        self.d.pieslice(self.box(b), start, end, fill=fill, outline=outline,
                        width=max(1, int(sc(width))))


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
    d = c.d
    # Warm wall gradient
    for y in range(H):
        t = y / H
        r = int(252 - 30 * t)
        g = int(231 - 42 * t)
        b = int(196 - 52 * t)
        d.line([(0, sc(y)), (sc(W), sc(y))], fill=(r, g, b, 255), width=S)
    # Sun glow top-left
    glow = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse(c.box([-260, -300, 620, 520]), fill=(255, 240, 180, 110))
    glow = glow.filter(ImageFilter.GaussianBlur(sc(60)))
    c.img.paste(Image.alpha_composite(c.img.convert("RGBA"), glow).convert("RGB"), (0, 0))
    c.d = ImageDraw.Draw(c.img, "RGBA")

    # Window (left) with daylight
    c.rrect([56, 64, 372, 470], 18, fill=(255, 252, 244, 255), outline=(150, 105, 70, 255), width=6)
    c.rrect([78, 86, 350, 448], 10, fill=(186, 226, 240, 255))
    # sky sun + hills + cloud
    c.circle(292, 150, 40, fill=(255, 236, 150, 255))
    c.poly([(78, 448), (78, 360), (180, 300), (268, 362), (350, 322), (350, 448)],
           fill=(150, 205, 150, 255))
    c.ellipse([104, 128, 196, 168], fill=(255, 255, 255, 235))
    c.ellipse([140, 108, 226, 152], fill=(255, 255, 255, 235))
    # window cross bars
    c.line([(214, 86), (214, 448)], fill=(255, 252, 244, 255), width=14)
    c.line([(78, 267), (350, 267)], fill=(255, 252, 244, 255), width=14)
    c.line([(214, 86), (214, 448)], fill=(150, 105, 70, 255), width=3)
    c.line([(78, 267), (350, 267)], fill=(150, 105, 70, 255), width=3)
    # sill + tiny plant
    c.rrect([40, 462, 390, 492], 8, fill=(176, 124, 82, 255), outline=(130, 88, 55, 255), width=4)
    c.poly([(300, 462), (352, 462), (344, 414), (308, 414)], fill=(196, 92, 58, 255),
           outline=(140, 60, 36, 255), width=4)
    for (x, y, a) in [(326, 414, -50), (326, 414, -15), (326, 414, 25), (326, 414, 60)]:
        ex = x + 52 * math.sin(math.radians(a))
        ey = y - 58 * math.cos(math.radians(a))
        c.line(bezier((x, y), (x + (ex - x) * 0.3, y - 34), (ex, ey + 16), (ex, ey)),
               fill=(74, 150, 82, 255), width=9)
        c.ellipse([ex - 15, ey - 20, ex + 15, ey + 8], fill=(96, 176, 100, 255))

    # Hanging picture (right): a fish, cat's alibi decor
    c.rrect([800, 84, 966, 252], 10, fill=(255, 250, 238, 255),
            outline=(150, 105, 70, 255), width=7)
    c.ellipse([836, 140, 920, 196], fill=(120, 180, 205, 255))
    c.poly([(914, 168), (948, 140), (948, 196)], fill=(90, 150, 180, 255))
    c.circle(858, 162, 6, fill=INK)
    c.arc([836, 150, 880, 192], 300, 60, fill=(70, 120, 150, 255), width=4)

    # Tile backsplash band
    c.d.rectangle(c.box([0, 560, W, 720]), fill=(238, 214, 178, 255))
    for x in range(0, W + 1, 128):
        c.line([(x, 560), (x, 720)], fill=(214, 186, 146, 255), width=4)
    c.line([(0, 640), (W, 640)], fill=(214, 186, 146, 255), width=4)
    c.line([(0, 560), (W, 560)], fill=(196, 164, 120, 255), width=5)

    # Counter top
    c.d.rectangle(c.box([0, 720, W, H]), fill=(166, 112, 72, 255))
    c.d.rectangle(c.box([0, 720, W, 748]), fill=(196, 140, 92, 255))
    c.line([(0, 720), (W, 720)], fill=(120, 78, 46, 255), width=6)
    # wood grain streaks
    for i, y in enumerate(range(780, 1020, 44)):
        pts = [(x, y + 7 * math.sin(x / 140.0 + i)) for x in range(0, W + 1, 32)]
        c.line(pts, fill=(150, 98, 60, 160), width=4)


def shadow(c, cx, cy, rx, ry, alpha=70):
    sh = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    sd.ellipse(c.box([cx - rx, cy - ry, cx + rx, cy + ry]), fill=(60, 34, 18, alpha))
    sh = sh.filter(ImageFilter.GaussianBlur(sc(14)))
    base = c.img.convert("RGBA")
    c.img = Image.alpha_composite(base, sh).convert("RGB")
    c.d = ImageDraw.Draw(c.img, "RGBA")


def paw_print(c, cx, cy, s, angle_deg, fill):
    """Coffee paw print: main pad + 4 toes, rotated."""
    a = math.radians(angle_deg)
    ca, sa = math.cos(a), math.sin(a)

    def rot(x, y):
        return (cx + (x * ca - y * sa) * s, cy + (x * sa + y * ca) * s)

    # pad as blob
    pad = [rot(26 * math.cos(t), 20 * math.sin(t)) for t in
           [2 * math.pi * i / 24 for i in range(24)]]
    c.poly(pad, fill=fill)
    for (tx, ty, tr) in [(-30, -26, 10), (-11, -36, 11), (11, -36, 11), (30, -26, 10)]:
        p = rot(tx, ty)
        c.circle(p[0], p[1], tr * s, fill=fill)


def coffee_spill(c):
    # Big puddle spreading toward viewer from the mug (left foreground)
    c.poly(blob(300, 888, 300, 92, 0.10, 1.2), fill=COFFEE)
    c.poly(blob(300, 884, 268, 78, 0.10, 1.2), fill=(92, 56, 32, 255))
    c.poly(blob(252, 868, 150, 40, 0.12, 3.0), fill=COFFEE_L)
    # glossy highlight streaks
    c.arc([120, 836, 420, 916], 150, 215, fill=(255, 230, 200, 200), width=7)
    c.arc([330, 856, 560, 932], 20, 95, fill=(255, 230, 200, 150), width=6)
    # satellite droplets
    for (x, y, r) in [(640, 918, 13), (688, 884, 9), (96, 806, 10),
                      (588, 958, 16), (150, 962, 12), (716, 940, 8)]:
        c.circle(x, y, r, fill=COFFEE)
        c.circle(x - r * 0.3, y - r * 0.3, r * 0.32, fill=(255, 230, 200, 220))
    # Paw prints in coffee: trail from puddle straight to the cat. Evidence!
    paw_print(c, 486, 958, 0.8, -38, COFFEE)
    paw_print(c, 596, 978, 0.78, -30, (92, 56, 32, 255))
    paw_print(c, 706, 962, 0.75, -24, COFFEE)


def mug_and_saucer(c):
    shadow(c, 250, 836, 190, 34, 80)
    # Broken saucer shards behind mug
    c.poly([(96, 812), (196, 782), (214, 820), (130, 842)], fill=(245, 240, 230, 255),
           outline=(170, 160, 145, 255), width=4)
    c.poly([(420, 806), (492, 828), (452, 856), (404, 838)], fill=(245, 240, 230, 255),
           outline=(170, 160, 145, 255), width=4)
    c.poly([(150, 848), (206, 838), (196, 866), (146, 868)], fill=(232, 224, 208, 255),
           outline=(170, 160, 145, 255), width=3)

    # Mug on its side, mouth facing viewer-left, coffee pouring out
    # Body: tapered cylinder lying down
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
           fill=(255, 190, 180, 220), width=12)
    # Handle loop sticking up from the fallen mug
    c.arc([322, 630, 440, 740], 302, 148, fill=MUG_D, width=30)
    c.arc([322, 630, 440, 740], 302, 148, fill=MUG, width=18)
    c.arc([322, 630, 440, 740], 318, 100, fill=(232, 110, 116, 255), width=6)
    # Open mouth (ellipse) with coffee surface inside
    c.ellipse([118, 700, 228, 852], fill=(255, 246, 232, 255), outline=MUG_D, width=6)
    c.ellipse([136, 716, 214, 836], fill=COFFEE)
    c.ellipse([150, 730, 196, 800], fill=COFFEE_L)
    c.arc([146, 724, 208, 832], 120, 230, fill=(255, 230, 200, 230), width=6)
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
        c.poly(pts, fill=(96, 58, 34, 255), outline=(64, 36, 20, 255), width=3)
        c.line([(x - 13 * ca, y - 13 * sa), (x, y), (x + 13 * ca, y + 13 * sa)],
               fill=(56, 32, 18, 255), width=4)
    # Fresh steam curling off the spill
    for (sx, sy, ph) in [(210, 676, 0.0), (292, 656, 1.6)]:
        pts = [(sx + 13 * math.sin((sy - y) / 30.0 + ph), y)
               for y in range(sy, sy - 78, -8)]
        c.line(pts, fill=(255, 252, 246, 120), width=7)


def tail(c):
    # Puffed tail, spiky, curling up on the right -- pure panic
    spine = bezier((806, 800), (930, 760), (952, 600), (884, 470), 30)
    # draw as tapering spiky segments
    for i in range(len(spine) - 1):
        t = i / (len(spine) - 1)
        r = 34 + 30 * math.sin(math.pi * min(1.0, t * 1.15))
        x, y = spine[i]
        # spikes
        if i % 2 == 0:
            for k in range(5):
                a = 2 * math.pi * k / 5 + i * 0.55
                c.line([(x, y), (x + (r + 8) * math.cos(a), y + (r + 8) * math.sin(a))],
                       fill=FUR, width=18)
        c.circle(x, y, r, fill=FUR)
    # stripes on tail
    for i in (6, 12, 18, 24):
        x, y = spine[i]
        c.arc([x - 38, y - 38, x + 38, y + 38], 15, 165, fill=FUR_D, width=10)
    x, y = spine[-1]
    c.circle(x, y, 40, fill=CREAM)


def cat(c):
    shadow(c, 640, 906, 270, 46, 85)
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
    for (x, y, a) in [(548, 660, 24), (540, 724, 18), (824, 664, -24), (836, 728, -18)]:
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
    # Flattened ears (airplane ears = guilt)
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
        c.line(bezier((650 + dx, 238), (650 + dx * 1.1, 272), (650 + dx * 1.05, 300),
                      (650 + dx * 0.9, 326)), fill=FUR_D, width=15)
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
        c.circle(ix - 6, 436, 4, fill=(255, 255, 255, 220))
    # upper lids half-lowered, shifty
    c.arc([504, 344, 628, 470], 185, 355, fill=INK, width=9)
    c.arc([674, 344, 798, 470], 185, 355, fill=INK, width=9)
    # Raised worried eyebrows, slanted
    c.line(bezier((500, 338), (544, 312), (596, 308), (630, 330)), fill=FUR_DD, width=12)
    c.line(bezier((680, 330), (716, 306), (768, 308), (802, 334)), fill=FUR_DD, width=12)

    # Nose + tiny guilty mouth (small wobbly "o" of denial)
    c.poly([(632, 498), (674, 498), (653, 524)], fill=(232, 110, 120, 255),
           outline=(180, 70, 84, 255), width=4)
    c.line([(653, 524), (653, 540)], fill=INK, width=5)
    c.arc([622, 528, 654, 562], 10, 160, fill=INK, width=6)
    c.arc([652, 528, 684, 562], 20, 170, fill=INK, width=6)
    # one fang peeking, nervous
    c.poly([(668, 552), (682, 552), (675, 574)], fill=(255, 255, 255, 255),
           outline=INK, width=3)
    # Coffee drip on chin / whisker -- caught literally red-handed
    c.circle(700, 576, 10, fill=COFFEE)
    c.poly([(694, 576), (706, 576), (700, 600)], fill=COFFEE)

    # Whiskers drooping
    for (sx, sy, ex, ey) in [(572, 512, 452, 496), (570, 538, 458, 548),
                             (576, 560, 478, 594), (734, 512, 850, 494),
                             (736, 538, 848, 546), (730, 560, 828, 592)]:
        mid = ((sx + ex) / 2, (sy + ey) / 2 + 16)
        c.line(bezier((sx, sy), mid, mid, (ex, ey)), fill=(120, 84, 60, 220), width=5)

    # Sweat drops flying off
    for (x, y, s_) in [(416, 292, 1.0), (902, 252, 1.15),
                       (462, 196, 0.8), (372, 176, 0.7)]:
        drop = bezier((x, y - 40 * s_), (x + 26 * s_, y - 2 * s_),
                      (x + 20 * s_, y + 28 * s_), (x, y + 30 * s_)) + \
            bezier((x, y + 30 * s_), (x - 20 * s_, y + 28 * s_),
                   (x - 26 * s_, y - 2 * s_), (x, y - 40 * s_))
        c.poly(drop, fill=(140, 205, 245, 255), outline=(90, 160, 210, 255), width=4)
        c.circle(x - 7 * s_, y + 12 * s_, 5 * s_, fill=(255, 255, 255, 230))

    # Trembling motion lines around head/body
    for (b, a0, a1) in [([420, 380, 496, 540], 125, 175),
                        ([452, 600, 528, 780], 130, 180)]:
        c.arc(b, a0, a1, fill=(120, 84, 60, 190), width=6)

    # Innocent halo, tilted crooked -- trying too hard
    halo = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    hd = ImageDraw.Draw(halo)
    hd.ellipse(c.box([548, 150, 760, 216]), outline=(255, 205, 60, 255), width=int(sc(13)))
    hd.ellipse(c.box([548, 150, 760, 216]), outline=(255, 240, 170, 255), width=int(sc(5)))
    halo = halo.rotate(9, resample=Image.BICUBIC, center=(sc(654), sc(183)))
    base = c.img.convert("RGBA")
    c.img = Image.alpha_composite(base, halo).convert("RGB")
    c.d = ImageDraw.Draw(c.img, "RGBA")

    # Raised innocence paw, drawn last so it silhouettes clear of head/tail:
    # arm from right shoulder up beside the head, pink pads to viewer.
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
        c.arc(b, a0, a1, fill=(120, 84, 60, 200), width=6)


def vignette(c):
    v = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    vd = ImageDraw.Draw(v)
    vd.ellipse(c.box([-220, -180, W + 220, H + 220]), fill=(0, 0, 0, 0),
               outline=(80, 44, 20, 90), width=int(sc(150)))
    v = v.filter(ImageFilter.GaussianBlur(sc(70)))
    base = c.img.convert("RGBA")
    c.img = Image.alpha_composite(base, v).convert("RGB")
    c.d = ImageDraw.Draw(c.img, "RGBA")


def render():
    c = Canvas()
    background(c)
    coffee_spill(c)
    mug_and_saucer(c)
    cat(c)
    vignette(c)
    return c.img.resize((W, H), Image.LANCZOS)


def main():
    img = render()
    out = "/output/entry.png"
    try:
        os.makedirs(os.path.dirname(out), exist_ok=True)
        img.save(out, "PNG", optimize=True)
    except OSError:
        out = os.path.join(os.getcwd(), "entry.png")
        img.save(out, "PNG", optimize=True)
    print(f"wrote {out} {img.size[0]}x{img.size[1]}")


if __name__ == "__main__":
    main()
