#!/usr/bin/env python3
"""Review a machine's definition.json against open-xy's contract and UX rules.

Reads schema 1 (SDK 1 machines, a control's "display") and schema 2 (SDK 2, "unit" and "caption").

Two layers:
  structure  mirrors the main rules of open-xy tooling/definitions.py (the SDK's
             validator stays the authority; run `sdk.py test` before shipping)
  review     ux.md and api.md conventions the validator can't judge: clean
             defaults, engine-page scope, page layout, sdk version needs,
             display budget against the screen brief

Usage:
    python3 opxy/tools/lint_definition.py path/to/definition.json
        [--machine-json PATH] [--kind synth|drum|sample|effect|player|controller] [--strict] [--json]

machine.json beside the definition is read automatically for kind and sdk.
Exit codes: 0 clean (warnings allowed unless --strict), 1 findings at error
level, 2 usage, I/O or parse failure.
"""
from __future__ import annotations

import argparse
import copy
import json
import math
import re
import sys
from dataclasses import dataclass, asdict
from pathlib import Path

DISPLAY_FORMATS = ("ratio", "percent", "bipolar", "duration", "semitones", "enum", "division")
DISPLAY_LIMITS = {"paths": (0, 4), "points": (0, 64), "nodes": (1, 512), "texts": (0, 32), "palette": (1, 16)}
# open-xy staging display.md: > 256 nodes need sdk 1.8; > 4 texts 1.3, > 16 texts 1.7.
# Effects draw their own page from sdk 1.7, sample engines (forking the sampler) from 1.8.
OWN_SCREEN_SDK = {"synth": None, "controller": None, "drum": (1, 8), "effect": (1, 7), "sample": (1, 8), "player": (1, 26)}
DISPLAY_FIELDS = ("stateBytes", "stateAlignment", *DISPLAY_LIMITS)
# Extended drawing (display.md, Extended drawing): optional keys and the most each may be.
GLYPH_KEYS = ("glyphs", "glyphDefinitions", "glyphStart")
AUDIO_KEYS = ("audioWords", "audioTransport", "audioMode", "audioReset", "audioAccumulators", "outputLevels")
EXTENDED_KEYS = {"affine": 1, "fullCanvas": 1, "rgba": 1, "cubic": 1, "openPaths": 0xFFFFFFFF, "segmentPaths": 0xFFFFFFFF,
                 "quadratic": 1, "commands": 128, "countedPaths": 1, "glyphs": 64, "glyphDefinitions": 16, "glyphStart": 255,
                 "encoderActivity": 1, "audioWords": 256, "audioTransport": 1, "audioMode": 2, "audioReset": 1,
                 "audioAccumulators": 24, "outputLevels": 1}
EXTENDED_LIMITS = {"paths": 32, "points": 256}
EXTENDED_PAIRS, COUNTED_BYTES = 256, 2816
# open-xy staging tooling/definitions.py (2185ec8): pages a synth may hide (sdk 1.9), the stock sampler
# turns a sample engine's own screen may hand back on Shift (stockShift, sdk 1.10), and track control
# on an aux track (sdk 1.9).
HIDDEN_PAGES = ("envelope", "filter")
STOCK_SHIFT = ("", "start", "loopStart", "loopEnd", "end", "direction", "tune", "gain", "window", "loopWindow")
CONTROL_FIELDS = ("stateBytes", "stateAlignment")
CONTROL_OPTIONS = ("unique", "savedBytes", "aux", "sharedLfo", "inputNotes", "writes", "pageKeys")
CONTROL_WRITES = ("modulate", "play", "store")
AUX_TRACKS = (12,)
SAVED_CAPACITY = 8192
CONTROLS = {"synth": (4, 8), "drum": (8, 8), "sample": (1, 8), "effect": (1, 8), "player": (4, 8), "controller": (4, 8)}
VOICE = ("voiceBytes", "voiceAlignment", "voiceCapacity", "sharedBytes", "outputPeakQ31", "display")
RESOURCES = {
    "synth": VOICE,
    "drum": (*VOICE, "modelCount"),
    "sample": ("voiceCapacity",),
    "effect": (),
    "player": (),
    "controller": (*VOICE, "trackControl"),
}
# What each kind may also declare (open-xy tooling/roles.py, docs/parameters.md Services).
DRUM_KIT_CONTROLS = ("padVolume", "padRandom", "ampEnvelope", "trackEnvelope")
OPTIONAL_RESOURCES = {
    "synth": ("stereoOutput", "releaseCallback", "outputGainDb", "trackStage", "transport", "trackControl"),
    "drum": ("modelGroups", "chokeSameKey", "padControls", "parameterEdit", "modelEdit", "outputGainDb", "padMix", "tonePitch",
             *DRUM_KIT_CONTROLS),
    "sample": ("sampleAnalysis", "chokeSameKey", "padSettings", "drumControls", "stereoOutput", "sliceTiming",
               "extraShiftPresses", "padReleaseMask", "display", "stockShift", "outputGainDb"),
    "effect": ("bufferBytes", "transport", "display", "busShift", "tailFrames"),
    "player": ("display", "heldRootUpdates", "runAfterReset", "encoderTurns", "projectStateBytes", "stateExtraBytes",
               "trackInstrument", "controlUpdates", "lifecycle", "saveShift", "shiftButtons", "projectState", "patternLoop",
               "globalState", "noteSource", "tonePitch"),
    "controller": (),
}
COMMON_RESOURCES = ("deviceIdentity", "deviceSeed", "romFloat")
# Everything declared as 0 or 1. ampEnvelope and the like are switches, not amounts.
SWITCHES = ("stereoOutput", "releaseCallback", "transport", "chokeSameKey", "parameterEdit", "modelEdit", "padMix", "tonePitch",
            *DRUM_KIT_CONTROLS, "padSettings", "drumControls", "sliceTiming", "extraShiftPresses", "heldRootUpdates",
            "runAfterReset", "encoderTurns", "trackInstrument", "controlUpdates", "lifecycle", "saveShift", "projectState",
            "patternLoop", "globalState", "noteSource", *COMMON_RESOURCES)
# {resource: what it needs beside it}
NEEDS = {"projectState": "lifecycle", "patternLoop": "lifecycle", "runAfterReset": "lifecycle", "heldRootUpdates": "lifecycle",
         "globalState": "projectState", "projectStateBytes": "projectState", "stateExtraBytes": "projectState",
         "padControls": "padMix", "drumControls": "padSettings", "sliceTiming": "drumControls",
         "extraShiftPresses": "drumControls", "padReleaseMask": "drumControls"}
RANGES = {"projectStateBytes": (1, 4096), "stateExtraBytes": (1, 4096), "busShift": (0, 12), "padReleaseMask": (0, 15),
          "modelCount": (2, 64)}
TAIL_LIMIT = 1 << 24
# features.md: what an SDK 2 machine.json lists under "experimental" before it may use it.
EXPERIMENTAL = ("romFloat", "globalState", "heldRootUpdates", "ampEnvelope")
SHIFT_STATES = 1 << 20

# Schema 2 captions (docs/parameters.md, Captions).
UNITS = {"none": "", "hz": " Hz", "ms": " ms", "s": " s", "db": " dB", "cents": "c", "semitones": " st", "percent": "%",
         "ratio": ":1", "bpm": " BPM"}
STYLES = ("stock00to99", "value", "valueWithUnit", "enumLabel", "division", "custom")
V2_FIELDS = {"id", "label", "default", "mapping", "absent", "control", "description", "steps", "caption", "precision", "sign",
             "slot", "unit"}
HEADER_FITS, HEADER_HOLDS = 5, 7   # characters: what fits a 20 px column, and what the header's buffer keeps
LABEL = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ]{0,7}$")
MACHINE_ID = re.compile(r"^[a-z][a-z0-9_]{0,14}$")
IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
ENUM_LABEL = re.compile(r"^[A-Za-z0-9 .:*+_-]{1,15}$")
ENUM_LABEL_V2 = re.compile(r"[A-Za-z0-9 .:*+_/-]{1,15}")
IDENT_V2 = re.compile(r"[a-z][a-z0-9_-]{0,31}")
CHOICE_ID = re.compile(r"[a-z][a-zA-Z0-9_-]{0,63}")
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9 _-]{0,63}")
SDK_2 = re.compile(r"(?:\^2\.(\d+)(?:\.\d+)?|>=2\.(\d+)(?:\.\d+)? <3)")
# A machine's id is also its stock engine type, its C++ namespace and its files in content/ on the OP-XY, so it can't be one
# the OP-XY or the compiler already uses (docs/rules.md, Registration boundary).
TAKEN_IDS = frozenset("""sampler drum drumline organ epiano prism hardsync dissolve axis wavetable simple midi multisampler delay
    reverb chorus phaser dist lofi arpeggio hold maestro
    adsr aux_track auxlfo bar battery_low chord clock com cv dbox dbox_t2 delete_popup device_icons device_popup devices drum2
    duallfo dynaenv ep eq external_midi filter fmstrings fmstrings2 font_test fx_filter fx_send game generic_fx generic_fx2
    generic_synth group_popup in legal lfo_popup magic master master_dist mixer monitor octave off_popup ok palette pattern
    pitchbend playmode power_popup prefs prefs_generic prefs_left_menu presetbrowser project punch_popup reroutelfo rndlfo
    routing sample_editor sample_slicer save seq_popup sidechainlfo singlelfo slinky songmode step_popup tape tbuttons tempo
    track_popup tuning_editor usb_audio xy_palette
    bass keys lead pad pluck strings bandpasser clap conga cymbal ensemble harmonium hihat kick perc sfx shaker snare spectre
    subsun synth tom uknowaxel vintage vox
    alignas alignof and and_eq asm auto bitand bitor bool break case catch char char16_t char32_t class compl const constexpr
    const_cast continue decltype default delete do double dynamic_cast else enum explicit export extern false float for friend
    goto if inline int long mutable namespace new noexcept not not_eq nullptr operator or or_eq private protected public
    register reinterpret_cast return short signed sizeof static static_assert static_cast struct switch template this
    thread_local throw true try typedef typeid typename union unsigned using virtual void volatile wchar_t while xor xor_eq
    opxy std""".split())
RESERVED_PREFIXES = ("extensions", "sdk", "kit", "stock", "local")

# ux.md: controls that colour or degrade the sound default to off.
COLOURING = re.compile(r"crush|bits?\b|drift|noise|nois|drive|driv|dirt|grit|dust|wow|flutter|"
                       r"distort|satur|fuzz|mod|depth|aphx|chaos|random|rand|glitch|lofi|wobble", re.I)
# ux.md: the engine page holds the sound's own parameters, not another envelope/LFO/mod amount.
STOCK_DUTY = re.compile(r"^(attack|att|decay|dcy|dec|sustain|sus|release|rel|env|lfo|lfo ?rate|lfo ?depth)$", re.I)


@dataclass
class Finding:
    level: str  # "error" | "warn" | "note"
    where: str
    rule: str
    message: str


class Review:
    def __init__(self) -> None:
        self.findings: list[Finding] = []

    def add(self, level: str, where: str, rule: str, message: str) -> None:
        self.findings.append(Finding(level, where, rule, message))

    def require(self, ok: bool, where: str, rule: str, message: str) -> bool:
        if not ok:
            self.add("error", where, rule, message)
        return ok


def is_number(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def sdk_tuple(v) -> tuple[int, ...] | None:
    if not isinstance(v, str):
        return None
    if m := SDK_2.fullmatch(v):          # "^2.0" or ">=2.0 <3"
        return 2, int(m[1] or m[2])
    try:
        return tuple(int(p) for p in v.split("."))
    except ValueError:
        return None


def is_int(v, lo: float = -math.inf, hi: float = math.inf) -> bool:
    return type(v) is int and lo <= v <= hi


def check_mapping(r: Review, where: str, p: dict, v2: bool = False) -> None:
    m = p.get("mapping")
    if not r.require(isinstance(m, dict), where, "mapping", "mapping must be an object"):
        return
    kind = m.get("kind")
    r.require((p.get("display") == "enum") == (kind == "enum"), where, "mapping", "enum mapping and enum display must go together")
    expected = {
        "linear": ("kind", "minimum", "maximum"),
        "anchors": ("kind", "values"),
        "power": ("kind", "maximum", "exponent"),
        "exponential": ("kind", "minimum", "maximum"),
        "enum": ("kind", "labels"),
    }
    if not r.require(isinstance(kind, str) and kind in expected, where, "mapping", f"unsupported mapping kind {kind!r}"):
        return
    extra = set(m) - set(expected[kind])
    missing = set(expected[kind]) - set(m)
    r.require(not extra and not missing, where, "mapping",
              f"{kind} mapping needs exactly {list(expected[kind])} (missing {sorted(missing)}, unknown {sorted(extra)})")
    if missing:
        return
    if kind == "linear":
        if r.require(is_number(m["minimum"]) and is_number(m["maximum"]), where, "mapping", "linear bounds must be numbers"):
            r.require(m["minimum"] < m["maximum"], where, "mapping", "linear mapping must increase (clockwise goes up)")
    elif kind == "anchors":
        vals = m["values"]
        if r.require(isinstance(vals, list) and 3 <= len(vals) <= 256 and all(is_number(v) for v in vals),
                     where, "mapping", "anchors need 3..256 numbers; use linear for two"):
            r.require(all(a < b for a, b in zip(vals, vals[1:])), where, "mapping", "anchors must increase")
    elif kind == "power":
        r.require(is_number(m["maximum"]) and 0 <= m["maximum"], where, "mapping", "power maximum must be ≥ 0")
        r.require(is_number(m["exponent"]) and 0.01 <= m["exponent"] <= 32 and m["exponent"] != 1,
                  where, "mapping", "power exponent in 0.01..32 and not 1 (that's linear)")
    elif kind == "exponential":
        r.require(is_number(m["minimum"]) and m["minimum"] > 0 and is_number(m["maximum"]) and m["maximum"] >= m["minimum"],
                  where, "mapping", "exponential needs 0 < minimum ≤ maximum")
    elif kind == "enum":
        labels = m["labels"]
        r.require(isinstance(labels, list) and 2 <= len(labels) <= 256 and len(set(map(str, labels))) == len(labels)
                  and all(isinstance(s, str) and (ENUM_LABEL_V2.fullmatch(s) if v2 else ENUM_LABEL.match(s)) for s in labels),
                  where, "mapping", "enum labels: 2..256 unique strings of ≤ 15 plain characters")
        if isinstance(labels, list) and p.get("caption") != "custom":
            long = [s for s in labels if isinstance(s, str) and len(s) > 5]
            if long:
                r.add("warn", where, "caption-width",
                      f"enum labels over ~5 characters may not fit the 20 px header column: {long[:4]}")
    if p.get("display") == "division":
        r.require(m == {"kind": "linear", "minimum": 0, "maximum": 1}, where, "mapping", "a division control maps linearly 0..1")


def is_extended(disp: dict) -> bool:
    return any(k in disp for k in EXTENDED_KEYS) or any(
        is_int(disp.get(k)) and disp[k] > DISPLAY_LIMITS[k][1] for k in EXTENDED_LIMITS)


def check_display(r: "Review", defn: dict, disp, sdk: tuple[int, ...] | None, kind: str) -> None:
    where = "resources.display"
    if not isinstance(disp, dict):
        if defn.get("schema") == 2:
            r.add("error", where, "display", "display must be an object")
        return
    extended = is_extended(disp)
    unknown = set(disp) - set(DISPLAY_FIELDS) - set(EXTENDED_KEYS)
    r.require(not unknown, where, "display", f"unknown fields {sorted(unknown)}")
    for f, (a, b) in DISPLAY_LIMITS.items():
        v = disp.get(f)
        if extended:
            b = EXTENDED_LIMITS.get(f, b)
            a = 0 if f == "palette" and disp.get("affine") else a
        r.require(is_int(v, a, b), where, "display", f"{f} must be {a}..{b} (got {v!r})")
    if extended:
        check_extended(r, disp, sdk, kind)
    elif isinstance(disp.get("paths"), int) and isinstance(disp.get("points"), int):
        r.require((disp["points"] >= 2) == (disp["paths"] > 0), where, "display",
                  "paths have 2..64 points; a display without paths declares 0 points")
    sb, sa = disp.get("stateBytes"), disp.get("stateAlignment")
    r.require(is_int(sb, 4) and is_int(sa) and sa in (4, 8, 16) and sb % sa == 0,
              where, "display", "stateBytes whole words with alignment 4/8/16")
    texts, nodes = disp.get("texts"), disp.get("nodes")
    if is_int(disp.get("paths")) and is_int(nodes):
        r.require(disp["paths"] <= nodes, where, "display", "each path is also a node, so nodes must be at least paths")
    if sdk is not None:
        if isinstance(texts, int) and texts > 4:
            r.require(sdk >= (1, 3), where, "sdk", "more than 4 text slots need sdk 1.3+")
        if isinstance(texts, int) and texts > 16:
            r.require(sdk >= (1, 7), where, "sdk", "more than 16 text slots need sdk 1.7+")
        if isinstance(nodes, int) and nodes > 256:
            r.require(sdk >= (1, 8), where, "sdk", "more than 256 nodes need sdk 1.8+")
    if "press" in defn and isinstance(texts, int) and texts < 16:
        r.add("note", where, "header",
              "two pages without 16 text slots: fine with the stock header, but page_header.hpp takes all sixteen")


def check_extended(r: "Review", disp: dict, sdk: tuple[int, ...] | None, kind: str) -> None:
    """display.md, Extended drawing: which keys go together. Any of them, even as 0, makes the display extended."""
    where = "resources.display"

    def need(ok, message: str) -> None:
        r.require(bool(ok), where, "extended", message)

    need(kind != "sample", "a sample engine's screen can't use extended drawing")
    bad = [k for k in EXTENDED_KEYS if k in disp and not is_int(disp[k], 0, EXTENDED_KEYS[k])]
    for k in bad:
        need(False, f"{k} must be 0..{EXTENDED_KEYS[k]} (got {disp[k]!r})")
    if bad or not all(is_int(disp.get(k)) for k in DISPLAY_LIMITS):
        return
    get = lambda k: disp.get(k, 0)  # noqa: E731
    paths, points, commands = disp["paths"], disp["points"], get("commands")
    if get("quadratic"):
        need(get("affine") and paths and not points and commands >= 2
             and not any(get(k) for k in ("cubic", "openPaths", "segmentPaths", "countedPaths")),
             "quadratic paths need affine, paths, points 0, 2..128 commands and no other path option")
    else:
        need(not commands, "commands needs quadratic")
        need((points >= 2) == (paths > 0), "paths have 2..256 points; a display without paths declares 0 points")
    if get("countedPaths"):
        need(get("affine") and paths and not get("cubic"), "countedPaths needs affine and paths, and not cubic")
        need(paths * (8 + 8 * points) <= COUNTED_BYTES, f"counted paths: paths * (8 + 8 * points) is at most {COUNTED_BYTES} bytes")
    else:
        pairs = paths * (2 * commands if get("quadratic") else points)
        need(pairs <= EXTENDED_PAIRS, f"paths hold at most {EXTENDED_PAIRS} coordinate pairs in all (this declares {pairs})")
    opened, segments = get("openPaths"), get("segmentPaths")
    need(opened < 1 << paths and segments < 1 << paths and not opened & segments,
         "openPaths and segmentPaths name declared paths, never the same one")
    if get("cubic"):
        need(paths and points == 4 and not opened and not segments, "cubic paths have exactly four points and no open or segment mask")
    if get("rgba"):
        need(get("affine") and disp["palette"] == 0, "rgba needs affine and palette 0")
    if get("glyphs"):
        need(get("affine") and get("glyphDefinitions") and paths <= get("glyphStart")
             and get("glyphStart") + 2 * get("glyphs") <= disp["nodes"],
             "glyphs need affine, 1..16 glyphDefinitions, and two nodes each from glyphStart, after the paths")
    else:
        need(not get("glyphDefinitions") and not get("glyphStart"), "glyphDefinitions and glyphStart need glyphs")
    audio = [k for k in AUDIO_KEYS if k in disp]
    need(not audio or kind in ("synth", "effect"), f"{audio} are for synth and effect screens")
    if get("audioTransport"):
        words, mode = get("audioWords"), disp.get("audioMode")
        need(words and mode is not None, "audioTransport needs audioWords and audioMode")
        need(mode != 1 or words == 1, "audioMode 1 (one packed accumulator) needs audioWords 1")
        need(mode != 2 or 1 <= disp.get("audioAccumulators", 1) < words, "audioMode 2 needs fewer audioAccumulators than audioWords")
        need(mode == 2 or "audioAccumulators" not in disp, "audioAccumulators needs audioMode 2")
        need(mode != 1 or not get("audioReset"), "audioReset needs audioMode 0 or 2")
    else:
        need(not set(audio) - {"audioTransport", "outputLevels"}, "the other audio keys need audioTransport")
    if sdk is not None:
        least = (1, 28) if kind in ("drum", "player") else (1, 20)
        r.require(sdk >= least, where, "sdk", f"extended drawing on a {kind} needs sdk {least[0]}.{least[1]}+")
        if any(k in disp for k in GLYPH_KEYS + AUDIO_KEYS):
            r.require(sdk >= (1, 27), where, "sdk", "glyph, audio and level keys need sdk 1.27+")
            need(sdk[0] != 1 or kind in ("synth", "effect") or not any(k in disp for k in GLYPH_KEYS),
                 "glyphs on a kit's or player's screen need SDK 2")


# ── schema 2 ─────────────────────────────────────────────────────────────────

def saved_identity(defn: dict) -> dict:
    """What a project saves by: parameter order, Shift order and the choices of each enum."""
    out = {}
    for group in ("parameters", "shift"):
        out[group] = []
        for p in defn.get(group, []):
            labels = p["mapping"].get("labels", [])
            out[group].append([p["id"], bool(p.get("absent")), [v.get("id") if isinstance(v, dict) else f"label:{v}" for v in labels]
                               if isinstance(labels, list) else []])
    return out


def apply_layout(r: Review, defn: dict, kind: str) -> None:
    """layout names each row's controls; only a second-page column is free to differ from the saved order."""
    layout = defn.pop("layout", {})
    if not r.require(isinstance(layout, dict) and set(layout) <= {"pages", "shift"}, "layout", "layout",
                     'layout holds "pages" and "shift"'):
        return
    for key, rows in layout.items():
        where, controls = f"layout.{key}", defn.get("parameters" if key == "pages" else "shift", [])
        if not r.require(isinstance(rows, list) and 1 <= len(rows) <= 2
                         and all(isinstance(row, list) and 1 <= len(row) <= 4 for row in rows), where, "layout",
                         "one or two rows of one to four ids, null for a gap"):
            continue
        flat = [v for row in rows for v in row if v is not None]
        if not r.require(all(isinstance(v, str) for v in flat) and sorted(flat) == sorted(p["id"] for p in controls), where,
                         "layout", "list every control's id exactly once"):
            continue
        for i, p in enumerate(controls):
            page = next(n for n, row in enumerate(rows) if p["id"] in row)
            column = rows[page].index(p["id"])
            fixed = key == "shift" or kind in ("sample", "player") or i < 4
            r.require(page == i // 4 and (not fixed or column == i % 4), where, "layout",
                      f"{p['id']!r} can't move there: the first four and the Shift row keep their saved order, and a page is four slots")
            if not fixed:
                r.require(p.get("control", column) == column, where, "layout", f"{p['id']!r} also names control {p.get('control')}")
                p["control"] = column


def scaled(p: dict, value: float) -> float:
    return value * (100 if p["unit"] == "percent" else 1)


def evaluate(mapping: dict, x: float) -> float:
    kind = mapping["kind"]
    if kind == "linear":
        return mapping["minimum"] + (mapping["maximum"] - mapping["minimum"]) * x
    if kind == "anchors":
        vals, at = mapping["values"], x * (len(mapping["values"]) - 1)
        i = min(int(at), len(vals) - 2)
        return vals[i] + (vals[i + 1] - vals[i]) * (at - i)
    if kind == "power":
        return mapping["maximum"] * x ** mapping["exponent"]
    return mapping["minimum"] * math.exp(math.log(mapping["maximum"] / mapping["minimum"]) * x)


def caption_text(p: dict, x: float) -> str:
    """A numeric caption as the SDK prints it, near enough to judge its width."""
    unit = 10 ** p["precision"]
    n = math.floor(abs(scaled(p, evaluate(p["mapping"], x))) * unit + 0.5)
    negative = evaluate(p["mapping"], x) < 0 and n
    return (("-" if negative else "+" if p["sign"] == "always" else "") + f"{n / unit:.{p['precision']}f}"
            + (UNITS[p["unit"]] if p["caption"] == "valueWithUnit" else ""))


def table_fits(mapping: dict) -> bool:
    """A curve is stored as 256 samples joined by lines. open-xy refuses one that strays over 1/256 of the range."""
    if mapping["kind"] not in ("power", "exponential"):
        return True
    span = evaluate(mapping, 1) - evaluate(mapping, 0)
    for i in range(255):
        a, b = evaluate(mapping, i / 255), evaluate(mapping, (i + 1) / 255)
        if b - a > span / 256 and max(abs(evaluate(mapping, (i + k / 64) / 255) - (a + (b - a) * k / 64))
                                      for k in range(1, 64)) > span / 256:
            return False
    return True


def control_v1(r: Review, p: dict, where: str, i: int, kind: str, shift: bool) -> dict:
    """Check a schema 2 control's own fields and return it in schema 1's shape, so one set of rules reads both."""
    unknown = set(p) - V2_FIELDS
    r.require(not unknown, where, "fields", f"unknown fields {sorted(unknown)}"
              + (': schema 2 uses "unit" and "caption" instead of "display"' if "display" in unknown else ""))
    r.require(is_int(p.get("slot", i), i, i), where, "slot", f"slot is the saved position, {i} here; it can't move")
    r.require(isinstance(p.get("description", ""), str), where, "fields", "description must be text")
    out = {k: v for k, v in p.items() if k in ("id", "label", "default", "mapping", "control", "absent")}
    mapping = p["mapping"]
    enum = mapping.get("kind") == "enum"
    if "steps" in p:
        r.require(not shift and not enum and not p.get("absent") and kind in ("synth", "effect", "player", "drum", "controller")
                  and is_int(p["steps"], 2, 255), where, "steps",
                  "steps is 2..255 encoder positions for a numeric main control (an enum counts its own; a sample engine has none)")
    unit, style = p.get("unit", "none"), p.get("caption", "enumLabel" if enum else "stock00to99")
    precision, sign = p.get("precision", 0), p.get("sign", "auto")
    good = r.require(unit in list(UNITS), where, "caption", f"unit must be one of {tuple(UNITS)}")
    good &= r.require(style in STYLES, where, "caption", f"caption must be one of {STYLES}")
    good &= r.require(is_int(precision, 0, 4), where, "caption", "precision is 0..4 decimal places")
    good &= r.require(sign in ("auto", "always"), where, "caption", 'sign is "auto" or "always"')
    if good:
        good &= r.require(style in ("enumLabel", "custom") if enum else style != "enumLabel", where, "caption",
                          f"{style} doesn't fit {'an enum: use enumLabel' if enum else 'a number: use a numeric style'} or custom")
        good &= r.require(style not in ("division", "enumLabel") or unit == "none", where, "caption", f"{style} takes no unit")
    out["display"] = "enum" if enum else "division" if style == "division" else "percent"
    if enum:
        labels, names, ids = mapping.get("labels"), [], []
        if r.require(isinstance(labels, list), where, "mapping", "an enum lists its choices in labels"):
            for n, entry in enumerate(labels):
                if isinstance(entry, str):
                    entry = {"id": f"choice{n}", "label": entry}
                    if n == 0:
                        r.add("warn", where, "choice-ids", "plain string choices are saved by their text, so they can never be "
                              'renamed; give each one {"id", "label"}')
                if r.require(isinstance(entry, dict) and set(entry) == {"id", "label"} and isinstance(entry["id"], str)
                             and bool(CHOICE_ID.fullmatch(entry["id"])) and entry["id"] not in ids, where, "mapping",
                             f"choice {n} needs its own id (a lowercase letter first) and a label"):
                    ids.append(entry["id"])
                    names.append(entry["label"])
            out["mapping"] = dict(mapping, labels=names)
    if p.get("absent") is not None:
        return out
    out.update(unit=unit, caption=style, precision=precision, sign=sign)
    if good and not enum:
        numeric_caption(r, where, out)
    return out


def numeric_caption(r: Review, where: str, p: dict) -> None:
    probe = Review()
    check_mapping(probe, where, p, True)
    m, style = p["mapping"], p["caption"]
    numbers = [n for v in m.values() for n in (v if isinstance(v, list) else [v]) if is_number(n)]
    if not r.require(all(abs(n) <= 1e9 for n in numbers), where, "mapping", "mapping numbers stay within ±1e9") or probe.findings:
        return  # check_mapping reports the rest
    r.require(m["kind"] != "exponential" or m["minimum"] >= 1e-9, where, "mapping", "exponential minimum is at least 1e-9")
    lo, hi = scaled(p, evaluate(m, 0)), scaled(p, evaluate(m, 1))
    if style in ("value", "valueWithUnit"):
        fits = max(abs(lo), abs(hi)) * 10 ** p["precision"] < (1 << 31) - 1
        if not r.require(fits and table_fits(m), where, "caption",
                         "the SDK can't print this curve from its 256-step table; flatten the mapping or use a custom caption"):
            return
        points = {0.0, 1.0} | ({p["default"]} if is_number(p.get("default")) and 0 <= p["default"] <= 1 else set())
        longest = max((caption_text(p, x) for x in sorted(points)), key=len)
        if len(longest) > HEADER_HOLDS:
            r.add("warn", where, "caption-width", f"the header keeps {HEADER_HOLDS} characters, so {longest!r} is cut off")
        elif len(longest) > HEADER_FITS:
            r.add("warn", where, "caption-width",
                  f"{longest!r} is over ~{HEADER_FITS} characters and may not fit the 20 px header column; caption value drops the suffix")
        if lo < 0 < hi and p["sign"] == "auto":
            r.add("note", where, "sign", 'the range crosses zero: "sign": "always" shows which side the control is on')
    elif style == "stock00to99" and (p["unit"] != "none" or (m["kind"] in ("linear", "power", "exponential") and hi != 1)
                                     or m["kind"] == "anchors" and (lo, hi) != (0, 1)):
        r.add("warn", where, "real-units",
              f"stock00to99 prints 00 to 99 and never the mapped {lo:g}..{hi:g}; use value or valueWithUnit to show the real number")
    elif style == "division":
        r.add("note", where, "caption-width",
              f"dotted divisions print as '1/16 dotted' and ParameterHeader keeps {HEADER_HOLDS} characters; give it a short form with setCaption")
    if p["unit"] == "percent" and max(abs(lo), abs(hi)) > 1000:
        r.add("warn", where, "real-units", f"percent is a fraction times 100, so this range prints up to {hi:g}%; map 0..1 instead")


def to_schema_1(r: Review, source: dict, kind: str) -> dict | None:
    """Check what only schema 2 has (layout, slots, captions, models, savedOrder) and hand the rest on in schema 1's shape."""
    defn = copy.deepcopy(source)
    for k in ("$schema", "description"):
        r.require(isinstance(defn.pop(k, ""), str), k, "fields", f"{k} must be text")
    for group in ("parameters", "shift"):
        entries = defn.get(group, [])
        if not r.require(isinstance(entries, list) and all(isinstance(p, dict) and isinstance(p.get("id"), str)
                         and isinstance(p.get("mapping"), dict) for p in entries), group, group,
                         f"{group} must be a list of controls, each with an id and a mapping"):
            return None
    apply_layout(r, defn, kind)
    order = defn.pop("savedOrder", None)
    if "savedOrder" in source:
        r.require(order == saved_identity(source), "savedOrder", "saved-order",
                  "the saved slots or choices differ from savedOrder; restore the ids and their order, don't edit the record")
    for group in ("parameters", "shift"):
        if group in defn:
            defn[group] = [control_v1(r, p, f"{group}[{i}] {p['id']}", i, kind, group == "shift")
                           for i, p in enumerate(defn[group])]
    check_models(r, defn, source, kind)
    control = defn["resources"].get("trackControl") if isinstance(defn.get("resources"), dict) else None
    if isinstance(control, dict) and control.get("aux") in ("externalCv", ["externalCv"]):
        control["aux"] = list(AUX_TRACKS)
    identity = defn.get("id")
    if isinstance(identity, str):
        r.require(identity not in TAKEN_IDS and not any(identity == x or identity.startswith(x + "_") for x in RESERVED_PREFIXES),
                  "definition", "id", f"{identity!r} is taken by the OP-XY's own content, by C++ or by the SDK; rename the machine")
    return defn


def check_models(r: Review, defn: dict, source: dict, kind: str) -> None:
    models, custom = defn.pop("models", None), defn.pop("drumDefaults", None)
    if "drumDefaults" in source:
        r.require(custom == "custom" and models is not None, "drumDefaults", "models", 'drumDefaults is "custom", beside models')
    if "models" not in source:
        return
    res = defn.get("resources")
    if not r.require(kind == "drum" and isinstance(models, list) and isinstance(res, dict)
                     and len(models) == res.get("modelCount"), "models", "models", "models is for a drum kit: one entry per modelCount"):
        return
    for i, m in enumerate(models):
        where = f"models[{i}]"
        if not r.require(isinstance(m, dict) and {"name", "count"} <= set(m) <= {"name", "count", "labels", "defaults"}
                         and is_int(m["count"], 1, 8), where, "models", "a model has a name, a count of 1..8, and optional labels and defaults"):
            continue
        labels = m.get("labels", [p.get("label") for p in defn.get("parameters", [])[:m["count"]]])
        r.require(isinstance(labels, list) and len(labels) == m["count"]
                  and all(isinstance(x, str) and LABEL.fullmatch(x) for x in [m["name"], *labels]), where, "models",
                  "a model's name and its labels (one per control) are at most eight letters, digits or spaces")
        d = m.get("defaults")
        r.require((custom == "custom" and "defaults" not in m)
                  or isinstance(d, list) and len(d) == m["count"] and all(is_int(n, 0, 127) for n in d), where, "models",
                  'defaults holds one 0..127 integer per control (or leave it out with "drumDefaults": "custom")')


# ── both schemas ─────────────────────────────────────────────────────────────

def review(defn: dict, kind: str, sdk: tuple[int, ...] | None, machine: dict | None = None) -> Review:
    r = Review()
    v2 = is_int(defn.get("schema"), 2, 2)
    if v2:
        defn = to_schema_1(r, defn, kind)
        if defn is None:
            return r
    base = "synth" if kind == "controller" else kind    # a controller is a synth that steers other tracks
    top = ({"schema", "id", "name", "parameters", "presets", "resources"} | ({"press"} if "press" in defn else set())
           | ({"shift"} if base in ("synth", "effect", "player") and "shift" in defn else set())
           | ({"hidePages"} if "hidePages" in defn else set()))
    r.require(set(defn) == top, "definition", "fields",
              f"fields must be exactly {sorted(top)} (unknown {sorted(set(defn) - top)}, missing {sorted(top - set(defn))})")
    r.require(v2 or defn.get("schema") == 1, "definition", "schema", "schema must be 1 or 2")
    r.require(isinstance(defn.get("id"), str) and bool(MACHINE_ID.match(defn.get("id", ""))), "definition", "id",
              "id: a lowercase letter, then letters, digits or _, at most 15. It never changes once published")
    if v2:
        r.require(isinstance(defn.get("name"), str) and bool(NAME.fullmatch(defn["name"])), "definition", "name",
                  "name: plain letters, digits, spaces, _ or -, at most 64")

    params = defn.get("parameters")
    if not r.require(isinstance(params, list), "parameters", "parameters", "parameters must be a list"):
        return r
    lo, hi = CONTROLS[kind]
    r.require(lo <= len(params) <= hi, "parameters", "count", f"{kind} needs {lo}..{hi} parameters (has {len(params)})")
    paged = defn.get("press") == "page"

    ids: list[str] = []
    absent: set[str] = set()
    positions: list[int] = []
    for i, p in enumerate(params):
        where = f"parameters[{i}]" + (f" {p.get('id')}" if isinstance(p, dict) else "")
        if not r.require(isinstance(p, dict), where, "parameter", "parameter must be an object"):
            continue
        alternate = base in ("synth", "drum", "effect") and i >= 4
        named = alternate and (base in ("synth", "drum") or "control" in p)
        if p.get("absent") is not None:
            check_absent(r, p, where, base, alternate, paged)
            if isinstance(p.get("id"), str):
                r.require(p["id"] not in ids, where, "id", "duplicate parameter id")
                ids.append(p["id"])
                absent.add(p["id"])
            if "control" in p:
                positions.append(p["control"] if is_int(p["control"]) else -1)
            continue
        check_control(r, p, where, ids, v2, named, kind)
        if named:
            c = p.get("control")
            r.require(isinstance(c, int) and not isinstance(c, bool) and 0 <= c < 4, where, "control", "alternate names control 0..3")
            positions.append(c if is_int(c) else -1)
        elif i >= 4:
            positions.append(i - 4)

    # pages
    if defn.get("press") == "click" and base == "player":
        r.require(len(params) <= 4, "press", "pages", '"press": "click" is for a player of up to four parameters')
    elif "press" in defn:
        r.require(paged and base in ("synth", "effect", "player") and 5 <= len(params) <= 8
                  and len(set(positions)) == len(positions) and bool(positions),
                  "press", "pages", 'a drum kit pages by itself: declare no "press"' if base == "drum" else
                  '"press": "page" needs 5..8 synth or effect parameters and at most one alternate per position')
        if sdk and kind == "effect":
            r.require(sdk >= (1, 7), "press", "sdk", "effect pages (press: page) need sdk 1.7+")
        elif sdk and base == "player":
            r.require(sdk >= (1, 16), "press", "sdk", "player pages (press: page) need sdk 1.16+")
        elif sdk:
            if len(params) == 8:
                r.require(sdk >= (1, 3), "press", "sdk", "eight-parameter pages need sdk 1.3+")
            elif sdk < (1, 4):
                r.add("error", "press", "sdk", "partial second pages (5–7 parameters) need sdk 1.4+")
    elif base == "synth" and len(params) > 4:
        r.add("warn", "press", "pages",
              'five or more synth parameters without "press": "page"; ux.md asks for two pages and the shared header')
    elif base == "player" and len(params) > 4:
        r.add("error", "press", "pages", 'a player with more than four parameters needs "press": "page"')
    if base == "drum" and len(params) == 8:
        r.require(sorted(positions) == [0, 1, 2, 3], "parameters", "pages", "a drum kit's last four parameters take one encoder each")

    row = check_shift(r, defn, base, paged, ids, sdk, v2, kind) if base in ("synth", "effect", "player") and "shift" in defn else set()

    # hidden stock pages (sdk 1.9)
    if "hidePages" in defn:
        pages = defn["hidePages"]
        r.require(kind in ("synth", "drum") and isinstance(pages, list) and bool(pages) and len(set(map(str, pages))) == len(pages)
                  and all(pg in HIDDEN_PAGES for pg in pages), "hidePages", "hidePages",
                  '"hidePages" lists "envelope" and/or "filter", for a synth or a drum kit')
        if sdk is not None:
            r.require(sdk >= (1, 9), "hidePages", "sdk", "hidePages needs sdk 1.9+")

    # presets
    presets = defn.get("presets")
    present = set(ids) - absent
    if r.require(isinstance(presets, dict) and len(presets) <= 64, "presets", "presets", "presets must be an object of ≤ 64"):
        for name, preset in presets.items():
            where = f"presets.{name}"
            if v2:
                r.require(bool(NAME.fullmatch(name)), where, "preset", "a preset's name is plain letters, digits, spaces, _ or -")
            if not r.require(isinstance(preset, dict), where, "preset", "preset must be an object"):
                continue
            extra, missing = set(preset) - present - row, present - set(preset)
            r.require(not extra and not missing, where, "preset",
                      f"must hold exactly the declared controls (missing {sorted(missing)}, unknown {sorted(extra)})")
            bad = [k for k, v in preset.items() if not (is_number(v) and 0 <= v <= 1)]
            r.require(not bad, where, "preset", f"values must be in [0, 1]: {bad}")
        if not presets and kind != "player":
            r.add("note", "presets", "presets", "no presets; ux.md wants presets that sound good straight away")

    # resources
    res = defn.get("resources")
    if r.require(isinstance(res, dict), "resources", "resources", "resources must be an object"):
        if v2 or kind in ("drum", "player", "controller"):
            check_resources(r, defn, res, kind, sdk, v2)
        elif kind == "synth":
            need = set(RESOURCES[kind])
            r.require(need <= set(res), "resources", "resources", f"synth resources need {sorted(need)} (missing {sorted(need - set(res))})")
            check_voice(r, res)
            check_display(r, defn, res.get("display"), sdk, kind)
            if "trackControl" in res:
                check_track_control(r, res, sdk)
        else:
            if "display" in res:
                own_screen(r, kind, sdk, v2)
                check_display(r, defn, res["display"], sdk, kind)
            if "stockShift" in res:
                check_stock_shift(r, res, sdk, kind)
            r.add("note", "resources", "resources", f"{kind} resources not reviewed beyond structure; check api.md")
        if sdk and sdk[0] == 2:
            check_sdk_2(r, defn, res, kind, machine or {})
    return r


def check_absent(r: Review, p: dict, where: str, base: str, alternate: bool, paged: bool) -> None:
    """An empty slot that keeps later parameters at their saved index (parameters.md, Alternate controls)."""
    r.require(base in ("synth", "player"), where, "absent", "only a synth or a player leaves a slot absent")
    want = {"id", "label", "default", "mapping", "display", "absent"} | ({"control"} if alternate and "control" in p else set())
    r.require(set(p) == want and p["absent"] is True and p.get("label") == "" and is_number(p.get("default")) and p["default"] == 0
              and p.get("mapping") == {"kind": "linear", "minimum": 0, "maximum": 1} and p.get("display") == "percent", where, "absent",
              'an absent slot has an empty label, default 0 and a linear 0..1 mapping, and nothing else')
    r.require(isinstance(p.get("id"), str) and bool(IDENT_V2.fullmatch(p["id"])), where, "id",
              "parameter id: a lowercase letter, then lowercase letters, digits, _ or -")
    if "control" in p:
        r.require(is_int(p["control"], 0, 3) and paged, where, "control", "only a paged synth puts an absent slot on an encoder, 0..3")


def check_control(r: Review, p: dict, where: str, ids: list[str], v2: bool, named: bool, kind: str) -> None:
    """One parameter in schema 1's shape (schema 2 adds its caption fields), plus the review ux.md asks of it."""
    want = {"id", "label", "default", "mapping", "display"} | ({"control"} if named else set())
    have = set(p) - ({"unit", "caption", "precision", "sign"} if v2 else set())
    r.require(have == want, where, "fields",
              f"needs exactly {sorted(want)} (unknown {sorted(have - want)}, missing {sorted(want - have)})")
    pid = p.get("id")
    if r.require(isinstance(pid, str) and bool(IDENT.match(pid) or v2 and IDENT_V2.fullmatch(pid)), where, "id",
                 "parameter id must be an identifier"):
        if v2:
            r.require(bool(IDENT_V2.fullmatch(pid)), where, "id", "parameter id: a lowercase letter, then lowercase letters, digits, _ or -")
        r.require(pid not in ids, where, "id", "duplicate parameter id")
        ids.append(pid)
    label = p.get("label", "")
    r.require(isinstance(label, str) and bool(LABEL.match(label)), where, "label",
              f"label {label!r}: at most eight letters, digits or spaces")
    d = p.get("default")
    r.require(is_number(d) and 0 <= d <= 1, where, "default", "default must be a number in [0, 1]")
    r.require(p.get("display") in DISPLAY_FORMATS, where, "display", f"display must be one of {DISPLAY_FORMATS}")
    check_mapping(r, where, p, v2)

    # review layer
    enum = v2 and p.get("display") == "enum"     # a mode switch called Mode isn't a modulation amount
    if isinstance(label, str) and COLOURING.search(label) and is_number(d) and d > 0 and not enum:
        r.add("warn", where, "clean-defaults",
              f"{label!r} reads like a colouring/degrading control but defaults to {d}; ux.md asks these to default off")
    # a kit's decay is each key's own, and the track's amp envelope doesn't reach a kit's voices
    if isinstance(label, str) and STOCK_DUTY.match(label.strip()) and (kind != "drum" or "lfo" in label.lower()):
        r.add("warn", where, "engine-scope",
              f"{label!r} looks like an envelope/LFO control; the OP-XY already has those. Keep it only if it's the sound's own (say why in the brief)")
    if not v2 and p.get("display") == "percent" and isinstance(p.get("mapping"), dict) and p["mapping"].get("kind") == "linear":
        mn, mx = p["mapping"].get("minimum"), p["mapping"].get("maximum")
        if is_number(mn) and is_number(mx) and (mn, mx) != (0, 1):
            r.add("warn", where, "real-units",
                  f"percent display over a {mn}..{mx} range; the header will show 0–100, not the real unit. Consider ratio/semitones/duration or header text")


def check_shift(r: Review, defn: dict, base: str, paged: bool, ids: list[str], sdk, v2: bool, kind: str) -> set[str]:
    """The Shift row. Returns a synth's row ids: a preset may set those, and doesn't have to."""
    shift, seen, row = defn["shift"], list(ids), set()
    most = 8 if base == "synth" or base == "player" and paged else 4
    if not r.require(isinstance(shift, list) and 1 <= len(shift) <= most, "shift", "shift",
                     "shift row: 1..4 enum controls" if base == "effect" else f"shift row: 1..{most} controls"):
        return row
    combos = 1
    for i, s in enumerate(shift):
        where = f"shift[{i}]"
        if not r.require(isinstance(s, dict), where, "shift", "shift control must be an object"):
            continue
        m = s.get("mapping") if isinstance(s.get("mapping"), dict) else {}
        labels = m.get("labels") if isinstance(m.get("labels"), list) else []
        if base == "synth" and s.get("absent") is not None:
            check_absent(r, s, where, base, False, paged)
            r.require(s.get("id") not in seen, where, "id", "duplicate parameter id")
            seen.append(s.get("id"))
            continue
        if base == "synth" or v2 or base == "player":
            check_control(r, s, where, seen, v2, False, kind)
        if base == "synth":
            row.add(s.get("id"))
            r.require(s.get("display") != "division", where, "shift", "a synth's Shift row holds amounts and enums, not divisions")
            r.require(len(labels) <= 128, where, "shift", "a synth's Shift row enum has at most 128 choices")
            continue
        r.require(s.get("display") == "enum" and m.get("kind") == "enum", where, "shift", "shift controls are enums")
        if base == "player":
            r.require(len(labels) <= 255, where, "shift", "a player's shift control has at most 255 choices")
            continue
        if not v2:
            r.require(isinstance(s.get("label"), str) and bool(LABEL.match(s.get("label", ""))), where, "label",
                      "label: at most eight letters, digits or spaces")
        combos *= max(1, len(labels))
    r.require(combos <= SHIFT_STATES, "shift", "shift", f"shift choices together make {combos} combinations; at most 1,048,576")
    if base == "synth":
        r.require(bool(row), "shift", "shift", "a Shift row holds at least one control that isn't absent")
        count = len(defn["parameters"])
        r.require(paged or count == 4 and len(shift) <= 4, "shift", "shift",
                  'a synth\'s Shift row sits under its pages: four parameters and up to four entries, or "press": "page" and up to eight')
        r.require(not (isinstance(defn.get("resources"), dict) and "trackControl" in defn["resources"]), "shift", "shift",
                  "a machine on an aux track can't have a Shift row")
    if sdk is not None:
        least = {"effect": (1, 7), "synth": (1, 13), "player": (1, 16)}[base]
        r.require(sdk >= least, "shift", "sdk", f"a {'' if base == 'effect' else base + ' '}shift row needs sdk {least[0]}.{least[1]}+")
    if base == "player":
        r.add("note", "shift", "shift", "a player's header shows no Shift captions, so its page names these choices itself")
    return row


def own_screen(r: Review, kind: str, sdk, v2: bool) -> None:
    need_sdk = OWN_SCREEN_SDK[kind]
    if sdk is not None and need_sdk:
        r.require(sdk >= need_sdk, "resources.display", "sdk",
                  f"a {kind} drawing its own screen needs sdk {'.'.join(map(str, need_sdk))}+")
    if kind == "sample":
        r.add("note", "resources.display", "own-screen",
              'a sample engine draws its own screen only when it forks the sampler ("base": "sampler"); it '
              "takes over the sampler page's encoders, so stock's start, end, loop and gain are gone from that "
              "page unless stockShift hands them back on Shift (sdk 1.10; api.md, Own screen)")
    if kind == "effect":
        r.add("note", "resources.display", "own-screen",
              "preview the page beside a synth with sdk.py preview (preview.md, Send effects); output levels and audio resets "
              "are device only" if v2 else "effects have no browser preview yet; check the page on a device")
    if kind == "player":
        r.add("note", "resources.display", "own-screen",
              "a one-page player keeps the stock header; a paged one draws the two-page header itself (player.md, A player's own drawn page)")


def check_voice(r: Review, res: dict) -> None:
    vb, va = res.get("voiceBytes"), res.get("voiceAlignment")
    if isinstance(vb, int) and isinstance(va, int):
        r.require(vb >= 4 and va in (4, 8, 16) and vb % va == 0, "resources", "voice", "voiceBytes whole words, alignment 4/8/16")
    cap = res.get("voiceCapacity")
    if isinstance(cap, int):
        r.require(1 <= cap <= 256, "resources", "voice", "voiceCapacity 1..256")
        if cap < 8:
            r.add("warn", "resources", "voice", f"voiceCapacity {cap}; stock plays up to 8 notes per track")


def check_resources(r: Review, defn: dict, res: dict, kind: str, sdk, v2: bool) -> None:
    """Every resource by kind: what's required, what's allowed, and what each needs beside it."""
    where = "resources"
    need = set(RESOURCES[kind])
    allowed = need | set(OPTIONAL_RESOURCES[kind]) | set(COMMON_RESOURCES)
    r.require(need <= set(res), where, where, f"{kind} resources need {sorted(need)} (missing {sorted(need - set(res))})")
    r.require(set(res) <= allowed, where, where, f"a {kind} can't declare {sorted(set(res) - allowed)}")
    for k in SWITCHES:
        r.require(k not in res or is_int(res[k], 0, 1), where, where, f"{k} must be 0 or 1")
    for k, (a, b) in RANGES.items():
        r.require(k not in res or is_int(res[k], a, b), where, where, f"{k} must be {a}..{b}")
    for k, other in NEEDS.items():
        r.require(not res.get(k) or res.get(other) == 1, where, where, f"{k} needs {other}")
    r.require(not (res.get("deviceSeed") and res.get("deviceIdentity")), where, where, "declare deviceSeed or deviceIdentity, not both")
    if "deviceSeed" in res or kind == "synth" and "transport" in res:
        r.require(sdk is None or sdk[0] == 2, where, "sdk", "deviceSeed, and transport on a synth, need SDK 2")
    gain = res.get("outputGainDb", 0)
    r.require(is_number(gain) and 0 <= gain <= 30.1, where, where, "outputGainDb is 0..30.1 dB")

    if "voiceBytes" in need:
        for k in ("voiceBytes", "voiceAlignment", "voiceCapacity", "sharedBytes", "outputPeakQ31"):
            r.require(k not in res or is_int(res[k]), where, "voice", f"{k} must be a whole number")
        check_voice(r, res)
        r.require(not is_int(res.get("sharedBytes")) or res["sharedBytes"] >= 0 and res["sharedBytes"] % 4 == 0, where, "voice",
                  "sharedBytes is 0 or whole words")
        r.require(not is_int(res.get("outputPeakQ31")) or 0 < res["outputPeakQ31"] < 1 << 31, where, "voice", "outputPeakQ31 is 1..2147483647")
    if "display" in res:
        own_screen(r, kind, sdk, v2)
        check_display(r, defn, res["display"], sdk, kind)
    if "trackControl" in res:
        check_track_control(r, res, sdk)
        r.require(kind == "controller" or sdk is None or sdk[0] == 1, "resources.trackControl", "trackControl",
                  'in SDK 2 a machine that steers other tracks is "kind": "controller", not a synth')
    if "trackStage" in res:
        t = res["trackStage"]
        ok = isinstance(t, dict) and {"stateBytes", "stateAlignment", "tailFrames"} <= set(t) <= {"stateBytes", "stateAlignment", "tailFrames", "audio"}
        r.require(ok and is_int(t["stateBytes"], 4) and is_int(t["stateAlignment"]) and t["stateAlignment"] in (4, 8)
                  and t["stateBytes"] % t["stateAlignment"] == 0 and is_tail(t["tailFrames"]) and is_int(t.get("audio", 0), 0, 1),
                  "resources.trackStage", "trackStage", 'trackStage: stateBytes aligned to 4 or 8, tailFrames (or "unbounded") and optional audio 0/1')
        r.require(not ok or not t.get("audio") or isinstance(res.get("display"), dict) and res["display"].get("audioTransport"),
                  "resources.trackStage", "trackStage", "trackStage audio needs the display's audioTransport")
    if kind == "effect":
        size = res.get("bufferBytes", 4)
        r.require(is_int(size, 4, 524288) and size % 4 == 0, where, where, "bufferBytes is whole words, at most 524288")
        r.require("tailFrames" not in res or is_tail(res["tailFrames"]), where, where, 'tailFrames is 0..16777216 or "unbounded"')
    if kind == "sample":
        r.require(is_int(res.get("voiceCapacity"), 27, 256), where, "voice", "a sample engine's voiceCapacity is 27..256")
        heap = res.get("sampleAnalysis", 0)
        r.require(is_int(heap) and (heap == 0 or 4096 <= heap <= 1 << 21 and heap % 4 == 0), where, where,
                  "sampleAnalysis is 0, or 4096 bytes to 2 MiB in whole words")
        if "stockShift" in res:
            check_stock_shift(r, res, sdk, kind)
    if kind == "player":
        r.require(not (res.get("stateExtraBytes") and res.get("globalState")), where, where, "stateExtraBytes and globalState don't go together")
        r.require(not res.get("saveShift") or bool(defn.get("shift")) and defn.get("press") != "page", where, where,
                  "saveShift needs a shift row on a one-page player")
        buttons = res.get("shiftButtons", ["minus"])
        r.require(isinstance(buttons, list) and bool(buttons) and all(b in ("minus", "plus") for b in buttons)
                  and len(set(map(str, buttons))) == len(buttons), where, where, 'shiftButtons lists "minus" and/or "plus"')
    if kind == "drum":
        check_kit(r, res)


def is_tail(v) -> bool:
    return v == "unbounded" or is_int(v, 0, TAIL_LIMIT)


def check_kit(r: Review, res: dict) -> None:
    where, text = "resources", re.compile(r"[A-Za-z0-9][A-Za-z0-9 -]{0,7}")
    on = [k for k in DRUM_KIT_CONTROLS if res.get(k)]
    r.require(not (res.get("padMix") and on), where, "kit", f"{on} are for a kit without padMix")
    r.require(not (res.get("ampEnvelope") and res.get("trackEnvelope")), where, "kit", "ampEnvelope and trackEnvelope are both M2: declare one")
    r.require(not (res.get("modelEdit") and res.get("parameterEdit")), where, "kit", "modelEdit takes parameterEdit's place: declare one")
    if "modelGroups" in res:
        groups = res["modelGroups"]
        r.require(isinstance(groups, list) and 2 <= len(groups) <= 16
                  and all(isinstance(g, dict) and set(g) == {"label", "count"} and isinstance(g["label"], str)
                          and text.fullmatch(g["label"]) and is_int(g["count"], 1) for g in groups)
                  and sum(g["count"] for g in groups) == res.get("modelCount"), where, "kit",
                  "modelGroups: 2..16 groups with a short label and a count, adding up to modelCount")
    if "padControls" in res:
        fields = res["padControls"]
        r.require(isinstance(fields, list) and 1 <= len(fields) <= 2
                  and all(isinstance(f, dict) and {"label", "bits"} <= set(f) <= {"label", "bits", "signed"}
                          and isinstance(f["label"], str) and text.fullmatch(f["label"]) and type(f.get("signed", False)) is bool
                          and is_int(f["bits"], *((2, 8) if f.get("signed") else (1, 7))) for f in fields)
                  and sum(f["bits"] for f in fields) <= 9, where, "kit",
                  "padControls: one or two fields of 1..7 bits (2..8 signed), 9 bits in all")


def check_sdk_2(r: Review, defn: dict, res: dict, kind: str, machine: dict) -> None:
    """features.md: an SDK 2 machine opts into experimental features by name in machine.json."""
    r.require("parameterEdit" not in res, "resources", "sdk", "SDK 2 replaces parameterEdit with modelEdit")
    used = [k for k in EXPERIMENTAL if res.get(k)] + (["hidePages"] if defn.get("hidePages") else [])
    listed = machine.get("experimental")
    missing = [k for k in used if k not in (listed if isinstance(listed, list) else [])]
    r.require(not missing, "machine.json", "experimental", f'add {missing} to "experimental" in machine.json')


def check_stock_shift(r: "Review", res: dict, sdk, kind: str) -> None:
    names = res["stockShift"]
    where = "resources.stockShift"
    if not r.require(kind == "sample", where, "stockShift", "stockShift is for a sample engine's own screen"):
        return
    if not r.require(isinstance(names, list) and 1 <= len(names) <= 4 and all(isinstance(n, str) for n in names),
                     where, "stockShift", "stockShift lists what Shift and encoders 1..4 edit: at most four names"):
        return
    r.require("crossfade" not in names, where, "stockShift",
              "stockShift can't name crossfade: SampleBlock doesn't carry it, so the engine couldn't hear it")
    unknown = [n for n in names if n not in STOCK_SHIFT]
    r.require(not unknown, where, "stockShift",
              f"unknown {unknown}; it takes {', '.join(n for n in STOCK_SHIFT if n)}, or '' for the machine's own fine turn")
    named = [n for n in names if n]
    r.require(bool(named), where, "stockShift", "stockShift names no stock control: leave it out instead")
    r.require(len(set(named)) == len(named), where, "stockShift", "stockShift names a stock control twice")
    r.require("display" in res, where, "stockShift", "stockShift needs resources.display (it's for the own screen)")
    if sdk is not None:
        r.require(sdk >= (1, 10), where, "sdk", "stockShift needs sdk 1.10+")


def check_track_control(r: "Review", res: dict, sdk) -> None:
    c = res["trackControl"]
    where = "resources.trackControl"
    if not r.require(isinstance(c, dict), where, "trackControl", "trackControl must be an object"):
        return
    allowed = set(CONTROL_FIELDS) | set(CONTROL_OPTIONS)
    r.require(set(CONTROL_FIELDS) <= set(c) <= allowed, where, "trackControl",
              f"trackControl holds {list(CONTROL_FIELDS)} and optionally {list(CONTROL_OPTIONS)}")
    sb, sa = c.get("stateBytes"), c.get("stateAlignment")
    r.require(is_int(sb, 4) and is_int(sa) and sa in (4, 8, 16) and sb % sa == 0,
              where, "trackControl", "track control state must occupy aligned whole words")
    if "savedBytes" in c:
        r.require(is_int(c["savedBytes"], 1, SAVED_CAPACITY), where, "trackControl",
                  f"savedBytes 1..{SAVED_CAPACITY}")
    aux = c.get("aux")
    r.require(isinstance(aux, list) and bool(aux) and all(is_int(t) for t in aux) and set(aux) <= set(AUX_TRACKS)
              and len(set(aux)) == len(aux),
              where, "trackControl", f"track control runs on an aux track: aux lists {list(AUX_TRACKS)}")
    r.require(c.get("unique") is True, where, "trackControl", "a track control machine is unique")
    for k in ("sharedLfo", "inputNotes", "pageKeys"):
        r.require(type(c.get(k, False)) is bool, where, "trackControl", f"{k} must be true or false")
    if "writes" in c:
        w = c["writes"]
        r.require(isinstance(w, list) and all(x in CONTROL_WRITES for x in w) and len(set(map(str, w))) == len(w), where, "trackControl",
                  f"writes lists the operations it needs, each once, from {list(CONTROL_WRITES)}")
        r.require(sdk is None or sdk[0] == 2, where, "sdk", "trackControl.writes needs SDK 2")
    if sdk is not None:
        r.require(sdk >= (1, 9), where, "sdk", "track control needs sdk 1.9+")
    r.add("note", where, "trackControl",
          "runs on aux track 12 with its own page on M1 (api.md, Aux tracks); show the muted state on the page, "
          "passing control::Input.muted to the display through Overlay::display (ux.md, Aux tracks)")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Review definition.json against open-xy's contract and UX rules.")
    ap.add_argument("definition", type=Path)
    ap.add_argument("--machine-json", type=Path, help="machine.json (default: beside the definition)")
    ap.add_argument("--kind", choices=sorted(CONTROLS), help="override the kind from machine.json")
    ap.add_argument("--strict", action="store_true", help="treat warnings as failures")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    args = ap.parse_args(argv)

    try:
        defn = json.loads(args.definition.read_text(encoding="utf-8"))
    except FileNotFoundError:
        print(f"lint_definition: file not found: {args.definition}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as exc:
        print(f"lint_definition: not valid JSON ({args.definition}): {exc}", file=sys.stderr)
        return 2
    if not isinstance(defn, dict):
        print("lint_definition: definition must be a JSON object", file=sys.stderr)
        return 2

    mj_path = args.machine_json or args.definition.with_name("machine.json")
    machine: dict = {}
    if mj_path.exists():
        try:
            machine = json.loads(mj_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            print(f"lint_definition: machine.json is not valid JSON ({mj_path}): {exc}", file=sys.stderr)
            return 2
    elif args.machine_json:
        print(f"lint_definition: file not found: {mj_path}", file=sys.stderr)
        return 2
    kind = args.kind or machine.get("kind") or "synth"
    if kind not in CONTROLS:
        print(f"lint_definition: unknown kind {kind!r}; it's one of {', '.join(CONTROLS)}", file=sys.stderr)
        return 2
    sdk = sdk_tuple(machine.get("sdk"))

    r = review(defn, kind, sdk, machine)
    errors = sum(f.level == "error" for f in r.findings)
    warns = sum(f.level == "warn" for f in r.findings)
    if args.json:
        print(json.dumps({"definition": str(args.definition), "kind": kind, "sdk": machine.get("sdk"),
                          "errors": errors, "warnings": warns, "findings": [asdict(f) for f in r.findings]}, indent=2))
    else:
        n = len(defn.get("parameters", [])) if isinstance(defn.get("parameters"), list) else 0
        print(f"{args.definition}  kind={kind} sdk={machine.get('sdk', '?')} parameters={n}")
        for f in r.findings:
            mark = {"error": "E", "warn": "W", "note": "·"}[f.level]
            print(f"  {mark} {f.rule:<15} {f.where}: {f.message}")
        print(f"{errors} error(s), {warns} warning(s)")
    if errors or (args.strict and warns):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
