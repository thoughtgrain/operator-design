"""Where things live, and keeping every path the server touches inside the repo (or the configured workspace)."""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OPXY = ROOT / "opxy"
TOOLS = OPXY / "tools"
LIBRARY = ROOT / "library"
TRAINING = ROOT / "training"
PROPOSALS = TRAINING / "proposals"
AGENT_ROLES = TRAINING / "agents"

MACHINE_ID = re.compile(r"^[a-z][a-z0-9_]{0,14}$")


class ToolError(Exception):
    """A problem the caller can fix (bad argument, missing file). Reported as a tool error, not a crash."""


def workspace() -> Path:
    """Where screens/ lives. Defaults to the repo; OPXY_WORKSPACE points it at another checkout."""
    env = os.environ.get("OPXY_WORKSPACE")
    return Path(env).expanduser().resolve() if env else ROOT


def screens_dir() -> Path:
    return workspace() / "screens"


def allowed_roots() -> list[Path]:
    roots = [ROOT, workspace()]
    return list(dict.fromkeys(roots))


def resolve(path: str | os.PathLike, *, must_exist: bool = True, base: Path | None = None) -> Path:
    """Resolve a user-supplied path relative to the workspace and refuse anything outside the allowed roots."""
    if path is None or str(path).strip() == "":
        raise ToolError("path is empty")
    p = Path(path).expanduser()
    if not p.is_absolute():
        p = (base or workspace()) / p
    p = p.resolve()
    if not any(p == r or r in p.parents for r in allowed_roots()):
        raise ToolError(f"{path} is outside the repo and workspace; set OPXY_WORKSPACE to work elsewhere")
    if must_exist and not p.exists():
        raise ToolError(f"not found: {rel(p)}")
    return p


def rel(p: Path) -> str:
    """A path as the person would write it: relative to the repo or workspace when it's inside one."""
    for r in allowed_roots():
        try:
            return str(p.resolve().relative_to(r))
        except ValueError:
            continue
    return str(p)


def machine_dir(machine_id: str, *, must_exist: bool = True) -> Path:
    if not isinstance(machine_id, str) or not MACHINE_ID.match(machine_id):
        raise ToolError("machine_id must be lower case, start with a letter, ≤ 15 chars of a-z, 0-9, _ (the SDK id rule)")
    d = screens_dir() / machine_id
    if must_exist and not d.is_dir():
        raise ToolError(f"no screen folder for {machine_id}; run screen_init first")
    return d


def load_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ToolError(f"not found: {rel(path)}") from exc
    except json.JSONDecodeError as exc:
        raise ToolError(f"{rel(path)} is not valid JSON: {exc}") from exc


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def colour_allowed() -> bool:
    """Colour is an override set in the harness's MCP config (OPXY_COLOUR=allow), never from a tool call."""
    return os.environ.get("OPXY_COLOUR", "").strip().lower() in ("allow", "allowed", "on", "1", "true")


def colour_policy() -> dict:
    if colour_allowed():
        return {"mode": "colour allowed", "set": "OPXY_COLOUR=allow in this harness's MCP config",
                "rules": ["grey is still the default; use colour only where the brief says why",
                          "red stays reserved for stock recording and parameter locks",
                          "two to four accent hues, each with a role, kept the same across pages and animation",
                          "ship a designed panel.grayscale.svg.fragment and lint it with grayscale_of",
                          "every hue difference also has a shape, label, position or outline difference"]}
    return {"mode": "grey only", "set": "default; colour needs OPXY_COLOUR=allow in the harness's MCP config "
                                       "(python3 mcp/setup.py <client> --colour). An agent can't turn it on."}


def shift_header_mode() -> str:
    """How the header shows Shift controls, set in the harness's MCP config (OPXY_SHIFT_HEADER), never from a tool call.
    replace (default): Shift swaps the header's four slots for the Shift controls of the page being edited.
    stack: open-xy's stacked rows (page 1's Shift controls over page 2's), as the SDK's page_header draws them."""
    v = os.environ.get("OPXY_SHIFT_HEADER", "").strip().lower()
    return "stack" if v in ("stack", "stacked") else "replace"


def shift_policy() -> dict:
    if shift_header_mode() == "stack":
        return {"mode": "stack", "set": "OPXY_SHIFT_HEADER=stack in this harness's MCP config",
                "rules": ["while Shift is held, the header shows the Shift rows stacked as open-xy's page_header draws them: "
                          "page 1's over page 2's, the page the encoders are on bright",
                          "release restores the page titles and values; nothing below the header moves"]}
    return {"mode": "replace", "set": "default; stacked Shift rows need OPXY_SHIFT_HEADER=stack in the harness's MCP config "
                                      "(python3 mcp/setup.py <client> --shift-stack). An agent can't change it.",
            "rules": ["while Shift is held, the header's four slots show the Shift controls of the page the encoders are on "
                      "(entries 4 * line .. 4 * line + 3), in the same single-row layout, titles and values; no second row",
                      "release puts the page's own titles and values back; Shift changes only the header's texts and bars, "
                      "in one frame, and nothing below the header moves",
                      "on device: ParameterHeader does this for four controls when it's given the synth's Shift row; with two pages it "
                      "would stack the rows, so while isShiftHeld() draw that page's Shift titles and values in place of your own"]}


PREVIEW_MODES = ("sweep", "after-pick")
PREVIEW_OFF = ("after-pick", "after", "off", "wait", "later", "0", "false", "no")


def pick_preview(override: str | None = None) -> dict:
    """Whether a pass's five variants come with knob sweeps the person can play before they pick.

    sweep (default): each designer also writes bench.py, and design_pass_submit draws c<N>-000/050/100 + playing
    from it, so the knobs (and MIDI) move every variant on the bench. after-pick: no sweeps; the knobs arrive with the
    picked variant's frame set. That saves the generator work on four variants that won't be picked.
    OPXY_PICK_PREVIEW sets the default in the harness's MCP config; a pass can override it at design_pass_start,
    because this is a cost choice, not part of the OP-XY's look. OPXY_PICK_PREVIEW_STEPS=5 draws 0/25/50/75/100."""
    raw = (override if override is not None else os.environ.get("OPXY_PICK_PREVIEW", "")).strip().lower()
    mode = "after-pick" if raw in PREVIEW_OFF else "sweep"
    five = os.environ.get("OPXY_PICK_PREVIEW_STEPS", "").strip() == "5"
    steps = [0, 25, 50, 75, 100] if five else [0, 50, 100]
    src = "this pass" if override is not None else ("OPXY_PICK_PREVIEW in this harness's MCP config"
                                                    if os.environ.get("OPXY_PICK_PREVIEW") else "default")
    return {"mode": mode, "steps": steps if mode == "sweep" else [], "set": src}


def catalog() -> dict:
    return load_json(OPXY / "catalog.json")


def tokens() -> dict:
    return load_json(OPXY / "tokens.json")
