# Constraints

The hard numbers I design against. Every line points at its source so I can re-check it when the SDK moves. If this file and open-xy disagree, open-xy is right and this file is stale.

Sources, pinned to what I read on 2027-01-01 (open-xy `staging` 85c637cb, version 0.9.8):

- **[display]** open-xy `docs/display.md`
- **[ux]** open-xy `docs/ux.md`
- **[params]** open-xy `docs/parameters.md` (the definition, captions, pages and resources; most of this used to be in `docs/api.md`)
- **[effect]**, **[sample]**, **[drum]**, **[player]**, **[synth]**, **[aux]** open-xy `docs/machines/` `effect.md`, `sample-engine.md`, `drum.md`, `player.md`, `synth.md`, `track-control.md`
- **[rules]** open-xy `docs/rules.md`; **[features]** `docs/features.md`; **[preview]** `docs/preview.md`; **[migrate]** `docs/migration/v1-to-v2.md`
- **[abi]** open-xy `docs/abi-1.2.1.md`, for the few things only the firmware notes say
- **[tmpl]** open-xy `sdk/platform/opxy-1.2.1/display/screen.svg`
- **[te]** teenage.engineering/products/op-xy
- **[house]** my own rule, for this repo's identity; open-xy doesn't require it

## SDK 2, and machines still on SDK 1

New machines use SDK 2: `"sdk": "^2.0"` in `machine.json` and `"schema": 2` in `definition.json`. They're two separate switches ([params]). `schema` in the definition picks how controls are written down; `sdk` picks the C++ callbacks. `machine.json` keeps its own `"schema": 1`.

**If a machine is on SDK 1**, leave it there until someone wants to move it: both kinds build into one image. Its definition is schema 1 (`"display": "percent"` and friends instead of `unit` and `caption`), and its `sdk` is a plain number that has to be high enough for what it uses. The ones I hit: eight-parameter pages and > 4 texts 1.3, 5–7 parameters 1.4, a grayscale variant 1.5, an effect's own page, its shift row and > 16 texts 1.7, a sample engine's or kit's own screen and > 256 nodes 1.8, track control on aux track 12 (a `synth` there, not a `controller`) 1.9, `stockShift` and `amp` 1.10, a synth's Shift row 1.13, a player's pages and shift row 1.16, extended drawing 1.20, a player's own page 1.26, audio, glyph and level keys 1.27, extended drawing on a kit or player 1.28. `lint_definition.py` checks those. An SDK 2 machine has all of it, apart from the experimental features it has to opt into (Definition, below). Moving one over is `sdk.py migrate`, and saved slots, ids and choice order must not change ([migrate]).

## Canvas

| Rule | Value | Source |
| --- | --- | --- |
| Drawable screen | **480 × 220 px**, black | [tmpl], [ux] |
| Panel spec | TE lists the panel as 480 × 222. I design to the SDK's 220 because that's what machines draw into. | [te] |
| Stock header | y 0–20: a stepped grey bar, eight 60 × 20 steps; four titles (10 px) over four values (20 px) | [tmpl] |
| Machine artwork | Starts below y = 20. Covering the top 20 px hides the stock header (then I draw my own). | [display] |
| Two-page header | Occupies y 0–38. Keep other artwork below ~38. | [ux] |
| Shift in the header | Shift **replaces** the header's contents: while Shift is held, the four slots show the Shift controls of the page the encoders are on (entries `4 × line` to `4 × line + 3`), titles and values, in the same single-row layout; release puts the page back. No second row and no sub-header on the page. With four controls `ParameterHeader` does this by itself when it's given the synth's Shift row. With two pages it stacks both Shift rows instead; that's an override a person sets per harness (`OPXY_SHIFT_HEADER=stack`), never from a conversation. Check `shift_policy`. On device, for two pages: don't pass the row to `ParameterHeader`; while `isShiftHeld()`, draw that page's Shift titles and values in place of your own. Either way Shift changes only the header's texts and bars, in one frame; nothing below the header moves | [display], [ux], [house] |
| Drum kit held-pad strip | Holding a pad (without Shift) for 0.3 s slides stock's strip up from the bottom edge naming scramble, copy, paste and reset; it covers the bottom of the kit's art until the pad is let go, and the display gets no input for it. Keep a kit's essential art out of the bottom band | [drum], [abi] |
| Control columns | Four, 120 px wide. Titles at x `5 + 120i`, values at x `65 + 120i`. | [ux] |
| Coordinate range | Nodes/texts may sit at x −64..640, y −64..320 (Q10). Hidden parks at (640, 320). | [display] |

## Colour

Grey is the default here, on purpose. The OP-XY's own screens are grey, and the point of this repo is that a machine looks like part of that instrument; open-xy's own first principle now says the same ("a machine should feel as if the OP-XY made it: its type, its greys, its motion and its page conventions", ux.md, Principles). open-xy itself now allows colour (optional guidance in [ux], and a developer-authored grayscale variant or automatic conversion in [display]), so colour is a legal choice; it's just not the default. Colour is an **override**, and it lives in the harness's MCP config, not in a conversation: the server only accepts colour when its config sets `OPXY_COLOUR=allow` (`python3 mcp/setup.py <client> --colour`). Each harness (Claude Code, Claude Desktop, Codex, LM Studio, Ollama) opts in separately, so a person decides it once, in a file, and no agent can switch it on by asking. The repo's own `.mcp.json` leaves it off.

| Rule | Value | Source |
| --- | --- | --- |
| Default palette | Grey only. Up to 16 palette entries per machine. | [house], [display] |
| Colour override | Off unless the harness's MCP config sets `OPXY_COLOUR=allow`. Then frames may use colour (`lint_frame.py --colour`), and the brief records why this machine uses it | [house] |
| Colour needs a grayscale design | With the override, the machine also ships `panel.grayscale.svg.fragment` (`"graphics": {"grayscale": …}`, a `machine.json` entry), designed as carefully as the colour one, never left to automatic conversion. Same bound IDs, element types, origins, fill-vs-none and outline topology; every paint grey | [house], [display] |
| Colour roles | Two to four accent hues, each with a role (an oscillator, a parameter group, a signal path), kept the same across pages, presets and animation; a role table in the brief: role, colour, its grey, and one more cue that isn't colour | [ux] |
| Colour is never the only cue | The grayscale version must read on its own, so every hue difference also has a shape, label, position or outline difference | [ux] |
| Red | Stock uses bright red for recording and parameter locks. I never use red in machine art, colour override or not, so red keeps its meaning. | [te], [house] |
| Header greys | Bar steps `#000000 #323232 #4B4B4B #646464 #7D7D7D #969696 #AFAFAF #CDCDCD` | [tmpl] |
| Header text | `#CBCBCB` on the dark half, `#000000` on the light half | [tmpl], [ux] |
| Inactive page row | Titles `#5A5A5A`, values `#707070` | [ux] |
| Meaning of grey | Grey is inactive, bright is active | [ux] |

## Type

| Rule | Value | Source |
| --- | --- | --- |
| Device font | Univers Next Pro Light (`font-family="UniversNextPro-Light"`) | [ux], [tmpl] |
| Header sizes | Titles 10 px; values 20 px edited, 13 px inactive | [ux] |
| Minimum | Nothing under ~8 px | [ux] |
| Labels | One or two words, ≤ 8 characters, lower case | [ux] |
| Header values | The default caption, `stock00to99`, always prints two digits, `00` to `99`, so a control at full reads `99`, not `100`. Use a real unit when it tells the musician more. ≤ ~5 characters: a 20 px value has ~53 px before the next column; `5.5mm` needs 64. The buffer keeps 7 characters and drops the rest. Measure in the device font, don't count characters. | [ux], [params] |
| Text slots | 0–32, ≤ 23 characters each | [display] |
| Header text override | `header[i]` replaces the stock value at position `i` (≤ ~5 characters); an empty string keeps the stock value. Hosts without the synth template bind text leaves named `<prefix>_header_value_0..3` (and optional `_header_title_0..3`) the same way | [display] |
| Text at rest | A layout must read at unit scale; scaling text is momentary decoration | [ux] |

## Frame budget (what `definition.json` declares)

| Field | Limit | Source |
| --- | --- | --- |
| `paths` (mutable outlines) | 0–4; they are nodes `0..paths-1` | [display] |
| `points` per outline | 2–64 | [display] |
| `nodes` | 1..512, and at least `paths` | [display] |
| `texts` | 0..32. The two-page header takes 16 of them, and eight nodes | [display] |
| `palette` | 1–16 | [display] |
| Node scale | Uniform only, positive, ≤ 2 | [display] |
| Node turn | Unit vector; `sweep(value, half)` up to ±1800 tenths of a degree | [display] |
| Redraw | ~**20 changed nodes per frame** on average while notes sound (release tails included), low peak, at every setting including the heaviest; **zero at rest**. Rest starts when the last note's animation has finished, not at the note-off: motion can fade out with the note (the held count reaching zero begins its release; a synth can pace it from `ampEnvelope()`'s release), as long as it reaches a still frame and stops changing nodes. open-xy's CPU profiling leaves graphics out, so this cost only shows on the device | [ux], [house] |
| Path keys | Change a path's `key` only when its points change. A key that includes time redraws the whole path every frame. | [display], [ux] |
| Moving fills | Expensive. Allowed where they earn it; check heavy ones on the device. | [ux] |

### Extended drawing

A display that declares any extended key, even as 0, or more than 4 paths or 64 points, is *extended*: it uses `draw::ExtendedFrame` and a separate renderer. A display that declares none keeps the plain limits above, its renderer and its generated code exactly as before. Synths, controllers, effects, drum kits and players can use it; a sample engine's screen can't. `lint_definition.py` checks the combinations, and `lint_frame.py --extended`, or a `--definition` that declares extended keys, lints frames against these limits.

| Key | What it allows | Source |
| --- | --- | --- |
| `paths`, `points` | Up to 32 mutable outlines and up to 256 points per path, but **256 coordinate pairs in all**: `paths × points ≤ 256`. So 4 outlines of 64, 8 of 32, or 32 of 8, never 32 of 256 | [display] |
| `affine: 1` | Full 2D affine node transforms; path coordinates reach ±8192 px; `palette` may be 0. Still flat: an affine node skews and scales in the screen's plane, it doesn't turn a 3D shape | [display] |
| `fullCanvas: 1` | The machine owns all 480 × 220: the SDK header is left out. Control values still arrive in the input, and ux.md's rule still holds, so the machine shows each value itself. A drum kit's header comes back over the drawing only while Shift is held | [display], [ux] |
| `rgba: 1` | Per-node 32-bit colour; needs `affine` and `palette: 0`. Colour rules still apply (`OPXY_COLOUR`) | [display] |
| `cubic: 1`; `openPaths`, `segmentPaths` | One cubic Bézier per path, four points each; open polylines or separate segments. One or the other, not both on a path | [display] |
| `quadratic: 1` with `commands` | Line-and-quadratic paths that change each frame: `affine`, `points: 0`, 2..128 commands. Each command costs two of the 256 pairs | [display] |
| `countedPaths: 1` | Paths with a varying active point count; needs `affine`. Its own budget instead of the 256 pairs: `paths × (8 + 8 × points) ≤ 2816` bytes | [display] |
| `glyphs`, `glyphDefinitions`, `glyphStart` | Outlines chosen per frame from the machine's own artwork; needs `affine` and two nodes a glyph. On SDK 2 kits and players have them too | [display] |
| `encoderActivity: 1` | Which physical encoders were touched this frame (`input.encoders`); check `available` first. A player's browser preview shows none | [display], [preview] |
| `audioTransport: 1` + `audioWords` 1..256 + `audioMode` | The machine's own audio, published from `render` or `process` as words its screen reads in `input.audio.words`. Synth and effect only. An empty span means no new data, not silence. The browser preview carries an effect's own snapshots too; audio resets and a track stage's words are device only | [display], [preview] |
| `outputLevels: 1` | Stock's output and input level words, raw Q31, read only. Synth and effect only; an effect's preview has none | [display] |

Extended limits widen what's buildable, not what belongs. A screen still answers to the redraw budget, the line weights and the OP-XY's calm; 256 points shared between the outlines is room for one subject drawn well, not for more subjects.

## Drawing on the device (preview won't show these)

| Rule | Value | Source |
| --- | --- | --- |
| Outlines enclose area | A line is a thin closed ribbon, never a stroke traced out and back | [display] |
| Near-reversal | Treat a turn within ~2.5° of straight back as a fault; give sharp tips a small flat end | [display] |
| Point spacing | Neighbouring points ≥ 1/8 px apart (both edges of a ribbon too) | [display] |
| Closing edge | Last→first edge ≥ 1/4 px; start the outline where both edges are long | [display] |
| Fills | Only elements authored with a fill ever fill; paint recolours a fill but never adds or removes one. A mutable outline authored `fill="none"` draws hollow; one authored with an explicit `#RRGGBB` fill stays filled, and may only have one when its geometry encloses area | [display] |
| Subpaths | Every `path`, bound or not: one subpath, ≤ 64 points | [display] |
| Touching parts | Parts that meet share one outline or the same pivot/transform | [display] |
| Bound path shape | Exactly `M`, `points − 1` × `L`, `Z`; `fill="none"`, or an explicit `#RRGGBB` fill when the outline encloses area (Fills, above); every point distinct; every mutable outline in a frame has the same point count | [display] |
| Bound transforms | `matrix(1 0 0 1 x y)` or none | [display] |
| Mutable outline extent | Points within ±64 px of the node's origin (place the node, author points relative to it) | [display] |
| Numbers | ≤ 4 fractional digits, no exponent notation | [display] |
| Paint | Explicit fill and stroke on every leaf; no group style inheritance, no browser-only features | [display] |
| IDs | `<prefix>_node_<i>`, `<prefix>_text_<i>`, `<prefix>_palette_<i>` (palette entries parked off screen) | [display] |

## Legibility at 1:1

| Rule | Value | Source |
| --- | --- | --- |
| Judge size | Look at every frame at 480 × 220, not enlarged | [ux] (review at native size) |
| Small parts | Avoid parts under ~3–4 px | [ux] |
| Hatching | Avoid lines closer than ~3 px | [ux] |
| Grey-only differences | Don't show a difference only with a slightly dimmer grey | [ux] |

## Perceptible change

This one is mine, not open-xy's. open-xy's ux.md asks that a control visibly change the screen and says "too subtle reads as broken", but gives no number. These floors make it testable. They live in `tokens.json` → `perceptibility`, and `tools/perceptibility.py` measures them on 1:1 renders.

| Rule | Value |
| --- | --- |
| What counts as changed | A pixel in the body (below the header) whose brightness moves by ≥ 24/255, about one stock grey step |
| Area changed, 0 → 100, by audible score | score 1: 0.5 % · 2: 0.8 % · 3: 1.2 % · 4: 1.6 % · 5: 2.5 % of the body (the body is ~87,000 px, so 2.5 % is ~2,200 px) |
| Each half (0 → 50, 50 → 100) | ≥ 40 % of the full-range floor, so a control doesn't do all its work at one end |
| Spread of the change | Its bounding box spans ≥ 40 px, so a big change in one tiny spot doesn't pass |
| Note response (rest → playing) | ≥ 2 % of the body, spanning ≥ 40 px |

Design-time floors per channel, the travel a control needs before it has a chance of passing:

| Channel | Floor over the full range |
| --- | --- |
| Position | ≥ 24 px |
| Rotation | ≥ 30° |
| Scale | ≥ 1.6× |
| Shade | ≥ 3 grey steps, and never alone |
| Count | ≥ 12 items, or doubling |
| Shape | some point moves ≥ 16 px |
| Note flare | ≥ 1.4× scale or ≥ 2 grey steps on top of a position or scale change |

## Motion

| Rule | Value | Source |
| --- | --- | --- |
| Idle | Still. Motion answers a note, press or turn. | [ux] |
| Ease | Exponential ease-out, settles in 0.15–0.2 s | [ux] |
| Reduced motion / track change | Jump to the end state | [ux] |
| Note animation | Start on `noteStarted()`, animate while notes are held, then release; a fixed-length animation stops while a long note still sounds | [display], [house] |
| Note serial | Counts per track, not per key; several note starts between frames can merge into one. Where keys play different sounds, as a drum kit's do, an animation started by the serial alone also plays for keys that weren't hit. A kit has the answer: `triggerKey()`, `triggerModel()` and `triggerControls()` describe the pad that was actually played, whichever one is selected | [display] |
| Held notes | `heldNotes()` can be absent, and absent isn't zero: a known zero means nothing is held, an absent count says nothing about release. Animate for as long as notes are held, then release | [display], [ux] |
| Amp envelope | `ampEnvelope()`, on a synth's, sample engine's or player's own screen, holds the envelope page's attack, decay, sustain and release as control positions (Q31), not times. Release runs the other way (larger is shorter). It's a per-frame snapshot of what the envelope page shows, not a voice's envelope. It can be absent: don't animate from an unknown one. An effect's preview gives zeros. A drum kit's voices ignore the track's envelope unless the kit declares `trackEnvelope`, so a kit's screen normally doesn't follow it | [display], [drum], [abi] |
| Note activity | `heldNotes()`, `noteStarted()` and `noteSerial()` follow stock's note gate, not the sound: no promise the sound has ended at a note-off. The first frame after a reset or track change sets a baseline and emits no events | [display] |
| Display reset | `display_reset` runs when the page is selected and when its track changes, so a short entrance animation there is allowed; continuing on the same page and track doesn't reset | [display] |
| Parameter reset | The optional `display_parameter_reset(state, slot)` runs when the host resets one parameter, so that control can ease back to its default without resetting the whole display | `opxy/ui/Drawing.hpp` |
| No on/off controls | Every control eases through its range visually; none is only an on/off change in the drawing | [ux] |

## Which machines draw a screen

Each kind's `display` callback borrows its own input type. They share `track()`, `elapsed()`, `reducedMotion()`, `shown(i)`, `position(i)`, `normalized(id)`, `line()`, `isShiftHeld()` and `choice(i)` ([display]). `shown(i)` is which parameter encoder `i` has now, `position(i)` its value, and a slot is where it's saved; on page 2 those aren't the same number.

| Kind | Where its screen is | Input | What it gets, and what to watch | Source |
| --- | --- | --- | --- | --- |
| `synth` | Its engine page | `SynthScreenInput` | Notes, amp envelope, the Shift row, and its own audio when extended | [display], [synth] |
| `drum` | The kit's engine page | `KitScreenInput` | The selected key's `model()`, `pan()`, `level()` and `pad(i)`, plus the last played pad (`triggerKey()`), which is a separate thing: you can edit the kick while the hat plays. Eight controls, paged by the kit itself when the model uses the last four; no `press` in the definition | [display], [drum], [ux] |
| `sample` | Over the sampler's page, when it forks the sampler (`"base": "sampler"`) | `SampleScreenInput` | `sampleOverview()`: 96 min/max bins over the whole sample, the outer markers, reverse, gain, and `assigned`/`loaded` states (say how to load one when nothing's assigned; show nothing stale while it loads). The screen takes over the sampler page's encoders, so stock's start, end, loop and gain are gone from that page unless `stockShift` hands them back on Shift + encoder; otherwise they need the engine's own controls. Plain drawing only, and no browser preview | [sample], [display], [preview] |
| `effect` | Its send page (replaces stock's FX page on M1 of the send) | `EffectScreenInput` | All eight controls, which send it's on (14 or 15), and its shift row. No notes: it moves when a control turns, or with the sound if it publishes its own audio (Extended drawing). It **does** have a browser preview now, beside a synth: `sdk.py preview --machine <effect>`, then `serve_harness.py --preview <synth> --effect <effect>` with the screen switched to Send. Output levels and audio resets still need a device | [effect], [preview] |
| `player` | Its own page, when it declares `resources.display` | `PlayerScreenInput` | Draws like a synth, and its `display` also gets the player's own `State` and `Controls` (Shift values and turns come from there). Notes, held count and amp envelope are its track's. One page keeps the stock header; a paged one draws the two-page header itself; `fullCanvas` has none. Without `resources.display` it has the 24-dot page, which binds no artwork of mine. The builder previews the page silently. open-xy hasn't run a drawn player page on a device yet, so it's **pending device** whatever the preview shows | [player], [preview] |
| `controller` | M1 of aux track 12 (CV's track, kept silent), chosen with Shift + M1 | `SynthScreenInput` | For a machine that steers other tracks: a sequencer or function track. Same drawing as a synth, no audio words. Sixteen words a tick come from its control code (`overlay.display()`, read with `from_control`), always 0 in the browser preview. M2/M3 come to it as actions; M4 is the shared LFO only with `sharedLfo`. Show when the track is muted: mute is its bypass, and the control sees `isMuted()` and passes it on | [aux], [ux] |

Player or controller? A `player` sits on an instrument track and turns the notes played there into other notes. A `controller` sits on aux track 12 and reaches across tracks. If the machine only changes what its own track plays, it's a player, and since it draws its own page there's no longer a reason to dress it up as a track-control synth.

## Definition (`definition.json`, schema 2)

`python3 opxy/tools/lint_definition.py` reads schema 2 and schema 1, and takes the kind from `machine.json`.

| Rule | Value | Source |
| --- | --- | --- |
| Top-level fields | `schema` (2), `id`, `name`, `parameters`, `presets`, `resources`; optional `press`, `shift`, `layout`, `hidePages`, `savedOrder`, `description`, `$schema`, and for a kit `models` and `drumDefaults` | [params] |
| `id` | Lowercase letter then letters/digits/_, ≤ 15, and not a name the OP-XY uses already (`prism`, `tape`, `filter`, `kick`, `keys`…) or a C++ keyword. Presets store it, so it never changes once published | [rules] |
| Parameter count | Synth and controller 4–8; drum kit exactly 8; sample and effect 1–8; player 4, or 5–8 paged | [params] |
| Parameter fields | `id`, `label`, `default`, `mapping`; optional `slot`, `unit`, `caption`, `precision`, `sign`, `steps`, `description`; `control` 0..3 on an alternate (index ≥ 4) of a synth, kit or effect. No `display`: that's schema 1 | [params] |
| `slot` | The saved position. It must equal the array index, so it's a label on a fact, not a way to move a control. Shift controls take slots 8–15 | [params] |
| Labels | ≤ 8 letters, digits or spaces; shown lower case | [params] |
| Values | Defaults and preset values in [0, 1]; presets hold exactly the declared controls (a synth's Shift row is optional in one), ≤ 64 presets. Players have no instrument presets | [params], [player] |
| Mappings | `linear` (increasing), `anchors` (3–256 increasing), `power` (exponent ≠ 1), `exponential` (0 < min ≤ max), `enum` (2–256 choices, labels ≤ 15 characters) | [params] |
| Enum choices | `{"id": "slow", "label": "Slow"}`. The id is what's saved, so the label can be reworded later. Plain strings still work, but then the text is the saved identity | [params] |
| `steps` | 2–255 encoder positions for a numeric main control on a synth, kit, effect or player. An enum counts its own | [params] |
| `layout` | Optional `pages` and `shift`, one or two rows of up to four ids, `null` for a gap: `[["a","b","c","d"],["drive",null,"mix"]]`. It only chooses which encoder a second-page control sits under; the first four and the Shift row stay in saved order | [params] |
| Two pages | `"press": "page"`: synth, controller, effect or player, 5–8 parameters, ≤ 1 alternate per position. A player with more than four has to. A kit never declares it. `"press": "click"` is a one-page player that takes encoder clicks itself | [params], [player] |
| Synth Shift row | `shift`: 1–8 controls, entry `i` under page `i / 4`'s encoder `i % 4`; amounts or enums of ≤ 128 choices, no divisions. Needs four controls, or two pages for entries 5–8. Presets and step locks keep them. Keep what's played on the pages and what's set less often on the row. In the header, Shift replaces (see Shift in the header). Not on a controller | [synth], [ux] |
| Effect shift row | 1–4 enum controls chosen with Shift + encoders; all choices together ≤ 1,048,576 combinations; with a shift row, Shift no longer gives fine steps | [effect] |
| Player Shift layer | 1–4 enums of 2–255 choices, or up to 8 on a paged player. No Shift captions in the header, so the player's page names the row's choices itself: the one place a page carries text the header doesn't. A press with Shift held doesn't switch the page, and the values aren't saved with the project unless a one-page player declares `saveShift` | [player], [ux] |
| Experimental features | `hidePages`, a kit's `ampEnvelope`, `romFloat`, `globalState`, `heldRootUpdates`, a player's timed `step` and a voice's `settled` also need their name in `machine.json`'s `"experimental"` list | [features] |
| Voice capacity | 1–256; 8 covers one track (stock plays ≤ 8 notes per track). A sample engine needs 27 or more | [params] |
| Saved sounds | Parameter order, Shift order, choice ids and mappings are what saved sounds rest on; a new slot at 0 must sound as before. `savedOrder` records them: fix the definition when it disagrees, never the record | [params], [migrate] |

### Captions

What the header prints comes from `caption`, `unit`, `precision` and `sign` ([params]). `ParameterHeader` draws it, and the browser shows the same string, so a frame's header text should be exactly what the definition would print.

| `caption` | For | Prints |
| --- | --- | --- |
| `stock00to99` | Any number (the default) | `00` to `99`, the position, never the mapped value |
| `value` | Any number | The mapped value, no suffix: `+3.5`, `440` |
| `valueWithUnit` | Any number | The same with its suffix: `440 Hz`, `-6 dB`, `+3 st`, `80%`, `100 ms`, `+5c`, `2.0:1`, `120 BPM` |
| `enumLabel` | An enum (its default) | The choice's label |
| `division` | Linear 0..1, no unit | `1/32` to `1/2` in eight steps. The dotted ones are spelled out (`1/16 dotted`), which is more than `ParameterHeader` keeps, so draw your own short form with `setCaption` |
| `custom` | Anything | Nothing: the machine writes its own with `setCaption` |

`unit` is one of `none`, `hz`, `ms`, `s`, `db`, `cents`, `semitones`, `percent`, `ratio`, `bpm`. `precision` is 0–4 decimals. `"sign": "always"` prints the plus too, which is what a control with a middle wants. `percent` is a fraction times 100, so map it 0..1, not 0..100.

The suffix costs width, and there isn't much: `+12.0 st` is eight characters and the header keeps seven. So I use `valueWithUnit` when the longest string stays around five (`80%`, `+5c`, `9 ms`) and `value` when it doesn't, with a label that makes the unit obvious.

## Controls

| Rule | Value | Source |
| --- | --- | --- |
| Direction | Clockwise makes the shown number rise; name the control for what rises | [ux] |
| Count | ≤ 4 uses the stock header; 5–8 uses two pages (`"press": "page"`) via `opxy/ui/ParameterHeader.hpp` (a player on the dot page gets its two-page header from the SDK; one that draws its own page draws it); more than 8 on a synth goes on a Shift row | [ux], [player] |
| Scope | The engine page holds the sound's own parameters, not another envelope/LFO/mod amount | [ux] |
