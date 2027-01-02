"""Specs for the players, sequencers and functions drawn in concepts/draw/players.py."""


def amount():
    return dict(kind="linear", minimum=0, maximum=1)


def whole(lo, hi):
    return dict(kind="linear", minimum=lo, maximum=hi)


# Slow to fast, so turning up means more repeats. A dot after the number is a dotted note.
DIVISIONS = dict(kind="enum", labels=[dict(id=i, label=t) for i, t in (
    ("half", "1/2"), ("quarter", "1/4"), ("dotted8", "1/8."), ("eighth", "1/8"), ("dotted16", "1/16."), ("sixteenth", "1/16"),
    ("dotted32", "1/32."), ("thirtySecond", "1/32"))])


def ctl(id, label, default, score, moves, mapping=None, unit="none", caption=None, precision=0):
    """With no mapping it's a plain amount, shown 00 to 99."""
    return dict(id=id, label=label, default=default, mapping=mapping or amount(), unit=unit,
                caption=caption or ("value" if mapping else "stock00to99"), precision=precision, score=score, moves=moves)


SPECS = [
    dict(id="ferris", name="Ferris", category="player",
         concept="Each car is one note of the held chord, and its height on the turning wheel sets its pitch as it passes the start point.",
         sounds="An arpeggio that climbs and falls in a smooth circle instead of a straight up or down run.",
         subject="A ferris wheel on two lattice legs, with a hanging car for every note.",
         style="detailed line art",
         controls=[
             ctl("cars", "Cars", .45, 4, "the number of cars and spokes on the wheel", whole(3, 16)),
             ctl("range", "Range", .85, 5, "the radius of the wheel, in octaves covered", whole(1, 4), precision=1),
             ctl("start", "Start", .45, 3, "the wheel turns, carrying the bright first car round"),
             ctl("gate", "Gate", .6, 4, "the size of every car", whole(0.05, 1), "percent"),
         ]),
    dict(id="domino", name="Domino", category="player",
         concept="A held chord falls like a row of dominoes: each note starts when the tile before it reaches it.",
         sounds="Strummed chords that can rush, drag, swell or fade across their notes.",
         subject="A row of dominoes in perspective, the first few already leaning on the next.",
         style="hidden-line 3D",
         controls=[
             ctl("tiles", "Tiles", .45, 4, "the number of dominoes in the row", whole(4, 15)),
             ctl("gap", "Gap", .55, 5, "the distance between dominoes, which is the time between notes", dict(kind="exponential", minimum=5, maximum=400), "ms"),
             ctl("ease", "Ease", .45, 3, "the tiles bunch up at the far end or at the near end", whole(-99, 99)),
             ctl("ramp", "Ramp", .6, 4, "the tiles grow or shrink along the row, as the velocities do", whole(-99, 99)),
         ]),
    dict(id="juggle", name="Juggle", category="player",
         concept="Each arc is one held note, and every ball that lands in a cup plays it; each arc carries one more ball than the last.",
         sounds="Polyrhythms such as three against four against five, all sharing one bar.",
         subject="Balls travelling along overlapping arcs between two rows of cups.",
         style="single-weight contour",
         controls=[
             ctl("arcs", "Arcs", .45, 5, "the number of arcs and the cups they land in", whole(2, 6)),
             ctl("balls", "Balls", .45, 5, "the number of balls on every arc", whole(1, 5)),
             ctl("height", "Height", .45, 4, "the height of the arcs, which is the time between landings", dict(kind="exponential", minimum=.25, maximum=4), caption="value", precision=2),
             ctl("phase", "Phase", .45, 3, "the balls move along their arcs, each arc by a different amount"),
         ]),
    dict(id="abacus", name="Abacus", category="player",
         concept="One key plays a chord: every rod is a voice, and how far its beads are pushed along sets that voice's pitch.",
         sounds="Full chords from single keys, from tight clusters to wide open voicings.",
         subject="A framed abacus with groups of beads slid along its rods and the spare beads parked at the right.",
         style="bold closed outlines",
         controls=[
             ctl("voices", "Voices", .45, 5, "the number of rods", whole(3, 8)),
             ctl("double", "Double", .45, 3, "the number of beads moved on every rod, one for each doubled octave", whole(1, 5)),
             ctl("root", "Root", .45, 5, "all the moved beads slide along together", whole(-12, 12), "semitones"),
             ctl("spread", "Spread", .45, 4, "the beads on higher rods slide further, making a diagonal"),
         ]),
    dict(id="carom", name="Carom", category="player",
         concept="A ball shot across a billiard table plays one note of the chord at each cushion it hits, timed by the distance between hits.",
         sounds="Uneven echoes of a chord that fall into repeating patterns at certain angles.",
         subject="A billiard table in perspective with the cue, the ball and its whole path drawn on the cloth.",
         style="hidden-line 3D",
         controls=[
             ctl("bounces", "Bounces", .45, 4, "the number of cushion hits drawn along the path", whole(1, 12)),
             ctl("angle", "Angle", .45, 5, "the cue turns and the whole path changes with it", whole(17, 72)),
             ctl("table", "Table", .45, 4, "the width of the table, which is the time between hits"),
             ctl("start", "Start", .45, 3, "the ball and cue move from the left of the table to the right"),
         ]),
    dict(id="fuse", name="Fuse", category="player",
         concept="A held note burns along a fuse, and each side branch it reaches fires a short burst of repeats.",
         sounds="A note broken into bursts of fast repeats with gaps of silence between them.",
         subject="A twisted fuse along a winding line, burnt to ash behind the spark, with a small charge on every branch.",
         style="detailed line art",
         controls=[
             ctl("length", "Length", .4, 4, "the number of bends in the fuse", whole(1, 8), precision=1),
             ctl("sparks", "Bursts", .45, 5, "the number of side branches", whole(2, 12)),
             ctl("burst", "Repeats", .45, 4, "the length of every branch", whole(2, 16)),
             ctl("burn", "Start", .35, 3, "the spark moves along the fuse and leaves ash behind it", whole(0, 1), "percent"),
         ]),
    dict(id="spintop", name="Top", category="player",
         concept="Notes repeat once per turn of the top, and as it leans the turns take unequal times.",
         sounds="Steady repeats that sway early and late around the beat.",
         subject="A wooden spinning top leaning on its point, with the rings it traces on the floor.",
         style="edge-lit silhouette",
         controls=[
             ctl("wobble", "Wobble", .45, 5, "the top leans further over"),
             ctl("rate", "Rate", .45, 5, "the number of segments on the top and the length of the motion lines round it", DIVISIONS, caption="enumLabel"),
             ctl("weight", "Weight", .45, 3, "the width of the body, which slows the sway"),
             ctl("drift", "Drift", .45, 3, "the size of the rings traced on the floor, which is how far notes stray from the beat"),
         ]),
    dict(id="musicbox", name="Musicbox", category="sequencer",
         concept="Pins on a turning cylinder lift the teeth of a comb: a pin's place along the cylinder is its pitch and its place around it is its time.",
         sounds="A looping melody of plucked notes that repeats exactly on every turn.",
         subject="A pinned cylinder with a crank, turning under a steel comb.",
         style="detailed line art",
         controls=[
             ctl("length", "Length", .45, 4, "the thickness of the cylinder, which is the number of steps in one turn", whole(8, 64)),
             ctl("notes", "Teeth", .45, 4, "the number of comb teeth, which is the number of pitches", whole(8, 30)),
             ctl("pins", "Pins", .45, 5, "the number of pins on the cylinder", whole(0.06, 0.5), "percent"),
             ctl("start", "Start", .45, 3, "the cylinder turns and carries its pins round"),
         ]),
    dict(id="train", name="Train", category="sequencer",
         concept="Each car of the train is a step, and it plays when it passes the middle of the trestle.",
         sounds="A rolling step pattern whose accents shift against the beat.",
         subject="A steam engine pulling hoppers, log wagons and box cars across a timber trestle.",
         style="detailed line art",
         controls=[
             ctl("steps", "Cars", .45, 5, "the number of cars in the train", whole(3, 12)),
             ctl("load", "Load", .45, 4, "the height of the load in every car, which is its velocity", whole(1, 127)),
             ctl("beats", "Beats", .45, 4, "the number of trestle legs, which is the number of accents in the bar", whole(3, 12)),
             ctl("shift", "Shift", .45, 3, "the whole train moves along the trestle"),
         ]),
    dict(id="punch", name="Punch", category="sequencer",
         concept="A punched paper roll passes over a drum, and every hole plays its lane for as long as the hole is long.",
         sounds="Player piano patterns, from sparse single notes to dense held chords.",
         subject="A wide sheet of punched paper drawn over a spoked drum.",
         style="hidden-line 3D",
         controls=[
             ctl("lanes", "Lanes", .45, 4, "the number of lanes across the paper", whole(4, 16)),
             ctl("holes", "Holes", .45, 5, "the number of holes in the paper", whole(0.1, 0.62), "percent"),
             ctl("gate", "Length", .45, 4, "the length of every hole", whole(0.13, 0.92), "percent"),
             ctl("feed", "Feed", .45, 3, "the paper moves over the drum and the drum turns with it"),
         ]),
    dict(id="escape", name="Escape", category="sequencer",
         concept="The anchor lets the wheel move one tooth at a time, and each tooth it releases is one step.",
         sounds="A ticking line of alternating low and high notes with adjustable swing.",
         subject="The upper half of a clock's escape wheel with the anchor rocking above it.",
         style="bold closed outlines",
         controls=[
             ctl("steps", "Teeth", .25, 5, "the number of teeth on the wheel", whole(10, 36)),
             ctl("swing", "Swing", .45, 5, "the width of the anchor, which is how late every second tick is", whole(0.5, 0.75), "percent"),
             ctl("rock", "Interval", .45, 4, "the anchor rocks further over, which is the distance between the two pitches", whole(0, 24), "semitones"),
             ctl("start", "Start", .45, 3, "the wheel turns and carries the bright first tooth round"),
         ]),
    dict(id="semaphore", name="Semaphore", category="function",
         concept="Each of eight signal arms stands for one track: a level arm mutes it and a raised arm lets it play.",
         sounds="Tracks dropping in and out of the mix in set groups, at once or one after another.",
         subject="Eight railway signal arms on posts along a girder gantry.",
         style="bold closed outlines",
         controls=[
             ctl("open", "Open", .45, 5, "the number of raised arms", whole(0, 8)),
             ctl("shift", "Shift", .45, 4, "which arms are raised", whole(0, 7)),
             ctl("level", "Level", .45, 4, "the angle of the raised arms, which is how loud the open tracks are"),
             ctl("stagger", "Stagger", .45, 3, "the posts change from equal heights to uneven ones, which is the delay between tracks"),
         ]),
    dict(id="crane", name="Crane", category="function",
         concept="The crane picks a few notes out of a pattern and sets them down later in time and higher or lower in pitch.",
         sounds="A phrase answered by a shifted and transposed part of itself.",
         subject="A dockside crane on rails, holding containers over rows of stacked ones.",
         style="detailed line art",
         controls=[
             ctl("time", "Time", .45, 5, "the trolley and its load move along the boom", whole(0, 16)),
             ctl("pitch", "Pitch", .45, 5, "the load is hoisted up or let down", whole(-24, 24), "semitones"),
             ctl("notes", "Notes", .45, 4, "the number of containers the crane holds", whole(1, 4)),
             ctl("stack", "Stack", .45, 3, "the height of the stacks on the dock, which is how many copies are left"),
         ]),
    dict(id="balance", name="Balance", category="function",
         concept="Two tracks sit in two pans: tipping the beam crossfades between them, and moving weights across trades their notes.",
         sounds="One part turning into another by level, by swapped notes, or both.",
         subject="A two-pan balance, with square weights for one track and round hatched ones for the other.",
         style="bold closed outlines",
         controls=[
             ctl("mix", "Mix", .38, 5, "the beam tips and one pan rises as the other drops", whole(-99, 99)),
             ctl("trade", "Trade", .2, 5, "square and round weights change pans", whole(0, 1), "percent"),
             ctl("notes", "Notes", .45, 4, "the number of weights in each pan", whole(2, 10)),
             ctl("curve", "Curve", .5, 3, "the beam slides over its pivot, making one arm longer", whole(-99, 99)),
         ]),
]
