# Categories

Every machine I design for falls into one category, and the category is the first filter on which patterns are worth trying. A drum voice and a step sequencer have almost nothing in common on screen: one is an object you hit, the other is state over time. Sorting by category up front keeps me from proposing an orrery for a reverb.

The machine-readable version is `catalog.json`. The MCP server reads it (`opxy_patterns` filters by category, `design_pass_start` draws its five directions from it), so when I change a row here I change it there too.

## The categories

| Category | SDK `kind` | What it is | What its screen usually shows |
| --- | --- | --- | --- |
| **engine** | `synth` | A voice that makes the sound: oscillators, folders, filters, physical models | The mechanism or the signal path, reshaped by each control |
| **drum** | `drum` (a kit), or `synth` / `sample` for one voice | A percussion voice or kit | The instrument itself, because the player already knows its parts by sight |
| **sampler** | `sample` | Plays, slices or granulates recorded audio | The material (stack of slices, grain field) and where playback sits in it, drawn from the sample overview |
| **effect** | `effect` | Processes another track's audio | What happens to the signal on its way through: taps, a space, a transfer curve |
| **player** | `player` | Turns the notes played on its track into other notes | The rule that picks notes, drawn as something with the same shape |
| **sequencer** | `controller` (or `player`, when it only drives its own track) | Step, pattern or multi-page sequencing | A sequence over time, with history visible without a list |
| **function** | `controller` | Keys are functions acting on a target track | The target being acted on, not a panel of function cells |

What each one gets to draw with differs (`constraints.md`, Which machines draw a screen):

- **engine** and **drum** voices built as synths draw their engine page. A **drum kit** (`kind: drum`, always eight controls) also gets the selected key's model, pan and level, its choices and the Shift state, and separately the last pad played. So the screen can show which drum the encoders are editing, and hit the drum that actually sounded.
- An **effect** draws its own send page, with an optional shift row of modes. It gets no notes, so the page moves when a control turns, or with the sound if the effect publishes its own audio. The browser preview plays it beside a synth (`constraints.md`), so I can judge the motion before a device is in hand.
- A **sampler** (a sample engine forking the stock sampler) draws over the sampler's page. It gets a 96-bin overview of the sample, the outer markers and whether a sample is loaded, so the sample itself is the obvious subject. It takes over the sampler page's encoders, so stock's start, end, loop and gain are gone from that page unless `stockShift` hands them back on Shift + encoder. If trimming matters and the engine doesn't hand it back, two of its own controls have to be start and end, and the screen shows them on the overview. This is the one kind with no browser preview, so it's stills and then a device.

- A **player** is its own SDK kind now and draws its own page with `PlayerScreenInput`, the same frame rules as a synth's. It sits on an instrument track in front of the track's sound, and its `display` reads the player's own state, so the drawing can show the rule working and not just the notes coming out. Four controls keep the stock header; five to eight are two pages it draws itself. Its Shift choices get no header captions, so the page names them.

`sequencer` and `function` machines that reach across tracks are `kind: controller`. They run on aux track 12, CV's track, which the SDK keeps silent, and steer the instrument tracks from there. There's one per pattern, chosen with Shift + M1 on track 12, and its page is on M1. Two things shape its screen. The page's controls are the machine's own, sequenced and locked like any track's. And mute is its bypass, so the page has to show when it's muted (`ux.md`, Aux tracks); the control code sees `isMuted()` and passes it to the display in its sixteen `overlay.display()` words.

On SDK 1 a controller was a `synth` with `resources.trackControl`, and before players could draw (SDK 1.26) that was also the only way to give a player a picture. That's why the player screens in `screens/` say `synth`. They still build as they are. A new one starts as `player`, or as `controller` if it steers other tracks. P12–P14 were designed before any of this existed, so their handoffs still say "no SDK kind"; that's out of date.

The SDK `kind` and the category aren't the same thing. `kind` is the contract with open-xy (it decides the control counts and resources `lint_definition.py` checks); the category is a design decision about what the screen is of. Theseus is `kind: synth`, category `drum`.

## Which patterns fit

My reading of where each pattern has worked or should work. `*` means it's a layout discipline that applies on top of any subject.

| Pattern | engine | drum | sampler | effect | player | sequencer | function |
| --- | --- | --- | --- | --- | --- | --- | --- |
| P1 Section drawing | ● | ● | | ● | | | |
| P2 Diagram + trace | ● | | | ● | | | |
| P3 Trace as subject | ● | | | ● | | | |
| P4 Stack in depth | ● | | ● | ● | | | |
| P5 Field and figure | ● | | ● | | ● | | |
| P6 Figures (caution) | ● | ● | | | | | |
| P9 One-bit ink (caution) | ● | | | | | | |
| P10 Voice field | ● | | | ● | | | |
| P11 Instrument stack | | ● | | | | | |
| P12 Orrery | | | | | ● | ● | |
| P13 Capture | | | | | ● | | ● |
| P14 Loom | | | | | ● | ● | ● |
| P15 Cell field | ● | | ● | ● | | | |
| P7 Column affinity, P8 Headers | * | * | * | * | * | * | * |

A pattern outside its column isn't banned, it just has to earn it in the subject pass: the candidate says why this machine is the exception.

## Where the category is recorded

- `screens/<id>/brief.md`: the **Category** row in intake, next to the SDK kind.
- `library/README.md`: the Category column.
- `catalog.json`: `library.<entry>.category`, so the server can answer "show me every audited drum screen".

## Adding a category

Only when a machine doesn't fit any row above, and only through training mode (`training/README.md`): the proposal adds the row here, the entry in `catalog.json`, and says which patterns fit it. A new category with no fitting pattern is a sign the first machine in it needs a new pattern too.
