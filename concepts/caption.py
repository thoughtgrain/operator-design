"""What the header prints for a control, worked out from its mapping.

The arithmetic follows open-xy's tooling/parameters.py (the saved word is 31 bits, curves are 256 samples with
straight lines between them, halves round away from zero), so a drawing shows the number the device would.
build.py compares the two whenever an open-xy checkout is there.
"""
from __future__ import annotations

import math
from decimal import ROUND_HALF_UP, Decimal

TOP = (1 << 31) - 1
SUFFIX = dict(none="", hz=" Hz", ms=" ms", s=" s", db=" dB", cents="c", semitones=" st", percent="%", ratio=":1", bpm=" BPM")
DIVISIONS = ("1/32", "1/32 dotted", "1/16", "1/16 dotted", "1/8", "1/8 dotted", "1/4", "1/2")
# schema 1 names a display instead of a unit and a caption
DISPLAY_V1 = {"ratio": ("ratio", "valueWithUnit", 1, "auto"), "duration": ("ms", "valueWithUnit", 0, "auto"),
              "percent": ("none", "stock00to99", 0, "auto"), "division": ("none", "division", 0, "auto"),
              "enum": ("none", "enumLabel", 0, "auto"), "bipolar": ("percent", "valueWithUnit", 0, "always"),
              "semitones": ("semitones", "valueWithUnit", 1, "always")}


def style(p):
    """(unit, caption, precision, sign) for a schema 1 or schema 2 parameter."""
    if "display" in p:
        return DISPLAY_V1[p["display"]]
    enum = p["mapping"]["kind"] == "enum"
    return p.get("unit", "none"), p.get("caption", "enumLabel" if enum else "stock00to99"), p.get("precision", 0), p.get("sign", "auto")


def _table(mapping, scale):
    kind = mapping["kind"]
    if kind == "linear":
        values = [mapping["minimum"], mapping["maximum"]]
    elif kind == "anchors":
        values = mapping["values"]
    elif kind == "power":
        values = [mapping["maximum"] * (i / 255) ** mapping["exponent"] for i in range(255)] + [mapping["maximum"]]
    else:
        lo, hi = mapping["minimum"], mapping["maximum"]
        r = math.log(hi / lo)
        values = [lo] + [lo * math.exp(r * (i / 255)) for i in range(1, 255)] + [hi]
    return [int((Decimal(str(v)) * scale).to_integral_value(rounding=ROUND_HALF_UP)) for v in values]


def caption(p, v):
    """The header text at knob position v (0..1)."""
    unit, how, places, sign = style(p)
    word = math.floor(max(0.0, min(1.0, float(v))) * TOP + 0.5)
    if how == "custom" or p.get("absent"):
        return ""
    if how == "stock00to99":
        return f"{((word >> 8) * 100) >> 23:02}"
    if how == "enumLabel":
        labels = p["mapping"]["labels"]
        pick = labels[(word >> 16) * len(labels) >> 15]
        return pick["label"] if isinstance(pick, dict) else pick
    if how == "division":
        return DIVISIONS[word >> 28]
    table = _table(p["mapping"], 10 ** places * (100 if unit == "percent" else 1))
    i, part = divmod(word * (len(table) - 1), TOP)
    n = table[i]
    if part:
        d = table[i + 1] - n
        n += (1 if d >= 0 else -1) * ((abs(d) * part + TOP // 2) // TOP)
    digits = str(abs(n)).zfill(places + 1)
    if places:
        digits = digits[:-places] + "." + digits[-places:]
    return ("-" if n < 0 else "+" if sign == "always" else "") + digits + (SUFFIX[unit] if how == "valueWithUnit" else "")
