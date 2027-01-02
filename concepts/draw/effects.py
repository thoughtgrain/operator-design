"""Thirteen effects: the object does to the signal what the effect does to the sound."""
from math import atan2, cos, exp, floor, pi, sin

from .kit import *

# Rest positions that differ from the preview's 0.45, so the contact sheet shows the real defaults.
PEEK = {
    "louver": {"angle": 0.5, "depth": 0.5},
    "press": {"threshold": 0.5, "ratio": 0.4, "gain": 0.35, "release": 0.3},
    "stairs": {"repeats": 0.5, "decay": 0.6},
    "hourglass": {"length": 0.65, "hold": 0.5, "grain": 0.4, "spray": 0.4},
    "mangle": {"drive": 0.3, "press": 0.5, "bias": 0, "knee": 0.5},
    "periscope": {"shift": 0.792, "fine": 0.5, "window": 0.35, "mix": 0.7},
    "funnel": {"centre": 0.5},
    "grater": {"crush": 0.35, "hold": 0.35, "jitter": 0, "drive": 0.4},
    "vane": {"width": 0.65, "centre": 0.5, "shape": 0},
    "ladder": {"cutoff": 0.6, "res": 0.3, "slope": 1, "drive": 0},
}


def _rand(i, j=0):
    """A fixed scatter value 0..1 for the pair (i, j)."""
    return (sin(i * 127.1 + j * 311.7 + 1.3) * 43758.5453) % 1


def _coils(k, x0, x1, centre, r, turns, hot):
    """A helix along x as hidden-line halves: back halves first, then front halves with a dark edge."""
    def at(t):
        a = t * turns * TAU
        return x0 + (x1 - x0) * t + 7 * sin(a), centre(t) - r * cos(a)
    halves = turns * 2
    for front in (False, True):
        for i in range(halves):
            if (i % 2 == 0) != front:
                continue
            pts = [at(t) for t in span(14, i / halves, (i + 1) / halves)]
            if front:
                k.line(pts, K, 6)
                k.line(pts, A if hot((i + .5) / halves) else B, 2.5)
            else:
                k.line(pts, D, 1.5)


def spring(k, v, n):
    length, tension, drip, mixv = v["length"], v["tension"], v["drip"], v["mix"]
    x0, x1 = 62, mix(220, 424, length)
    r = mix(9, 27, mixv)
    turns = steps(1 - tension, 9, 22)
    amp = mix(0, 19, drip)
    ph = 2.4 if n else 0
    # the tank: a tray behind the springs
    k.poly([(20, 30), (460, 30), (460, 212), (20, 212)], D, 1.5)
    k.poly([(27, 37), (453, 37), (453, 205), (27, 205)], F, 1.2)
    k.hatch([(x1 + 16, 37), (453, 37), (453, 205), (x1 + 16, 205)], F, 8)
    for row, cy in enumerate((77, 165)):
        def centre(t, cy=cy, row=row):
            return cy + sin(pi * t) * (amp * sin(t * TAU * 1.5 + ph + row * .9) + (7 * sin(t * TAU * 2.5 + row) if n else 0))
        k.seg(x0, cy, x1, cy, F, 1.2)
        _coils(k, x0 + 9, x1 - 9, centre, r, turns, lambda t, row=row: row == 0 and abs(t - (.66 if n else .3)) < .09)
    for x, s in ((x0, -1), (x1, 1)):
        k.poly([(x - 7, 42), (x + 7, 42), (x + 7, 200), (x - 7, 200)], B, 2)
        for cy in (77, 165):
            k.box(x - 7 + (-15 if s < 0 else 14), cy - 13, 15, 26, C, 1.5)
            k.circ(x, cy, 4, C, 1.5)


def louver(k, v, n):
    angle, slats, rate, depth = v["angle"], v["slats"], v["rate"], v["depth"]
    x0, x1, cy, H = 44, 436, 121, 76
    count = steps(slats, 5, 16)
    pitch = (x1 - x0) / count
    k.poly([(26, 26), (454, 26), (454, 216), (26, 216)], C, 2)
    k.poly([(38, 36), (442, 36), (442, 206), (38, 206)], D, 1.5)
    k.seg(38, 121, 442, 121, F, 1.2)
    mid = count // 2
    for i in range(count):
        x = x0 + pitch * (i + .5)
        swing = mix(0, .62, depth) * sin(TAU * mix(.5, 3.5, rate) * (i + .5) / count + (2.2 if n else 0))
        th = clamp(mix(.06, .9, angle) * 1.0 + swing * .8, .03, .97) * pi / 2
        w = pitch * .54
        dx, dz = w * cos(th), w * sin(th)
        a, b = H * (1 + dz / 260), H * (1 - dz / 260)
        pts = [(x - dx, cy - a), (x + dx + .8, cy - b), (x + dx + .8, cy + b), (x - dx, cy + a)]
        k.poly(pts, A if i == mid else B, 2)
        if dx > 5:
            q = [(mix(x - dx, x + dx, t), y) for t, y in ((.0, cy + a * .1), (1, cy + b * .1), (1, cy + b - 3), (0, cy + a - 3))]
            k.hatch(q, E if i == mid else F, 6)
        for s in (-1, 1):
            k.seg(x, cy + s * (H + 9), x, cy + s * (H + 1), D, 1.5)


def press(k, v, n):
    thr, ratio, gain, rel = v["threshold"], v["ratio"], v["gain"], v["release"]
    cy, cx = 124, 240
    gap = mix(7, 40, thr) - (3 if n else 0)
    ram, half = mix(9, 64, ratio), 74
    for x in (cx - 92, cx + 92):
        k.box(x - 8, 40, 16, 172, C, 1.5)
        for y in span(7, 62, 196):
            k.seg(x - 7, y, x + 7, y - 8, F, 1.2)
    k.poly([(cx - 112, 26), (cx + 112, 26), (cx + 112, 46), (cx - 112, 46)], B, 2)
    k.poly([(cx - 112, 202), (cx + 112, 202), (cx + 112, 216), (cx - 112, 216)], B, 2)
    top, bot = cy - gap, cy + gap
    for s, face, wall in ((-1, top, 46), (1, bot, 202)):
        k.box(cx - ram, min(face + s * 14, wall), 2 * ram, abs(wall - face) - 14, B, 2)
        k.hatch([(cx, min(face + s * 14, wall) + 2), (cx + ram - 2, min(face + s * 14, wall) + 2),
                 (cx + ram - 2, max(face + s * 14, wall) - 2), (cx, max(face + s * 14, wall) - 2)], F, 5)
        k.box(cx - half, min(face, face + s * 14), 2 * half, 14, B, 2)
    out = mix(12, 74, gain)
    full = mix(cx + half + 14, 476, rel)

    def env(x):
        if x < cx - half - 26:
            return 52.0
        if x < cx - half:
            return mix(52, gap - 4, (x - cx + half + 26) / 26)
        if x < cx + half:
            return gap - 4
        t = clamp((x - cx - half) / (full - cx - half))
        return mix(gap - 4, out, t ** 1.8)
    ph = 2.6 if n else 0
    k.line([(x, cy + env(x) * sin(x * .31 + ph)) for x in span(330, 0, 480)], A, 2)


def sluice(k, v, n):
    thr, att, rel, flo = v["threshold"], v["attack"], v["release"], v["floor"]
    gx, bed, sill = 236, 206, 172
    lx, rx = gx - 24 - mix(4, 170, att), gx + 24 + mix(4, 176, rel)
    gate = mix(148, 66, thr)
    up = 86 if n else 124
    down = mix(198, 136, flo) - (8 if n else 0)
    spill = up < gate - 3

    def ground(x):
        if x < gx:
            return mix(bed, sill, clamp((x - lx) / (gx - 24 - lx)))
        return mix(sill, bed, clamp((x - gx - 24) / (rx - gx - 24)))

    def water(a, b, level, seed):
        y = level + 9
        row = 0
        while y < bed - 2:
            xs = [x for x in span(61, a, b) if ground(x) > y + 3]
            if len(xs) > 1:
                k.line([(x, y + 1.6 * sin(x / 13 + row * 1.9 + seed + (2 if n else 0))) for x in span(31, xs[0], xs[-1])], F if row % 2 else E, 1.2)
            y += 10
            row += 1
    # the level the water has to pass, marked along the canal on the side the sound comes from
    k.seg(0, gate, gx - 20, gate, C, 1.8)
    for x in span(6, 16, 196):
        k.seg(x, gate, x, gate + 6, C, 1.5)
    water(0, gx - 9, up, 0)
    water(gx + 11, 480, down, 2)
    # the canal floor, cut through
    prof = [(0, bed), (lx, bed), (gx - 24, sill), (gx + 24, sill), (rx, bed), (480, bed)]
    k.hatch(prof + [(480, 219), (0, 219)], E, 6)
    k.line(prof, B, 2)
    wave = 3.5 if n else 1.2
    k.line([(x, up + wave * sin(x / 15)) for x in span(50, 0, gx - 8)], A, 2.2)
    k.line([(x, min(ground(x) - 2, down + wave * sin(x / 12 + 1))) for x in span(50, gx + 10, 480)], C, 2)
    if spill:
        reach = 34 + (gate - up) * .9
        fall = down - up
        for j in range(4):
            o = j * 7
            k.line(bez((gx - 8, up + 1 + o * .8), (gx + reach * .7 - o, up + 2 + o), (gx + reach - o, up + fall * .5), (gx + reach + 6 - o, down)), B if j == 0 else D, 2 if j == 0 else 1.5)
        for j in range(3):
            k.arc(gx + reach, down + 2, 14 + j * 13, 5 + j * 4, pi, TAU, C, 1.5)
    # guides, beam, screw and wheel
    for s in (-1, 1):
        k.box(gx + s * 17 - 4, 50, 8, sill - 50, C, 1.5)
    k.box(gx - 5, 42, 10, max(4, gate - 42), D, 1.5)
    for y in span(max(2, int((gate - 50) / 6)), 54, gate - 4):
        k.seg(gx - 5, y + 2, gx + 5, y - 2, D, 1.2)
    k.poly([(gx - 12, gate), (gx + 12, gate), (gx + 12, sill), (gx - 12, sill)], B, 2.2)
    k.hatch([(gx - 12, gate), (gx + 12, gate), (gx + 12, sill), (gx - 12, sill)], C, 5)
    k.box(gx - 30, 44, 60, 9, B, 2)
    k.ell(gx, 33, 34, 7, B, 2)
    k.ell(gx, 33, 8, 2.5, C, 1.5)
    turn = 1.1 if n else .3
    for j in range(3):
        a = turn + j * TAU / 3
        k.seg(gx + 8 * cos(a), 33 + 2.5 * sin(a), gx + 32 * cos(a), 33 + 6.5 * sin(a), C, 1.5)


def stairs(k, v, n):
    time, reps, decay, slope = v["time"], v["repeats"], v["decay"], v["slope"]
    tw = mix(30, 94, time)
    drop = mix(40, 122, slope)
    count = int(480 / tw) + 2
    rise = drop * tw / 480
    dx, dy = 20, 8
    x0 = -18
    top = 202 - drop

    def tread(i):
        return top + rise * i
    bounces = min(steps(reps, 1, 8), count - 1)
    for i in range(count - 1, -1, -1):
        x, y = x0 + tw * i, tread(i)
        c, w = (B, 2) if i <= bounces else (F, 1.2)  # the steps the ball lands on are the bright ones
        k.poly([(x, y), (x + tw, y), (x + tw + dx, y - dy), (x + dx, y - dy)], c, w)
        k.poly([(x + tw, y), (x + tw + dx, y - dy), (x + tw + dx, y - dy + rise), (x + tw, y + rise)], c, w)
    face = [(x0, 219)]
    for i in range(count):
        face += [(x0 + tw * i, tread(i)), (x0 + tw * (i + 1), tread(i))]
    face += [(x0 + tw * count, 219)]
    k.solid(face, K)
    k.hatch(face, F, 7)
    lit = 2 * bounces + 2
    k.line(face[lit:-1], E, 1.5)
    k.line(face[1:lit + 1], B, 2)
    keep = mix(.5, .97, decay)
    r = 9

    def land(i):
        return x0 + tw * (i + .5) + dx / 2, tread(i) - dy / 2 - r

    def hop(i, t):
        (ax, ay), (bx, by) = land(i), land(i + 1)
        h = min(42, (ay + by) / 2 - 36) * keep ** i
        return mix(ax, bx, t), mix(ay, by, t) - 4 * h * t * (1 - t)
    for i in range(bounces):
        k.line([hop(i, t) for t in span(20)], C if i < 4 else D, 1.5)
        k.circ(*hop(i, .5), max(3.5, r * keep ** i), C, 1.5)
        k.circ(*land(i + 1), 3, D, 1.5)
    bx, by = hop(0, 0 if not n else .5)
    if n:
        for i in range(bounces):
            lx, ly = land(i + 1)
            w = 27 * keep ** i + 7
            k.hoop(lx, ly + r, w, w * .3, B, 1.5)
            k.hoop(lx, ly + r, w * .6, w * .18, C, 1.5)
    k.disc(bx, by, r + 2, A)


def hourglass(k, v, n):
    length, hold, grain, spray = v["length"], v["hold"], v["grain"], v["spray"]
    cx, cy, R, H, neck = 240, 121, 104, 80, 7

    def half(y):
        t = clamp(abs(y - cy) / H)
        return neck + (R - neck) * (sin(t * pi / 2) ** 1.25) * (1 - .16 * max(0, t - .7) / .3)
    ys = span(31, cy - H, cy + H)
    for s in (-1, 1):
        x = cx + s * (R + 22)
        k.box(x - 4, 38, 8, 166, C, 1.5)
        for y in (60, 121, 182):
            k.box(x - 7, y - 4, 14, 8, C, 1.5)
    left = [(cx - half(y), y) for y in ys]
    k.poly(left + [(2 * cx - x, y) for x, y in reversed(left)], B, 2.2)
    for y in (27, 204):
        k.poly([(cx - R - 40, y), (cx + R + 40, y), (cx + R + 40, y + 11), (cx - R - 40, y + 11)], B, 2)
    g = mix(1.7, 5.2, grain)
    step = g * 2 + mix(2.6, 3.4, grain)
    # the sand above: a dished surface, in rows of grains
    lvl = mix(cy - 16, cy - H + 14, length)
    low = cy + H - mix(8, 62, hold)

    def grains(a, b, surf, hot):
        y, row = b - (step * .42 if n else 0), 0
        while y > a:
            w = half(y) - g - 4
            m = int(w / step)
            for i in range(-m, m + 1):
                x = cx + (i + (.5 if row % 2 else 0)) * step
                if abs(x - cx) < w and y > surf(x):
                    k.circ(x, y, g, hot if y - surf(x) < step else D, 1.2)
            y -= step * .9
            row += 1

    def dish(x):
        return lvl + (26 if n else 14) * exp(-((x - cx) / 26) ** 2)

    def pile(x):
        # a thin stream builds a steep heap, a wide scatter a flat one, with about the same sand in each
        return max(cy + 20, low - mix(20, -4, spray)) + abs(x - cx) * mix(.8, .05, spray)
    grains(lvl - 2, cy - 10, dish, B)
    grains(pile(cx) - 2, cy + H - g - 4, pile, B)
    k.line([(x, dish(x) - g - 2) for x in span(30, cx - half(lvl) + 4, cx + half(lvl) - 4)], C, 1.5)
    # the grains that hang in the air
    spread = mix(1, 62, spray)
    falls = steps(1 - grain, 7, 20)
    shift = 9 if n else 0
    for i in range(falls):
        y = cy + 4 + (pile(cx) - cy - 6) * (i + .3) / falls + shift
        if y > pile(cx) - 2:
            continue
        w = min(half(y) - g - 5, spread * (.3 + (y - cy) / (pile(cx) - cy)))
        k.disc(cx + w * (2 * ((i * .618 + (.4 if n else 0)) % 1) - 1), y, max(1.8, g * .9), A)


def mangle(k, v, n):
    drive, prs, bias, knee = v["drive"], v["press"], v["bias"], v["knee"]
    cx, cy, dx, dy = 232, 130, 46, -20
    gap = mix(20, 4, prs)
    r = mix(17, 32, knee)
    amp, off = mix(13, 56, drive), mix(0, 24, bias)
    ph = 1.9 if n else 0

    def y(x):
        raw = amp * sin(x * .088 + ph) + off
        lim = gap - 2
        d = cx - x
        if d > 0:
            lim += r - math.sqrt(r * r - d * d) if d < r else r + (d - r) * 3
        return cy - max(-lim, min(lim, raw))

    def seen(x, s0):
        """Whether the sheet hides its own point x at depth s0 behind a nearer fold."""
        px, py = x + s0 * dx, y(x) + s0 * dy
        last = None
        for i in range(24):
            q = (s0 - .06) * i / 23
            g = y(px - q * dx) + q * dy - py
            if last is not None and g * last < 0:
                return False
            last = g
        return True

    def roller(ry, turn):
        ux, uy = dy, -dx
        l = math.hypot(ux, uy)
        a = atan2(uy / l, ux / l)
        side = ring(cx + dx, ry + dy, r, r, 20, 0, a, a + pi) + ring(cx, ry, r, r, 20, 0, a + pi, a + TAU)
        k.poly(side, B, 2)
        for i in range(1, 6):
            q = a + pi * i / 6
            k.seg(cx + r * cos(q), ry + r * sin(q), cx + dx + r * cos(q), ry + dy + r * sin(q), E, 1.2)
        face(ry, turn)

    def face(ry, turn):
        k.circ(cx, ry, r, B, 2.2)
        k.circ(cx, ry, r * .72, D, 1.5)
        for i in range(3):
            q = turn + i * TAU / 3
            k.seg(cx + 5 * cos(q), ry + 5 * sin(q), cx + r * .7 * cos(q), ry + r * .7 * sin(q), D, 1.5)
        k.circ(cx, ry, 5, C, 1.5)
    turn = 1.0 if n else .2
    for x in (cx + dx - 48, cx + dx + 40):
        k.box(x, 32, 9, 184, C, 1.5)
    k.box(cx + dx - 58, 25, 117, 9, B, 2)
    roller(cy + gap + r, -turn)
    xs = span(121, -50, 482)
    for a, b in zip(xs, xs[1:]):
        k.solid([(a, y(a)), (b + .5, y(b)), (b + dx + .5, y(b) + dy), (a + dx, y(a) + dy)], K)
    for x in span(34, -46, 478):
        vis = [q for q in span(12, .05, 1) if seen(x, q)]
        if vis and vis[-1] - vis[0] > .2:
            k.seg(x + vis[0] * dx, y(x) + vis[0] * dy, x + vis[-1] * dx, y(x) + vis[-1] * dy, E, 1.2)
    run = []
    for x in span(266, -50, 480) + [None]:
        if x is not None and seen(x, 1):
            run.append((x + dx, y(x) + dy))
        else:
            if len(run) > 2:
                k.line(run, D, 1.5)
            run = []
    face(cy + gap + r, -turn)
    k.line([(x, y(x)) for x in xs], A, 2.3)
    roller(cy - gap - r, turn)
    crank = .25 if n else .95
    hx, hy = cx - 54 * cos(crank), cy - gap - r - 42 * sin(crank)
    k.line([(cx, cy - gap - r), (hx, hy)], B, 4)
    k.box(hx - 15, hy - 5, 17, 10, B, 1.5)


def umbrella(k, v, n):
    depth, thr, att, rel = v["depth"], v["threshold"], v["attack"], v["release"]
    cx = 240
    W = mix(34, 176, depth) * (1.1 if n else 1)
    dome = mix(22, 58, att)
    rim = mix(150, 98, thr)
    crown = rim - dome
    ground = 211

    def canopy(x):
        t = (x - cx) / W
        return rim - dome * max(0, 1 - t * t) ** .62 if abs(t) < 1 else 999
    shelter = mix(rim + 4, ground - 2, rel)
    gap = 15
    cols = int(480 / gap) + 1
    for c in range(cols):
        x = 6 + c * gap
        y = 22 - 34 * _rand(c) + (17 if n else 0)
        while y < ground - 15:
            ln = 15
            inside = abs(x - cx) < W - 1
            if y > 23:
                if inside:
                    if y + ln < canopy(x) - 3:
                        k.seg(x, y, x - 1.5, y + ln, C, 1.5)
                else:
                    k.seg(x, y, x - 1.5, y + ln, C, 1.5)
            y += 30
        # under the canopy the rain comes back from the ground up, in closer drops, until it reaches the rim
        y = ground - 16 - 9 * _rand(c, 5)
        while abs(x - cx) < W - 1 and y > shelter:
            k.seg(x, y, x - 1.5, y + 14, B, 1.8)
            y -= 21
    k.seg(0, ground + 2, 480, ground + 2, D, 1.5)
    for c in range(cols):
        x = 6 + c * gap
        if abs(x - cx) > W * rel:
            k.arc(x, ground + 1, 5, 3, pi, TAU, E, 1.2)
    # shaft and crook
    hook = min(204, rim + 74)
    k.line([(cx, rim - 6), (cx, hook - 8)] + ring(cx + 9, hook - 8, 9, 9, 12, 0, pi, 0), B, 3)
    # canopy: outline with scalloped rim, ribs running to the points
    top = [(x, canopy(x)) for x in [cx - W * cos(t) for t in span(28, .02, pi - .02)]]
    scallop = []
    pts = span(7, cx + W, cx - W)
    for a, b in zip(pts, pts[1:]):
        scallop += [(mix(a, b, t), rim - min(9, W * .09) * sin(pi * t)) for t in span(5)[:-1]]
    k.poly(top + [(cx + W, rim)] + scallop[1:] + [(cx - W, rim)], A, 2.3)
    for p in pts[1:-1]:
        u = (p - cx) / W
        k.line([(cx + W * u * sin(t), rim - dome * cos(t) * (1 - .0 * abs(u))) for t in span(12, .05, pi / 2)], C, 1.5)
    k.seg(cx, crown - 9, cx, crown, B, 3)
    if n:
        for i, t in enumerate(span(9, -.85, .85)):
            x = cx + t * W
            y = canopy(x)
            for s in (-1, 1):
                k.seg(x + s * 3, y - 4, x + s * 8, y - 11, C, 1.5)


def periscope(k, v, n):
    shift, fine, window, mixv = v["shift"], v["fine"], v["window"], v["mix"]
    x, y0 = 190, 121.0
    semis = mix(-1, 1, shift)
    up = -57 * semis
    y0 -= up * .75
    y1 = 121 + up
    bore = mix(14, 36, window)
    q = clamp(semis * 5, -1, 1) * pi / 4
    tilt = clamp(y1 + mix(46, -46, fine), 48, 196) - y1
    tilt = atan2(tilt, 290)
    ph = 2.2 if n else 0
    # the tube, cut open, with the two ports the sight line uses
    for s in (-1, 1):
        k.seg(x + s * (bore + 5), 26, x + s * (bore + 5), 216, C, 1.5)
        k.seg(x + s * (bore + 13), 26, x + s * (bore + 13), 216, C, 1.5)
        a, b = sorted((x + s * (bore + 5), x + s * (bore + 13)))
        k.hatch([(a, 26), (b, 26), (b, 216), (a, 216)], D, 4)
    k.box(x - bore - 13, 25, 2 * bore + 26, 6, B, 2)
    k.box(x - bore - 13, 211, 2 * bore + 26, 6, B, 2)
    for s in (-1, 1):
        a, b = sorted((x + s * (bore + 13), x + s * (bore + 62)))
        k.box(a, 198, b - a, 11, B, 2)
        for g in span(5, bore + 28, bore + 54):
            k.seg(x + s * g, 199, x + s * g, 208, D, 1.2)
    ph_h = bore * .62 + 5
    k.solid([(x - bore - 16, y0 - ph_h), (x, y0 - ph_h), (x, y0 + ph_h), (x - bore - 16, y0 + ph_h)], K)
    k.solid([(x, y1 - ph_h), (x + bore + 16, y1 - ph_h), (x + bore + 16, y1 + ph_h), (x, y1 + ph_h)], K)
    wave = bore * .5

    def beam(px, py, a, length, lam, amp, c, w):
        ca, sa = cos(a), sin(a)
        m = min(300, max(30, int(length / lam * 14)))
        pts = []
        for t in span(m):
            d = t * length
            o = amp * sin(d / lam * TAU + ph)
            pts.append((px + d * ca - o * sa, py + d * sa + o * ca))
        k.line(pts, c, w)
    beam(0, y0, 0, x, 52, wave, C, 2)
    if mixv < .97:
        k.solid([(x + bore + 3, y0 - 20), (x + bore + 15, y0 - 20), (x + bore + 15, y0 + 20), (x + bore + 3, y0 + 20)], K)
        beam(x, y0, 0, 480 - x, 52, wave * 1.2 * (1 - mixv), E, 1.5)
    if abs(up) > 8:
        for s in (-1, 1):
            k.seg(x + s * wave * .8, y0, x + s * wave * .8, y1, D, 1.5)
    beam(x, y1, tilt, 320, 52 / 2 ** semis, max(3, wave * mix(.15, 1.15, mixv)), A, 2.3)
    for my, a in ((y0, -q), (y1, -q + tilt / 2)):
        ca, sa, l = cos(a), sin(a), bore * 1.12
        nx, ny = (-sa * 5, ca * 5)
        side = 1 if my == y0 else -1
        if q < 0:
            side = -side
        pts = [(x - l * ca, my - l * sa), (x + l * ca, my + l * sa)]
        back = [(p[0] + nx * side, p[1] + ny * side) for p in pts]
        k.poly(pts + back[::-1], B, 2)


def funnel(k, v, n):
    mouth, spout, centre, slope = v["mouth"], v["spout"], v["centre"], v["slope"]
    cx, R = 240, mix(84, 206, mouth)
    sx, r = mix(120, 360, centre), mix(6, 34, spout)
    top, ry = 62, mix(12, 24, mouth)
    throat, end = mix(98, 166, slope), 200
    k.solid([(cx - R, top), (sx - r, throat), (sx - r, end), (sx + r, end), (sx + r, throat), (cx + R, top)], K)
    for q in (-1, 1):
        k.line([(cx + q * R, top + 2), (sx + q * r, throat), (sx + q * r, end)], B, 2.2)
    k.arc(sx, end, r, 4, 0, pi, B, 2)
    shade = [(cx + R * .25, top + ry), (cx + R - 5, top + 5), (sx + r - 2, throat), (sx + r * .2, throat)]
    k.hatch(shade, F, 6)
    for t in (.33, .66):
        w, c, y = mix(R, r, t), mix(cx, sx, t), mix(top, throat, t)
        k.arc(c, y, w, mix(ry, 4, t), .05, pi - .05, E, 1.2)
    k.arc(sx, throat, r, 4, 0, pi, C, 1.5)
    k.ell(cx, top, R, ry, B, 2.2)
    k.hoop(cx, top, R - 7, ry - 4, D, 1.5)
    lines = 13
    ph = 2 if n else 0
    for i, t in enumerate(span(lines, -1, 1)):
        x = cx + t * (R - 16)
        hot = i == lines // 2
        y = top + (ry - 7) * (.0 if hot else .55 * (1 if i % 2 else -1)) * (1 - t * t) ** .5
        a = 8 if n else 2
        k.line([(x + a * sin(u * 9 + i * .7 + ph) * u, mix(23, y, u)) for u in span(14)], A if hot else C, 2.2 if hot else 1.5)
    for i, t in enumerate(span(5, -1, 1)):
        x = sx + t * (r - 2)
        k.line([(x + (3 if n else .8) * sin(u * 7 + i + ph) * u, mix(end, 219, u)) for u in span(8)], A if i == 2 else C, 2.2 if i == 2 else 1.5)


def grater(k, v, n):
    crush, hold, jitter, drive = v["crush"], v["hold"], v["jitter"], v["drive"]
    cy = 122
    amp = mix(18, 78, drive)
    ph = 1.7 if n else 0

    def sig(x):
        return amp * sin(x * .042 + ph)
    # chips: the signal in held, rounded pieces
    w = mix(8, 40, hold)
    lv = mix(4, 46, crush)
    x, i = 292.0, 0
    while x < 480:
        s = sig(x)
        y = cy - round(s / lv) * lv + jitter * 46 * (2 * _rand(i, 2 + ph) - 1)
        h = mix(8, 34, crush)
        edge = h / 2 + jitter * w * .4
        y = clamp(y, 26 + edge, 214 - edge)
        a = jitter * 1.5 * (_rand(i, 7) - .5)
        c, s2 = cos(a), sin(a)
        hw, hh = w * .42, h / 2
        k.poly([(x + w / 2 + p * c - q * s2, y + p * s2 + q * c) for p, q in ((-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh))], B, 1.5)
        x += w
        i += 1
    k.line([(x, cy - sig(x)) for x in span(70, 0, 172)], A, 2.3)
    # the plate, turned towards us

    def at(u, t):
        return 160 + 118 * u, mix(mix(44, 32, u), mix(204, 214, u), t)
    k.line(bez(at(.28, 0), (194, 20), (240, 18), at(.72, 0)), B, 4)
    plate = [at(0, 0), at(1, 0), at(1, 1), at(0, 1)]
    k.poly(plate, B, 2.3)
    k.poly([at(0, 0), at(0, 1), (152, 200), (152, 48)], C, 1.5)
    k.line([at(.07, .04), at(.93, .04), at(.93, .96), at(.07, .96), at(.07, .04)], E, 1.2)
    nx, ny = steps(1 - hold, 2, 5), steps(1 - hold, 3, 9)
    size = mix(.5, .92, crush)
    for r in range(ny):
        for c in range(nx):
            u = .13 + .74 * (c + (.28 if r % 2 else .72)) / nx
            t = .09 + .84 * (r + .5) / ny
            hx, hy = at(u, t)
            rx, rr = 118 * .74 / nx * .44 * size, 170 * .84 / ny * .42 * size
            k.ell(hx, hy, rx, rr, C, 1.5)
            k.arc(hx, hy + rr * .25, rx * 1.15, rr * .95, .05, pi - .05, B, 2)


def vane(k, v, n):
    rate, width, centre, shape = v["rate"], v["width"], v["centre"], v["shape"]
    cx, cy = mix(130, 350, centre), 92
    L = mix(46, 124, width)
    th = -.5 + (3.25 if n else 0)
    # wind: the motion across the stereo field, one line per level
    cycles = mix(1, 7, rate)
    for j, y in enumerate((40, 78, 116, 152)):
        pts = []
        for x in span(150, 0, 480):
            s = sin(x / 480 * TAU * cycles + j * .5 + (2.4 if n else 0))
            sq = clamp(s * 9, -1, 1)
            pts.append((x, y + 10 * mix(s, sq, shape)))
        k.line(pts, E, 1.5)
    # roof ridge
    k.poly([(0, 186), (480, 186), (480, 222), (0, 222)], C, 1.5)
    for r in range(3):
        y = 190 + r * 11
        for i in range(17):
            k.arc(i * 30 + (15 if r % 2 else 0), y, 15, 10, 0, pi, D, 1.2)
    k.poly([(0, 180), (480, 180), (480, 189), (0, 189)], B, 2)

    def at(r, h, a=th):
        return cx + r * cos(a), cy + r * .24 * sin(a) - h
    k.poly([(cx - 20, 180), (cx - 6, 164), (cx + 6, 164), (cx + 20, 180)], B, 2)
    # fixed cross arms
    for a in (.35, .35 + pi / 2, .35 + pi, .35 + pi * 1.5):
        p = (cx + 46 * cos(a), 140 + 11 * sin(a))
        k.line([(cx, 140), p], C, 2)
        k.circ(*p, 4.5, C, 1.5)
    k.poly([(cx - 3, cy), (cx + 3, cy), (cx + 3, 166), (cx - 3, 166)], B, 2)
    k.circ(cx, 124, 8, B, 2)
    # the vane: one flat plate turning on the rod
    s = L / 100
    plate = [at(-100 * s, 30 * s), at(-58 * s, 20 * s), at(-46 * s, 4), at(62 * s, 4), at(62 * s, 17 * s), at(100 * s, 0),
             at(62 * s, -17 * s), at(62 * s, -4), at(-46 * s, -4), at(-58 * s, -20 * s), at(-100 * s, -30 * s), at(-80 * s, 0)]
    k.poly(plate, A, 2.3)
    k.hatch([at(-94 * s, 24 * s), at(-60 * s, 16 * s), at(-50 * s, 0), at(-60 * s, -16 * s), at(-94 * s, -24 * s), at(-75 * s, 0)], D, 5)
    k.seg(cx, cy - 6, cx, cy - 32, B, 3)
    k.circ(cx, cy - 36, 6, B, 2)
    k.arc(cx, cy, L + 8, (L + 8) * .24, .5, 2.4, C, 1.5)


def ladder(k, v, n):
    cut, res, slope, drive = v["cutoff"], v["res"], v["slope"], v["drive"]
    x0, x1, far, near, lean = 22, 412, 126, 164, 44
    # two sawhorses, drawn first so the ladder rests on them
    k.seg(0, 210, 480, 210, D, 1.5)
    for x in (92, 352):
        for dx, top, c in ((lean, far, D), (0, near, B)):
            k.line([(x + dx, top + 6), (x + dx - 24, 210 - (14 if dx else 0))], c, 2.2)
            k.line([(x + dx, top + 6), (x + dx + 24, 210 - (14 if dx else 0))], c, 2.2)
        k.seg(x - 10, 190, x + 10, 190, C, 1.8)
    rungs = (4, 6, 9, 13)[steps(slope, 0, 3)]
    edge = mix(x0 + 50, x1 - 10, cut)
    k.solid([(x0, near), (x1, near), (x1 + lean, far), (x0 + lean, far)], K)
    k.poly([(x0 + lean, far - 5), (x1 + lean, far - 5), (x1 + lean, far + 5), (x0 + lean, far + 5)], C, 1.8)
    for x in span(rungs, x0 + 14, x1 - 14):
        on = x <= edge
        c, w = (B, 2) if on else (E, 1.2)
        k.poly([(x - 2.5, near), (x + 2.5, near), (x + lean + 2.5, far), (x + lean - 2.5, far)], c, w)
    k.poly([(x0, near - 6), (x1, near - 6), (x1, near + 6), (x0, near + 6)], B, 2)
    mid, off = 70, lean / 2
    fall = mix(46, 13, slope)

    def sig(x):
        keep = 1 / (1 + exp((x - edge) / fall * 3))
        peak = mix(0, 30, res) * exp(-((x - edge + 22) / 44) ** 2)
        tall = min(43, (mix(16, 34, drive) * keep + peak) * (1.3 if n else 1))
        return x + off, mid - tall * sin((x - x0) / 31 * TAU + (pi if n else 0))

    k.line([sig(x) for x in span(220, x0 - 40, min(x1 + 30, edge + fall * 2.2))], A, 2.4)
