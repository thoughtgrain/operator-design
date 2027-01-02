# The static API

I wanted everything in this repo (the 50 concepts, every design pass, the guidelines) searchable from a website or an agent without running a server. So `api/build.py` reads the repo and writes plain JSON and images to `dist-api/v1/`. Put that folder on any static host and it works.

`.github/workflows/api.yml` builds it on every push to main and publishes it with GitHub Pages, at:

```
https://thoughtgrain.github.io/operator-design/v1/
```

It's read-only, and it doesn't need a key. It doesn't draw new screens: that's the [MCP server](../mcp/README.md), which runs on your computer with your own AI agent.

```js
const api = 'https://thoughtgrain.github.io/operator-design/v1/';
const { machines } = await (await fetch(api + 'machines.json')).json();
const drums = machines.filter((m) => m.category === 'drum');
const picture = api + drums[0].image;   // paths in the JSON are relative to v1/
```

To build it yourself:

```sh
python3 concepts/build.py     # draws and checks the concepts (writes concepts/machines/)
python3 api/build.py          # writes dist-api/v1/
python3 -m http.server -d dist-api 8000
```

It needs Python 3.10+, Pillow (for WebP and downscaling) and the same SVG renderer the other tools use. `dist-api/` is generated and git-ignored. The build stops if the output goes over 60 MB, a record points at a file that isn't there, or a control's text isn't what its screen prints.

**Every path in the JSON is relative to the `v1/` folder**, not to the file it's in. Join it to wherever you host `v1/`. Nothing starts with a slash, so any base URL works. A browser on another origin needs the host to send `Access-Control-Allow-Origin`; most static hosts do that or have a setting for it.

## Files

| File | What's in it |
| --- | --- |
| `index.json` | version, counts, licence, source commit, the list of files |
| `machines.json` | one light record per machine, enough for a grid with filters |
| `machines/<id>.json` | everything about one machine |
| `passes.json` | every design pass, without the variants' full text |
| `patterns.json`, `guidelines.json` | `opxy/*.md` split by heading |
| `limits.json` | `opxy/tokens.json` as is |
| `search.json` | a compact index to search in the browser |
| `guides/<name>.md` | the same guides, whole, as Markdown |
| `templates/` | a starter drawing and a brief to fill in |
| `../llms.txt` | where an AI agent should start (below) |
| `images/<id>/…` | WebP, 960 × 440; thumbnails 480 × 220; sheets at their own size |

Fields that don't apply are `null` or an empty list, never missing. I add fields without changing the version; removing or renaming one means `v2/`.

## For AI agents

`https://thoughtgrain.github.io/operator-design/llms.txt` tells a language model what's here and how to use it: how to find a screen, how to draw a new one, the rules that are easy to miss, and when to stop and ask the person. I write it by hand in `api/llms.txt`. The build fills in the addresses, and stops if a link in it goes nowhere or a guide isn't listed.

The guides are also published whole, because a model follows a page of Markdown better than the same text cut into JSON.

It's guidance, not a checker. An agent that only reads these files can't lint a drawing or measure it. The [MCP server](../mcp/README.md) can.

## machines.json

```jsonc
{
  "version": 1,
  "count": 91,
  "categories": {"engine": 23, "drum": 8},      // counts, for filter chips
  "machines": [{
    "id": "harp",                               // unique, also the file name
    "name": "Harp",
    "origin": "concept",                        // concept | screen | library
    "category": "engine",                       // engine drum sampler effect player sequencer function, or null
    "style": "single-weight contour",           // way of drawing, or null
    "concept": "one sentence: how the sound is made",   // or null
    "subject": "one sentence: what's drawn",            // or null
    "status": "concept: one drawing, …",        // plain text, show it
    "controls": [{"id": "pluck", "label": "Pluck"}],
    "passCount": 0,
    "thumbnail": "images/harp/thumb.webp",      // 480 × 220, or null
    "image": "images/harp/rest.webp",           // 960 × 440, or null
    "url": "machines/harp.json"
  }]
}
```

`origin` says how far a drawing got. A **concept** is one drawing generated from a spec: nobody picked it from five. A **screen** is a machine from `screens/` with its design passes. A **library** entry was shared as a reference; its `status` carries the audit verdict.

## machines/&lt;id&gt;.json

All of the above, plus:

```jsonc
{
  "sounds": "what you hear",
  "source": "concepts/machines/harp",           // folder in the repo
  "controls": [{
    "id": "pluck", "label": "Pluck", "slot": 0,
    "default": 0.5,                             // knob position, 0..1
    "mapping": {"kind": "linear", "minimum": 0, "maximum": 1},
    "unit": "none", "caption": "stock00to99", "precision": 0,
    "captions": {"0": "00", "50": "50", "100": "99", "default": "50"},  // what the header prints, or null. On older screens, any of the four can be null
    "moves": "what changes in the picture",     // or null
    "score": 5,                                 // how much it changes the sound, 1..5, or null
    "changedPct": 6.1,                          // % of the screen that changes 0 → 100, or null
    "floorPct": 2.5,                            // the least allowed for that score, or null
    "frames": {"0": "images/harp/c1-000.webp", "50": "…", "100": "…"}   // or null
  }],
  "presets": {"Name": {"pluck": 0.5}},
  "definition": {},                             // definition.json as it is, or null
  "machine": {},                                // machine.json as it is, or null
  "images": {
    "thumbnail": "…", "rest": "…",
    "playing": "…",                             // or null
    "sheet": "…",                               // every frame on one sheet, or null
    "svg": "images/harp/rest.svg"               // or null
  },
  "checks": {                                   // concepts only, otherwise null
    "lintErrors": 0, "lintWarnings": 0,
    "noteChangedPct": 4.2, "noteFloorPct": 2.0,
    "shapes": 71, "shapesMoving": 40, "shapesChangingOutline": 31,
    "problems": []                              // checks it didn't pass, in plain text
  },
  "passes": [],                                 // below
  "documents": [{"title": "Brief", "source": "screens/drill/brief.md", "text": "…markdown…"}]
}
```

## Passes

Each pass is five variants and what the owner decided about them. I keep the reasons word for word, including the rejections, because they explain more than the drawings do.

```jsonc
{
  "id": "drill/02-subject", "machine": "drill", "number": 2,
  "kind": "subject",                            // subject | frames | revision
  "category": "engine",
  "state": "selected",                          // selected | rejected | ready_for_pick | open | needs_revision
  "created": "2026-11-06T08:11:59",
  "focus": "what the pass was asked for",       // or null
  "decision": {                                 // null until someone decides
    "result": "selected",                       // or "rejected"
    "variant": "v3",                            // null for a rejection
    "reason": "…", "by": "…", "at": "2026-11-06T12:27:43"
  },
  "variants": [{
    "variant": "v3", "picked": true,
    "subject": "…", "direction": "…", "style": "edge-lit silhouette",
    "controls": ["ratio: the crank's throw …"],
    "reference": "…", "risks": "…",
    "thumbnail": "…", "image": "…"              // or null
  }]
}
```

`passes.json` is `{version, count, passes: [...]}` with the same records, except each variant only has `variant`, `picked`, `style`, `subject` and `thumbnail`.

## Text

`patterns.json` and `guidelines.json` are `{version, count, sections: [...]}`. A section is `{id, title, level, text, document, source, anchor, parents}`. `source` is the path in the repo, `anchor` is GitHub's anchor for the heading, and `parents` lists the headings above it.

## search.json

```jsonc
{"version": 1, "count": 700, "entries": [
  {"id": "machine:harp", "type": "machine", "title": "Harp", "text": "…", "tags": ["engine", "concept"],
   "category": "engine", "url": "machines/harp.json", "thumbnail": "images/harp/thumb.webp"}
]}
```

`type` is `machine`, `pass`, `variant`, `pattern` or `guideline`. Text is plain, with the markdown taken out, and long sections are cut; `url` has the full version. For a section it's `patterns.json#<id>`, for a pass `machines/<id>.json#<pass>`. Variants of one pass are separate entries, so a search lands on a drawing. Lowercase it, split the query into words, count the hits, and it's good enough; there's no stemming or scoring in the file.
