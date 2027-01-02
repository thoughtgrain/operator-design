"""Seven players, four sequencers and three functions: machines that move notes instead of making sound."""
from math import asin, cos, exp, hypot, pi, sin

from .kit import *


PEEK = {
    "ferris": {"range": .85, "gate": .6},
    "domino": {"gap": .55, "ramp": .6},
    "fuse": {"burn": .35, "length": .4},
    "escape": {"steps": .25},
    "balance": {"mix": .38, "curve": .5, "trade": .2},
}


class Eye:
    """A perspective camera at pos, looking at a point. y is up, f is the scale at distance 1."""

    def __init__(self, pos, at, f, cx=240, cy=120):
        d = [b - a for a, b in zip(pos, at)]
        m = hypot(*d)
        self.p, self.f, self.cx, self.cy = pos, f, cx, cy
        self.w = [q / m for q in d]
        m = hypot(self.w[0], self.w[2])
        self.r = [-self.w[2] / m, 0, self.w[0] / m]
        r, w = self.r, self.w
        self.u = [r[1] * w[2] - r[2] * w[1], r[2] * w[0] - r[0] * w[2], r[0] * w[1] - r[1] * w[0]]

    def far(self, p):
        return sum((a - b) * c for a, b, c in zip(p, self.p, self.w))

    def __call__(self, *p):
        d = [a - b for a, b in zip(p, self.p)]
        z = max(.05, sum(a * b for a, b in zip(d, self.w)))
        return (self.cx + self.f * sum(a * b for a, b in zip(d, self.r)) / z,
                self.cy - self.f * sum(a * b for a, b in zip(d, self.u)) / z)

    def many(self, pts):
        return [self(*p) for p in pts]


SIDES = ((0, 1, 3, 2), (4, 5, 7, 6), (0, 1, 5, 4), (2, 3, 7, 6), (0, 2, 6, 4), (1, 3, 7, 5))


def block(k, eye, corners, c=B, w=1.5):
    """A box from eight corners in x, y, z bit order: only the faces that point at the eye."""
    mid = [sum(p[i] for p in corners) / 8 for i in range(3)]
    seen = []
    for s, f in enumerate(SIDES):
        m = [sum(corners[i][j] for i in f) / 4 for j in range(3)]
        if sum((a - b) * (a - e) for a, b, e in zip(m, mid, eye.p)) < 0:
            k.poly(eye.many([corners[i] for i in f]), c, w)
            seen.append(s)
    return seen


def turned(pts, x, y, a):
    c, s = cos(a), sin(a)
    return [(x + px * c - py * s, y + px * s + py * c) for px, py in pts]


# ---- players

def ferris(k, v, n):
    cars = steps(v["cars"], 3, 16)
    R = mix(40, 78, v["range"])
    cx, cy = 240, 106
    turn = -pi / 2 + v["start"] * 1.7 * pi + (pi / cars if n else 0)
    for s in (-1, 1):
        k.line([(cx + s * 4, cy), (cx + s * 92, 213)], D, 2)
        k.line([(cx + s * 12, cy), (cx + s * 112, 213)], D, 2)
        for t in span(5, .3, .94):
            k.seg(cx + s * mix(4, 92, t), mix(cy, 213, t), cx + s * mix(12, 112, t + .05), mix(cy, 213, t + .05), E, 1.2)
    k.poly([(96, 210), (384, 210), (396, 216), (84, 216)], C, 1.5)
    for r in (R, R - 9):
        k.hoop(cx, cy, r, r, B if r == R else C, 2 if r == R else 1.5)
    for i in range(cars):
        a = turn + TAU * i / cars
        k.seg(cx + 10 * cos(a), cy + 10 * sin(a), cx + R * cos(a), cy + R * sin(a), C, 1.5)
        b = a + TAU / cars
        for p, q, r0, r1 in ((a, b, R - 9, R), ):
            for j in range(max(1, 24 // cars)):
                m = max(1, 24 // cars)
                t0, t1 = mix(p, q, j / m), mix(p, q, (j + 1) / m)
                k.seg(cx + r0 * cos(t0), cy + r0 * sin(t0), cx + r1 * cos(t1), cy + r1 * sin(t1), E, 1.2)
    k.circ(cx, cy, 11, B, 2)
    k.circ(cx, cy, 4, C, 1.5)
    s = mix(5, 17, v["gate"]) * min(1, mix(.62, 1, R / 76) * (1 if cars < 11 else .84))
    for i in reversed(range(cars)):
        a = turn + TAU * i / cars
        x, y = cx + R * cos(a), cy + R * sin(a)
        sway = .32 * sin(i * 2.4 + 1) if n else 0
        hot = i == 0
        col = A if hot else B
        k.poly(turned([(0, 0), (s, s * .75), (-s, s * .75)], x, y, sway), col, 1.5)
        k.poly(turned([(-s, s * .95), (s, s * .95), (s * .74, s * 1.9), (-s * .74, s * 1.9)], x, y, sway), col, 2.2 if hot else 1.5, A if hot else K)
        k.circ(x, y, 2.4, col, 1.5)


def domino(k, v, n):
    count = steps(v["tiles"], 4, 15)
    gap = mix(.2, .5, v["gap"])
    p = mix(.5, 1.9, v["ease"])
    total = gap * (count - 1)
    xs = [total * (t ** p) - total / 2 for t in span(count)]
    eye = Eye((-4.1, 2.3, 4.0), (-.1, .48, 0), 500, 236, 122)
    ramp = mix(-.5, .5, v["ramp"])
    hs = [1.05 * (1 + ramp * (2 * t - 1)) for t in span(count)]
    front = (count - 1) * (.72 if n else .3)
    thick, half = .12, .36
    seen = [eye(x + d, y, z) for x, h in zip(xs, hs) for d in (0, .3 * h) for y in (0, h) for z in (-half, half)]
    lo, hi = [min(p[q] for p in seen) for q in (0, 1)], [max(p[q] for p in seen) for q in (0, 1)]
    size = min(1, 440 / (hi[0] - lo[0]), 180 / (hi[1] - lo[1]))
    eye.f *= size
    eye.cx, eye.cy = 240 - ((lo[0] + hi[0]) / 2 - 236) * size, 119 - ((lo[1] + hi[1]) / 2 - 122) * size
    for z in (-.62, .62):
        k.line(eye.many([(x, 0, z) for x in span(12, -3.3, 3.3)]), E, 1.2)
    items = []
    for i, (x, h) in enumerate(zip(xs, hs)):
        room = (xs[i + 1] - x - thick) if i < count - 1 else 9
        lean = asin(clamp(room / h, .05, .98)) if room < 9 else 1.5
        a = lean if i < front - .5 else lean * .5 if i < front + .5 else 0
        items.append((i, x, h, a, abs(i - front) <= .5))
    marked = False
    for i, x, h, a, hot in reversed(items):
        hot = hot and not marked
        marked = marked or hot

        def at(u, y, z):
            return x + thick + (u - thick) * cos(a) + y * sin(a), max(0, -(u - thick) * sin(a) + y * cos(a)), z
        corners = [at(thick * (b & 1), h * (b >> 1 & 1), half * (1 if b >> 2 else -1)) for b in range(8)]
        k.hatch(eye.many([(x + thick, 0, half), (x + thick + .05, 0, half), (x + .55 * h, 0, half + .24), (x + .3 * h, 0, half + .24)]), F, 5)
        block(k, eye, corners, A if hot else B, 2.2 if hot else 1.5)
        face = [(u, z) for u, z in ((.25, -.16), (.25, .16), (.75, 0))] if i % 3 else [(.25, 0), (.68, -.16), (.68, .16), (.82, 0)]
        k.line(eye.many([at(0, h * .5, -half * .8), at(0, h * .5, half * .8)]), A if hot else D, 1.5)
        for q, z in face:
            px, py = eye(*at(0, h * q, z))
            k.disc(px, py, 2.4, A if hot else C)


def juggle(k, v, n):
    arcs = steps(v["arcs"], 2, 6)
    per = steps(v["balls"], 1, 5)
    H = mix(44, 156, v["height"])
    floor = 196
    step = 300 / (arcs + 1)
    k.seg(20, 212, 460, 212, E, 1.5)
    paths = []
    for j in range(arcs):
        x0 = 50 + j * step * .82
        x1 = x0 + 380 - (arcs - 1) * step * .82
        h = H * (1 - .5 * j / arcs)
        paths.append((x0, x1, h))
    for j, (x0, x1, h) in enumerate(paths):
        k.line([(mix(x0, x1, t), floor - 8 - h * 4 * t * (1 - t)) for t in span(61)], D if j else C, 1.5)
    for x0, x1, h in paths:
        for x in (x0, x1):
            k.poly([(x - 15, floor - 4), (x + 15, floor - 4), (x + 9, 211), (x - 9, 211)], C, 1.5)
            k.seg(x - 11, floor + 3, x + 11, floor + 3, E, 1.2)
    for j, (x0, x1, h) in reversed(list(enumerate(paths))):
        m = per + j
        r = mix(13, 9, v["arcs"]) * mix(1.1, .85, v["balls"])
        for i in range(m):
            t = (i + .5 + v["phase"] * .6 * (j + 1) ** .5 + (.5 if n else 0)) / m % 1
            x, y = mix(x0, x1, t), floor - 8 - h * 4 * t * (1 - t)
            hot = j == 0 and i == 0
            if hot:
                k.disc(x, y, r + 1, A)
                continue
            k.circ(x, y, r, B, 2)
            k.arc(x, y, r - 4, r - 4, .1, pi * .8, D, 1.5)


def abacus(k, v, n):
    rods = steps(v["voices"], 3, 8)
    moved = steps(v["double"], 1, 5)
    x0, x1, y0, y1 = 44, 436, 34, 208
    k.poly([(x0 - 14, y0 - 8), (x1 + 14, y0 - 8), (x1 + 14, y1 + 6), (x0 - 14, y1 + 6)], B, 2.2)
    k.poly([(x0, y0 + 2), (x1, y0 + 2), (x1, y1 - 4), (x0, y1 - 4)], C, 1.5)
    for a, b in (((x0 - 14, y0 - 8), (x0, y0 + 2)), ((x1 + 14, y0 - 8), (x1, y0 + 2)), ((x0 - 14, y1 + 6), (x0, y1 - 4)), ((x1 + 14, y1 + 6), (x1, y1 - 4))):
        k.seg(*a, *b, C, 1.5)
    pitch = (y1 - y0 - 6) / rods
    hh = min(15, pitch * .44)
    w = 17
    total = 7
    for i in range(rods):
        y = y0 + 2 + pitch * (i + .5)
        up = rods - 1 - i
        k.seg(x0, y - 1.5, x1, y - 1.5, D, 1.2)
        k.seg(x0, y + 1.5, x1, y + 1.5, D, 1.2)
        room = x1 - (total - moved) * w - 6 - moved * w - x0 - 8
        want = v["root"] * .55 + (v["spread"] * .62 * up / (rods - 1)) + (((up * 5) % 3) * .05)
        px = x0 + 6 + room * clamp(want + (.1 if n else 0) * (1 if want < .9 else -1))
        for j in range(total):
            bx = px + w * (j + .5) if j < moved else x1 - 3 - w * (total - j - .5)
            on = j < moved
            hot = on and up == 0 and j == 0
            hx = w / 2 - .5
            lens = [(bx - 2.5, y - hh), (bx + 2.5, y - hh), (bx + hx, y - 2.5), (bx + hx, y + 2.5), (bx + 2.5, y + hh), (bx - 2.5, y + hh), (bx - hx, y + 2.5), (bx - hx, y - 2.5)]
            k.poly(lens, A if hot else B if on else D, 2 if on else 1.5, A if hot else K)
            if not on:
                k.hatch(lens, F, 4)
            elif not hot:
                k.seg(bx - hx + 1, y, bx + hx - 1, y, D, 1.2)


def carom(k, v, n):
    a, b = mix(1.1, 2.0, v["table"]), 1.0
    eye = Eye((0, 3.3, 3.5), (0, -.1, .1), 430, 240, 106)
    rim, low = .16, -.3
    for sx in (-1, 1):
        x = sx * (a - .02)
        k.poly(eye.many([(x - .13, low, b + rim), (x + .13, low, b + rim), (x + .09, low - .36, b + rim), (x - .09, low - .36, b + rim)]), C, 1.5)
    k.poly(eye.many([(-a - rim, .06, b + rim), (a + rim, .06, b + rim), (a + rim, low, b + rim), (-a - rim, low, b + rim)]), B, 2)
    k.hatch(eye.many([(-a - rim, .0, b + rim), (a + rim, .0, b + rim), (a + rim, low, b + rim), (-a - rim, low, b + rim)]), F, 6)
    k.poly(eye.many([(-a - rim, .06, -b - rim), (a + rim, .06, -b - rim), (a + rim, .06, b + rim), (-a - rim, .06, b + rim)]), B, 2.2)
    k.poly(eye.many([(-a, 0, -b), (a, 0, -b), (a, 0, b), (-a, 0, b)]), C, 1.5)
    for t in span(7, -.86, .86):
        for z in (-b - rim / 2, b + rim / 2):
            k.disc(*eye(a * t, .06, z), 1.8, D)
    x, z = mix(-.6, .7, v["start"]) * a, .55
    ang = mix(.3, 1.25, v["angle"])
    dx, dz = cos(ang), -sin(ang)
    first = (x, z, dx, dz)
    pts = [(x, z)]
    for _ in range(steps(v["bounces"], 1, 12)):
        tx = ((a if dx > 0 else -a) - x) / dx
        tz = ((b if dz > 0 else -b) - z) / dz
        t = min(tx, tz)
        x, z = x + dx * t, z + dz * t
        pts.append((x, z))
        if tx < tz:
            dx = -dx
        else:
            dz = -dz
    t = .55 * min(((a if dx > 0 else -a) - x) / dx, ((b if dz > 0 else -b) - z) / dz)
    pts.append((x + dx * t, z + dz * t))
    flat = [eye(px, 0, pz) for px, pz in pts]
    for i, (p, q) in enumerate(zip(flat, flat[1:])):
        k.line([p, q], B if n else D, 2.2 if n else 1.5)
    for px, py in flat[1:-1]:
        k.ell(px, py, 9 if n else 6, 5 if n else 3.4, B, 1.5)
    k.circ(*flat[-1], 8, C, 1.5)
    x, z, dx, dz = first
    if n:
        p, q = max(zip(flat, flat[1:]), key=lambda s: hypot(s[1][0] - s[0][0], s[1][1] - s[0][1]))
        k.disc((p[0] + q[0]) / 2, (p[1] + q[1]) / 2 - 6, 12, A)
    else:
        k.disc(flat[0][0], flat[0][1] - 6, 12, A)
    back = .5 if n else .2
    p = eye(x - dx * back, .14, z - dz * back)
    q = eye(x - dx * (back + .85), .3, z - dz * (back + .85))
    m = hypot(q[0] - p[0], q[1] - p[1])
    nx, ny = -(q[1] - p[1]) / m, (q[0] - p[0]) / m
    k.poly([(p[0] + nx * 2, p[1] + ny * 2), (q[0] + nx * 4.5, q[1] + ny * 4.5), (q[0] - nx * 4.5, q[1] - ny * 4.5), (p[0] - nx * 2, p[1] - ny * 2)], B, 1.5)


def fuse(k, v, n):
    winds = mix(.8, 3.2, v["length"])
    amp = 50

    def at(t):
        x = 36 + 408 * t
        return x - 17 * sin(t * winds * TAU * 2) * min(1, 4 * t * (1 - t) * 3), 120 + amp * sin(t * winds * TAU) * min(1, t * 6 + .3)
    burn = clamp(mix(.06, .84, v["burn"]) + (.1 if n else 0))
    sp = at(burn)
    many = steps(v["sparks"], 2, 12)
    reach = mix(10, 40, v["burst"]) * mix(1.1, .6, v["sparks"])
    for i, t in enumerate(span(many, .1, .93)):
        x, y = at(t)
        (ax, ay), (bx, by) = at(t - .004), at(t + .004)
        m = hypot(bx - ax, by - ay)
        ux, uy = (bx - ax) / m, (by - ay) / m
        s = -1 if i % 2 else 1

        def out(a, d):
            """A point a along the fuse and d away from it, on this branch's side."""
            return x + ux * a - uy * d * s, y + uy * a + ux * d * s
        if not (28 < out(14, reach + 24)[1] < 212 and 10 < out(14, reach + 24)[0] < 470):
            s = -s
        done = t < burn
        pts = bez((x, y), out(3, reach * .4), out(10, reach * .5), out(11, reach), 12)
        k.line(pts, F if done else C, 1.5 if done else 2.4)
        tx, ty = pts[-1]
        near = abs(t - burn) < .16
        if done:
            for q in range(8):
                a = TAU * q / 8 + .2
                r = (12 if n and near else 7) + reach * .12
                k.seg(tx + 4 * cos(a), ty + 4 * sin(a), tx + r * cos(a), ty + r * sin(a), B if n and near else E, 1.5)
        else:
            k.poly([out(3, reach), out(19, reach), out(19, reach + 24), out(3, reach + 24)], B, 1.5)
            for d in (6, 18):
                k.seg(*out(3, reach + d), *out(19, reach + d), C, 1.5)
    if burn > .03:
        ash = [at(t) for t in span(int(70 * burn) + 3, 0, burn)]
        for p, q in list(zip(ash, ash[1:]))[::2]:
            k.seg(*p, *q, E, 1.5)
    rest = [at(t) for t in span(int(110 * (1 - burn)) + 4, burn, 1)]
    k.line(rest, B, 9)
    k.line(rest, K, 5.5)
    dist = 0
    for p, q in zip(rest, rest[1:]):
        m = hypot(q[0] - p[0], q[1] - p[1]) or 1
        dist += m
        if dist > 6:
            dist = 0
            ux, uy = (q[0] - p[0]) / m, (q[1] - p[1]) / m
            k.seg(p[0] - uy * 3 - ux * 2, p[1] + ux * 3 - uy * 2, p[0] + uy * 3 + ux * 2, p[1] - ux * 3 + uy * 2, C, 1.5)
    rays = 16 if n else 11
    for q in range(rays):
        a = TAU * q / rays + (.15 if n else 0)
        r = (38 if n else 25) * (1 if q % 2 else .62)
        k.seg(sp[0] + 6 * cos(a), sp[1] + 6 * sin(a), sp[0] + r * cos(a), sp[1] + r * sin(a), A, 2)
    k.disc(*sp, 5, A)


def spintop(k, v, n):
    lean = mix(0, .5, v["wobble"])
    th = lean if not n else -lean - .07
    W = mix(46, 104, v["weight"])
    tx, ty = 240, 196
    sq = .24
    trail = mix(20, 190, v["drift"])
    for j in range(3):
        r = trail * (1 - j * .27)
        k.hoop(tx, ty, r, r * .1 + 1.5, (C, D, E)[j], 1.5)
    prof = [(3, 0), (W * .3, 20), (W * .72, 44), (W * .97, 66), (W, 78), (W * .94, 90), (W * .62, 104), (W * .22, 112), (7, 118), (6, 148), (9, 151), (9, 158)]

    def up(x, h):
        return turned([(x, -h)], tx, ty, th)[0]
    k.poly([up(x, h) for x, h in prof] + [up(-x, h) for x, h in reversed(prof)], B, 2.2)
    k.hatch([up(x, h) for x, h in prof[1:5]] + [up(W * .45, 74), up(W * .2, 30)], F, 6)

    def band(r, h, c, w, a0=.05, a1=pi - .05):
        x, y = up(0, h)
        k.arc(x, y, r, r * sq, a0, a1, c, w, th)
    band(W * .72, 44 + 4, D, 1.5)
    x, y = up(0, 78)
    k.ell(x, y, W, W * sq, B, 2, K, th)
    x, y = up(0, 92)
    k.ell(x, y, W * .8, W * .8 * sq, C, 1.5, K, th)
    x, y = up(0, 104)
    k.ell(x, y, W * .5, W * .5 * sq, D, 1.5, K, th)
    spokes = steps(v["rate"], 2, 14)
    for i in range(spokes):
        a = TAU * i / spokes + (.5 if n else 0)
        p = (W * .8 * cos(a), 92 - W * .8 * sq * sin(a))
        q = (W * .52 * cos(a + .5), 104 - W * .5 * sq * sin(a + .5))
        k.line([up(*p), up(*q)], C, 1.5)
        if sin(a) < 0:
            k.line([up(W * cos(a), 78 + W * sq * sin(a)), up(W * .72 * cos(a + .25), 46 + W * .72 * sq * sin(a + .25))], D, 1.5)
    k.poly([up(6, 104), up(6, 148), up(10, 150), up(10, 158), up(-10, 158), up(-10, 150), up(-6, 148), up(-6, 104)], A, 2.2)
    sweep = mix(.2, 2.1, v["rate"]) * (1.2 if n else 1)
    for s in (-1, 1):
        for j in range(1 + steps(v["rate"], 0, 3) + n):
            x, y = up(0, 78)
            r = W + 14 + 12 * j
            mid = 0 if s > 0 else pi
            k.arc(x, y, r, r * sq * 1.2, mid - sweep * .5, mid + sweep * .5, (B, C, D, D, E)[j], 1.5, th)


# ---- sequencers

def musicbox(k, v, n):
    R = mix(28, 54, v["length"])
    x0, x1 = 62, 408
    cy = 212 - R
    teeth = steps(v["notes"], 8, 30)
    sq = .34
    turn = v["start"] * 2.6 + (.2 if n else 0)
    top = cy - R
    k.seg(30, cy, 60, cy, B, 3)
    k.ell(x0 - 6, cy, (R + 5) * sq, min(R + 5, 217 - cy), C, 1.5)
    k.poly(ring(x1, cy, R * sq, R, 20, 0, -pi / 2, pi / 2) + ring(x0, cy, R * sq, R, 20, 0, pi / 2, pi * 1.5), B, 2.2)
    k.ell(x1, cy, R * sq, R, B, 2)
    k.hoop(x1, cy, R * sq * .72, R * .72, D, 1.5)
    k.ell(x1, cy, R * sq * .25, R * .25, C, 1.5)
    k.line([(x1, cy), (448, cy), (448, cy - 26), (466, cy - 26)], B, 3)
    rows = 18
    xs = span(teeth, x0 + 12, x1 - 24)
    dens = mix(.06, .5, v["pins"])
    struck = []
    for i, x in enumerate(xs):
        for r in range(rows):
            if ((i * 37 + r * 61 + (i * r * 7) % 13 * 5) % 100) / 100 >= dens:
                continue
            a = (r / rows * TAU + turn) % TAU
            if a < pi:
                y = cy - R * cos(a)
                big = 2 + 1.8 * sin(a)
                k.ell(x, y, big * .8 + .6, big + .4, B if a < 2.2 else D, 1.5)
                if a < .36:
                    struck.append(i)
    tip = top + 5
    if not struck:
        struck = [teeth // 2]
    hot = min(struck, key=lambda i: abs(i - teeth * .45))
    w = min(5, 130 / teeth)

    def bar(x):
        return mix(38, 38 + (tip - 62) * .55, (x - x0) / (x1 - x0))
    for i, x in enumerate(xs):
        up = 11 if n and i in struck else 0
        k.poly([(x - w, bar(x) + 6), (x + w, bar(x) + 6), (x + w * .6, tip - up), (x - w * .6, tip - up)], A if i == hot else C, 2.2 if i == hot else 1.5)
        if n and i in struck:
            for s in (-1, 1):
                k.seg(x + s * (w + 2.5), bar(x) + 24, x + s * (w + 2.5), tip - 8, D, 1.5)
    plate = [(x0 - 4, 27), (x1 - 8, 27 + (tip - 62) * .55), (x1 - 8, 45 + (tip - 62) * .55), (x0 - 4, 45)]
    k.poly(plate, B, 2.2)
    for t in (.12, .5, .88):
        x = mix(x0 - 4, x1 - 8, t)
        k.circ(x, 36 + (tip - 62) * .55 * t, 5, D, 1.5)
        k.seg(x - 3, 36 + (tip - 62) * .55 * t - 3, x + 3, 36 + (tip - 62) * .55 * t + 3, D, 1.5)


def train(k, v, n):
    cars = steps(v["steps"], 3, 12)
    deck = 118
    shift = mix(-76, 24, v["shift"]) + (16 if n else 0)
    bents = steps(v["beats"], 3, 12)
    for x in span(bents, 24, 456):
        for s in (-1, 1):
            k.line([(x + s * 5, deck + 12), (x + s * 17, 216)], C, 2)
        for a, b in ((.05, .36), (.36, .68), (.68, 1)):
            ya, yb = mix(deck + 12, 216, a), mix(deck + 12, 216, b)
            wa, wb = mix(5, 17, a), mix(5, 17, b)
            k.seg(x - wa, ya, x + wb, yb, E, 1.2)
            k.seg(x + wa, ya, x - wb, yb, E, 1.2)
            k.seg(x - wb, yb, x + wb, yb, D, 1.5)
    gap = 432 / (bents - 1)
    for i in range(bents - 1):
        x = 24 + gap * i
        k.seg(x + 11, 166, x + gap - 11, 166, E, 1.5)
    k.poly([(0, deck), (480, deck), (480, deck + 12), (0, deck + 12)], B, 2)
    for i in range(32):
        k.seg(i * 15 + 4, deck + 3, i * 15 + 4, deck + 9, D, 1.5)
    L = 440 / (cars + 1)
    w = L - 7
    h = min(34, w * .62 + 6)
    r = min(7.5, w * .15)
    hot = cars // 2
    for i in range(-1, cars):
        x = 462 + shift - max(L - 7, 40) - (i + 1) * L
        y = deck - 2 * r
        col = A if i == hot else B
        sw = 2.2 if i == hot else 1.5
        if i == -1:
            e = max(w, 40)
            k.poly([(x, y), (x, y - h - 12), (x + e * .36, y - h - 12), (x + e * .36, y - h * .72), (x + e * .94, y - h * .72), (x + e, y - h * .36), (x + e * .94, y)], B, 2.2)
            k.poly([(x - 3, y - h - 16), (x + e * .36 + 4, y - h - 16), (x + e * .36 + 4, y - h - 11), (x - 3, y - h - 11)], B, 1.5)
            k.box(x + 4, y - h - 6, e * .2, h * .42, C, 1.5)
            k.poly([(x + e * .7, y - h * .72), (x + e * .68, y - h * 1.15), (x + e * .84, y - h * 1.15), (x + e * .82, y - h * .72)], B, 1.5)
            for t in (.48, .6):
                k.seg(x + e * t, y - h * .72, x + e * t, y, E, 1.2)
            k.poly([(x + e * .92, y), (x + e + 7, deck - 3), (x + e * .92, deck - 3)], C, 1.5)
            for t in (.16, .42, .68):
                k.circ(x + e * t, deck - r - 1, r + 1, B, 1.5)
            puff = 9 if n else 6
            for q in range(4):
                px, py = x + e * .72 - q * (17 + 6 * n), y - h * 1.15 - 9 - q * 4
                if py - puff > 24:
                    k.arc(px, py, puff + q * 2, puff * .7 + q, pi * .9, pi * 2.1, C if n else D, 1.5)
            continue
        k.seg(x + w, y - 3, x + L, y - 3, C, 2)
        kind = i % 3
        fill = clamp(mix(.1, 1, v["load"]) * (.72 + .28 * ((i * 5) % 4) / 3))
        pile = 30 * fill * min(1, h / 30)
        bed = h * .5
        if kind == 0:
            heap = [(x + 3 + (w - 6) * t, y - bed - pile * (sin(pi * t) ** .6)) for t in span(14)]
            k.poly(heap, C, 1.5)
            k.hatch(heap, D, 4.5)
            k.poly([(x, y - bed), (x + w, y - bed), (x + w * .84, y), (x + w * .16, y)], col, sw)
        elif kind == 1:
            H = bed * .5 + pile + 4
            k.poly([(x, y - H), (x + w, y - H), (x + w, y), (x, y)], col, sw)
            for t in span(max(2, int(w / 9)), .12, .88):
                k.seg(x + w * t, y - H + 3, x + w * t, y - 2, E, 1.2)
        else:
            k.poly([(x, y - 5), (x + w, y - 5), (x + w, y), (x, y)], col, sw)
            lr = clamp(w * .11, 3, 7)
            for row in range(max(1, int(pile / (lr * 1.8) + .5))):
                m = 4 - row
                for q in range(max(1, m)):
                    k.circ(x + w / 2 + (q - (m - 1) / 2) * lr * 2, y - 5 - lr - row * lr * 1.75, lr, C, 1.5)
            for t in (.04, .96):
                k.seg(x + w * t, y - 5, x + w * t, y - 8 - pile, col, 1.5)
        for t in (.2, .8):
            k.circ(x + w * t, deck - r - 1, r, C, 1.5)


def punch(k, v, n):
    lanes = steps(v["lanes"], 4, 16)
    eye = Eye((1.5, 3.5, 5.0), (0, -.2, 0), 372, 240, 138)
    R, hw, back, drop = .8, 1.95, 2.3, .62
    arc = R * pi / 2
    full = back + arc + drop

    def at(x, s):
        """s runs from the far end of the paper, over the drum, down the front."""
        if s < back:
            return x, R, s - back
        if s < back + arc:
            a = (s - back) / R
            return x, R * cos(a), R * sin(a)
        return x, back + arc - s, R
    ends = [(R * cos(a), R * sin(a)) for a in span(41, 0, TAU)[:-1]]
    k.poly(eye.many([(-2.35, y, z) for y, z in ends]), C, 1.5)
    band = [(R * cos(a), R * sin(a)) for a in span(16, -.5, 2.6)]
    k.poly(eye.many([(-2.35, y, z) for y, z in band] + [(2.35, y, z) for y, z in reversed(band)]), C, 1.5)
    k.poly(eye.many([(2.35, y, z) for y, z in ends]), B, 2.2)
    k.poly(eye.many([(2.35, y * .78, z * .78) for y, z in ends]), D, 1.5)
    turn = v["feed"] * 2 + (.3 if n else 0)
    for i in range(6):
        a = TAU * i / 6 + turn
        k.line(eye.many([(2.35, .2 * cos(a), .2 * sin(a)), (2.35, .74 * cos(a), .74 * sin(a))]), C, 1.5)
    k.poly(eye.many([(2.35, y * .2, z * .2) for y, z in ends]), B, 1.5)
    rows = span(8, 0, back) + span(12, back, back + arc)[1:] + [full]
    k.poly(eye.many([at(-hw, s) for s in rows] + [at(hw, s) for s in reversed(rows)]), B, 2.2)
    lw = 2 * (hw - .2) / lanes
    for i in range(lanes + 1):
        x = -hw + .2 + lw * i
        k.line(eye.many([at(x, s) for s in rows]), F, 1.2)
    dens = mix(.1, .62, v["holes"])
    long = mix(.13, .92, v["gate"])
    off = v["feed"] * 3 + (.42 if n else 0)
    best = None
    marks = []
    for i in range(lanes):
        x = -hw + .2 + lw * (i + .5)
        for r in range(-5, 9):
            if ((i * 53 + (r % 12) * 29 + (i * (r % 12)) % 7 * 11) % 100) / 100 >= dens:
                continue
            s0 = r + off + (i % 2) * .0
            s1 = s0 + long
            s0, s1 = max(s0, .1), min(s1, full - .06)
            if s1 - s0 < .07:
                continue
            marks.append((x, s0, s1))
            d = abs((s0 + s1) / 2 - back - .5) + abs(x) * .5
            if best is None or d < best[0]:
                best = (d, len(marks) - 1)
    for j, (x, s0, s1) in enumerate(marks):
        q = lw * .32
        ss = span(7, s0, s1)
        hot = best and j == best[1]
        near = s1 > back - .6
        k.poly(eye.many([at(x - q, s) for s in ss] + [at(x + q, s) for s in reversed(ss)]), A if hot else B if near else D, 2 if hot else 1.5, A if hot else K)


def escape(k, v, n):
    cx, cy, R = 240, 200, 110
    teeth = steps(v["steps"], 10, 36)
    turn = -pi / 2 - .9 + v["start"] * 1.5 + (pi / teeth if n else 0)
    depth = mix(20, 12, v["steps"])
    pitch = TAU / teeth
    for i in range(teeth):
        a = turn + pitch * i
        pts = [(R - depth, a - pitch * .5), (R - depth * .45, a - pitch * .2), (R, a - .006), (R, a + .012), (R - depth, a + pitch * .16), (R - depth, a + pitch * .5)]
        pol = [(cx + r * cos(t), cy + r * sin(t)) for r, t in pts]
        if min(p[1] for p in pol) < 218:
            k.line(pol, B, 2)
    k.hoop(cx, cy, R - depth - 11, R - depth - 11, C, 1.5)
    for i in range(5):
        a = turn + TAU * i / 5
        r = R - depth - 11
        for s in (-.07, .07):
            k.seg(cx + 20 * cos(a + s * 2), cy + 20 * sin(a + s * 2), cx + r * cos(a + s), cy + r * sin(a + s), C, 1.5)
    a = turn
    k.solid([(cx + r * cos(t), cy + r * sin(t)) for r, t in ((R - depth, a - pitch * .4), (R - depth * .45, a - pitch * .2), (R, a - .01), (R, a + .016), (R - depth, a + pitch * .16))], A)
    k.circ(cx, cy, 20, B, 2)
    k.circ(cx, cy, 7, C, 1.5)
    half = mix(.42, 1.0, v["swing"])
    px, py = 240, 42
    rock = mix(.02, .24, v["rock"]) * (-1 if n else 1)

    def near(r, t):
        return cx + r * sin(t) - px, cy - r * cos(t) - py
    out, inn = [], []
    for t in span(13, -half, half):
        u = abs(t) / half
        lift = mix(R + 32, R + 15, u ** 1.5)
        out.append(near(lift + 15 * (1 - .35 * u), t))
        inn.append(near(lift, t))
    l0, l1 = near(R + 4, -half + .02), near(R + 4, -half + .10)
    r0, r1 = near(R + 4, half - .10), near(R + 4, half - .02)
    shape = [l0] + out + [r1, r0] + inn[::-1][1:-1] + [l1]
    k.poly(turned(shape, px, py, rock), B, 2.4)
    k.circ(px, py, 12, B, 2.2)
    k.circ(px, py, 4, C, 1.5)


# ---- functions

def semaphore(k, v, n):
    on = steps(v["open"], 0, 8)
    first = steps(v["shift"], 0, 7)
    stag = v["stagger"]
    k.poly([(14, 160), (466, 160), (466, 184), (14, 184)], B, 2)
    for i in range(16):
        x = 14 + i * 28.25
        k.line([(x, 184), (x + 14.1, 160), (x + 28.2, 184)], D, 1.5)
    for s in (-1, 1):
        x = 240 + s * 200
        for q in (-11, 11):
            k.seg(x + q, 184, x + q, 217, B, 2)
        k.seg(x - 11, 184, x + 11, 217, D, 1.5)
        k.seg(x + 11, 184, x - 11, 217, D, 1.5)
    order = (3, 6, 1, 4, 7, 0, 5, 2)
    for i in range(8):
        x = 58 + i * 55
        y = 98 + mix(0, 34, stag) * (1 - 2 * ((i * 3) % 8) / 7) * .9
        go = (order[i] - first) % 8 < on
        a = mix(.25, 1.25, v["level"]) if go else 0
        if n and go:
            a = a - .5 if a > .8 else a + .5
        k.poly([(x - 3, y - 18), (x + 3, y - 18), (x + 3, 160), (x - 3, 160)], C, 1.5)
        k.poly([(x - 5, y - 18), (x, y - 27), (x + 5, y - 18)], C, 1.5)
        k.seg(x - 8, 151, x + 8, 151, D, 1.5)
        hot = i == order.index((first) % 8) and on > 0
        arm = [(-37, -8), (7, -6), (7, 6), (-37, 8)]
        k.poly(turned(arm, x, y, a), A if hot else B if go else C, 2.2 if go else 1.5, A if hot else K)
        if not go:
            k.hatch(turned(arm, x, y, a), D, 4.5)
        elif not hot:
            k.line(turned([(-30, -7), (-30, 7)], x, y, a), C, 2)
        for q in (0, 1):
            k.circ(*turned([(11, -5 + 10 * q)], x, y, a)[0], 4.2, B if go else D, 1.5)
        k.circ(x, y, 3, B, 1.5)


def crane(k, v, n):
    gy = 214
    k.seg(0, gy, 480, gy, C, 2)
    k.hatch([(0, gy + 1), (480, gy + 1), (480, 219), (0, 219)], F, 6)
    for x in (34, 118):
        k.poly([(x - 5, 62), (x + 5, 62), (x + 7, 205), (x - 7, 205)], B, 2)
        k.poly([(x - 15, 205), (x + 15, 205), (x + 15, 209), (x - 15, 209)], B, 1.5)
        for q in (-9, 9):
            k.circ(x + q, 210, 4, C, 1.5)
    k.poly([(39, 130), (113, 130), (113, 138), (39, 138)], B, 1.5)
    k.seg(40, 130, 112, 66, D, 1.5)
    k.seg(40, 66, 112, 130, D, 1.5)
    k.seg(40, 204, 112, 139, D, 1.5)
    k.seg(40, 139, 112, 204, D, 1.5)
    k.poly([(108, 62), (116, 27), (122, 27), (128, 62)], B, 2)
    for x in (300, 448):
        k.seg(119, 29, x, 54, C, 1.5)
    k.seg(119, 29, 18, 54, C, 1.5)
    k.poly([(8, 54), (468, 54), (468, 66), (8, 66)], B, 2)
    for i in range(23):
        x = 8 + i * 20
        k.line([(x, 66), (x + 10, 54), (x + 20, 66)], D, 1.2)
    k.box(10, 38, 50, 16, B, 1.5)
    k.hatch([(12, 40), (58, 40), (58, 52), (12, 52)], E, 4)
    wide = steps(v["notes"], 1, 4)
    bw, bh = 31, 20
    tx = mix(150 + wide * bw / 2, 470 - wide * bw / 2, v["time"])
    ty = mix(141, 84, v["pitch"]) - (30 if n and v["pitch"] < .6 else -30 if n else 0)
    cols = 10
    top = mix(.6, 3.4, v["stack"])
    for c in range(cols):
        x = 150 + c * 32.2
        for r in range(int(round(top * (.45 + .55 * ((c * 7 + 2) % 5) / 4)))):
            y = gy - 1 - (r + 1) * 16
            k.box(x, y, 29, 15, D, 1.5)
            for q in span(4, 6, 23):
                k.seg(x + q, y + 3, x + q, y + 12, F, 1.2)
    k.poly([(tx - 21, 66), (tx + 21, 66), (tx + 15, 76), (tx - 15, 76)], B, 2)
    for s in (-1, 1):
        k.circ(tx + s * 13, 66, 4.5, B, 1.5)
        for top_x, load_x in ((11, .42), (4, .2)):
            k.seg(tx + s * top_x, 76, tx + s * wide * bw * load_x, ty - 6, B, 1.8)
    W = wide * bw
    k.poly([(tx - W / 2, ty - 7), (tx + W / 2, ty - 7), (tx + W / 2, ty - 2), (tx - W / 2, ty - 2)], B, 1.5)
    for i in range(wide):
        x = tx - W / 2 + i * bw
        k.box(x + 1, ty, bw - 2, bh + 4, A, 2.2)
        for q in span(4, 7, bw - 8):
            k.seg(x + q, ty + 4, x + q, ty + bh, C, 1.5)


def balance(k, v, n):
    px, py = 240, 64
    tilt = mix(-.18, .18, v["mix"]) + ((-.12 if v["mix"] > .5 else .12) if n else 0)
    off = mix(-38, 38, v["curve"])
    la, ra = 130 - off, 130 + off
    k.poly([(234, 60), (246, 60), (250, 200), (230, 200)], B, 2)
    k.poly([(222, 200), (258, 200), (268, 206), (212, 206)], C, 1.5)
    k.poly([(176, 206), (304, 206), (312, 215), (168, 215)], B, 2)
    many = steps(v["notes"], 2, 10)
    trade = steps(v["trade"], 0, many)
    for side, arm in ((-1, la), (1, ra)):
        ex, ey = turned([(side * arm, 0)], px, py, tilt)[0]
        pan = ey + 88
        W = 62
        for q in (-1, 1):
            k.seg(ex, ey, ex + q * W, pan, C, 1.5)
        k.seg(ex, ey, ex + 14, pan + 5, E, 1.2)
        for i in range(many):
            row, col = divmod(i, 5)
            x = ex + (col - (min(5, many - row * 5) - 1) / 2) * 22
            y = pan - row * 22
            if (side < 0) != ((i * 7 + 3) % many < trade if many % 7 else i < trade):
                k.box(x - 9.5, y - 20, 19, 19, B, 1.5)
                k.seg(x - 5, y - 15, x + 5, y - 15, D, 1.5)
            else:
                k.circ(x, y - 11, 9.5, C, 1.5)
                k.hatch(ring(x, y - 11, 8.5, 8.5, 20), C, 4)
        k.poly([(ex - W, pan), (ex + W, pan)] + [(ex + W * cos(a), pan + 17 * sin(a)) for a in span(14, .1, pi - .1)], B, 2.2)
        k.circ(ex, ey, 4, B, 1.5)
    beam = [(-la, -3), (-la * .5, -8), (0, -12), (ra * .5, -8), (ra, -3), (ra, 3), (ra * .5, 5), (0, 8), (-la * .5, 5), (-la, 3)]
    k.poly(turned(beam, px, py, tilt), B, 2.4)
    for s, arm in ((-1, la), (1, ra)):
        k.poly(turned([(s * 14, -6), (s * arm * .55, -3.5), (s * arm * .55, 2), (s * 14, 4)], px, py, tilt), D, 1.5)
    k.poly(turned([(-3, 8), (3, 8), (1.2, 80), (-1.2, 80)], px, py, tilt), A, 2, A)
    k.arc(px, py, 84, 84, pi / 2 - .5, pi / 2 + .5, C, 1.5)
    k.circ(px, py, 8, B, 2)
