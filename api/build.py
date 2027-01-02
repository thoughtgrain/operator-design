#!/usr/bin/env python3
"""Write the repo out as a static JSON API: dist-api/v1/ (shapes in api/README.md).

    python3 api/build.py [--out dist-api] [--jobs N]

It reads concepts/machines/ (concepts/build.py writes that), screens/, library/ and opxy/, and never writes to them.
Exit codes: 0 ok, 1 a check on the output failed, 2 something it needs is missing.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "opxy" / "tools")]
import raster  # noqa: E402
from concepts.caption import caption, style  # noqa: E402

try:
    from PIL import Image
except ImportError:
    sys.exit("api/build.py needs Pillow to write WebP: pip install pillow")

VERSION = 1
FULL, THUMB = (960, 440), (480, 220)
LIMIT_MB = 60
# Folders from before passes existed have no frames/rest.svg, so I name the picture that shows each one best.
HERO = {"conductor": "screens/conductor/frames2/m1/rest.svg", "loom": "screens/loom/m4-keys.png",
        "ariadne": "screens/ariadne/concepts/loom-stills.png", "meikyu": "library/meikyu-orrery/contact.png",
        "theseus": "library/theseus-tower/frames/rest.svg"}
# These pictures are boards of several 480 x 220 frames. I show the first one.
BOARDS = ("screens/ariadne/concepts/loom-stills.png", "library/meikyu-orrery/contact.png", "library/loom-pages/pages.png")
CATEGORY = {"conductor": "sequencer", "loom": "sequencer", "ariadne": "function", "meikyu": "player",
            "theseus": "drum", "toro": "engine"}
DOCS = ("README.md", "brief.md", "concepts.md", "map.md", "motion.md", "review.md", "handoff.md", "audit.md")


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def plain(md: str) -> str:
    """Markdown to one line of text, for searching."""
    t = re.sub(r"```.*?```", " ", md or "", flags=re.S)
    t = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", t)
    t = re.sub(r"^[\s|:-]+$", " ", t, flags=re.M)
    t = re.sub(r"[`*|#>]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def cut(text: str, n: int) -> str:
    return text if len(text) <= n else text[:n].rsplit(" ", 1)[0] + "…"


# ── images ───────────────────────────────────────────────────────────────────

class Images:
    """Collects what to draw, then does it all at once in parallel."""

    def __init__(self, out: Path):
        self.out, self.tool, self.jobs = out, raster.find(), {}
        if not self.tool:
            sys.exit(raster.HINT)

    def add(self, src: Path | None, name: str, size=FULL) -> str | None:
        """Queue src as images/<name>.webp. size None keeps the picture's own size. Returns the served path."""
        if not src or not src.is_file():
            return None
        path = f"images/{name}.webp"
        self.jobs[path] = (src, size)
        return path

    def copy(self, src: Path, name: str) -> str | None:
        if not src.is_file():
            return None
        dst = self.out / "images" / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        return f"images/{name}"

    def draw(self, path: str) -> None:
        src, size = self.jobs[path]
        with tempfile.TemporaryDirectory() as tmp:
            if src.suffix == ".svg":
                png = Path(tmp) / "a.png"
                # always rendered at 2x and scaled down from there, so thumbnails keep their thin lines
                r = subprocess.run([self.tool, "-w", "960", "-h", "440", "-b", "black", "-o", str(png), str(src)],
                                   capture_output=True, text=True)
                if r.returncode:
                    raise RuntimeError(f"{rel(src)}: {r.stderr.strip()}")
                im = Image.open(png).convert("RGB")
            else:
                im = Image.open(src).convert("RGB")
                if size and rel(src) in BOARDS:
                    im = im.crop((0, 0, 480, 220))
        if size and im.size != size:
            scale = min(size[0] / im.width, size[1] / im.height)
            im = im.resize((max(1, round(im.width * scale)), max(1, round(im.height * scale))), Image.LANCZOS)
            if im.size != size:
                page = Image.new("RGB", size)
                page.paste(im, ((size[0] - im.width) // 2, (size[1] - im.height) // 2))
                im = page
        dst = self.out / path
        dst.parent.mkdir(parents=True, exist_ok=True)
        im.save(dst, "WEBP", lossless=True, method=4)  # line art: sharper than lossy, and smaller

    def run(self, workers: int) -> None:
        with ThreadPoolExecutor(workers) as pool:
            list(pool.map(self.draw, self.jobs))


# ── records ──────────────────────────────────────────────────────────────────

def header(svg: Path | None) -> list[str]:
    """The four values printed across the top of a screen, left to right."""
    if not svg or svg.suffix != ".svg" or not svg.is_file():
        return []
    found = re.findall(r'<text[^>]*matrix\(1 0 0 1 ([\d.]+) ([\d.]+)\)"[^>]*>([^<]*)</text>', svg.read_text(encoding="utf-8"))
    return [next((t for x, y, t in found if float(y) < 20 and n * 120 + 60 <= float(x) < (n + 1) * 120), None) for n in range(4)]


def printed(slot: int, rest: Path | None, sweep: dict[str, Path]) -> dict | None:
    """What one control says on its screen as drawn, and at each knob position there's a drawing for."""
    def at(svg):
        return (header(svg) or [None] * 4)[slot] if slot < 4 else None
    text = {**{k: at(sweep.get(k)) for k in ("0", "50", "100")}, "default": at(rest)}
    return text if any(text.values()) else None


def control_records(definition: dict | None, extra: dict[str, dict] | None = None) -> list[dict]:
    """A control's text comes from its mapping, except on the older screens (schema 1). Those were drawn with their own
    number formats, which the mapping doesn't say, so `extra` has what each screen prints."""
    out = []
    for i, p in enumerate((definition or {}).get("parameters", [])):
        if p.get("absent"):
            continue
        more = (extra or {}).get(p["id"], {})
        try:
            text = {k: caption(p, v) for k, v in (("0", 0), ("50", .5), ("100", 1), ("default", p["default"]))}
        except (KeyError, ValueError, TypeError):
            text = None
        unit, how, places, _ = style(p)
        if "display" in p:
            text = more.get("printed")
            unit = "s" if p["display"] == "duration" else unit  # its mapping is in seconds
        out.append({"id": p["id"], "label": p["label"], "slot": p.get("slot", i), "default": p["default"],
                    "mapping": p["mapping"], "unit": unit, "caption": how,
                    "precision": places, "captions": text, "moves": more.get("moves"),
                    "score": more.get("score"), "changedPct": more.get("changedPct"), "floorPct": more.get("floorPct"),
                    "frames": more.get("frames")})
    return out


def documents(folder: Path) -> list[dict]:
    out = []
    for name in DOCS:
        f = folder / name
        if f.is_file():
            text = f.read_text(encoding="utf-8")
            head = re.search(r"^# (.+)$", text, re.M)
            out.append({"title": plain(head[1]) if head else name, "source": rel(f), "text": text})
    return out


def machine(**given) -> dict:
    """Every field of the record, so a reader never has to check whether one exists."""
    base = dict(id=None, name=None, origin=None, category=None, style=None, concept=None, subject=None, status=None,
                controls=[], passCount=0, thumbnail=None, image=None, url=None, sounds=None, source=None, presets={},
                definition=None, machine=None, images=dict(thumbnail=None, rest=None, playing=None, sheet=None, svg=None),
                checks=None, passes=[], documents=[])
    base.update(given)
    base.update(passCount=len(base["passes"]), thumbnail=base["images"]["thumbnail"], image=base["images"]["rest"],
                url=f"machines/{base['id']}.json")
    return base


def light(m: dict) -> dict:
    keys = ("id", "name", "origin", "category", "style", "concept", "subject", "status", "passCount", "thumbnail", "image", "url")
    return {**{k: m[k] for k in keys}, "controls": [{"id": c["id"], "label": c["label"]} for c in m["controls"]]}


def concept(folder: Path, taken: set[str], img: Images) -> dict:
    rec = load(folder / "concept.json")
    definition = load(folder / "definition.json")
    mid = folder.name if folder.name not in taken else folder.name + "-concept"
    frames = folder / "frames"
    extra = {}
    for n, c in enumerate(rec["controls"], 1):
        pics = {str(v): img.add(frames / f"c{n}-{v:03d}.svg", f"{mid}/c{n}-{v:03d}") for v in (0, 50, 100)}
        extra[c["id"]] = {**c, "frames": pics}
    shapes, checks = rec["shapes"], rec["checks"]
    return machine(
        id=mid, name=rec["name"], origin="concept", category=rec["category"], style=rec["style"], concept=rec["concept"],
        subject=rec["subject"], sounds=rec["sounds"], status=rec["status"], source=rel(folder),
        controls=control_records(definition, extra), presets=definition["presets"], definition=definition,
        machine=load(folder / "machine.json"),
        images=dict(thumbnail=img.add(frames / "rest.svg", f"{mid}/thumb", THUMB), rest=img.add(frames / "rest.svg", f"{mid}/rest"),
                    playing=img.add(frames / "playing.svg", f"{mid}/playing"),
                    sheet=img.add(folder / "sheet.webp", f"{mid}/sheet", None),
                    svg=img.copy(frames / "rest.svg", f"{mid}/rest.svg")),
        checks=dict(lintErrors=checks["lintErrors"], lintWarnings=checks["lintWarnings"],
                    noteChangedPct=checks["noteChangedPct"], noteFloorPct=checks["noteFloorPct"],
                    shapes=shapes["total"], shapesMoving=shapes["moving"], shapesChangingOutline=shapes["changingOutline"],
                    problems=checks["problems"]))


def pass_record(folder: Path, img: Images) -> dict:
    p = load(folder / "pass.json")
    sel, rej = p.get("selection") or {}, p.get("rejection") or {}
    said = sel or rej
    given = {v["variant"]: v for v in p.get("variants", [])}
    ways = {d["variant"]: d for d in p.get("directions", [])}
    variants = []
    for vid in sorted(set(given) | set(ways)):
        v, d = given.get(vid, {}), ways.get(vid, {})
        pattern = v.get("pattern")
        direction = v.get("angle") or d.get("angle") or "; ".join(d[k] for k in ("composition", "camera", "emphasis") if d.get(k)) \
            or (f"pattern {pattern}" if pattern and pattern.lower() != "none" else None)
        rest = next((folder / vid / f"rest.{x}" for x in ("svg", "png") if (folder / vid / f"rest.{x}").is_file()), None)
        name = f"{p['machine']}/{folder.name}/{vid}"
        controls = v.get("controls") or []
        variants.append({"variant": vid, "picked": sel.get("variant") == vid, "subject": v.get("subject"), "direction": direction,
                         "style": v.get("drawing_language") or d.get("drawingLanguage"),
                         "controls": [c if isinstance(c, str) else json.dumps(c) for c in controls]
                         if isinstance(controls, list) else [f"{k}: {t}" for k, t in controls.items()],
                         "reference": v.get("reference"), "risks": v.get("risks"),
                         "thumbnail": img.add(rest, name + "-thumb", THUMB), "image": img.add(rest, name)})
    decision = {"result": "selected" if sel else "rejected", "variant": sel.get("variant"), "reason": said.get("reason"),
                "by": said.get("chosenBy"), "at": said.get("at")} if said else None
    return {"id": f"{p['machine']}/{folder.name}", "machine": p["machine"], "number": p["number"], "kind": p["kind"],
            "category": p.get("category"), "state": p["state"], "created": p.get("created"), "focus": p.get("focus"),
            "decision": decision, "variants": variants}


def said_about(controls: list[str], cid: str, label: str) -> str | None:
    for line in controls:
        head, _, tail = line.partition(":")
        if head.strip().lower() in (cid.lower(), label.lower()) and tail:
            return tail.strip()
    return None


def screen(folder: Path, img: Images) -> dict:
    mid = folder.name
    definition, sdk = load(folder / "definition.json"), load(folder / "machine.json")
    passes = [pass_record(f.parent, img) for f in sorted(folder.glob("passes/*/pass.json"))]
    raw = [load(f) for f in sorted(folder.glob("passes/*/pass.json"))]
    brief = (folder / "brief.md").read_text(encoding="utf-8") if (folder / "brief.md").is_file() else ""

    def row(name):
        m = re.search(rf"^\| {name} \| (.+?) \|\s*$", brief, re.M)
        return plain(m[1]) if m else None

    # The latest pick is the design. Without one, the picture is the first of the last five.
    picks = [p for p in passes if p["decision"] and p["decision"]["result"] == "selected"]
    chosen = next((v for v in picks[-1]["variants"] if v["picked"]), None) if picks else None
    with_text = next((v for p in reversed(picks) for v in p["variants"] if v["picked"] and v["subject"]), {})
    last = passes[-1] if passes else None
    hero = folder / "frames" / "rest.svg"
    if not hero.is_file() and mid in HERO:
        hero = ROOT / HERO[mid]
    if not hero.is_file() and last:
        at = picks[-1] if chosen else last
        variant = (chosen or last["variants"][0])["variant"]
        hero = folder / "passes" / at["id"].split("/")[1] / variant / "rest.svg"
    waiting = last and last["state"] in ("ready_for_pick", "open", "needs_revision")
    if waiting and chosen:
        status = f"design picked ({chosen['variant']}); five more {last['kind']} variants are waiting for a pick"
    elif waiting:
        status = "five drawings waiting for a pick; the picture is the first of them"
    elif chosen:
        status = f"design picked ({chosen['variant']} of pass {picks[-1]['number']})"
    else:
        status = "design work from before passes were recorded"
    table = brief.split("score 1–5", 1)[-1] if "score 1–5" in brief else ""
    scores = {int(n): int(x) for n, x in re.findall(r"^\|\s*(\d+)\b[^|]*\|.*\|\s*([1-5])\b[^|]*\|\s*$", table.split("\n## ")[0], re.M)}
    extra = {}
    for n, p in enumerate((definition or {}).get("parameters", []), 1):
        slot = p.get("slot", n - 1)
        pics, sweep = {}, {}
        for v in (0, 50, 100):
            src = next((f for f in (folder / "frames" / f"c{n}-{v:03d}.svg", folder / "frames" / f"{p['id']}-{v}.svg") if f.is_file()), None)
            if src:
                pics[str(v)] = img.add(src, f"{mid}/c{n}-{v:03d}")
                sweep[str(v)] = src
        extra[p["id"]] = {"printed": printed(slot, hero, sweep),
                          "moves": said_about(with_text.get("controls", []), p["id"], p["label"]),
                          "score": scores.get(n),
                          "frames": pics if len(pics) == 3 else None}
    sheet = next((f for f in (folder / "contact.png", folder / "frames" / "contact.png") if f.is_file()), None)
    playing = folder / "frames" / "playing.svg"
    return machine(
        id=mid, name=(definition or {}).get("name") or mid.capitalize(), origin="screen",
        category=(raw[0].get("category") if raw else None) or CATEGORY.get(mid), style=with_text.get("style"),
        concept=row("Concept") or (sdk or {}).get("description"), sounds=row("Sounds like"), subject=with_text.get("subject"),
        status=status, source=rel(folder), controls=control_records(definition, extra),
        presets=(definition or {}).get("presets", {}), definition=definition, machine=sdk, passes=passes,
        documents=documents(folder),
        images=dict(thumbnail=img.add(hero, f"{mid}/thumb", THUMB), rest=img.add(hero, f"{mid}/rest"),
                    playing=img.add(playing, f"{mid}/playing"), sheet=img.add(sheet, f"{mid}/sheet", None),
                    svg=img.copy(hero, f"{mid}/rest.svg") if hero.suffix == ".svg" else None))


def library(key: str, entry: dict, img: Images) -> dict:
    folder = ROOT / "library" / key
    docs = documents(folder)
    text = docs[0]["text"] if docs else ""
    reg = entry.get("regression") or {}
    frames = ROOT / reg["frames"] if reg.get("frames", "").startswith("screens/") else folder / "frames"
    rest = next((f for f in (frames / "rest.svg", frames / "rest.png", folder / "contact.png", folder / "pages.png") if f.is_file()), None)
    about = re.search(r"^## The screen\s+(.+?)(?=\n## )", text, re.M | re.S)
    controls = []
    for n, (name, score) in enumerate(zip(reg.get("names", []), reg.get("scores", []))):
        pics, sweep = {}, {}
        for v in (0, 50, 100):
            src = next((frames / f"c{n + 1}-{v:03d}.{x}" for x in ("svg", "png") if (frames / f"c{n + 1}-{v:03d}.{x}").is_file()), None)
            if src:
                pics[str(v)] = img.add(src, f"{key}/c{n + 1}-{v:03d}")
                sweep[str(v)] = src
        moves = re.search(rf"^\| {re.escape(name)} \| \d \|(.+)\|\s*$", text, re.M | re.I)
        controls.append({"id": name.lower(), "label": name, "slot": n, "default": None, "mapping": None, "unit": None,
                         "caption": None, "precision": None, "captions": printed(n, rest, sweep),
                         "moves": plain(moves[1].split("|")[-1]) if moves else None, "score": score, "changedPct": None,
                         "floorPct": None, "frames": pics if len(pics) == 3 else None})
    playing = next((frames / f"playing.{x}" for x in ("svg", "png") if (frames / f"playing.{x}").is_file()), None)
    sheet = next((folder / f for f in ("contact.png", "pages.png") if (folder / f).is_file()), None)
    title = re.search(r"^# (.+)$", text, re.M)
    return machine(
        id=key, name=plain(title[1]) if title else key, origin="library", category=entry["category"],
        subject=cut(plain(about[1]), 600) if about else None, status=f"audit: {entry['verdict']}", source=rel(folder),
        controls=controls, documents=docs,
        images=dict(thumbnail=img.add(rest, f"{key}/thumb", THUMB), rest=img.add(rest, f"{key}/rest"),
                    playing=img.add(playing, f"{key}/playing"), sheet=img.add(sheet, f"{key}/sheet", None),
                    svg=img.copy(rest, f"{key}/rest.svg") if rest and rest.suffix == ".svg" else None))


# ── guidelines ───────────────────────────────────────────────────────────────

def anchor(title: str, seen: Counter) -> str:
    """GitHub's anchor for a heading."""
    a = re.sub(r"[^\w\- ]", "", re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", title).strip().lower()).replace(" ", "-")
    n = seen[a]
    seen[a] += 1
    return a if not n else f"{a}-{n}"


def sections(path: Path) -> list[dict]:
    lines, out, stack, fenced, seen = path.read_text(encoding="utf-8").splitlines(), [], [], False, Counter()
    for line in lines:
        if line.lstrip().startswith("```"):
            fenced = not fenced
        m = None if fenced else re.match(r"^(#{1,6})\s+(.+?)\s*#*$", line)
        if not m:
            if out:
                out[-1]["text"] += line + "\n"
            continue
        level, title, a = len(m[1]), m[2], anchor(m[2], seen)
        stack = [s for s in stack if s[0] < level]
        out.append({"id": f"{path.stem}/{a}", "title": plain(title), "level": level, "text": "", "document": path.stem,
                    "source": rel(path), "anchor": a, "parents": [s[1] for s in stack]})
        stack.append((level, plain(title)))
    for s in out:
        s["text"] = s["text"].strip()
    return [s for s in out if s["text"]]


# ── for language models ──────────────────────────────────────────────────────

BASE = "https://thoughtgrain.github.io/operator-design/"
BLOB = "https://github.com/thoughtgrain/operator-design/blob/main/"
GUIDES = ("protocol", "constraints", "craft", "patterns", "categories", "accessibility", "audit")
TEMPLATES = ("frame.svg", "brief.md")


def guide(name: str) -> str:
    """A guide as it is, except that links to files this API doesn't serve go to the repository."""
    def link(m):
        to = m[1]
        if re.match(r"(https?:|#|mailto:)", to) or to.split("#")[0] in {f"{g}.md" for g in GUIDES}:
            return m[0]
        return f"]({BLOB}{os.path.normpath('opxy/' + to)})"
    return re.sub(r"\]\(([^)\s]+)\)", link, (ROOT / "opxy" / f"{name}.md").read_text(encoding="utf-8"))


def write_guides(out: Path) -> str:
    """Writes guides/ and templates/ into v1, and returns llms.txt, which goes one folder up."""
    (out / "guides").mkdir()
    (out / "templates").mkdir()
    for g in GUIDES:
        (out / "guides" / f"{g}.md").write_text(guide(g), encoding="utf-8")
    for t in TEMPLATES:
        shutil.copyfile(ROOT / "opxy" / "templates" / t, out / "templates" / t)
    return (ROOT / "api" / "llms.txt").read_text(encoding="utf-8").replace("{base}", BASE)


def check_llms(text: str, out: Path) -> list[str]:
    """Every link in llms.txt to this API has to be a file in it, and every guide has to be listed."""
    links = re.findall(rf"\]\({re.escape(BASE)}v1/([^)]+)\)", text)
    bad = [f"llms.txt: v1/{x} isn't there" for x in links if not (out / x).is_file()]
    return bad + [f"llms.txt doesn't list guides/{g}.md" for g in GUIDES if f"guides/{g}.md" not in links]


# ── the rest ─────────────────────────────────────────────────────────────────

def search_entries(machines: list[dict], patterns: list[dict], guides: list[dict]) -> list[dict]:
    out = []
    for m in machines:
        moves = " ".join(f"{c['label']} {c['moves'] or ''}" for c in m["controls"])
        text = plain(" ".join(filter(None, (m["concept"], m["sounds"], m["subject"], moves))))
        out.append({"id": f"machine:{m['id']}", "type": "machine", "title": m["name"], "text": cut(text, 900),
                    "tags": [t for t in (m["category"], m["origin"], m["style"], *(c["label"].lower() for c in m["controls"])) if t],
                    "category": m["category"], "url": m["url"], "thumbnail": m["thumbnail"]})
        for p in m["passes"]:
            d = p["decision"] or {}
            url = f"{m['url']}#{p['id'].split('/')[1]}"
            pic = next((v["thumbnail"] for v in p["variants"] if v["picked"]), None) or p["variants"][0]["thumbnail"]
            text = " ".join(filter(None, (p["focus"], f"{d['result']}: {d['reason']}" if d else None, d.get("by"))))
            out.append({"id": f"pass:{p['id']}", "type": "pass", "title": f"{m['name']}, pass {p['number']}", "text": plain(text),
                        "tags": [t for t in (p["category"], p["kind"], p["state"], d.get("by")) if t], "category": p["category"],
                        "url": url, "thumbnail": pic})
            for v in p["variants"]:
                if v["subject"]:
                    out.append({"id": f"variant:{p['id']}/{v['variant']}", "type": "variant",
                                "title": f"{m['name']}, pass {p['number']}, {v['variant']}",
                                "text": cut(plain(f"{v['subject']} {' '.join(v['controls'])}"), 600),
                                "tags": [t for t in (p["category"], v["style"], "picked" if v["picked"] else None) if t],
                                "category": p["category"], "url": url, "thumbnail": v["thumbnail"]})
    for kind, name, rows in (("pattern", "patterns.json", patterns), ("guideline", "guidelines.json", guides)):
        for s in rows:
            out.append({"id": f"{kind}:{s['id']}", "type": kind, "title": s["title"], "text": cut(plain(s["text"]), 900),
                        "tags": [s["document"]], "category": None, "url": f"{name}#{s['id']}", "thumbnail": None})
    return out


def licence() -> dict:
    """Whatever licence files the repo has, by name, with the first line of each."""
    files = sorted(f for f in ROOT.iterdir() if f.is_file() and re.match(r"(LICEN[CS]E|NOTICE)", f.name, re.I))
    found = []
    for f in files:
        first = next((x.strip(" #") for x in f.read_text(encoding="utf-8").splitlines() if x.strip(" #")), f.name)
        found.append({"file": f.name, "title": first})
    return {"files": found, "note": None if found else "no licence file in the repo yet"}


def commit() -> dict:
    def git(*a):
        r = subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, text=True)
        return r.stdout.strip() if r.returncode == 0 else None
    return {"repository": "https://github.com/thoughtgrain/operator-design", "commit": git("rev-parse", "HEAD"),
            "modified": bool(git("status", "--porcelain"))}


def check(out: Path) -> list[str]:
    """Every picture and record the JSON names has to be there, no path may start with a slash or leave v1/, and the
    values have to match the screens."""
    bad = []

    def walk(value, where):
        if isinstance(value, dict):
            for k, v in value.items():
                walk(v, f"{where}.{k}")
        elif isinstance(value, list):
            for i, v in enumerate(value):
                walk(v, f"{where}[{i}]")
        elif isinstance(value, str) and re.match(r"^/?(images|machines)/[^ {]+\.(webp|svg|json)(#.*)?$", value):
            if value[0] == "/" or not (out / value.split("#")[0]).is_file():
                bad.append(f"{where}: {value} isn't there")
    for f in sorted(out.rglob("*.json")):
        walk(json.loads(f.read_text(encoding="utf-8")), f.relative_to(out).as_posix())
    # The text given for a control has to be what its screen prints.
    for f in sorted((out / "machines").glob("*.json")):
        m = json.loads(f.read_text(encoding="utf-8"))
        shown = header(out / m["images"]["svg"]) if m["images"]["svg"] else []
        for c in m["controls"]:
            want = shown[c["slot"]] if shown and c["slot"] < 4 else None
            have = (c["captions"] or {}).get("default")
            if want is not None and have != want:
                bad.append(f"{m['id']}.{c['id']}: the text says {have!r}, the screen prints {want!r}")
    return bad


def main() -> int:
    ap = argparse.ArgumentParser(description="Write the static JSON API.")
    ap.add_argument("--out", type=Path, default=ROOT / "dist-api")
    ap.add_argument("--jobs", type=int, default=(os.cpu_count() or 2) * 2)
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    # Built beside the old one and swapped in at the end, so a failed or running build never leaves half a site.
    tmp = Path(tempfile.mkdtemp(prefix=".v1-", dir=args.out))
    tmp.chmod(0o755)
    try:
        img = Images(tmp)
        screens = [screen(d, img) for d in sorted((ROOT / "screens").iterdir()) if d.is_dir()]
        catalog = load(ROOT / "opxy" / "catalog.json")
        shared = [library(k, e, img) for k, e in catalog["library"].items()]
        taken = {m["id"] for m in screens + shared}
        concepts = [concept(f.parent, taken, img) for f in sorted((ROOT / "concepts" / "machines").glob("*/concept.json"))]
        machines = concepts + screens + shared
        passes = [p for m in machines for p in m["passes"]]
        patterns = sections(ROOT / "opxy" / "patterns.md")
        guides = [s for f in sorted((ROOT / "opxy").glob("*.md")) if f.stem != "patterns" for s in sections(f)]
        entries = search_entries(machines, patterns, guides)
        img.run(args.jobs)

        def write(name, data, indent=None):
            f = tmp / name
            f.parent.mkdir(exist_ok=True)
            f.write_text(json.dumps(data, ensure_ascii=False, indent=indent, separators=None if indent else (",", ":")) + "\n", encoding="utf-8")

        for m in machines:
            write(f"machines/{m['id']}.json", m)
        write("machines.json", {"version": VERSION, "count": len(machines),
                                "categories": dict(Counter(m["category"] for m in machines if m["category"])),
                                "machines": [light(m) for m in machines]})
        brief_variant = ("variant", "picked", "style", "subject", "thumbnail")
        write("passes.json", {"version": VERSION, "count": len(passes), "passes": [
            {**p, "variants": [{k: v[k] for k in brief_variant} for v in p["variants"]]} for p in passes]})
        write("patterns.json", {"version": VERSION, "count": len(patterns), "sections": patterns})
        write("guidelines.json", {"version": VERSION, "count": len(guides), "sections": guides})
        write("limits.json", load(ROOT / "opxy" / "tokens.json"), 1)
        write("search.json", {"version": VERSION, "count": len(entries), "entries": entries})
        write("index.json", {
            "version": VERSION, "name": "operator-design", "built": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
            "source": commit(), "licence": licence(),
            "counts": {"machines": len(machines), **{o: sum(m["origin"] == o for m in machines) for o in ("concept", "screen", "library")},
                       "passes": len(passes), "variants": sum(len(p["variants"]) for p in passes), "patternSections": len(patterns),
                       "guidelineSections": len(guides), "searchEntries": len(entries), "images": len(img.jobs)},
            "endpoints": {"machines": "machines.json", "machine": "machines/{id}.json", "passes": "passes.json",
                          "patterns": "patterns.json", "guidelines": "guidelines.json", "limits": "limits.json", "search": "search.json", "guide": "guides/{name}.md", "llms": "../llms.txt"}}, 1)
        llms = write_guides(tmp)

        problems = check(tmp) + check_llms(llms, tmp)
        size = sum(f.stat().st_size for f in tmp.rglob("*") if f.is_file()) / 1e6
        if size > LIMIT_MB:
            problems.append(f"{size:.1f} MB is over the {LIMIT_MB} MB budget")
        for p in problems[:20]:
            print("problem:", p, file=sys.stderr)
        if problems:
            return 1
        final = args.out / "v1"
        if final.exists():
            shutil.rmtree(final)
        tmp.rename(final)
        (args.out / "llms.txt").write_text(llms, encoding="utf-8")
        print(f"{final}: {len(concepts)} concepts, {len(screens)} screens, {len(shared)} library, {len(passes)} passes, "
              f"{len(entries)} search entries, {len(img.jobs)} images, {size:.1f} MB")
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
