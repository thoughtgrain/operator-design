"""Five samplers: the sample is the material, so it's always the thing being handled.

The device hands a sample engine 96 low/high pairs (docs/display.md, Sample overview). WAVE stands in for them here.
"""
from math import cos, exp, pi, sin

from .kit import *

WAVE = [min(1.0, (exp(-((i % 24) / 7.0)) * (.98 if i % 48 < 24 else .72) + .1 * abs(sin(i * 1.7)) + .05)) for i in range(96)]


def wave(k, x0, x1, y, h, lo=0, hi=95, c=C, w=2.0, step=None):
    """The overview as bars between two bins."""
    n = max(2, int((x1 - x0) / (step or 5)))
    for i in range(n):
        a = WAVE[int(clamp(mix(lo, hi, i / (n - 1)), 0, 95))] * h
        x = mix(x0, x1, (i + .5) / n)
        k.solid([(x - w / 2, y - a - 1), (x + w / 2, y - a - 1), (x + w / 2, y + a + 1), (x - w / 2, y + a + 1)], c)


def reel(k, v, n):
    pos = v["start"]
    a = 2.2 * pos + (.95 if n else 0)
    for s, fullness in ((-1, 1 - pos), (1, pos)):
        cx, cy = 240 + s * 128, 97
        pack = mix(24, 58, fullness)
        k.circ(cx, cy, 64, B, 2)
        k.circ(cx, cy, pack, C, 1.5)
        for r in span(int(max(1, (pack - 20) / 7)), 24, max(25, pack - 4)):
            k.hoop(cx, cy, r, r, F, 1.2)
        for j in range(3):
            t = a + TAU * j / 3
            k.line([(cx + 20 * cos(t), cy + 20 * sin(t)), (cx + 60 * cos(t), cy + 60 * sin(t))], C, 2)
        k.circ(cx, cy, 16, B, 2)
        k.circ(cx, cy, 5, C, 1.5)
    y = 182
    k.line([(112 - 58, 110), (92, y)], C, 2)
    k.line([(368 + 58, 110), (388, y)], C, 2)
    lo = pos * 70 + (5 if n else 0)
    width = mix(20, 95, v["length"])
    wave(k, 96, 384, y, 20, lo, min(95, lo + width * .6), D, 2)
    k.seg(92, y - 22, 388, y - 22, C, 1.5)
    k.seg(92, y + 22, 388, y + 22, C, 1.5)
    win = mix(22, 250, v["length"])
    k.line([(240 - win / 2, y - 28), (240 - win / 2, y + 28)], A, 2.4)
    k.line([(240 + win / 2, y - 28), (240 + win / 2, y + 28)], B, 2)
    wow = mix(0, 11, v["wow"])
    for edge in (39, 46):  # both edges of the tape
        k.line([(112 + 256 * t, edge + wow * sin(t * 15)) for t in span(40)] if wow > 1 else [(112, edge), (368, edge)], D, 1.5)
    sp = mix(6, 34, v["speed"])
    for s in (-1, 1):
        for r in (69, 74):
            k.arc(240 + s * 128, 97, r, r, -pi / 2, -pi / 2 + sp / 34 * 2.9, B, 2)


def flipbook(k, v, n):
    pages = steps(v["pages"], 4, 15)
    bend = mix(.1, 1.0, v["flick"])
    at = mix(.12, .88, v["page"])
    hx, hy = 240, 190
    L = 186

    def leaf(ang, curl):
        """One page from the spine: angle up from the right, bending by curl towards its free edge."""
        pts, x, y = [(hx, hy)], hx, hy
        for u in span(17, 0, 1):
            a = ang + curl * u
            x, y = x + L / 17 * cos(a), y - L / 17 * sin(a) * .84
            pts.append((x, min(y, hy - 1)))
        return pts
    for s in (-1, 1):
        k.poly([(hx, 192), (hx + s * 206, 192), (hx + s * 206, 210), (hx, 210)], B, 2)
        for y in (197.5, 203.5):
            k.seg(hx + s * 4, y, hx + s * 203, y, E, 1.2)
    hot = min(range(pages), key=lambda i: abs(i / (pages - 1) - at))
    hot = min(max(hot, 1), pages - 2)
    left, right = hot, pages - 1 - hot
    open_ = mix(.1, 1.12, v["spread"]) + (.12 if n else 0)
    for i in range(left):
        k.line(leaf(pi - .1 - open_ * (i + 1) / left, .5 * bend * (i + 1) / left), D, 1.5)
    for i in range(right):
        k.line(leaf(.1 + open_ * (i + 1) / right, -.5 * bend * (i + 1) / right), C, 1.5)
    pts = leaf(pi / 2 - .2 + .85 * bend * .5 + (.62 if n else 0), -.85 * bend)
    k.line(pts, A, 2.4)
    for q in range(13):
        h = WAVE[int((hot / pages * 80 + q * 2) % 96)] * 15
        x, y = pts[4 + q]
        k.seg(x - h, y, x + h, y, B, 2)


def shred(k, v, n):
    strips = steps(v["slices"], 4, 20)
    k.poly([(64, 92), (416, 92), (404, 118), (76, 118)], B, 2.2)
    feed = mix(0, 30, v["feed"])
    k.poly([(96, 26 + feed), (384, 26 + feed), (384, 91), (96, 91)], C, 1.5)
    wave(k, 104, 376, 60 + feed * .5, 24 - feed * .4, 0, 95, C, 2)
    w = 288 / strips
    step = 7 if strips % 7 else 5
    keys = [(mix(i, (i * step + 3) % strips, v["shuffle"]), i) for i in range(strips)]
    place = {i: q for q, (_, i) in enumerate(sorted(keys))}
    for i in range(strips):
        order = place[i]
        x = 96 + w * order
        drop = mix(0, 30, v["gap"]) * ((i * 5) % 4) / 3
        sway = 9 if n else 0
        y0, y1 = 120, 176 + drop
        hot = i == strips // 2
        g = mix(1, w * .28, v["gap"])
        k.poly([(x + g, y0), (x + w - g, y0), (x + w - g + sway, y1), (x + g + sway, y1)], A if hot else C, 2.2 if hot else 1.5)
        bars = max(1, int((w - 2 * g) / 6))
        for b in range(bars):
            h = WAVE[int(clamp((i + (b + .5) / bars) / strips * 95, 0, 95))] * 22
            xx = x + g + (w - 2 * g) * (b + .5) / bars + sway * .5
            k.seg(xx, 148 - h - 1, xx + .01, 148 + h + 1, B if hot else D, 2)
    for i in range(12):
        x = 88 + i * 27.6
        k.circ(x, 105, 7, C, 1.5)
        k.seg(x - 5 * cos(i), 105 - 5 * sin(i), x + 5 * cos(i), 105 + 5 * sin(i), D, 1.5)


def carousel(k, v, n):
    slots = steps(v["slots"], 6, 22)
    cam = Cam(0, mix(.2, .54, v["tilt"]), 1, 240, 135)
    R, r = 152, 100
    turn = v["slide"] * 2.2 + (.14 if n else 0)
    k.poly(cam.many([(R * cos(a), 0, R * sin(a)) for a in span(49, 0, TAU)[:-1]]), B, 2)
    items = []
    for i in range(slots):
        a = TAU * i / slots + turn
        items.append((sin(a), a, i))
    front = max(items)[2]
    hub = False
    for depth, a, i in sorted(items):
        if depth > 0 and not hub:
            hub = True
            k.poly(cam.many([(66 * cos(a), 0, 66 * sin(a)) for a in span(49, 0, TAU)[:-1]]), C, 2)
            k.poly(cam.many([(22 * cos(a), 0, 22 * sin(a)) for a in span(33, 0, TAU)[:-1]]), B, 2)
        hot = i == front
        h = mix(15, 40, v["size"]) + (20 if hot and n else 10 if hot else 0)
        ca, sa = cos(a), sin(a)
        b = 4 if not hot else (30 if n else 14)
        quad = cam.many([(r * ca, b, r * sa), ((R - 8) * ca, b, (R - 8) * sa), ((R - 8) * ca, b + h, (R - 8) * sa), (r * ca, b + h, r * sa)])
        if abs(ca) < .16:
            x, y = cam(0, b, (r + R) / 2 * (1 if sa > 0 else -1))
            quad = [(x - 24, y), (x + 24, y), (x + 24, y - h), (x - 24, y - h)] if hot else [(x - 5 - 20 * abs(ca), y), (x + 5 + 20 * abs(ca), y), (x + 5 + 20 * abs(ca), y - h), (x - 5 - 20 * abs(ca), y - h)]
        k.poly(quad, A if hot else B if depth > 0 else D, 2.2 if hot else 1.5)
        if hot:
            x = sum(p[0] for p in quad) / 4
            y = sum(p[1] for p in quad) / 4
            half = max(8, (max(p[0] for p in quad) - min(p[0] for p in quad)) / 2 - 6)
            wave(k, x - half, x + half, y, h * .3, i * 4 % 60, i * 4 % 60 + 24, B, 2, 5)


def loupe(k, v, n):
    wave(k, 0, 480, 120, 74, 0, 95, F, 2, 5)
    x = mix(96, 384, v["spot"])
    R = mix(46, 84, v["window"])
    cy = 121
    k.circ(x, cy, R + 7, B, 2.4)
    k.circ(x, cy, R, A, 2.4)
    zoom = mix(1, 5, v["zoom"])
    bins = 2 * R / 5 / zoom
    centre = x / 480 * 95 + (9 if n else 0)
    step = mix(5, 13, v["zoom"])
    m = int(2 * R / step)
    grain = mix(0, 1, v["grain"])
    for i in range(m):
        dx = mix(-R + step * .6, R - step * .6, i / max(1, m - 1))
        lim = (max(0, (R - 5) ** 2 - dx * dx)) ** .5
        h = min(lim, WAVE[int(clamp(centre + dx / R * bins / 2, 0, 95))] * 88 * (1.14 if n else 1))
        sh = (i % 3 - 1) * 22 * grain
        top, bot = max(-lim, -h + sh), min(lim, h + sh)
        if bot - top > 3:
            w = mix(2.2, 5, v["zoom"])
            k.solid([(x + dx - w / 2, cy + top), (x + dx + w / 2, cy + top), (x + dx + w / 2, cy + bot), (x + dx - w / 2, cy + bot)], B)
    a = pi * .25
    s = 1 if x < 260 else -1
    p = (x + s * (R + 8) * cos(a), cy + (R + 8) * sin(a))
    q = (p[0] + s * 62, p[1] + 62)
    k.line([p, q], B, 10)
    k.line([p, q], K, 6)
