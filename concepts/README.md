# Concepts

Fifty OP-XY machines that don't exist yet, one drawing each. I wanted a good volume of starting points that already follow the rules in `opxy/`: one subject, grey line art, every control visible in the picture, names and values in the header only.

**What they aren't.** My normal pass draws five variants of a machine and I pick one. Nobody did that here. These are drawings and their definitions. There's no DSP, and the `resources` sizes are placeholders. Each record says so in its `status`. If you want to build one, treat it as the brief and start at phase 2 of `opxy/protocol.md`.

## How it's put together

| | |
| --- | --- |
| `draw/kit.py` | shapes the device can draw: closed outlines, 64 points at most, explicit paint |
| `draw/*.py` | one function per machine, `name(k, v, n)`: a kit, four knob positions 0 to 1, and 1 while a note is held |
| `specs/*.py` | the words and the controls: what each one is called, its range, and how much it changes the sound (1 to 5) |
| `caption.py` | the header text, worked out from the mapping the way open-xy does it |
| `build.py` | draws everything, checks it, writes `machines/` |
| `machines/<id>/` | generated; change the drawing or the spec and build again |

Each `machines/<id>/` has `definition.json` and `machine.json` for open-xy, `frames/` (rest, playing, and every control at 0, 50 and 100), `rest.webp` and `sheet.webp` at 2x, `concept.json` with the measurements, and a `bench.py` so you can turn the knobs.

Drums are `synth` in `machine.json`, not `drum`: a kit in open-xy needs eight controls and at least two models, and these are single voices. Sequencers and functions are `controller`. The sizes under `resources` are placeholders that pass the validator, so don't read them as a budget.

The SVGs are packed tight, because there are 700 of them: path points are steps from the one before, to a tenth of a pixel, and points you couldn't see go are left out. They're still one closed subpath of straight lines each, which is what the device takes.

## Building

```sh
python3 concepts/build.py                # all of them
python3 concepts/build.py --only harp    # one, without comparing it to the rest
```

It needs an SVG renderer (see the repo's README) and Pillow, for the WebP files. If `OPEN_XY` points at an open-xy checkout, or there's one next to this repo, every definition goes through its validator and my captions are compared with its own.

The build fails when:

- a frame has a lint error
- a control changes less of the screen than its score asks for (0.5 % for a 1, up to 2.5 % for a 5), or nearly all of the change is in one half of the knob
- a held note changes less than 2 %
- a value in the header is longer than five characters
- two machines' rest frames differ on less than 4 % of the body

The folders are still written, and what failed is listed in `concept.json` under `checks.problems`. The fix is to make the drawing move more. Lowering the score would pass too, but the score is about the sound, so that's cheating.

The shape counts compare frames without tracking shapes by name: "moving" means no identical shape is in the other frame, and "changing outline" means no moved, turned or scaled copy is either. Use them to spot the expensive drawings. They aren't a node count.

## Adding one

Write the function in `draw/`, add a spec with the same id and four controls whose ids are the keys the function reads, put the most played one first, and build. Look at `sheet.webp`, and at the frames at 1:1, because the checks only count pixels.
