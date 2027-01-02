"""Six drums and percussion voices: the instrument itself, and only the struck part moves."""
from math import cos, exp, pi, sin

from .kit import *


def anvil(k, v, n):
    s = mix(0.72, 1.0, v["mass"])

    def at(pts):
        return [(250 + x * s, 212 - y * s) for x, y in pts]
    horn = mix(36, 154, v["horn"])
    body = at([(-96, 104), (78, 104), (78, 80), (40, 74), (30, 46), (46, 22), (74, 14), (74, 0), (-74, 0), (-74, 14), (-46, 22), (-32, 46), (-44, 70), (-96, 78)])
    k.poly(body, B, 2.2)
    k.hatch(at([(-44, 70), (-32, 46), (-46, 22), (-10, 22), (4, 46), (2, 76)]), F, 6)
    k.poly(at([(-96, 104), (-96 - horn * .55, 102), (-96 - horn, 92), (-96 - horn, 89), (-96 - horn * .5, 82), (-96, 76)]), B, 2.2)
    k.hatch(at([(-96, 96), (-96 - horn * .9, 91), (-96 - horn * .5, 83), (-96, 78)]), D, 4)
    k.seg(*at([(-96, 97)])[0], *at([(78, 97)])[0], D, 1.5)
    hit = mix(-64, 54, v["spot"])
    hx, hy = 250 + hit * s, 212 - 104 * s
    for i in range(7 if n else 3):
        t = pi * (1.08 + .84 * i / (6 if n else 2))
        r0, r1 = 26, 26 + mix(8, 52, v["force"]) * (1 if n else .35)
        k.seg(hx + r0 * cos(t), hy - 4 + r0 * .7 * sin(t), hx + r1 * cos(t), hy - 4 + r1 * .7 * sin(t), C, 1.5)
    lift = 0 if n else mix(.25, 1, v["force"]) * (hy - 78)
    a = lift * .8 / 178
    px, py = hx + 168, hy - 24 - lift * .2

    def rot(x, y):
        return px + x * cos(a) - y * sin(a), py + x * sin(a) + y * cos(a)
    k.poly([rot(-154, -5), rot(20, -4), rot(20, 5), rot(-154, 5)], B, 2)
    k.poly([rot(-178, -22), rot(-156, -26), rot(-156, 22), rot(-178, 22)], A, 2.2)


def gong(k, v, n):
    cx, cy = 240, 120
    R = mix(54, 92, v["size"])
    k.line([(112, 214), (126, 30), (354, 30), (368, 214)], C, 3)
    for s in (-1, 1):
        k.seg(cx + s * R * .55, 32, cx + s * R * .5, cy - R * .84, D, 1.5)
    k.circ(cx, cy, R, B, 2.4)
    shade = [(cx + r * cos(a), cy + r * sin(a)) for a, r in [(t, R - 3) for t in span(20, pi * .1, pi * .9)]]
    k.hatch(shade, F, 6)
    k.hoop(cx, cy, R * .84, R * .84, D, 1.5)
    boss = mix(10, 40, v["boss"])
    k.circ(cx, cy, boss, B, 2)
    k.arc(cx - boss * .1, cy - boss * .1, boss * .62, boss * .62, pi, pi * 1.5, C, 1.5)
    m = mix(0, R * .8, v["spot"])
    mx, my = cx + m * .8, cy + m * .6
    far = 6 if n else 34
    k.line([(mx + far + 12, my + far * .6 + 8), (mx + 150, my + 74)], C, 4)
    k.circ(mx + far * .8, my + far * .5, 15, A, 2.4)
    k.hatch(ring(mx + far * .8, my + far * .5, 12, 12, 20), D, 4)
    ringn = steps(v["wash"], 1, 6)
    for i in range(ringn):
        r = boss + (R * .84 - boss) * (i + 1) / (ringn + 1)
        w = (5 if n else 1.8)
        pts = [(cx + (r + w * sin(a * (5 + i) + i)) * cos(a), cy + (r + w * sin(a * (5 + i) + i)) * sin(a)) for a in span(60, 0, TAU)]
        k.line(pts, C if n else E, 1.5)


def slit(k, v, n):
    L = mix(150, 400, v["length"])
    x0, x1, cy, r = 240 - L / 2, 240 + L / 2, 138, 52
    k.poly([(x0, cy - r)] + [(x1, cy - r)] + ring(x1, cy, 19, r, 20, 0, -pi / 2, pi / 2) + [(x0, cy + r)] + ring(x0, cy, 19, r, 20, 0, pi / 2, pi * 1.5), B, 2.2)
    k.ell(x1, cy, 19, r, B, 2)
    for i in range(1, 4):
        k.hoop(x1, cy, 19 * i / 4, r * i / 4, E, 1.5)
    for i in range(4):
        y = cy + 14 + i * 10
        k.line([(x0 - 10 + (L - 4) * t, y + 2.5 * sin(t * 11 + i * 2)) for t in span(30)], F, 1.2)
    tongue = mix(.2, .78, v["tongue"]) * L
    gap = mix(5, 17, v["slot"])
    sx0, sx1 = 240 - tongue / 2, 240 + tongue / 2
    sy = cy - r + 21
    k.poly([(sx0, sy - gap / 2), (sx1, sy - gap / 2), (sx1, sy + gap / 2), (sx0, sy + gap / 2)], C, 2)
    k.hatch([(sx0, sy - gap / 2), (sx1, sy - gap / 2), (sx1, sy + gap / 2), (sx0, sy + gap / 2)], E, 3.5)
    dy = 6 if n else 0
    k.poly([(sx0, cy - r + 1), (240, cy - r + 1 + dy), (240, sy - gap / 2 + dy), (sx0, sy - gap / 2)], A, 2.2)
    k.poly([(240, cy - r + 1), (sx1, cy - r + 1), (sx1, sy - gap / 2), (240, sy - gap / 2)], B, 2)
    bx = mix(sx0 + 8, 236, .6)
    hard = mix(25, 7, v["beater"])
    by = cy - r - hard - (0 if n else 13)
    k.seg(bx - 8, by - 8, bx - 118, max(24, by - 34), C, 3)
    k.circ(bx, by, hard, B, 2.2)
    for i in range(int(mix(0, 5, 1 - v["beater"]))):
        k.hoop(bx, by, hard * (i + 1) / 6, hard * .9, D, 1.5)
    if n:
        for i in range(3):
            k.arc(bx, cy - r, 24 + i * 18, 20 + i * 13, pi * 1.1, pi * 1.9, D, 1.5)
    for x in (x0 + 26, x1 - 26):
        k.poly([(x - 18, cy + r + 2), (x + 18, cy + r + 2), (x + 26, 213), (x - 26, 213)], C, 1.5)


def kettle(k, v, n):
    cx, top = 240, 92
    R = mix(84, 146, v["size"])
    depth = mix(54, 112, v["bowl"])
    ys = ring(cx, top, R, depth, 30, 0, 0, pi)
    k.poly(ys, B, 2.2)
    k.hatch([p for p in ring(cx, top, R - 4, depth - 4, 30, 0, .12, pi * .46)] + [(cx + 20, top + 14)], F, 6)
    sink = mix(0, 1, v["pedal"])
    k.arc(cx, top + 8 + 22 * sink, R + 6, R * .2, .04, pi - .04, C, 2)
    k.poly(ring(cx, top, R + 6, R * .2, 48), B, 2.2)
    press = mix(.15, .8, v["spot"])
    amp = 15 if n else 4
    for i in range(1, 5):
        rr = (R - 4) * i / 5
        k.hoop(cx, top + (amp * exp(-i * .5) if n else 0), rr, rr * .2, D if i < 4 else E, 1.5)
    hx = cx + R * press * .9
    k.ell(hx, top + 2, 16 + amp, (16 + amp) * .26, A, 2.2)
    k.line([(hx + 10, top - (10 if n else 34)), (hx + 104, top - 62)], C, 3)
    k.ell(hx + 3, top - (9 if n else 33), 13, 10, B, 2, K, -.4)
    for i in range(8):
        a = TAU * i / 8 + .2
        x, y = cx + (R + 6) * cos(a), top + R * .2 * sin(a)
        if sin(a) > -.2:
            k.poly([(x - 4, y - 7), (x + 4, y - 7), (x + 3, y + 16 + 22 * sink), (x - 3, y + 16 + 22 * sink)], C, 1.5)
    py = 212
    k.seg(cx - R * .6, top + depth * .82, cx - R * .8, py, C, 2)
    k.seg(cx + R * .6, top + depth * .82, cx + R * .8, py, C, 2)
    tilt = mix(-.5, .5, sink)
    k.poly([(cx - 34 * cos(tilt), 197 - 34 * sin(tilt) - 4), (cx + 34 * cos(tilt), 197 + 34 * sin(tilt) - 4), (cx + 34 * cos(tilt), 197 + 34 * sin(tilt) + 4), (cx - 34 * cos(tilt), 197 - 34 * sin(tilt) + 4)], B, 2)


def wires(k, v, n):
    cx, R, ry = 240, 158, 30
    shell = mix(20, 62, v["shell"])
    top = 55
    bot = top + shell
    k.poly(ring(cx, bot, R, ry, 30, 0, 0, pi) + ring(cx, top, R, ry, 30, 0, pi, 0), B, 2.2)
    k.ell(cx, top, R, ry, B, 2.2)
    k.hoop(cx, top, R * .92, ry * .9, D, 1.5)
    dip = 9 if n else 0
    hx = cx + 26
    k.ell(hx, top + dip, 26, 7, A, 2.2)
    k.line([(hx, top + dip - 4), (hx + 150, top - 28 if not n else top - 20)], C, 3)
    for i in range(9):
        a = pi * (i + .5) / 9
        x, y = cx + R * cos(a), ry * sin(a)
        k.seg(x, top + y + 4, x, bot + y - 2, E, 1.5)
    count = steps(v["wires"], 3, 20)
    loose = mix(0, 13, v["loose"]) * (1.5 if n else 1) + (5 if n else 0)
    gap = mix(4, 5.6, .5)
    lev = mix(0, 1, v["throw"])
    base = min(196, bot + ry + mix(24, 5, lev))
    spread = (count - 1) * gap
    spread = min(spread, 211 - base)
    for i, y in enumerate(span(count, base, base + spread)):
        half = 128 - abs(i - count / 2) * 2
        k.line([(cx - half + 2 * half * t, y + loose * .45 * sin(t * 34 + i * 1.3) * sin(pi * t)) for t in span(58)], B, 1.5)
    for s in (-1, 1):
        k.box(cx + s * 134 - 5, base - 5, 10, spread + 10, B, 2)
    px, py, a = cx + R + 12, top + 26, mix(-1.15, 1.25, lev)
    k.poly([(px + x * cos(a) - y * sin(a), py + x * sin(a) + y * cos(a)) for x, y in ((0, -7), (52, -5), (52, 5), (0, 7))], B, 2)
    k.circ(px, py, 9, C, 2)


def chimes(k, v, n):
    count = steps(v["tubes"], 4, 15)
    base = mix(70, 128, v["length"])
    grade = mix(4, 74, v["grade"])
    k.poly([(44, 34), (436, 34), (436, 44), (44, 44)], B, 2)
    xs = span(count, 72, 408)
    w = min(9, 130 / count)
    hit = round(mix(0, count - 1, v["spot"]))
    for i, x in enumerate(xs):
        l = base + grade * (1 - i / (count - 1)) - 8
        sway = (11 if i == hit else 3 if abs(i - hit) == 1 else 0) * n
        k.seg(x, 44, x + sway * .2, 56, D, 1.5)
        hot = i == hit
        y1 = min(208, 56 + l)
        k.poly([(x - w + sway * .2, 56), (x + w + sway * .2, 56), (x + w + sway, y1), (x - w + sway, y1)], A if hot else B, 2.2 if hot else 1.5)
        k.hoop(x + sway * .2, 57, w, 2.6, C, 1.5)
        k.seg(x - w * .3 + sway * .2, 64, x - w * .3 + sway, y1 - 6, E, 1.5)
    hx = xs[hit]
    my = 78
    k.poly([(hx - 50 + 14 * n, my - 14), (hx - 16 + 6 * n, my - 14), (hx - 16 + 6 * n, my + 14), (hx - 50 + 14 * n, my + 14)], B, 2.2)
    k.line([(hx - 36, my + 14), (hx - 58, my + 118)], C, 4)
