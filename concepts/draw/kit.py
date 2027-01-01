"""The drawing kit for concepts: shapes the OP-XY can draw, and nothing else.

Every line is a closed ribbon, every outline is one subpath of at most 64 points, and every shape carries its
own paint, because those are the device's rules (opxy/constraints.md, Drawing on the device). The machine modules
only ever call this kit, so a drawing can't break them by accident.
"""
from __future__ import annotations

import math

A, B, C, D, E, F, H, K = ("#CDCDCD", "#AFAFAF", "#969696", "#7D7D7D", "#646464", "#4B4B4B", "#323232", "#000000")
TAU = math.tau


def clamp(v, lo=0.0, hi=1.0):
    return max(lo, min(hi, v))


def mix(a, b, t):
    return a + (b - a) * t


def short(value):
    """A coordinate to a tenth of a pixel, in as few characters as it takes."""
    text = f"{value:.1f}".removesuffix(".0")
    return "0" if text == "-0" else text.replace("0.", ".", 1) if text.lstrip("-").startswith("0.") else text


def steps(v, lo, hi):
    """A knob position as a whole number from lo to hi."""
    return math.floor(mix(lo, hi, clamp(v)) + .5)  # halves go up, as they do in the header


def span(n, a=0.0, b=1.0):
    """n evenly spaced values from a to b."""
    return [a] if n < 2 else [a + (b - a) * i / (n - 1) for i in range(n)]


def bez(p0, p1, p2, p3, n=24):
    out = []
    for t in span(n):
        u = 1 - t
        out.append(tuple(u ** 3 * p0[i] + 3 * u * u * t * p1[i] + 3 * u * t * t * p2[i] + t ** 3 * p3[i] for i in (0, 1)))
    return out


def ring(cx, cy, rx, ry, n=48, rot=0.0, a0=0.0, a1=TAU):
    c, s = math.cos(rot), math.sin(rot)
    full = abs(a1 - a0 - TAU) < 1e-6
    count = n if full else n + 1
    pts = []
    for i in range(count):
        a = a0 + (a1 - a0) * i / n
        x, y = rx * math.cos(a), ry * math.sin(a)
        pts.append((cx + x * c - y * s, cy + x * s + y * c))
    return pts


class Cam:
    """A fixed camera: orthographic, turned by yaw and looking down by pitch. y is up."""

    def __init__(self, yaw, pitch, scale, cx, cy):
        self.cy_, self.sy = math.cos(yaw), math.sin(yaw)
        self.cp, self.sp = math.cos(pitch), math.sin(pitch)
        self.s, self.ox, self.oy = scale, cx, cy

    def __call__(self, x, y, z):
        xr, zr = x * self.cy_ + z * self.sy, -x * self.sy + z * self.cy_
        return self.ox + xr * self.s, self.oy - (y * self.cp - zr * self.sp) * self.s

    def many(self, pts):
        return [self(*p) for p in pts]


class Kit:
    def __init__(self):
        self.parts: list[str] = []

    # -- output
    def _path(self, pts, fill, stroke, width):
        out = []
        for x, y in pts:
            p = (round(clamp(x, -900, 1400), 1), round(clamp(y, -900, 1400), 1))
            if not out or math.dist(p, out[-1]) >= 0.3:
                out.append(p)
        while len(out) > 2 and math.dist(out[0], out[-1]) < 0.3:
            out.pop()
        if len(out) < 3:
            return
        out = self._thin(self._soften(out))
        if len(out) > 64:
            step = len(out) / 64
            out = [out[int(i * step)] for i in range(64)]
        seen, clean = set(), []
        for p in out:
            if p not in seen:
                seen.add(p)
                clean.append(p)
        if len(clean) < 3 or not (max(p[0] for p in clean) > 0 and min(p[0] for p in clean) < 480
                                  and max(p[1] for p in clean) > 20 and min(p[1] for p in clean) < 220):
            return
        # one closed subpath of straight lines: the first point, then the step to each next one
        d = f"m{short(clean[0][0])} {short(clean[0][1])}"
        for (ax, ay), (bx, by) in zip(clean, clean[1:]):
            for step in (short(bx - ax), short(by - ay)):
                d += step if step[0] == "-" else " " + step
        d += "z"
        paint = f'stroke="{stroke}" stroke-width="{width:g}"' if stroke != "none" else 'stroke="none"'
        self.parts.append(f'<path d="{d}" fill="{fill}" {paint}/>')

    @staticmethod
    def _thin(pts, off=0.08):
        """Drop points that sit within off px of the line between their neighbours. Nobody can see them go."""
        def side(run):
            keep, todo = {0, len(run) - 1}, [(0, len(run) - 1)]
            while todo:
                a, b = todo.pop()
                (x0, y0), (x1, y1) = run[a], run[b]
                dx, dy = x1 - x0, y1 - y0
                size = dx * dx + dy * dy or 1e-9
                far, at = off, None
                for i in range(a + 1, b):
                    t = clamp(((run[i][0] - x0) * dx + (run[i][1] - y0) * dy) / size)
                    gap = math.hypot(run[i][0] - x0 - t * dx, run[i][1] - y0 - t * dy)
                    if gap > far:
                        far, at = gap, i
                if at is not None:
                    keep.add(at)
                    todo += [(a, at), (at, b)]
            return [run[i] for i in sorted(keep)][:-1]
        half = max(range(len(pts)), key=lambda i: math.dist(pts[i], pts[0]))
        thin = side(pts[:half + 1]) + side(pts[half:] + pts[:1])
        return thin if len(thin) > 2 else pts

    @staticmethod
    def _soften(pts):
        """Drop points that turn almost straight back: the device streaks from them."""
        changed = True
        while changed and len(pts) > 3:
            changed = False
            n = len(pts)
            for i in range(n):
                a, b, c = pts[i - 1], pts[i], pts[(i + 1) % n]
                u, v = (a[0] - b[0], a[1] - b[1]), (c[0] - b[0], c[1] - b[1])
                lu, lv = math.hypot(*u), math.hypot(*v)
                if lu and lv and (u[0] * v[0] + u[1] * v[1]) / (lu * lv) > math.cos(math.radians(3)):
                    pts = pts[:i] + pts[i + 1:]
                    changed = True
                    break
        return pts

    # -- closed shapes
    def poly(self, pts, c=C, w=1.5, fill=K):
        self._path(pts, fill, c, w)

    def solid(self, pts, fill):
        self._path(pts, fill, "none", 0)

    def box(self, x, y, w, h, c=C, sw=1.5, fill=K):
        self.poly([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], c, sw, fill)

    def circ(self, x, y, r, c=C, w=1.5, fill=K):
        if r >= 1.5 and -r < x < 480 + r and 20 - r < y < 220 + r:
            self.parts.append(f'<circle cx="{round(x, 2):g}" cy="{round(y, 2):g}" r="{round(r, 2):g}" fill="{fill}" stroke="{c}" stroke-width="{w:g}"/>')

    def disc(self, x, y, r, fill=A):
        if r >= 1.5 and -r < x < 480 + r and 20 - r < y < 220 + r:
            self.parts.append(f'<circle cx="{round(x, 2):g}" cy="{round(y, 2):g}" r="{round(r, 2):g}" fill="{fill}" stroke="none"/>')

    def ell(self, cx, cy, rx, ry, c=C, w=1.5, fill=K, rot=0.0):
        self.poly(ring(cx, cy, rx, ry, 48, rot), c, w, fill)

    # -- lines, always as ribbons
    def line(self, pts, c=E, w=1.2):
        """A polyline as closed ribbons: split at sharp corners and every 31 points."""
        clean = [pts[0]]
        for p in pts[1:]:
            if math.dist(p, clean[-1]) > 0.4:
                clean.append(p)
        if len(clean) < 2:
            return
        runs, run = [], [clean[0]]
        for i in range(1, len(clean)):
            run.append(clean[i])
            sharp = False
            if i < len(clean) - 1:
                a = math.atan2(clean[i][1] - clean[i - 1][1], clean[i][0] - clean[i - 1][0])
                b = math.atan2(clean[i + 1][1] - clean[i][1], clean[i + 1][0] - clean[i][0])
                sharp = abs((b - a + math.pi) % TAU - math.pi) > 0.7
            if sharp or len(run) == 31:
                runs.append(run)
                run = [clean[i]]
        if len(run) > 1:
            runs.append(run)
        for r in runs:
            left, right = [], []
            for i, (x, y) in enumerate(r):
                x0, y0 = r[max(0, i - 1)]
                x1, y1 = r[min(len(r) - 1, i + 1)]
                l = math.hypot(x1 - x0, y1 - y0) or 1
                nx, ny = -(y1 - y0) / l * w / 2, (x1 - x0) / l * w / 2
                left.append((x + nx, y + ny))
                right.append((x - nx, y - ny))
            self._path(left + right[::-1], c, "none", 0)

    def seg(self, x0, y0, x1, y1, c=E, w=1.2):
        self.line([(x0, y0), (x1, y1)], c, w)

    def arc(self, cx, cy, rx, ry, a0, a1, c=D, w=1.5, rot=0.0):
        n = max(6, int(abs(a1 - a0) / TAU * 56))
        self.line(ring(cx, cy, rx, ry, n, rot, a0, a1), c, w)

    def hoop(self, cx, cy, rx, ry, c=D, w=1.5, rot=0.0):
        """An ellipse you can see through."""
        for q in range(2):
            self.arc(cx, cy, rx, ry, q * math.pi, (q + 1) * math.pi, c, w, rot)

    def hatch(self, pts, c=F, gap=5.0, w=1.1, angle=math.pi / 4):
        """Diagonal hairlines clipped to a polygon: for what's there but not active, and for shadow."""
        ca, sa = math.cos(angle), math.sin(angle)
        rot = [(x * ca + y * sa, -x * sa + y * ca) for x, y in pts]
        lo, hi = min(p[1] for p in rot), max(p[1] for p in rot)
        v = math.ceil(lo / gap) * gap
        while v < hi:
            xs = []
            for (x0, y0), (x1, y1) in zip(rot, rot[1:] + rot[:1]):
                if (y0 <= v < y1) or (y1 <= v < y0):
                    xs.append(x0 + (v - y0) / (y1 - y0) * (x1 - x0))
            xs.sort()
            for a, b in zip(xs[::2], xs[1::2]):
                if b - a > 4:
                    self.seg(a * ca - v * sa, a * sa + v * ca, b * ca - v * sa, b * sa + v * ca, c, w)
            v += gap


BAR = (K, H, F, E, D, C, B, A)


def header(labels, values):
    """The stock header: eight steps of grey, four names, four values."""
    out = [f'<rect x="{i * 60}" y="0" width="60" height="20" fill="{g}" stroke="none"/>' for i, g in enumerate(BAR)]
    for i, (label, value) in enumerate(zip(labels, values)):
        ink = "#CBCBCB" if i < 2 else K
        for x, y, size, text in ((5 + 120 * i, 10, 10, label.lower()), (65 + 120 * i, 17.44, 20, value)):
            out.append(f'<text transform="matrix(1 0 0 1 {x} {y})" fill="{ink}" stroke="none" '
                       f'font-family="UniversNextPro-Light" font-size="{size}px">{text}</text>')
    return out


def frame(kit, labels, values):
    body = ['<rect x="0" y="0" width="480" height="220" fill="#000000" stroke="none"/>', *header(labels, values), *kit.parts]
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="480" height="220" viewBox="0 0 480 220">\n'
            + "\n".join(body) + "\n</svg>\n")
