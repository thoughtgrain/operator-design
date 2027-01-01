"""Twelve engines: voices that make the sound."""
from math import cos, exp, pi, sin

from .kit import *


def harp(k, v, n):
    def neck(x):
        t = (x - 110) / 270
        return 52 + 34 * sin(pi * t) * (0.5 + 1.1 * v["tension"]) + 26 * t

    def board(x):
        return mix(206, 92, (x - 110) / 270)
    k.hatch([(110, 198), (380, 84), (404, 98), (130, 214)], F, 6)
    k.line([(104, 206), (382, 88), (404, 99), (124, 214), (104, 206)], C, 1.5)
    count = steps(v["strings"], 7, 30)
    mid = mix(0.1, 0.9, v["pluck"])
    hot = round(count * .22)
    for i, x in enumerate(span(count, 128, 366)):
        y0, y1 = neck(x), board(x)
        py = mix(y0, y1, mid)
        if i == hot:
            tip = (x + (20 if n else 11), py)
            k.line([(x, y0), tip, (x, y1)], A, 2.2)
            if n:
                k.line([(x, y0), (x - 20, py), (x, y1)], C, 1.5)
        elif n:  # the other strings answer, less the further they are
            far = 5 / (1 + abs(i - hot) * .12)
            for s in (-1, 1):
                k.line([(x + s * far * sin(pi * t), mix(y0, y1, t)) for t in span(9)], E, 1.2)
        else:
            k.seg(x, y0, x, y1, E, 1.2)
    k.line([(x, mix(neck(x), board(x), mid)) for x in span(24, 118, 378)], D, 1.5)
    k.poly([tip, (tip[0] + 26, tip[1] - 13), (tip[0] + 31, tip[1]), (tip[0] + 26, tip[1] + 13)], A, 2.2)
    top = [(x, neck(x)) for x in span(20, 104, 388)]
    k.poly(top + [(x, y - 13) for x, y in reversed(top)], B, 2)
    k.poly([(102, 50), (112, 50), (114, 208), (100, 208)], B, 2)
    w = mix(0, 262, v["damp"])
    if w > 6:
        felt = [(112, board(112) - 16), (112 + w, board(112 + w) - 16), (112 + w, board(112 + w) - 2), (112, board(112) - 2)]
        k.poly(felt, D, 1.5)
        k.hatch(felt, D, 4)


def saw(k, v, n):
    bend, bow = v["bend"], v["bow"]
    L = mix(250, 400, v["length"])
    x0 = 240 - L / 2
    amp = mix(8, 62, bend)

    def edge(t):
        return x0 + L * t, 150 - amp * sin(t * TAU * 0.86 + 0.25) - 34 * t
    top = [edge(t) for t in span(30)]
    width = [mix(52, 15, t) for t in span(30)]
    low = [(x + 4, y + w) for (x, y), w in zip(top, width)]
    if n:
        for s in (-13, 13):
            for edge_line in (top, low):
                k.line([(x, y + s * sin(i / 29 * pi * 3)) for i, (x, y) in enumerate(edge_line)], D, 1.5)
    k.poly(top + low[::-1], B, 2)
    teeth = steps(v["teeth"], 8, 44)
    for t in span(teeth, 0.03, 0.97):
        x, y = edge(t)
        y += mix(52, 15, t)
        h = mix(13, 5, v["teeth"])
        k.poly([(x - 3, y - 1), (x + 4, y - 1), (x + 1.5, y + h), (x - 0.5, y + h)], C, 1)
    hx, hy = top[0]
    k.poly([(hx - 44, hy - 6), (hx + 2, hy - 2), (hx + 6, hy + 54), (hx - 30, hy + 62), (hx - 52, hy + 30)], C, 1.5)
    k.ell(hx - 24, hy + 27, 10, 15, D, 1.5)
    bt = mix(0.22, 0.86, bow)
    bx, by = edge(bt)
    if n:
        bx, by = bx + 16, by + 20
    k.line([(bx - 50, by - 74), (bx + 46, by + 62)], A, 2.2)
    k.line(bez((bx - 50, by - 74), (bx - 20, by - 62), (bx + 52, by + 30), (bx + 46, by + 62)), C, 1.5)


def jug(k, v, n):
    s = mix(0.72, 1.05, v["size"])
    cx, base = 220, 210
    R, neckw = 82 * s, mix(10, 32, v["neck"])
    top = base - 168 * s
    prof = [(neckw, top), (neckw, top + 32 * s), (neckw + 8, top + 42 * s), (R * .86, top + 70 * s), (R, top + 104 * s),
            (R * .95, base - 22), (R * .78, base)]
    left, right = [(cx - x, y) for x, y in prof], [(cx + x, y) for x, y in prof]
    k.poly(left + right[::-1], B, 2.2)
    level = mix(base - 8, top + 74 * s, v["fill"])

    def half(y):
        for (x0, y0), (x1, y1) in zip(prof, prof[1:]):
            if y0 <= y <= y1:
                return mix(x0, x1, (y - y0) / (y1 - y0))
        return prof[-1][0]
    ys = span(10, level, base - 5)
    water = [(cx - half(y) + 5, y) for y in ys]
    k.hatch(water + [(2 * cx - x, y) for x, y in reversed(water)], E, 5, 1.2, 0)
    w = half(level) - 4
    k.ell(cx, level, w, 7 * s, A, 2)
    k.ell(cx, top, neckw + 5, 6, B, 2)
    k.line(bez((cx - neckw - 2, top + 14), (cx - 70 * s - 14, top + 4), (cx - 92 * s - 10, top + 50 * s), (cx - R * .86, top + 76 * s)), B, 5)
    reach = mix(30, 190, v["breath"])
    for i in range(5):
        y = top - 9 + (i - 2) * mix(1.5, 5, v["breath"])
        sway = 5 * n
        k.line([(cx + neckw + 8 + reach * t, y + 10 * t * (i - 2) * 0.8 + sway * sin(t * 9 + i)) for t in span(16)], C if i == 2 else D, 1.5)
    if n:
        for r in (1, 2):
            k.hoop(cx, level + r * 14, w * (1 - .1 * r), 7 * s, C, 1.5)


def flue(k, v, n):
    L = mix(150, 380, v["length"])
    x0, r = 62, 34
    y = 122
    k.hatch([(x0, y - r - 9), (x0 + L, y - r - 9), (x0 + L, y - r), (x0, y - r)], E, 4)
    k.hatch([(x0 + 44, y + r), (x0 + L, y + r), (x0 + L, y + r + 9), (x0 + 44, y + r + 9)], E, 4)
    for dy in (-r - 9, -r):
        k.seg(x0, y + dy, x0 + L, y + dy, B, 2)
    cut = mix(18, 64, v["cut"])
    for dy in (r, r + 9):
        k.seg(x0 + 8 + cut, y + dy, x0 + L, y + dy, B, 2)
    k.poly([(x0 + 8 + cut, y + r + 1), (x0 + 30 + cut, y + r - 12), (x0 + 38 + cut, y + r + 9), (x0 + 8 + cut, y + r + 9)], B, 1.5)
    k.poly([(x0 - 34, y - 5), (x0, y - r - 9), (x0 + 5, y - r - 9), (x0 + 5, y + r + 9), (x0, y + r + 9), (x0 - 34, y + 5)], B, 2)
    k.seg(0, y - 5, x0 - 34, y - 5, C, 1.5)
    k.seg(0, y + 5, x0 - 34, y + 5, C, 1.5)
    stop = v["stop"]
    lid = mix(0, 1, stop)
    ex = x0 + L
    k.poly([(ex - 7, y - r + 1), (ex + 7, y - r + 1), (ex + 7, y - r + 2 * r * lid + 2), (ex - 7, y - r + 2 * r * lid + 2)], B, 2)
    wind = mix(8, 25, v["wind"])
    start, end = x0 + 12, ex - 8
    for s in (-1, 1):
        k.line([(mix(start, end, t), y + s * wind * sin(pi * (0.5 + 2.5 * t) * (1 - .17 * stop)) * (1.2 if n else 1)) for t in span(60)], A if s == 1 else D, 2 if s == 1 else 1.5)
    for i in range(3):
        k.line([(x0 + 2 + (cut + 20) * t, y + r + 15 + i * 7 + mix(4, 26, v["wind"]) * t * t + (4 * sin(t * 8 + i) if n else 0)) for t in span(12)], D, 1.5)


def zipper(k, v, n):
    teeth = steps(v["pitch"], 9, 30)
    pull = mix(70, 400, v["open"])
    gape = mix(14, 62, v["spread"])
    cy = 120
    pitch = 470 / teeth

    def off(x):
        if x >= pull:
            return 0.0
        t = (pull - x) / pull
        return gape * (1 - (1 - t) ** 2)
    for s in (-1, 1):
        pts = [(x, cy + s * (off(x) + 22)) for x in span(28, 0, 480)]
        edge = [(x, cy + s * (off(x) + 60)) for x in span(28, 0, 480)]
        for j in range(4):
            k.line([(a[0], mix(a[1], b[1], j / 3)) for a, b in zip(pts, edge)], (D, F, F, E)[j], 1.5)
        for i in range(teeth):
            x = 6 + pitch * (i + (0.5 if s == 1 else 0))
            o = off(x)
            # past the slider the two rows mesh, so the teeth are narrower and reach past the middle
            h = mix(10, 27, v["bite"]) if o > 4 else 33
            lean = mix(0, 9, v["bite"]) if o > 4 else 0
            y = cy + s * (o + 22)
            w = pitch * (0.32 if o > 4 else 0.18)
            pts = [(x - w, y), (x + w, y), (x + w + lean, y - s * h), (x - w + lean, y - s * h)]
            k.poly(pts, B if o > 4 else C, 1.5)
    wob = 5 if n else 0
    k.poly([(pull - 20, cy - 22), (pull + 22, cy - 13), (pull + 22, cy + 13), (pull - 20, cy + 22)], A, 2.2)
    k.poly([(pull - 4, cy - 5), (pull + 50, cy - 8 + wob), (pull + 58, cy + wob), (pull + 50, cy + 8 + wob), (pull - 4, cy + 5)], A, 2)
    if n:
        for i in range(3):
            k.line([(x, cy + (i - 1) * 9 * sin((x) / 480 * pi * 6)) for x in span(40, 0, max(20, pull - 26))], D, 1.5)


def fan(k, v, n):
    cx, cy, R = 240, 122, 84
    blades = steps(v["blades"], 2, 9)
    tw = mix(0.15, 0.95, v["pitch"])
    hole = mix(R + 2, R * 0.42, v["shroud"])
    turn = mix(0, 2.4, v["speed"]) + (0.25 if n else 0)
    for b in range(blades):
        a = turn + TAU * b / blades
        w = min(0.95, 2.4 / blades) * mix(0.55, 1.0, v["pitch"])
        lead = [(r, a + (r / R) ** 1.4 * 0.5) for r in span(8, 16, R - 6)]
        trail = [(r, a + w + (r / R) * 0.5 * tw) for r in span(8, 16, R - 6)]
        pts = [(cx + r * cos(t), cy + r * sin(t)) for r, t in lead] + [(cx + r * cos(t), cy + r * sin(t)) for r, t in reversed(trail)]
        k.poly(pts, A if b == 0 else B, 2)
        if b:
            k.hatch([p for p in pts], F, 6, 1.1, a)
        drag = mix(0.05, 0.8, v["speed"]) * (1.25 if n else 1)
        for r in (R - 12, R - 30, R - 48):
            k.arc(cx, cy, r, r, a - drag, a - 0.05, D, 1.5)
    k.circ(cx, cy, 16, B, 2)
    k.circ(cx, cy, 5, C, 1.5)
    for r in (R + 2, R + 9):
        k.hoop(cx, cy, r, r, C, 2)
    if hole < R - 2:
        for i in range(36):
            a = TAU * i / 36
            k.seg(cx + hole * cos(a), cy + hole * sin(a), cx + R * cos(a), cy + R * sin(a), D, 1.5)
        k.hoop(cx, cy, hole, hole, B, 2)
    for s in (-1, 1):
        k.line([(cx + s * (R + 8), cy + 20), (cx + s * (R + 40), 212)], C, 2)
    k.seg(70, 213, 410, 213, D, 1.5)


def coil(k, v, n):
    turns = steps(v["turns"], 3, 13)
    r = mix(18, 62, v["depth"])
    length = mix(170, 410, v["ratio"])
    taper = v["taper"]
    x0 = 240 - length / 2
    cy = 122

    def rad(t):
        return r * mix(1, abs(1 - 2 * t) * 1.15 + .12, taper)

    def at(t, ph=0):
        a = t * turns * TAU
        return x0 + length * t - .34 * length / turns * sin(a), cy - rad(t) * cos(a), sin(a)
    per = 26
    for front in (False, True):
        for i in range(turns * 2):
            lo, hi = i / (turns * 2), (i + 1) / (turns * 2)
            pts = [at(t) for t in span(per, lo, hi)]
            is_front = pts[per // 2][2] > 0
            if is_front == front:
                mid = abs((i + .5) / (turns * 2) - 0.5) < (0.5 / turns)
                col = (A if mid else B) if front else E
                if front:
                    k.line([p[:2] for p in pts], K, 7)
                k.line([p[:2] for p in pts], col, 3 if front else 2)
        if not front:
            k.seg(20, cy, 460, cy, C, 2)
    k.line([(20, cy), (x0, cy), at(0)[:2]], C, 2)
    k.line([at(1)[:2], (x0 + length, cy), (460, cy)], C, 2)
    if n:
        for s in (-1, 1):
            k.line([(x0 + length * t, cy + s * (rad(t) + 14)) for t in span(40)], C, 1.5)
            k.line([(x0 + length * t, cy + s * (rad(t) + 24)) for t in span(40)], E, 1.5)


def spanbridge(k, v, n):
    towers = (118, 362)
    deck = 168
    top = mix(112, 46, v["height"])
    sag = mix(0.25, 0.97, v["slack"])
    sway = (12 if n else 0)

    def deckY(x):
        load = mix(0, 26, v["load"])
        return deck + load * exp(-((x - 240) / 70) ** 2) + sway * sin((x - 118) / 244 * TAU) * (1 if 118 < x < 362 else 0)

    def cable(x):
        if x < towers[0]:
            return mix(deck, top, x / towers[0])
        if x > towers[1]:
            return mix(top, deck, (x - towers[1]) / (480 - towers[1]))
        t = (x - 240) / 122
        return mix(top + (deck - 8 - top) * sag, top, t * t)
    for t in towers:
        k.poly([(t - 9, top - 6), (t + 9, top - 6), (t + 12, 213), (t - 12, 213)], B, 2)
        for y in span(5, top + 14, 200):
            k.line([(t - 8, y), (t + 8, y + 16)], E, 1.2)
    hangers = steps(v["strings"], 9, 47)
    for i, x in enumerate(span(hangers, 8, 472)):
        if min(abs(x - t) for t in towers) < 12:
            continue
        k.seg(x, cable(x), x, deckY(x), D if i % 2 else C, 1.5)
    for s in ((0, 118), (118, 362), (362, 480)):
        k.line([(x, cable(x)) for x in span(30, *s)], A, 2.2)
    d = [(x, deckY(x)) for x in span(31, 0, 480)]
    k.poly(d + [(x, y + 8) for x, y in reversed(d)], B, 1.5)
    if v["load"] > .04:
        s = mix(6, 17, v["load"])
        y = deckY(240)
        k.poly([(240 - s, y - 2), (240 - s, y - s * 1.3), (240 + s, y - s * 1.3), (240 + s, y - 2)], C, 1.5)
        k.hatch([(240 - s, y - 2), (240 - s, y - s * 1.3), (240 + s, y - s * 1.3), (240 + s, y - 2)], D, 4)
    for i in range(3):
        k.line([(x, 204 + i * 5 + 1.5 * sin(x / 16 + i)) for x in span(60, 140, 340)], F, 1.2)


def goblet(k, v, n):
    cx = 240
    R = mix(54, 100, v["size"])
    rim, bowl = 54, 54 + mix(74, 100, v["size"])

    def half(y):
        t = clamp((y - rim) / (bowl - rim))
        return R * (1 - t ** 2.6) ** 0.5 * (0.9 + .1 * (1 - t)) + 4
    ys = span(20, rim, bowl)
    side = [(cx - half(y), y) for y in ys]
    k.poly(side + [(2 * cx - x, y) for x, y in reversed(side)], C, 2)
    lvl = mix(bowl - 10, rim + 10, v["fill"])
    wys = span(12, lvl, bowl - 3)
    water = [(cx - half(y) + 6, y) for y in wys]
    if lvl < bowl - 9:
        k.hatch(water + [(2 * cx - x, y) for x, y in reversed(water)], F, 6, 1.2, 0)
    k.ell(cx, lvl, half(lvl) - 5, half(lvl) * .15, B, 1.5)
    waves = 2 if v["rub"] < .3 else 3 if v["rub"] < .7 else 5
    wob = (10 if n else 2.5) * (0.5 + v["rub"])

    def rimline(s):
        pts = [(p[0] + s * wob * cos(waves * a) * cos(a), p[1] + s * wob * .6 * cos(waves * a) * sin(a))
               for p, a in zip(ring(cx, rim, R + 4, R * .2, 60), span(61, 0, TAU))]
        return pts + pts[:1]
    k.solid(ring(cx, rim, R + 2, R * .2, 48), K)
    if n:
        k.line(rimline(-1), D, 1.5)
        for q in (.3, .62):
            k.hoop(cx, lvl, (half(lvl) - 5) * q, half(lvl) * .15 * q, C, 1.5)
        for q in (1, 2):
            for a0 in (-.5, pi - .5):
                k.arc(cx, rim + 14, R + 6 + 15 * q, 26 + 13 * q, a0, a0 + 1, D, 1.5)
    k.line(rimline(1), A, 2.2)
    a = mix(0.25, pi - .25, v["rub"])
    fx, fy = cx + (R + 4) * cos(a), rim + R * .2 * sin(a)
    k.arc(cx, rim, R + 17, R * .2 + 10, 0.1, a, C, 2)
    k.poly([(fx - 7, fy - 1), (fx + 7, fy - 1), (fx + 22, fy - 34), (fx + 6, fy - 36)], B, 2)
    foot = 212
    sw = mix(3, 13, v["stem"])
    k.poly([(cx - sw, bowl), (cx + sw, bowl), (cx + sw * .7, foot - 16), (cx + 46, foot - 3), (cx - 46, foot - 3), (cx - sw * .7, foot - 16)], C, 2)
    k.ell(cx, foot - 3, mix(38, 66, v["stem"]), 6, C, 2)


def rake(k, v, n):
    tines = steps(v["voices"], 2, 11)
    fanw = mix(26, 200, v["detune"])
    hub = (240, 48)
    k.poly([(234, 22), (246, 22), (248, 52), (232, 52)], B, 2)
    y1 = 176
    dig = mix(0, 30, v["depth"])
    for i, t in enumerate(span(tines, -1, 1)):
        x = 240 + t * fanw
        hot = i == tines // 2
        pts = bez(hub, (240 + t * fanw * .2, 90), (x, 100), (x, y1 - 8), 20)
        pts += [(x, y1 - 8 + dig * .5), (x + 7, y1 + 6 + dig)]
        if n:
            for s in (-1, 1):
                k.line([(px + s * 7 * sin(pi * u), py) for (px, py), u in zip(pts[:20], span(20))], D, 1.5)
        k.line(pts, A if hot else B, 3 if hot else 2)
        amp = mix(2, 10, v["drag"]) * (1.5 if n else 1)
        y = y1 + 10 + dig * .4
        for s in (-4, 4):
            k.line([(x + s + amp * sin(u * 7 + i * 1.7 * v["drag"]), mix(y, 219, u)) for u in span(12)], D, 1.5)
    half = fanw * .62
    k.line([(240 - half, 112 + 14), (240, 106), (240 + half, 112 + 14)], C, 2.2)
    k.line([(0, y1 + 8), (480, y1 + 8)], E, 1.5)
    for r in range(int(mix(2, 15, v["drag"]))):
        x = (r * 97 + 31) % 470
        k.circ(x + 4, 192 + (r * 41) % 20, 3.2, D, 1.5)
    k.circ(*hub, 9, B, 2)


def throat(k, v, n):
    x0, x1, mid = 48, 430, 118

    def gap(t):
        base = 40
        tongue = mix(0, 36, v["tongue"]) * exp(-((t - mix(.25, .7, v["place"])) / .13) ** 2)
        lips = mix(30, 2, v["lips"]) * exp(-((t - 1) / .1) ** 2)
        return base - tongue - lips, tongue
    ts = span(31)
    roof = [(mix(x0, x1, t), mid - 42 - 16 * sin(pi * t) + mix(30, 2, v["lips"]) * .55 * exp(-((t - 1) / .1) ** 2)) for t in ts]
    floor = [(mix(x0, x1, t), mid + 40 - gap(t)[1] * 1.75 - mix(30, 2, v["lips"]) * .55 * exp(-((t - 1) / .1) ** 2)) for t in ts]
    k.hatch(roof + [(x1, 50), (x0, 50)], F, 7)
    k.hatch(floor + [(x1, 206), (x0, 206)], F, 7)
    k.line(roof, B, 2.2)
    k.line(floor, B, 2.2)
    k.line([(x1, roof[-1][1]), (x1 + 8, roof[-1][1] - 12), (x1 + 4, 54)], B, 2)
    k.line([(x1, floor[-1][1]), (x1 + 8, floor[-1][1] + 12), (x1 + 4, 204)], B, 2)
    fold = mix(3, 15, v["breath"]) * (1.5 if n else 1)
    k.poly([(x0 - 18, roof[0][1] - 6), (x0 + 2, roof[0][1] - 4), (x0 + 10, mid - fold), (x0 - 4, mid - fold)], C, 2)
    k.poly([(x0 - 18, floor[0][1] + 6), (x0 + 2, floor[0][1] + 4), (x0 + 10, mid + fold), (x0 - 4, mid + fold)], C, 2)

    def height(wall, t):
        i = min(29, int(t * 30))
        return mix(wall[i][1], wall[i + 1][1], t * 30 - i)
    lines = 5
    for j in range(lines):
        f = (j + 1) / (lines + 1)
        amp = mix(0, 4, v["breath"]) + (3 if n else 0)
        pts = [(mix(x0 + 14, x1 + 34, t), mix(height(roof, t), height(floor, t), f) + amp * sin(t * 30 + j)) for t in span(44)]
        k.line(pts, A if j == 2 else D, 2 if j == 2 else 1.5)


def tines(k, v, n):
    count = steps(v["tines"], 5, 17)
    arch = mix(-1, 1, v["spread"])
    k.poly([(92, 122), (388, 122), (404, 214), (76, 214)], C, 2)
    hole = mix(8, 30, v["body"])
    if n:
        for q in (1, 2, 3, 4):
            k.hoop(240, 180, hole + 26 * q, min(31, hole + 5 * q), D, 1.5)
    k.circ(240, 176, hole, B, 2)
    k.hatch(ring(240, 176, mix(6, 27, v["body"]), mix(6, 27, v["body"]), 24), E, 5)
    for i, t in enumerate(span(count, -1, 1)):
        x = 240 + t * 132
        w = min(8, 108 / count)
        l = min(112, mix(30, 98, v["length"]) * (1 - .32 * abs(t) * (1 + arch) + .3 * abs(t) * (1 - arch) - .12))
        y = 140 - l
        hot = i == count // 2
        lift = max(26 - y, (-18 if hot else -7 if abs(i - count // 2) == 1 else 0) * n)
        k.poly([(x - w, 148), (x - w, y + 6 + lift), (x - w * .5, y + lift), (x + w * .5, y + lift), (x + w, y + 6 + lift), (x + w, 148)], A if hot else B, 2)
        if n and hot:
            for s in (1, 2, 3):
                k.arc(x, y - 4, 16 * s + 6, 12 * s, pi * 1.15, pi * 1.85, C, 1.5)
    k.poly([(98, 128), (382, 128), (384, 136), (96, 136)], B, 2)
    k.poly([(96, 142), (384, 142), (385, 147), (95, 147)], D, 1.5)
