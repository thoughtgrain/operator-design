"""End-to-end tests for the operator-design MCP server. Run from the repo root:

    python3 -m unittest discover mcp/tests

Everything runs against a temporary copy of the repo, so screens, passes and proposals made here never touch the
real tree.
"""
from __future__ import annotations

import argparse
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REAL = Path(__file__).resolve().parents[2]
TMP = Path(tempfile.mkdtemp(prefix="opxy-mcp-test-"))
COPY = TMP / "repo"
for item in ("mcp", "opxy", "library", "training", "AGENTS.md", ".claude", ".codex", "screens/toro/frames",
             "screens/toro/definition.json", "screens/toro/machine.json", "screens/toro/blocks/frames"):
    src = REAL / item
    if src.is_dir():
        shutil.copytree(src, COPY / item, ignore=shutil.ignore_patterns("*.mp4", "*.wav", "__pycache__", "tests"))
    elif src.exists():
        (COPY / item).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, COPY / item)
for leftover in (COPY / "training/proposals").glob("*/"):
    shutil.rmtree(leftover)
sys.path.insert(0, str(COPY / "mcp"))

from opxy_mcp import passes, rpc, tools, training  # noqa: E402
from opxy_mcp.paths import ROOT, ToolError  # noqa: E402

sys.path.insert(0, str(REAL / "opxy/tools"))
import raster  # noqa: E402

RENDERER = raster.find()  # opxy-raster from the real repo's target/, or rsvg-convert
if RENDERER:
    os.environ.setdefault("OPXY_RASTER", RENDERER)  # the copy has no target/ of its own
HAS_RSVG = RENDERER is not None
SERVER = COPY / "mcp/server.py"


def runner_cli(name: str, argv: list) -> tuple[int, str, str]:
    from opxy_mcp import runner
    return runner.run_cli(name, [str(x) for x in argv])


def call(name: str, args: dict) -> tuple[bool, object]:
    r = rpc.Server(out=io.StringIO()).tools_call({"name": name, "arguments": args})
    text = r["content"][0]["text"]
    try:
        return r["isError"], json.loads(text)
    except json.JSONDecodeError:
        return r["isError"], text


def session(messages: list[dict], env: dict | None = None) -> list[dict]:
    lines = "\n".join(json.dumps(m) for m in messages) + "\n"
    res = subprocess.run([sys.executable, str(SERVER)], input=lines, capture_output=True, text=True, timeout=120,
                         env={**os.environ, **(env or {})})
    return [json.loads(line) for line in res.stdout.splitlines() if line.strip()]


INIT = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
        "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "test", "version": "0"}}}


class TestProtocol(unittest.TestCase):
    def test_running_from_the_copy(self):
        self.assertEqual(ROOT, COPY)

    def test_stdio_session(self):
        out = session([INIT, {"jsonrpc": "2.0", "method": "notifications/initialized"},
                       {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                       {"jsonrpc": "2.0", "id": 3, "method": "prompts/list"},
                       {"jsonrpc": "2.0", "id": 4, "method": "resources/read", "params": {"uri": "opxy://doc/categories"}},
                       {"jsonrpc": "2.0", "id": 5, "method": "nope"}])
        by_id = {m["id"]: m for m in out}
        self.assertEqual(by_id[1]["result"]["protocolVersion"], "2025-06-18")
        self.assertEqual(len(by_id[2]["result"]["tools"]), len(tools.TOOLS))
        self.assertIn("design-screen", [p["name"] for p in by_id[3]["result"]["prompts"]])
        self.assertIn("# Categories", by_id[4]["result"]["contents"][0]["text"])
        self.assertEqual(by_id[5]["error"]["code"], -32601)
        self.assertNotIn(None, by_id)  # notifications get no reply

    def test_shift_policy_defaults_to_replace(self):
        os.environ.pop("OPXY_SHIFT_HEADER", None)
        self.assertEqual(call("shift_policy", {})[1]["mode"], "replace")
        os.environ["OPXY_SHIFT_HEADER"] = "stack"
        try:
            self.assertEqual(call("shift_policy", {})[1]["mode"], "stack")
        finally:
            os.environ.pop("OPXY_SHIFT_HEADER", None)

    def test_compact_profile(self):
        out = session([INIT, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}], {"OPXY_PROFILE": "compact"})
        names = [t["name"] for t in out[1]["result"]["tools"]]
        self.assertLessEqual(len(names), 16)
        self.assertNotIn("training_approve", names)

    def test_parse_error_keeps_serving(self):
        res = subprocess.run([sys.executable, str(SERVER)], input="{not json\n" + json.dumps(INIT) + "\n",
                             capture_output=True, text=True, timeout=60)
        msgs = [json.loads(x) for x in res.stdout.splitlines()]
        self.assertEqual(msgs[0]["error"]["code"], -32700)
        self.assertIn("result", msgs[1])

    def test_argument_checks(self):
        err, text = call("opxy_patterns", {"category": "laser"})
        self.assertTrue(err)
        err, text = call("opxy_guide", {"doc": "protocol", "bogus": 1})
        self.assertTrue(err and "unknown argument" in text)

    def test_path_confinement(self):
        err, text = call("lint_frames", {"paths": "/etc/passwd"})
        self.assertTrue(err and "outside the repo" in text)
        err, text = call("lint_frames", {"paths": "../../../../etc/hosts"})
        self.assertTrue(err)


class TestKnowledge(unittest.TestCase):
    def test_catalog_matches_patterns_doc(self):
        text = (ROOT / "opxy/patterns.md").read_text(encoding="utf-8")
        doc = {m.group(1) for m in training.PATTERN_HEAD.finditer(text)}
        cat = json.loads((ROOT / "opxy/catalog.json").read_text(encoding="utf-8"))
        self.assertEqual(doc, set(cat["patterns"]))
        self.assertEqual(cat["iterations"]["perPass"], 5)

    def test_category_filter(self):
        _, data = call("opxy_patterns", {"category": "drum"})
        ids = [p["id"] for p in data["patterns"]]
        self.assertIn("P11", ids)
        self.assertNotIn("P12", ids)
        self.assertIn("P7", ids)  # disciplines apply everywhere

    def test_section_and_search(self):
        _, g = call("opxy_guide", {"doc": "protocol", "section": "Iterations"})
        self.assertIn("exactly five variants", g["content"])
        _, s = call("opxy_search", {"query": "nodes never tilt"})
        self.assertEqual(s["results"][0]["section"], "P10 · Voice field")


@unittest.skipUnless(HAS_RSVG, "no SVG renderer (opxy-raster or rsvg-convert)")
class TestChecks(unittest.TestCase):
    def test_lint_matches_cli(self):
        frames = sorted((ROOT / "library/theseus-tower/frames").glob("*.svg"))
        cli = subprocess.run([sys.executable, str(ROOT / "opxy/tools/lint_frame.py"), *map(str, frames), "--two-page", "--json"],
                             capture_output=True, text=True)
        want = json.loads(cli.stdout)
        _, got = call("lint_frames", {"paths": "library/theseus-tower/frames", "two_page": True})
        self.assertEqual((want["errors"], want["warnings"]), (got["errors"], got["warnings"]))

    def test_perceptibility_and_render(self):
        _, p = call("check_perceptibility", {"frames_dir": "library/theseus-tower/frames", "scores": [4, 4, 4, 4, 3, 3, 1, 3]})
        self.assertTrue(p["pass"])
        r = rpc.Server(out=io.StringIO()).tools_call({"name": "render_frame", "arguments": {"path": "library/theseus-tower/frames/rest.svg"}})
        self.assertEqual(r["content"][1]["type"], "image")

    def test_audit_never_writes_into_library(self):
        before = sorted(p.name for p in (ROOT / "library/theseus-tower").iterdir())
        _, a = call("audit_run", {"material_dir": "library/theseus-tower", "scores": [4, 4, 4, 4, 3, 3, 1, 3], "two_page": True})
        self.assertEqual(before, sorted(p.name for p in (ROOT / "library/theseus-tower").iterdir()))
        self.assertTrue(a["report"].startswith("screens/theseus-tower/audit/"))


SUBJECTS = [
    {"variant": "v1", "pattern": "P10", "drawing_language": "hidden-line isometric", "subject": "slabs whose heights follow the folded wave", "controls": ["x"]},
    {"variant": "v2", "pattern": "P4", "drawing_language": "star atlas", "subject": "wavetable frames receding as plates", "controls": ["x"]},
    {"variant": "v3", "pattern": "P1", "drawing_language": "patent section", "subject": "the folder cut open like a patent drawing", "controls": ["x"]},
    {"variant": "v4", "pattern": "P3", "drawing_language": "oscilloscope trace", "subject": "the output waveform drawn big and bright", "controls": ["x"]},
    {"variant": "v5", "pattern": "P15", "drawing_language": "survey plan", "subject": "grain texture cells lit by noise", "controls": ["x"]},
]


# Five clearly different, lint-clean drawings (theseus-tower frames, two-page header) stand in for drawn variants.
DRAWN = ["c1-000.svg", "c1-050.svg", "c2-000.svg", "c2-050.svg", "c2-100.svg"]


def draw_variants(pass_rel: str) -> None:
    for i, name in enumerate(DRAWN, 1):
        shutil.copy(ROOT / "library/theseus-tower/frames" / name, ROOT / pass_rel / f"v{i}" / "rest.svg")


def submit_subjects(variants=SUBJECTS):
    return call("design_pass_submit", {"machine_id": "passtest", "variants": variants, "two_page": True})


class TestPasses(unittest.TestCase):
    def setUp(self):
        shutil.rmtree(ROOT / "screens/passtest", ignore_errors=True)
        err, _ = call("screen_init", {"machine_id": "passtest", "category": "engine"})
        self.assertFalse(err)

    def test_five_distinct_directions(self):
        _, s = call("design_pass_start", {"machine_id": "passtest", "kind": "subject"})
        pairs = {(d["angle"], d["drawingLanguage"]) for d in s["directions"]}
        self.assertEqual(len(s["directions"]), 5)
        self.assertEqual(len(pairs), 5)
        self.assertEqual(len(s["agentBriefs"]), 5)

    def test_subject_variants_must_be_drawn(self):
        _, s = call("design_pass_start", {"machine_id": "passtest", "kind": "subject"})
        self.assertIn("drawn", s["fanOut"])
        _, r = submit_subjects()
        self.assertEqual(r["state"], "needs_revision")
        self.assertTrue(any("missing" in p and "rest.svg" in p for p in r["problems"]), r["problems"])
        draw_variants(s["pass"])
        _, r = submit_subjects()
        self.assertEqual(r["state"], "ready_for_pick", r["problems"])

    def test_subject_uniqueness_and_pick(self):
        _, s = call("design_pass_start", {"machine_id": "passtest", "kind": "subject"})
        draw_variants(s["pass"])
        err, text = call("design_pass_submit", {"machine_id": "passtest", "variants": SUBJECTS[:4]})
        self.assertTrue(err and "exactly 5" in text)
        dup = [dict(v) for v in SUBJECTS]
        dup[1] = {**SUBJECTS[0], "variant": "v2", "subject": SUBJECTS[0]["subject"] + " shape"}
        _, r = submit_subjects(dup)
        self.assertEqual(r["state"], "needs_revision")
        err, _ = call("design_pass_select", {"machine_id": "passtest", "variant": "v1", "reason": "r", "chosen_by": "me"})
        self.assertTrue(err)
        _, r = submit_subjects()
        self.assertEqual(r["state"], "ready_for_pick")
        _, r = call("design_pass_select", {"machine_id": "passtest", "variant": "v3", "reason": "r", "chosen_by": "me"})
        self.assertEqual(r["selected"], "v3")

    def test_reject_closes_a_pass(self):
        _, s = call("design_pass_start", {"machine_id": "passtest", "kind": "subject"})
        draw_variants(s["pass"])
        submit_subjects()
        err, _ = call("design_pass_reject", {"machine_id": "passtest", "reason": "none fit", "chosen_by": "me"})
        self.assertFalse(err)
        err, text = call("design_pass_start", {"machine_id": "passtest", "kind": "frames"})
        self.assertTrue(err and "subject pass" in text)
        err, s = call("design_pass_start", {"machine_id": "passtest", "kind": "subject"})
        self.assertFalse(err)
        self.assertTrue(s["pass"].endswith("02-subject"))

    def test_text_in_drawing_is_flagged(self):
        svg = ROOT / "screens/passtest/t.svg"
        svg.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="480" height="220" viewBox="0 0 480 220">'
                       '<rect x="0" y="0" width="480" height="220" fill="#000000"/>'
                       '<text transform="matrix(1 0 0 1 5 10)" fill="#CBCBCB" font-family="UniversNextPro-Light" font-size="10px">a</text>'
                       '<text transform="matrix(1 0 0 1 100 120)" fill="#7D7D7D" font-family="UniversNextPro-Light" font-size="10px">fig. 1</text>'
                       '</svg>', encoding="utf-8")
        err, r = call("lint_frames", {"paths": "screens/passtest/t.svg"})
        self.assertFalse(err, r)
        got = {g["rule"]: g["count"] for g in r["byRule"]}
        self.assertEqual(got.get("text-in-drawing"), 1, r)

    def test_frames_need_a_subject_first(self):
        err, text = call("design_pass_start", {"machine_id": "passtest", "kind": "frames"})
        self.assertTrue(err and "subject pass" in text)

    @unittest.skipUnless(HAS_RSVG, "no SVG renderer (opxy-raster or rsvg-convert)")
    def test_frame_uniqueness(self):
        _, s0 = call("design_pass_start", {"machine_id": "passtest", "kind": "subject"})
        draw_variants(s0["pass"])
        submit_subjects()
        call("design_pass_select", {"machine_id": "passtest", "variant": "v1", "reason": "r", "chosen_by": "me"})
        _, s = call("design_pass_start", {"machine_id": "passtest", "kind": "frames"})
        self.assertEqual(len({d["composition"] for d in s["directions"]}), 5)
        self.assertEqual(len({d["camera"] for d in s["directions"]}), 5)
        p = ROOT / s["pass"]
        lib = ROOT / "library/theseus-tower/frames"
        srcs = [lib / "rest.svg", lib / "c1-000.svg", lib / "c3-100.svg", lib / "c7-100.svg", lib / "c2-100.svg"]
        for i, src in enumerate(srcs, 1):
            shutil.copy(src, p / f"v{i}" / "rest.svg")
        _, r = call("design_pass_submit", {"machine_id": "passtest", "two_page": True})
        self.assertEqual(r["state"], "needs_revision")  # c3-100 and c7-100 differ on ~2.4% of the body
        self.assertTrue(any("v3 and v4" in x for x in r["problems"]), r["problems"])
        shutil.copy(lib / "c2-000.svg", p / "v4" / "rest.svg")
        _, r = call("design_pass_submit", {"machine_id": "passtest", "two_page": True})
        bad = [x for x in r["pairs"] if "pair" in x and not x["ok"]]
        self.assertEqual(r["state"] == "ready_for_pick", not bad)


SWEEP_SRCS = ["rest.svg", "c1-000.svg", "c3-100.svg", "c2-000.svg", "c2-100.svg"]  # theseus-tower frames that differ


class TestSweeps(unittest.TestCase):
    """Knob sweeps: each variant's bench.py drawn into keyframes before the pick, or deferred to after it."""

    def setUp(self):
        shutil.rmtree(ROOT / "screens/passtest", ignore_errors=True)
        call("screen_init", {"machine_id": "passtest", "category": "engine"})
        (ROOT / "screens/passtest/definition.json").write_text(json.dumps({"parameters": [
            {"id": "size", "label": "Size", "default": 0.5}, {"id": "tilt", "label": "Tilt", "default": 0.0}]}),
            encoding="utf-8")
        self.env = os.environ.pop("OPXY_PICK_PREVIEW", None)

    def tearDown(self):
        os.environ.pop("OPXY_PICK_PREVIEW", None)
        if self.env is not None:
            os.environ["OPXY_PICK_PREVIEW"] = self.env

    def frames_pass(self, preview=None) -> Path:
        _, s0 = call("design_pass_start", {"machine_id": "passtest", "kind": "subject", "preview": "after-pick"})
        draw_variants(s0["pass"])
        submit_subjects()
        call("design_pass_select", {"machine_id": "passtest", "variant": "v1", "reason": "r", "chosen_by": "me"})
        args = {"machine_id": "passtest", "kind": "frames", **({"preview": preview} if preview else {})}
        err, s = call("design_pass_start", args)
        self.assertFalse(err, s)
        self.assertEqual(s["preview"]["mode"], preview or "sweep")
        self.started = s
        return ROOT / s["pass"]

    def bench(self, folder: Path, src: str):
        lib = ROOT / "library/theseus-tower/frames" / src
        (folder / "bench.py").write_text(
            "from pathlib import Path\n"
            f"SRC = Path({str(lib)!r})\n"
            "def frame(values, notes):\n"
            "    print('chatty generators stay off the reply')\n"
            "    return SRC.read_text(encoding='utf-8')\n", encoding="utf-8")

    def test_cli_writes_the_protocol_names(self):
        d = Path(tempfile.mkdtemp(dir=ROOT / "screens/passtest"))
        self.bench(d, "rest.svg")
        (d / "c1-025.svg").write_text("<svg/>", encoding="utf-8")  # an older five-step sweep
        code, out, err = runner_cli("sweep", [d, "--definition", ROOT / "screens/passtest/definition.json", "--json"])
        self.assertEqual(code, 0, err)
        r = json.loads(out)
        self.assertEqual(r["written"], sorted(["rest.svg", "playing.svg"] + [f"c{n}-{v:03d}.svg" for n in (1, 2)
                                                                             for v in (0, 50, 100)]))
        self.assertFalse((d / "c1-025.svg").exists())
        (d / "rest.svg").write_text("<svg>hand drawn</svg>", encoding="utf-8")
        _, out, _ = runner_cli("sweep", [d, "--definition", ROOT / "screens/passtest/definition.json", "--json"])
        self.assertTrue(any("rest.svg isn't" in w for w in json.loads(out)["warnings"]))
        (d / "bench.py").write_text("def frame(values, notes):\n    return 'not svg'\n", encoding="utf-8")
        code, out, _ = runner_cli("sweep", [d, "--definition", ROOT / "screens/passtest/definition.json", "--json"])
        self.assertEqual(code, 1)
        self.assertIn("not SVG", json.loads(out)["error"])

    @unittest.skipUnless(HAS_RSVG, "no SVG renderer (opxy-raster or rsvg-convert)")
    def test_a_sweep_pass_needs_every_bench(self):
        p = self.frames_pass()
        self.assertTrue(all("bench.py" in b["brief"] for b in self.started["agentBriefs"]))
        for i, src in enumerate(SWEEP_SRCS, 1):
            if i < 5:
                self.bench(p / f"v{i}", src)
        shutil.copy(ROOT / "library/theseus-tower/frames" / SWEEP_SRCS[4], p / "v5" / "rest.svg")
        _, r = call("design_pass_submit", {"machine_id": "passtest", "two_page": True})
        self.assertEqual(r["state"], "needs_revision")
        self.assertTrue(any(x.startswith("v5: no bench.py") for x in r["problems"]), r["problems"])
        self.bench(p / "v5", SWEEP_SRCS[4])
        _, r = call("design_pass_submit", {"machine_id": "passtest", "two_page": True})
        self.assertEqual(r["state"], "ready_for_pick", r["problems"])
        self.assertIn("knob sweep", r["next"])
        self.assertTrue((p / "v3" / "c2-100.svg").exists())
        rec = json.loads((p / "pass.json").read_text())
        self.assertEqual(rec["variants"][0]["preview"]["frames"], 7)
        from opxy_mcp.bench import model
        view = model.pass_view("passtest", p.name)
        self.assertEqual(view["variants"][2]["set"], f"{p.name}/v3")
        self.assertEqual(view["variants"][2]["sweep"], {"controls": 2, "steps": [0, 50, 100]})

    @unittest.skipUnless(HAS_RSVG, "no SVG renderer (opxy-raster or rsvg-convert)")
    def test_after_pick_skips_the_sweep(self):
        p = self.frames_pass(preview="after-pick")
        self.assertFalse(any("bench.py" in b["brief"] for b in self.started["agentBriefs"]))
        for i, src in enumerate(SWEEP_SRCS, 1):
            shutil.copy(ROOT / "library/theseus-tower/frames" / src, p / f"v{i}" / "rest.svg")
        _, r = call("design_pass_submit", {"machine_id": "passtest", "two_page": True})
        self.assertEqual(r["state"], "ready_for_pick", r["problems"])
        self.assertFalse(list(p.glob("v*/c*-*.svg")))

    def test_preview_setting(self):
        from opxy_mcp.paths import pick_preview
        self.assertEqual(pick_preview()["mode"], "sweep")
        os.environ["OPXY_PICK_PREVIEW"] = "after-pick"
        self.assertEqual(pick_preview()["mode"], "after-pick")
        self.assertEqual(pick_preview("sweep")["set"], "this pass")
        err, text = call("design_pass_start", {"machine_id": "passtest", "kind": "subject", "preview": "maybe"})
        self.assertTrue(err)


PATTERN = """## P16 · Cable field

**The idea.** Draft pattern: patch cables hang between jacks and each control tensions one.

**Why it works.** Sag reads at arm's length.

**Pitfalls.**

- More than four cables blows the path budget."""
PATTERN_OPS = [
    {"op": "insert_section", "file": "opxy/patterns.md", "before": "## P8 · Headers", "content": PATTERN},
    {"op": "set_json", "file": "opxy/catalog.json", "pointer": "/patterns/P16",
     "value": {"name": "Cable field", "role": "subject", "categories": ["engine"]}},
    {"op": "replace_text", "file": "opxy/categories.md", "find": "| P15 Cell field | ● | | ● | ● | | | |\n",
     "replace": "| P15 Cell field | ● | | ● | ● | | | |\n| P16 Cable field | ● | | | | | | |\n"},
]


class TestBench(unittest.TestCase):
    """The bench page's server: the token, what it serves, picks through the same gate, and live frames."""

    @classmethod
    def setUpClass(cls):
        from opxy_mcp.bench import Bench
        cls.bench = Bench(port=8571).start()
        cls.base = f"http://127.0.0.1:{cls.bench.port}"

    @classmethod
    def tearDownClass(cls):
        cls.bench.stop()

    def req(self, path, body=None, token=True, headers=None):
        import urllib.error
        import urllib.request
        h = {"X-Bench-Token": self.bench.token} if token else {}
        h.update(headers or {})
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            h["Content-Type"] = "application/json"
        r = urllib.request.Request(self.base + path, data=data, headers=h, method="POST" if data else "GET")
        try:
            with urllib.request.urlopen(r, timeout=30) as res:
                return res.status, res.read(), res.headers
        except urllib.error.HTTPError as exc:
            return exc.code, exc.read(), exc.headers

    def setUp(self):
        shutil.rmtree(ROOT / "screens/passtest", ignore_errors=True)
        call("screen_init", {"machine_id": "passtest", "category": "engine"})

    def test_token_and_confinement(self):
        self.assertEqual(self.req("/api/machines", token=False)[0], 403)
        self.assertEqual(self.req("/api/health", token=False)[0], 200)
        self.assertEqual(self.req("/file/opxy/tokens.json")[0], 404)
        self.assertEqual(self.req("/file/screens/../AGENTS.md")[0], 404)
        status, body, headers = self.req("/file/screens/toro/frames/rest.svg")
        self.assertEqual(status, 200)
        self.assertIn("default-src 'none'", headers["Content-Security-Policy"])
        self.assertIn(b"sans-serif", body)  # served with a grotesk fallback for the licensed device face
        self.assertEqual(self.req("/api/message", {"machine": "toro", "text": "x"},
                                  headers={"Origin": "http://elsewhere.example"})[0], 403)

    def test_pick_goes_through_the_gate_and_reaches_the_agent(self):
        _, s = call("design_pass_start", {"machine_id": "passtest", "kind": "subject"})
        draw_variants(s["pass"])
        name = Path(s["pass"]).name
        body = {"machine": "passtest", "pass": name, "variant": "v2", "reason": "the cleanest mechanism", "chosenBy": "Tester"}
        status, text, _ = self.req("/api/pick", body)
        self.assertEqual(status, 400, "a pick before five unique variants are submitted must be refused")
        self.assertIn(b"needs five unique variants", text)
        submit_subjects()
        self.assertEqual(self.req("/api/pick", {**body, "reason": " "})[0], 400)
        status, _, _ = self.req("/api/pick", body)
        self.assertEqual(status, 200)
        rec = json.loads((ROOT / s["pass"] / "pass.json").read_text(encoding="utf-8"))
        self.assertEqual((rec["state"], rec["selection"]["chosenBy"]), ("selected", "Tester"))
        events = self.bench.hub.wait(1)
        self.assertEqual([e["type"] for e in events], ["pick"])
        journal = (ROOT / s["pass"] / "events.jsonl").read_text(encoding="utf-8")
        self.assertIn('"variant": "v2"', journal)
        view = json.loads(self.req(f"/api/pass/passtest/{name}")[1])
        self.assertEqual((view["selection"]["variant"], view["pickable"]), ("v2", False))

    def test_notes_take_known_verbs_only(self):
        self.assertEqual(self.req("/api/message", {"machine": "passtest", "text": "more", "verb": "louder"})[0], 400)
        self.assertEqual(self.req("/api/message", {"machine": "passtest", "text": "less sky", "verb": "quieter"})[0], 200)
        self.assertEqual(self.bench.hub.wait(1)[0]["verb"], "quieter")

    def test_keyframes_by_both_names(self):
        view = json.loads(self.req("/api/machine/toro")[1])
        frames = next(s for s in view["frameSets"] if s["id"] == "frames")["keyframes"]
        self.assertEqual(sorted(frames["controls"]["1"]), ["0", "100", "50"])
        self.assertTrue(frames["rest"].endswith("rest.svg"))

    def test_live_generator(self):
        (ROOT / "screens/passtest/definition.json").write_text(json.dumps(
            {"parameters": [{"id": "size", "label": "Size", "default": 0.5}]}), encoding="utf-8")
        (ROOT / "screens/passtest/bench.py").write_text(
            "def frame(values, notes):\n"
            "    r = 10 + 80 * values['size']\n"
            "    return f'<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"480\" height=\"220\">"
            "<circle cx=\"240\" cy=\"120\" r=\"{r:.1f}\" fill=\"none\" stroke=\"#CDCDCD\" stroke-width=\"2\"/></svg>'\n",
            encoding="utf-8")
        status, svg, _ = self.req("/gen/passtest.svg?v=1&n=0")
        self.assertEqual(status, 200)
        self.assertIn(b'r="90.0"', svg)
        self.assertEqual(self.req("/gen/passtest.svg?v=1,2&n=0")[0], 400)
        (ROOT / "screens/passtest/bench.py").write_text("def frame(values, notes):\n    raise ValueError('nope')\n",
                                                         encoding="utf-8")
        os.utime(ROOT / "screens/passtest/bench.py", (1, 1))  # a changed mtime restarts the worker
        status, text, _ = self.req("/gen/passtest.svg?v=0.2&n=0")
        self.assertEqual(status, 400)
        self.assertIn(b"nope", text)


class TestTraining(unittest.TestCase):
    def _through_review(self, ops, kind="new_pattern"):
        r = training.propose(kind, f"t {len(training.list_proposals()['proposals'])}", "s", "why", ops, by="drafter@t")
        training.advance(r["id"])
        training.record(r["id"], "audit", "pass", [], "auditor@t")
        training.record(r["id"], "review", "pass", [], "reviewer@t")
        return r["id"]

    def test_editable_files_only(self):
        with self.assertRaises(ToolError):
            training.propose("improve_doc", "x", "s", "r", [{"op": "append", "file": "opxy/tools/lint_frame.py", "content": "#"}])

    def test_stage_independence(self):
        r = training.propose("new_pattern", "indep", "s", "r", PATTERN_OPS, by="drafter@t")
        training.advance(r["id"])
        with self.assertRaises(ToolError):
            training.record(r["id"], "audit", "pass", [], "drafter@t")
        training.record(r["id"], "audit", "pass", [], "auditor@t")
        with self.assertRaises(ToolError):
            training.record(r["id"], "review", "pass", [], "auditor@t")

    def test_full_flow_with_cli_approval(self):
        pid = self._through_review(PATTERN_OPS)
        self.assertEqual(training.gate(pid)["state"], "awaiting_approval")
        with self.assertRaises(ToolError):
            training.approve(pid, "Someone")  # over MCP, without OPXY_APPROVERS
        res = subprocess.run([sys.executable, str(COPY / "mcp/train.py"), "approve", pid, "--by", "Tester"],
                             capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("## P16 · Cable field", (ROOT / "opxy/patterns.md").read_text(encoding="utf-8"))
        self.assertIn(pid, (ROOT / "training/CHANGELOG.md").read_text(encoding="utf-8"))
        # undo, so other tests see the original docs
        for f in ("opxy/patterns.md", "opxy/catalog.json", "opxy/categories.md"):
            shutil.copy(REAL / f, ROOT / f)

    def test_gate_blocks_five_iteration_change(self):
        pid = self._through_review([{"op": "set_json", "file": "opxy/catalog.json", "pointer": "/iterations/perPass", "value": 3}],
                                   kind="improve_doc")
        g = training.gate(pid)
        self.assertEqual(g["state"], "draft")
        self.assertTrue(any(c["check"] == "design passes stay at five variants" and not c["ok"] for c in g["checks"]))

    @unittest.skipUnless(HAS_RSVG, "no SVG renderer (opxy-raster or rsvg-convert)")
    def test_gate_tokens_need_constraints_and_regression(self):
        pid = self._through_review([{"op": "set_json", "file": "opxy/tokens.json", "pointer": "/perceptibility/minSpanPx", "value": 500}],
                                   kind="constraint_change")
        failed = {c["check"] for c in training.gate(pid)["checks"] if not c["ok"] and c["level"] == "error"}
        self.assertIn("token changes come with a constraints.md change", failed)
        self.assertIn("token changes bump source.ref", failed)
        self.assertIn("no library entry gets worse under this change", failed)

    def test_brief_carries_the_whole_diff(self):
        big = PATTERN + "\n\n" + "\n".join(f"- Detail line {i} that makes this proposal long." for i in range(400))
        ops = [dict(PATTERN_OPS[0], content=big)] + PATTERN_OPS[1:]
        r = training.propose("new_pattern", "long brief", "s", "why", ops, by="drafter@t")
        training.advance(r["id"])
        brief = training.advance(r["id"])["brief"]
        self.assertIn("Detail line 399", brief)
        self.assertNotIn("diff truncated", brief)

    def test_revision_clears_verdicts(self):
        pid = self._through_review(PATTERN_OPS)
        training.revise(pid, note="tweak", by="drafter@t")
        rec = training.load(pid)
        self.assertEqual((rec["state"], rec["audit"], rec["review"]), ("draft", None, None))


class TestSetup(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0, str(COPY / "mcp"))
        import setup as s
        self.s = s
        self.args = argparse.Namespace(python="/usr/bin/python3", profile=None, endpoint=None, model=None,
                                       approver=None, dry_run=False)

    def test_json_merge_keeps_other_servers(self):
        p = TMP / "client.json"
        p.write_text(json.dumps({"mcpServers": {"other": {"command": "x"}}, "theme": "dark"}))
        self.s.merge_json(p, self.s.stdio_entry(self.args), dry=False)
        data = json.loads(p.read_text())
        self.assertEqual(set(data["mcpServers"]), {"other", "operator-design"})
        self.assertEqual(data["theme"], "dark")

    def test_codex_write_is_idempotent(self):
        import tomllib
        p = TMP / "config.toml"
        p.write_text('model = "x"\n\n[mcp_servers.other]\ncommand = "y"\n')
        self.s.write_codex(p, self.args)
        self.args.model = "m"
        self.s.write_codex(p, self.args)
        data = tomllib.loads(p.read_text())
        self.assertEqual(data["model"], "x")
        self.assertIn("other", data["mcp_servers"])
        self.assertEqual(data["mcp_servers"]["operator_design"]["env"]["OPXY_AGENT_MODEL"], "m")
        self.assertEqual(p.read_text().count("[mcp_servers.operator_design]"), 1)

    def test_generated_agents_match_roles(self):
        import tomllib
        for f in (ROOT / ".codex/agents").glob("*.toml"):
            d = tomllib.loads(f.read_text())
            self.assertNotIn("training_approve(", d["developer_instructions"])
        for f in (ROOT / ".claude/agents").glob("*.md"):
            self.assertNotIn("training_approve", f.read_text().split("---")[1])


class TestPreview(unittest.TestCase):
    def setUp(self):
        shutil.rmtree(ROOT / "screens/prevtest", ignore_errors=True)
        call("screen_init", {"machine_id": "prevtest", "category": "engine"})

    def test_asks_first(self):
        _, r = call("preview_brief", {"machine_id": "prevtest"})
        self.assertEqual(r["state"], "ask_first")
        self.assertTrue(any("simulated" in q for q in r["askThePerson"]))

    def test_needs_motion_then_labels_audio(self):
        args = {"machine_id": "prevtest", "audio": "simulated", "shows": ["rest", "controls"]}
        _, r = call("preview_brief", args)
        self.assertEqual(r["state"], "not_ready")
        d = ROOT / "screens/prevtest"
        (d / "motion.md").write_text("# motion\n")
        for v in ("000", "050", "100"):
            shutil.copy(d / "frames/rest.svg", d / f"frames/c1-{v}.svg")
        _, r = call("preview_brief", args)
        self.assertEqual(r["state"], "ready")
        self.assertIn("not recorded from an OP-XY", r["audioNote"])
        self.assertTrue(any("simulated" in line for line in r["labelling"]))
        self.assertIn("You (the agent) render it", r["whoRenders"])
        self.assertFalse((d / "preview").exists())  # the server never makes the video


class TestColour(unittest.TestCase):
    def setUp(self):
        self.src = (ROOT / "screens/toro/frames/rest.svg").read_text(encoding="utf-8")
        self.dir = Path(tempfile.mkdtemp(dir=ROOT / "screens"))
        (self.dir / "orig.svg").write_text(self.src)
        (self.dir / "blue.svg").write_text(self.src.replace("#646464", "#3A7BD5"))
        (self.dir / "red.svg").write_text(self.src.replace("#646464", "#D02020"))
        (self.dir / "variant.svg").write_text(self.src.replace('id="toro_node_0"', 'id="elsewhere"', 1))

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)
        os.environ.pop("OPXY_COLOUR", None)

    def lint(self, **args):
        return call("lint_frames", {"paths": str(self.dir / args.pop("file")), **args})

    def test_grey_by_default(self):
        _, r = self.lint(file="blue.svg")
        self.assertTrue(r["errors"] and r["byRule"][0]["rule"] == "grey-only")
        err, text = self.lint(file="blue.svg", colour=True)
        self.assertTrue(err and "OPXY_COLOUR" in text)
        self.assertEqual(call("colour_policy", {})[1]["mode"], "grey only")

    def test_harness_config_allows_colour_but_never_red(self):
        os.environ["OPXY_COLOUR"] = "allow"
        _, r = self.lint(file="blue.svg", colour=True)
        self.assertEqual(r["errors"], 0)
        _, r = self.lint(file="red.svg", colour=True)
        self.assertEqual(r["byRule"][0]["rule"], "no-red")

    def test_grayscale_variant_must_match(self):
        _, r = self.lint(file="orig.svg", grayscale_of=str(self.dir / "orig.svg"))
        self.assertEqual(r["errors"], 0)
        _, r = self.lint(file="variant.svg", grayscale_of=str(self.dir / "orig.svg"))
        self.assertIn("variant-match", [x["rule"] for x in r["byRule"]])
        _, r = self.lint(file="blue.svg", grayscale_of=str(self.dir / "orig.svg"))
        self.assertIn("grey-only", [x["rule"] for x in r["byRule"]])


class TestOpenXYSync(unittest.TestCase):
    def lint_def(self, defn: dict, sdk: str, kind: str = "synth") -> set[str]:
        return {f["message"] for f in self.findings(defn, sdk, kind) if f["level"] == "error"}

    def test_node_and_text_limits(self):
        defn = json.loads((ROOT / "screens/toro/definition.json").read_text(encoding="utf-8"))
        defn["resources"]["display"].update(nodes=400, texts=24)
        errs = self.lint_def(defn, "1.7")
        self.assertIn("more than 256 nodes need sdk 1.8+", errs)
        self.assertNotIn("more than 16 text slots need sdk 1.7+", errs)
        self.assertFalse(self.lint_def(defn, "1.8") & {"more than 256 nodes need sdk 1.8+"})

    def test_staging_definition_fields(self):
        base = json.loads((ROOT / "screens/toro/definition.json").read_text(encoding="utf-8"))
        hide = dict(base, hidePages=["envelope"])
        self.assertIn("hidePages needs sdk 1.9+", self.lint_def(hide, "1.8"))
        self.assertFalse(self.lint_def(hide, "1.9"))
        tc = json.loads(json.dumps(base))
        tc["resources"]["trackControl"] = {"stateBytes": 16, "stateAlignment": 4, "unique": True, "aux": [12]}
        self.assertFalse(self.lint_def(tc, "1.9"))
        tc["resources"]["trackControl"]["aux"] = [9]
        self.assertTrue(any("aux lists [12]" in e for e in self.lint_def(tc, "1.9")))

    # ── SDK 2 ──
    def v2(self, kind: str = "synth", count: int = 4, resources: dict | None = None, **extra) -> dict:
        linear = {"kind": "linear", "minimum": 0, "maximum": 1}
        voice = {"voiceBytes": 16, "voiceAlignment": 4, "voiceCapacity": 8, "sharedBytes": 0, "outputPeakQ31": 1 << 30}
        display = {"stateBytes": 16, "stateAlignment": 4, "paths": 2, "points": 32, "nodes": 24, "texts": 16, "palette": 8}
        res = {"display": display, **(voice if kind in ("synth", "drum", "controller") else {}),
               **({"modelCount": 2} if kind == "drum" else {}), **({"voiceCapacity": 27} if kind == "sample" else {}), **(resources or {})}
        if kind == "controller":
            res.setdefault("trackControl", {"stateBytes": 8, "stateAlignment": 4, "unique": True, "aux": ["externalCv"]})
        params = [{"id": f"p{i}", "slot": i, "label": f"P{i}", "default": 0, "mapping": dict(linear), "unit": "none", "caption": "stock00to99",
                   **({"control": i - 4} if i >= 4 and kind not in ("player", "sample") else {})} for i in range(count)]
        return {"schema": 2, "id": "probe", "name": "Probe", "parameters": params, "presets": {}, "resources": res, **extra}

    def findings(self, defn: dict, sdk: str = "^2.0", kind: str = "synth", **machine) -> list[dict]:
        d = Path(tempfile.mkdtemp(dir=TMP))
        (d / "definition.json").write_text(json.dumps(defn))
        (d / "machine.json").write_text(json.dumps({"schema": 1, "sdk": sdk, "kind": kind, **machine}))
        res = subprocess.run([sys.executable, str(ROOT / "opxy/tools/lint_definition.py"), str(d / "definition.json"), "--json"],
                             capture_output=True, text=True)
        return json.loads(res.stdout)["findings"]

    def test_schema_2_takes_every_kind(self):
        for kind, count in (("synth", 4), ("drum", 8), ("sample", 4), ("effect", 3), ("player", 4), ("controller", 4)):
            with self.subTest(kind=kind):
                self.assertFalse(self.lint_def(self.v2(kind, count), "^2.0", kind))
                self.assertTrue(self.lint_def(self.v2(kind, 9), "^2.0", kind))
        self.assertFalse(self.lint_def(self.v2("player", 8, press="page"), ">=2.0 <3", "player"))
        self.assertTrue(any('needs "press": "page"' in e for e in self.lint_def(self.v2("player", 8), "^2.0", "player")))
        steering = self.v2("synth", resources={"trackControl": {"stateBytes": 8, "stateAlignment": 4, "unique": True, "aux": [12]}})
        self.assertTrue(any('"kind": "controller"' in e for e in self.lint_def(steering, "^2.0")))

    def test_schema_2_parameter_fields(self):
        for change, rule in (({"display": "percent"}, "fields"), ({"slot": 2}, "slot"), ({"unit": "furlong"}, "caption"),
                             ({"precision": 5}, "caption"), ({"sign": "never"}, "caption"), ({"caption": "enumLabel"}, "caption"),
                             ({"caption": "division", "unit": "hz"}, "caption"), ({"steps": 1}, "steps")):
            with self.subTest(change=change):
                d = self.v2()
                d["parameters"][0].update(change)
                self.assertIn(rule, {f["rule"] for f in self.findings(d) if f["level"] == "error"})
        d = self.v2()
        d["parameters"][0].update(mapping={"kind": "enum", "labels": [{"id": "slow", "label": "Slow"}, {"id": "fast", "label": "Fast"}]},
                                  caption="enumLabel")
        self.assertFalse(self.lint_def(d, "^2.0"))
        d["parameters"][0]["mapping"]["labels"][1]["id"] = "slow"
        self.assertTrue(self.lint_def(d, "^2.0"))

    def test_schema_2_captions_and_review_layer(self):
        def rules(**change):
            d = self.v2()
            d["parameters"][0].update(change)
            return {f["rule"] for f in self.findings(d) if f["level"] == "warn"}
        semis = {"kind": "linear", "minimum": -12, "maximum": 12}
        self.assertIn("real-units", rules(mapping=semis, unit="semitones"))
        self.assertIn("caption-width", rules(mapping=semis, unit="semitones", caption="valueWithUnit", precision=1, sign="always"))
        self.assertFalse(rules(mapping=semis, unit="semitones", caption="value", sign="always"))
        self.assertIn("clean-defaults", rules(label="Drive", default=0.4))
        self.assertIn("engine-scope", rules(label="Attack"))

    def test_schema_2_layout_names_the_second_page(self):
        d = self.v2("synth", 6, press="page", layout={"pages": [["p0", "p1", "p2", "p3"], ["p4", None, "p5"]]})
        for p in d["parameters"]:
            p.pop("control", None)
        self.assertFalse(self.lint_def(d, "^2.0"))
        d["layout"]["pages"][0] = ["p1", "p0", "p2", "p3"]
        self.assertTrue(any("keep their saved order" in e for e in self.lint_def(d, "^2.0")))

    def test_extended_drawing_shares_256_points(self):
        d = self.v2()
        d["resources"]["display"].update(paths=8, points=32)
        self.assertFalse(self.lint_def(d, "^2.0"))
        d["resources"]["display"].update(points=33)
        self.assertTrue(any("256 coordinate pairs in all" in e for e in self.lint_def(d, "^2.0")))
        d["resources"]["display"].update(points=32)
        self.assertTrue(any("needs sdk 1.20+" in e for e in self.lint_def(d, "1.19")))
        self.assertTrue(any("can't use extended" in e for e in self.lint_def(
            self.v2("sample", resources={"display": d["resources"]["display"]}), "^2.0", "sample")))

    def test_experimental_features_are_named_in_machine_json(self):
        d = self.v2(hidePages=["envelope"])
        self.assertIn("experimental", {f["rule"] for f in self.findings(d)})
        self.assertNotIn("experimental", {f["rule"] for f in self.findings(d, experimental=["hidePages"])})

    def test_a_stock_name_is_refused(self):
        self.assertTrue(any("taken" in e for e in self.lint_def(dict(self.v2(), id="tape"), "^2.0")))

    def test_screen_init_knows_players(self):
        try:
            err, r = call("screen_init", {"machine_id": "playertest", "category": "player"})
            self.assertFalse(err)
            self.assertEqual(r["kind"], "player")
        finally:
            shutil.rmtree(ROOT / "screens/playertest", ignore_errors=True)

    def test_mutable_outline_may_keep_a_fill(self):
        src = (ROOT / "screens/toro/frames/rest.svg").read_text(encoding="utf-8")
        d = Path(tempfile.mkdtemp(dir=ROOT / "screens"))
        try:
            import re as _re
            m = _re.search(r'(<path id="toro_node_0"[^>]*?)fill="none"', src)
            if not m:
                self.skipTest("toro's node 0 isn't a hollow mutable outline")
            (d / "f.svg").write_text(src.replace(m.group(0), m.group(1) + 'fill="#323232"', 1))
            defn = str(ROOT / "screens/toro/definition.json")
            _, r = call("lint_frames", {"paths": str(d / "f.svg"), "definition": defn, "two_page": True})
            self.assertNotIn("mutable-topology", [x["rule"] for x in r["byRule"] if x["level"] == "error"])
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_sdk_test_without_a_checkout(self):
        os.environ.pop("OPXY_SDK", None)
        err, text = call("sdk_test", {"machine": "screens/toro"})
        self.assertTrue(err and "OPXY_SDK" in text)

    def test_sdk_test_runs_the_checkout(self):
        fake = Path(tempfile.mkdtemp(dir=TMP))
        (fake / "sdk.py").write_text("import sys; print('ARGS', sys.argv[1:]); sys.exit(0)\n")
        os.environ["OPXY_SDK"] = str(fake)
        try:
            _, r = call("sdk_test", {"machine": "screens/toro"})
        finally:
            os.environ.pop("OPXY_SDK", None)
        self.assertTrue(r["pass"])
        self.assertIn("'test', '--machine'", r["output"])
        self.assertIn("--no-cpu", r["output"])


@unittest.skipUnless(HAS_RSVG, "no SVG renderer (opxy-raster or rsvg-convert)")
class TestPrecedents(unittest.TestCase):
    """toro-blocks and theseus-tower are audited screens that work. Any change to the tools, tokens or catalog that
    makes either fail is wrong until someone re-audits them and says why."""

    def test_precedents_still_pass(self):
        cat = json.loads((ROOT / "opxy/catalog.json").read_text(encoding="utf-8"))
        precedents = {k: v for k, v in cat["library"].items() if v.get("precedent")}
        self.assertEqual(set(precedents), {"toro-blocks", "theseus-tower"})
        for name, meta in precedents.items():
            reg = meta["regression"]
            frames = ROOT / reg["frames"] if "/" in reg["frames"] else ROOT / "library" / name / reg["frames"]
            _, lint = call("lint_frames", {"paths": str(frames), "two_page": reg.get("twoPage", False)})
            self.assertEqual(lint["errors"], 0, f"{name} no longer lints clean: {lint['byRule'][:3]}")
            _, p = call("check_perceptibility", {"frames_dir": str(frames), "scores": reg["scores"], "names": reg["names"],
                                                 "two_page": reg.get("twoPage", False)})
            self.assertTrue(p["pass"], f"{name} is now under the floor on {p['under']}")


@unittest.skipUnless(raster.name(RENDERER) == "opxy-raster", "opxy-raster not built (cargo build --release)")
class TestRenderer(unittest.TestCase):
    """opxy-raster draws the precedents' rest frames the way it did when the goldens were made. The body is compared
    with perceptibility's own measure, and the header is left out, because header text falls back to whichever sans
    the machine has installed. Regenerate a golden only on purpose:
        target/release/opxy-raster -w 480 -h 220 -b black -o mcp/tests/golden/<name>-rest.png <frames>/rest.svg"""

    FRAMES = {"toro-blocks": "screens/toro/blocks/frames/rest.svg", "theseus-tower": "library/theseus-tower/frames/rest.svg"}

    def test_precedent_goldens(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("percept_golden", REAL / "opxy/tools/perceptibility.py")
        percept = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(percept)
        step = json.loads((REAL / "opxy/tokens.json").read_text(encoding="utf-8"))["perceptibility"]["pixelStep"]
        for name, frame in self.FRAMES.items():
            with tempfile.TemporaryDirectory() as tmp:
                now = percept.render(REAL / frame, Path(tmp), RENDERER)
            golden = percept.decode_png((Path(__file__).parent / "golden" / f"{name}-rest.png").read_bytes())
            area, _ = percept.diff(now, golden, 38, step)
            self.assertLess(area, 0.5, f"{name}: {area:.2f}% of the body renders differently from the golden")

    def test_luma_matches_the_png_decoder(self):
        """opxy-raster --luma must give exactly the pixels decode_png reads from the same frame as a PNG, so the
        fast path can't move a perceptibility or uniqueness number."""
        import importlib.util
        spec = importlib.util.spec_from_file_location("percept_parity", REAL / "opxy/tools/perceptibility.py")
        percept = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(percept)
        frames = sorted((REAL / "screens/toro/blocks/frames").glob("*.svg"))[:6] + [REAL / self.FRAMES["theseus-tower"]]
        for frame in frames:
            with tempfile.TemporaryDirectory() as tmp:
                fast = percept.render(frame, Path(tmp), RENDERER, fast=True)
                slow = percept.render(frame, Path(tmp), RENDERER, fast=False)
            self.assertEqual(fast, slow, f"{frame.name}: --luma and the PNG decoder disagree")


class TestGreyByDefault(unittest.TestCase):
    def test_every_frame_in_the_repo_is_grey(self):
        """Colour is an override set per harness; nothing checked in may use it unless a machine's brief records one."""
        import re as _re
        found = {}
        for f in list(REAL.glob("**/*.svg")) + list(REAL.glob("**/*.svg.fragment")):
            if ".git" in f.parts:
                continue
            text = f.read_text(encoding="utf-8", errors="ignore")
            hues = sorted({h for h in _re.findall(r"#([0-9A-Fa-f]{6})\b", text)
                           if len({h[0:2].lower(), h[2:4].lower(), h[4:6].lower()}) > 1})
            if hues:
                found[str(f.relative_to(REAL))] = hues
        self.assertEqual(found, {}, "colour without the override")


def tearDownModule():
    shutil.rmtree(TMP, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
