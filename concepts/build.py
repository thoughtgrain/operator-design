#!/usr/bin/env python3
"""Draw every concept, measure it, and write concepts/machines/<id>/.

    python3 concepts/build.py [--only harp,saw] [--jobs N]

What lands in each folder is described in concepts/README.md. I check what the guidelines ask for, on the real pixels:
no lint errors, every control over its perceptibility floor, a note response of at least 2 %, and no two machines
whose rest frames differ on less than 4 % of the body. Numbers come from opxy/tokens.json and opxy/catalog.json.

Exit codes: 0 all pass, 1 something failed (the folders are still written, so I can look), 2 usage or a missing tool.
"""
from __future__ import annotations

import argparse
import functools
import importlib
import itertools
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [p for p in (str(ROOT), str(ROOT / "opxy" / "tools")) if p not in sys.path]
import contact_sheet  # noqa: E402
import lint_frame  # noqa: E402
import perceptibility  # noqa: E402
import raster  # noqa: E402
from concepts.caption import caption  # noqa: E402
from concepts.draw import kit  # noqa: E402

try:
    from PIL import Image
except ImportError:
    sys.exit("concepts/build.py needs Pillow to write WebP: pip install pillow")

MODULES = ("engines", "drums", "samplers", "effects", "players")
OUT = ROOT / "concepts" / "machines"
HEADER = 20
STATUS = "concept: one drawing, not picked from five, display budget not worked out, not run on a device"
SDK = (2, 0)
INKS = (0, 22, 36, 50, 62, 75, 88, 100, 112, 125, 137, 150, 162, 175, 190, 205)  # the stock greys and the steps between
GREYS = [min(INKS, key=lambda g: abs(g - p)) for p in range(256)]
# A drum kit in open-xy has eight controls and several models. These are single voices, so they're synths, the way theseus is.
KIND = {"engine": "synth", "drum": "synth", "sampler": "sample", "effect": "effect", "player": "player",
        "sequencer": "controller", "function": "controller"}


# ── specs and drawing ────────────────────────────────────────────────────────

@functools.lru_cache(maxsize=1)
def specs() -> tuple[dict, list[str]]:
    """Every spec by id, and a line for each module that isn't there yet."""
    found, skipped = {}, []
    for name in MODULES:
        missing = [f"concepts/{part}/{name}.py" for part in ("specs", "draw") if not (ROOT / "concepts" / part / f"{name}.py").is_file()]
        if missing:
            skipped.append(f"{name}: skipped, {' and '.join(missing)} not written yet")
            continue
        module, art = importlib.import_module(f"concepts.specs.{name}"), importlib.import_module(f"concepts.draw.{name}")
        for spec in module.SPECS:
            if spec["id"] in found:
                raise SystemExit(f"two specs are called {spec['id']}")
            if not hasattr(art, spec.get("draw", spec["id"])):
                raise SystemExit(f"{spec['id']}: concepts/draw/{name}.py has no {spec.get('draw', spec['id'])}()")
            found[spec["id"]] = {**spec, "module": name}
    return found, skipped


def draw(spec: dict, values: dict[str, float], note: float = 0) -> str:
    """One frame as SVG. values are knob positions by control id; anything left out sits at its default."""
    v = {c["id"]: min(1.0, max(0.0, float(values.get(c["id"], c["default"])))) for c in spec["controls"]}
    art = importlib.import_module(f"concepts.draw.{spec['module']}")
    k = kit.Kit()
    getattr(art, spec.get("draw", spec["id"]))(k, v, 1 if note >= 0.5 else 0)
    return kit.frame(k, [c["label"] for c in spec["controls"]], [caption(c, v[c["id"]]) for c in spec["controls"]])


# ── what a concept declares ──────────────────────────────────────────────────

def presets(spec: dict) -> dict:
    """The defaults, then the first control high and low with the others moved off their defaults. Same every run."""
    rng = random.Random(spec["id"])
    first = spec["controls"][0]
    out = {"Plain": {c["id"]: c["default"] for c in spec["controls"]}}
    for name, main, way in ((f"{first['label']} high", .88, 1), (f"{first['label']} low", .12, -1)):
        row = {}
        for i, c in enumerate(spec["controls"]):
            if i == 0:
                row[c["id"]] = main
            elif c["default"] == 0:  # controls that colour stay low
                row[c["id"]] = round(rng.uniform(.1, .35), 2) if way > 0 else 0
            else:
                step = rng.uniform(.18, .34) * way * (1 if i % 2 else -1)
                row[c["id"]] = round(min(.95, max(.05, c["default"] + step)), 2)
        out[name] = row
    return out


def resources(kind: str, shapes: int, changing: int) -> dict:
    """Placeholders that pass open-xy's validator. Nobody has worked out the real display budget yet."""
    paths = min(4, changing)
    display = dict(stateBytes=16, stateAlignment=4, paths=paths, points=64 if paths else 0, nodes=min(512, max(shapes, 1)), texts=0, palette=8)
    if kind == "sample":
        return dict(voiceCapacity=27, display=display)
    if kind in ("effect", "player"):
        return dict(display=display)
    voice = dict(voiceBytes=32, voiceAlignment=4, voiceCapacity=8, sharedBytes=0, outputPeakQ31=1 << 30, display=display)
    if kind == "controller":
        voice["trackControl"] = dict(stateBytes=16, stateAlignment=4, unique=True, aux=["externalCv"], writes=["play"])
    return voice


def definition(spec: dict, kind: str, shapes: int, changing: int) -> dict:
    keys = ("id", "label", "default", "mapping", "unit", "caption", "precision")
    return dict(schema=2, id=spec["id"], name=spec["name"],
                parameters=[dict(slot=i, **{k: c[k] for k in keys}) for i, c in enumerate(spec["controls"])],
                presets=presets(spec), resources=resources(kind, shapes, changing))


def manifest(spec: dict, kind: str) -> dict:
    text = spec["concept"]
    if len(text) > 160:  # the builder's limit
        text = text[:157].rsplit(" ", 1)[0].rstrip(",;") + "..."
    base = {"base": "sampler"} if kind == "sample" else {}
    return dict(schema=1, sdk="^2.0", kind=kind, **base, description=text)


@functools.lru_cache(maxsize=1)
def sdk():
    """open-xy's own validator and caption code, from $OPEN_XY or ../open-xy, or None."""
    for place in (os.environ.get("OPEN_XY"), ROOT.parent / "open-xy"):
        if place and (Path(place) / "tooling" / "definition_v2.py").is_file():
            sys.path.append(str(place))
            from tooling import definition_v2, parameters
            return definition_v2, parameters
    return None


def against_sdk(value: dict, kind: str) -> list[str]:
    """Problems open-xy finds in a definition, and any caption where my header and the device's would differ."""
    tools = sdk()
    if not tools:
        return []
    validator, device = tools
    try:
        checked = validator.validate(value, kind, sdk=SDK)
    except (ValueError, KeyError, TypeError) as exc:
        return [f"definition.json: {exc}"]
    out = []
    for mine, theirs in zip(value["parameters"], checked["parameters"]):
        for v in (0, .25, .5, .75, 1, mine["default"]):
            a, b = caption(mine, v), device.caption(theirs, int(v * 0x7FFFFFFF + .5))
            if a != b:
                out.append(f"{mine['id']} at {v:g} prints {a!r}, the device {b!r}")
    return out


# ── measuring ────────────────────────────────────────────────────────────────

def outlines(svg: str) -> list[tuple]:
    """Each drawn shape below the header as (kind, paint, points)."""
    out = []
    for el in ET.fromstring(svg):
        tag = el.tag.rsplit("}", 1)[-1]
        paint = (el.get("fill"), el.get("stroke"), el.get("stroke-width"))
        if tag == "path":
            pts = lint_frame.parse_path(el.get("d"))[0][0]["points"]
            out.append(("path", paint, tuple(complex(round(x, 1), round(y, 1)) for x, y in pts)))
        elif tag == "circle":
            out.append(("circle", paint, (complex(float(el.get("cx")), float(el.get("cy"))), float(el.get("r")))))
    return out


def centred(shape: tuple) -> tuple:
    pts = shape[2]
    mid = sum(pts) / len(pts)
    q = [p - mid for p in pts]
    return q, sum(abs(p) ** 2 for p in q)


def same_outline(a: tuple, b: tuple) -> bool:
    """True when b is a moved, turned or scaled: every point within half a pixel after the best fit."""
    (p, size), (q, _) = a, b
    if len(p) != len(q):
        return False
    fit = sum(x.conjugate() * y for x, y in zip(p, q)) / size
    return .5 <= abs(fit) <= 2 and all(abs(fit * x - y) <= .5 for x, y in zip(p, q))


def count_shapes(rest: str, others: list[str]) -> dict:
    """How many of the rest frame's shapes stay put in every other frame, and how many need a new outline in one.

    A shape counts as moving when no identical one is in the other frame, and as changing outline when none there
    is a moved, turned or scaled copy either. Shapes aren't tracked by name, so these are estimates for the budget."""
    base = outlines(rest)
    moving, changing = set(), set()
    mids = {i: centred(s) for i, s in enumerate(base) if s[0] == "path"}
    for other in others:
        shapes = outlines(other)
        there = set(shapes)
        pool: dict[int, list] = {}
        for s in there:
            if s[0] == "path":
                pool.setdefault(len(s[2]), []).append(centred(s))
        for i, s in enumerate(base):
            if s in there:
                continue
            moving.add(i)
            if s[0] == "path" and i not in changing and not any(same_outline(mids[i], c) for c in pool.get(len(s[2]), ())):
                changing.add(i)
    return dict(total=len(base), moving=len(moving), changingOutline=len(changing))


def tokens() -> dict:
    return json.loads((ROOT / "opxy" / "tokens.json").read_text(encoding="utf-8"))


def sheet(spec: dict, frames: Path, out: Path, tool: str) -> None:
    """Two columns, so it still reads on a phone: rest and playing, then each control at 0 and at 100."""
    rows = [[(frames / "rest.svg", "rest"), (frames / "playing.svg", "playing")]]
    for n, c in enumerate(spec["controls"], 1):
        rows.append([(frames / f"c{n}-{v:03d}.svg", f"{c['label']} at {v}") for v in (0, 100)])
    tree = contact_sheet.build([[f for f, _ in row] for row in rows])
    texts = [el for el in tree.getroot() if el.tag.endswith("}text")]
    for el, (_, name) in zip(texts, itertools.chain(*rows)):
        el.text = name
        el.set("font-size", "14")
    root = tree.getroot()
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "sheet.svg"
        tree.write(src, encoding="utf-8", xml_declaration=True)
        run(tool, src, out, int(root.get("width")) * 2, int(root.get("height")) * 2)


def run(tool: str, src: Path, out: Path, w: int, h: int) -> None:
    """src as lossless WebP, in the stock greys and one or two between them for the smoothed edges. For line art
    that's both sharper and smaller than lossy."""
    with tempfile.TemporaryDirectory() as tmp:
        png = Path(tmp) / "a.png"
        r = subprocess.run([tool, "-w", str(w), "-h", str(h), "-b", "black", "-o", str(png), str(src)], capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError(f"{src.name}: {r.stderr.strip()}")
        Image.open(png).convert("L").point(GREYS).convert("RGB").save(out, "WEBP", lossless=True, method=6)


def write(path: Path, value: dict) -> None:
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def check_spec(spec: dict) -> list[str]:
    bad = []
    if len(spec["controls"]) != 4:
        bad.append(f"{len(spec['controls'])} controls, needs 4")
    for c in spec["controls"]:
        for v in (0, .25, .5, .75, 1):
            if len(caption(c, v)) > 5:
                bad.append(f"{c['id']} prints {caption(c, v)!r}, longer than 5 characters")
                break
    return bad


BENCH = '''"""The knobs for {id}: frame(values, notes) draws any position, for the bench and opxy/tools/sweep.py."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from concepts.build import draw, specs  # noqa: E402

SPEC = specs()[0]["{id}"]


def frame(values: dict[str, float], notes: float) -> str:
    return draw(SPEC, values, notes)
'''


def make(mid: str) -> dict:
    """Write one machine's folder and hand back what I measured."""
    spec = specs()[0][mid]
    tool, t = raster.find(), tokens()
    p = t["perceptibility"]
    problems = check_spec(spec)
    folder = OUT / mid
    frames = folder / "frames"
    shutil.rmtree(folder, ignore_errors=True)
    frames.mkdir(parents=True)

    svgs = {"rest": draw(spec, {}), "playing": draw(spec, {}, 1)}
    for n, c in enumerate(spec["controls"], 1):
        for v in (0, 50, 100):
            svgs[f"c{n}-{v:03d}"] = draw(spec, {c["id"]: v / 100})
    for name, svg in svgs.items():
        (frames / f"{name}.svg").write_text(svg, encoding="utf-8")

    linter = lint_frame.FrameLinter(t, fragment=False, two_page=False, own_header=False)
    errors, warnings, rules = [], 0, {}
    for name in svgs:
        linter.lint(frames / f"{name}.svg")
        for f in linter.findings:
            if f.level == "error":
                errors.append(f"{name}: {f.rule}: {f.message}")
            elif f.rule != "header-zone" or not f.where.startswith(("<rect", "<text")):  # the header itself sits there
                warnings += 1
                rules[f.rule] = rules.get(f.rule, 0) + 1
    if errors:
        problems.append(f"{len(errors)} lint errors, first: {errors[0]}")

    with tempfile.TemporaryDirectory() as tmp:
        px = {name: perceptibility.render(frames / f"{name}.svg", Path(tmp), tool) for name in svgs}
    controls = []
    for n, c in enumerate(spec["controls"], 1):
        a, b, z = (px[f"c{n}-{v:03d}"] for v in (0, 50, 100))
        full, wide = perceptibility.diff(a, z, HEADER, p["pixelStep"])
        low, high = (perceptibility.diff(x, y, HEADER, p["pixelStep"])[0] for x, y in ((a, b), (b, z)))
        need = p["areaByScore"][str(c["score"])]
        ok = full >= need and wide >= p["minSpanPx"] and min(low, high) >= need * p["halfStepShare"]
        if not ok:
            problems.append(f"{c['id']} changes {full:.2f} % ({low:.2f} then {high:.2f}, {wide} px wide), needs {need} %")
        controls.append(dict(id=c["id"], label=c["label"], moves=c["moves"], score=c["score"], changedPct=round(full, 2),
                             floorPct=need, lowHalfPct=round(low, 2), highHalfPct=round(high, 2), ok=ok))
    note, wide = perceptibility.diff(px["rest"], px["playing"], HEADER, p["pixelStep"])
    if note < p["noteArea"] or wide < p["minSpanPx"]:
        problems.append(f"a note changes {note:.2f} %, needs {p['noteArea']} %")

    shapes = count_shapes(svgs["rest"], [s for name, s in svgs.items() if name != "rest"])
    kind = KIND[spec["category"]]
    most = max(len(outlines(s)) for s in svgs.values())
    value = definition(spec, kind, most, shapes["changingOutline"])
    problems += against_sdk(value, kind)
    write(folder / "definition.json", value)
    write(folder / "machine.json", manifest(spec, kind))
    (folder / "bench.py").write_text(BENCH.format(id=mid), encoding="utf-8")
    run(tool, frames / "rest.svg", folder / "rest.webp", 960, 440)
    sheet(spec, frames, folder / "sheet.webp", tool)
    record = dict(id=mid, name=spec["name"], category=spec["category"], style=spec["style"], concept=spec["concept"],
                  sounds=spec["sounds"], subject=spec["subject"], status=STATUS, controls=controls, shapes={**shapes, "mostInAFrame": most},
                  checks=dict(lintErrors=len(errors), lintWarnings=warnings, lintWarningRules=rules, noteChangedPct=round(note, 2),
                              noteFloorPct=p["noteArea"], definitionCheckedBy="open-xy" if sdk() else None))
    return dict(record=record, problems=problems, rest=bytes(itertools.chain(*px["rest"][HEADER:])))


def closest(job: tuple) -> tuple[str, float, str]:
    """(id, smallest % of the body that differs from any other machine, which one)"""
    mid, rests, step = job
    mine = rests[mid]
    best = (101.0, "")
    for other, theirs in rests.items():
        if other != mid:
            changed = sum(1 for a, b in zip(mine, theirs) if a - b >= step or b - a >= step)
            best = min(best, (100 * changed / len(mine), other))
    return mid, *best


def main() -> int:
    ap = argparse.ArgumentParser(description="Draw, check and write every concept.")
    ap.add_argument("--only", help="ids to build, e.g. harp,saw (the others stay as they are and aren't compared)")
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 2)
    args = ap.parse_args()
    if not raster.find():
        print(raster.HINT, file=sys.stderr)
        return 2
    everything, skipped = specs()
    ids = args.only.split(",") if args.only else list(everything)
    unknown = [i for i in ids if i not in everything]
    if unknown:
        print(f"no spec called {', '.join(unknown)}", file=sys.stderr)
        return 2
    OUT.mkdir(parents=True, exist_ok=True)
    if not args.only and not skipped:
        for old in OUT.iterdir():
            if old.is_dir() and old.name not in everything:
                shutil.rmtree(old)

    with ProcessPoolExecutor(args.jobs) as pool:
        done = dict(zip(ids, pool.map(make, ids)))
        floor = json.loads((ROOT / "opxy" / "catalog.json").read_text(encoding="utf-8"))["iterations"]["minPairwiseBodyDiffPct"]
        step = tokens()["perceptibility"]["pixelStep"]
        rests = {i: d["rest"] for i, d in done.items()}
        near = {i: (pct, other) for i, pct, other in pool.map(closest, [(i, rests, step) for i in ids])} if len(ids) > 1 else {}
    for i, d in done.items():
        if i in near:
            pct, other = near[i]
            d["record"]["checks"]["closest"] = dict(id=other, differsPct=round(pct, 2), floorPct=floor)
            if pct < floor:
                d["problems"].append(f"rest frame differs from {other} on only {pct:.2f} %, needs {floor} %")
        d["record"]["checks"]["problems"] = d["problems"]
        write(OUT / i / "concept.json", d["record"])

    print(f"{'id':<12}{'category':<10}{'lint':>5}{'warn':>6}  {'controls: % changed / floor':<62}{'note':>6}{'shapes':>8}{'move':>6}{'outline':>8}  closest")
    for i, d in done.items():
        r, c = d["record"], d["record"]["checks"]
        cells = "".join(f"{x['id'][:8]} {x['changedPct']:.1f}/{x['floorPct']}{'' if x['ok'] else '!'}".ljust(18) for x in r["controls"])
        close = f"{c['closest']['id']} {c['closest']['differsPct']:.1f}" if "closest" in c else ""
        print(f"{i:<12}{r['category']:<10}{c['lintErrors']:>5}{c['lintWarnings']:>6}  {cells}{c['noteChangedPct']:>6.1f}"
              f"{r['shapes']['total']:>8}{r['shapes']['moving']:>6}{r['shapes']['changingOutline']:>8}  {close}")
    for line in skipped:
        print(line)
    if not sdk():
        print("open-xy isn't next to this repo and OPEN_XY isn't set, so the definitions weren't validated")
    failed = {i: d["problems"] for i, d in done.items() if d["problems"]}
    for i, lines in failed.items():
        for line in lines:
            print(f"FAIL {i}: {line}")
    print(f"{len(done)} machines, {len(failed)} failing")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
