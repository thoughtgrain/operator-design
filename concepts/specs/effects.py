"""The thirteen effects: what each one does, its four controls and how they read in the header."""


def _c(id, label, default, mapping, unit, moves, score, precision=0, caption="value"):
    return dict(id=id, label=label, default=default, mapping=mapping, unit=unit, caption=caption,
                precision=precision, score=score, moves=moves)


def _lin(minimum, maximum):
    return dict(kind="linear", minimum=minimum, maximum=maximum)


def _exp(minimum, maximum):
    return dict(kind="exponential", minimum=minimum, maximum=maximum)


def _amt(id, label, default, moves, score):
    """A plain amount, shown 00 to 99."""
    return _c(id, label, default, _lin(0, 1), "none", moves, score, caption="stock00to99")


SPECS = [
    dict(id="spring", name="Spring", category="effect",
         concept="A spring reverb: sound enters at one end of two coiled springs, travels along them and comes out at the other end.",
         sounds="A metallic reverb with a wobbling, splashy tail on sharp sounds.",
         subject="Two long coils stretched between two end plates inside an open steel tank.",
         style="detailed line art",
         controls=[
             _c("length", "Length", .45, _lin(20, 400), "ms", "The right end plate slides along the tank and the springs stretch with it.", 4),
             _amt("tension", "Tension", .45, "The coils spread apart and there are fewer of them.", 3),
             _amt("drip", "Drip", .45, "The springs bend from straight into a deep wave.", 4),
             _amt("mix", "Mix", .45, "The coils grow from thin to wide.", 5)]),
    dict(id="louver", name="Louver", category="effect",
         concept="A tremolo in bands: each slat covers one band of the sound and turns open and shut, one after the other.",
         sounds="Bands of the sound fade in and out in turn, from a slow sweep to a fast flutter.",
         subject="A framed window of upright slats, each turned to a different angle.",
         style="hidden-line 3D",
         controls=[
             _amt("angle", "Angle", .5, "All the slats turn from shut to edge-on.", 4),
             _c("slats", "Slats", .45, _lin(5, 16), "none", "The window is divided into more, narrower slats.", 3),
             _c("rate", "Rate", .45, _exp(.1, 12), "hz", "The pattern of open and shut slats repeats more often across the window.", 4, 1),
             _amt("depth", "Depth", .5, "The slats turn further from one another.", 5)]),
    dict(id="press", name="Press", category="effect",
         concept="A compressor: the plates close on the loud parts of the signal, then the level is brought back up.",
         sounds="Loud and quiet parts move closer together, and the sound gets denser and steadier.",
         subject="A hydraulic press with a tall wave entering, a low wave between its plates and a levelled wave leaving.",
         style="bold closed outlines",
         controls=[
             _c("threshold", "Thresh", .5, _lin(-48, 0), "db", "The plates move apart and let a taller wave through.", 5),
             _c("ratio", "Ratio", .4, _exp(1, 20), "ratio", "The two rams grow from thin to thick.", 4, 1),
             _c("gain", "Gain", .35, _lin(0, 24), "db", "The wave leaving the press gets taller.", 4),
             _c("release", "Release", .3, _exp(20, 1200), "ms", "The wave takes longer to grow again after the press.", 3)]),
    dict(id="sluice", name="Sluice", category="effect",
         concept="A noise gate: sound passes only when its level rises above the top of the gate, as water spills over a sluice.",
         sounds="Hiss, hum and quiet tails are cut between notes.",
         subject="A canal cut through at its gate, with high water on the left, low water on the right and a screw and wheel above.",
         style="cutaway section",
         controls=[
             _c("threshold", "Thresh", .45, _lin(-60, 0), "db", "The gate rises out of the sill, and the line marked along the canal rises with it.", 5),
             _c("attack", "Attack", .45, _exp(.1, 50), "ms", "The canal floor in front of the gate becomes a longer ramp.", 2, 1),
             _c("release", "Release", .45, _exp(10, 2000), "ms", "The canal floor behind the gate becomes a longer ramp.", 4),
             _c("floor", "Floor", .45, _lin(-80, 0), "db", "The water behind the gate stands higher.", 3)]),
    dict(id="stairs", name="Stairs", category="effect",
         concept="An echo: each step the ball lands on is one repeat, lower and darker than the one before.",
         sounds="Separate repeats that get quieter and duller.",
         subject="A ball bouncing down a flight of steps, with the path of every bounce drawn.",
         style="hidden-line 3D",
         controls=[
             _c("time", "Time", .45, _exp(30, 1200), "ms", "The steps get wider and the bounces longer.", 5),
             _c("repeats", "Repeats", .5, _lin(1, 8), "none", "The ball bounces down more of the steps, and the steps it lands on light up.", 4),
             _amt("decay", "Decay", .6, "Each bounce keeps more of the height of the last.", 4),
             _amt("slope", "Slope", .45, "The flight gets steeper and starts higher.", 3)]),
    dict(id="hourglass", name="Hourglass", category="effect",
         concept="A freeze: a short piece of the sound is caught and its grains are held in place, so it keeps sounding.",
         sounds="A moment of the sound held as a steady or shimmering texture.",
         subject="An hourglass in a frame, its sand stopped in mid-air below the neck.",
         style="detailed line art",
         controls=[
             _c("length", "Length", .65, _exp(20, 2000), "ms", "More sand fills the upper glass.", 4),
             _c("hold", "Hold", .5, _exp(.2, 30), "s", "The heap in the lower glass grows.", 4, 1),
             _c("grain", "Grain", .4, _exp(5, 200), "ms", "Each grain of sand gets bigger.", 4),
             _amt("spray", "Spray", .4, "The hanging sand spreads from a thin stream to a wide scatter, and the heap under it flattens.", 3)]),
    dict(id="mangle", name="Mangle", category="effect",
         concept="A saturator: two rollers flatten the tops and bottoms of the wave that is fed between them.",
         sounds="Added harmonics, from light warmth to hard, squared-off distortion.",
         subject="A sheet shaped like a wave passing between the two rollers of a laundry mangle and coming out flat-topped.",
         style="hidden-line 3D",
         controls=[
             _c("drive", "Drive", .3, _lin(0, 36), "db", "The wave going in gets taller.", 5),
             _amt("press", "Press", .5, "The rollers close and the wave coming out gets flatter.", 5),
             _amt("bias", "Bias", 0, "The wave going in sits higher, so its top is flattened more than its bottom.", 3),
             _amt("knee", "Knee", .5, "The rollers grow and the wave is flattened more gradually.", 2)]),
    dict(id="umbrella", name="Umbrella", category="effect",
         concept="A ducker: when the trigger sounds, the umbrella keeps the rest of the sound off for a moment.",
         sounds="The sound drops away on each trigger and returns between them.",
         subject="An open umbrella in steady rain, with a dry space below it.",
         style="single-weight contour",
         controls=[
             _amt("depth", "Depth", .45, "The umbrella opens wider and keeps off more rain.", 5),
             _c("threshold", "Thresh", .45, _lin(-48, 0), "db", "The umbrella is held higher.", 4),
             _c("attack", "Attack", .45, _exp(.1, 100), "ms", "The canopy changes from flat to a tall dome.", 2, 1),
             _c("release", "Release", .45, _exp(20, 1500), "ms", "The dry space reaches further down.", 4)]),
    dict(id="periscope", name="Periscope", category="effect",
         concept="A pitch shifter: two mirrors take the signal in at one height and send it out at another.",
         sounds="The same sound up to an octave higher or lower, alone or next to the original.",
         subject="A periscope tube cut open, with two mirrors carrying a wave from one port to the other.",
         style="cutaway section",
         controls=[
             _c("shift", "Shift", 19 / 24, _lin(-12, 12), "semitones", "The mirrors move apart and the outgoing wave rises or falls and changes length.", 5),
             _c("fine", "Fine", .5, _lin(-50, 50), "cents", "The outgoing wave tilts down or up.", 2),
             _c("window", "Window", .35, _exp(10, 120), "ms", "The tube gets wider, and so do its mirrors.", 3),
             _amt("mix", "Mix", .7, "The shifted wave grows and the one going straight through shrinks.", 4)]),
    dict(id="funnel", name="Funnel", category="effect",
         concept="A band narrower: a wide signal goes in at the mouth and only a narrow band leaves by the spout.",
         sounds="The sound narrows towards a small, telephone-like band.",
         subject="A wide funnel with streams falling into its mouth and a few leaving its spout.",
         style="bold closed outlines",
         controls=[
             _c("mouth", "Width", .45, _lin(0, 100), "percent", "The mouth of the funnel gets wider.", 3),
             _c("spout", "Band", .45, _exp(50, 5000), "hz", "The spout gets wider.", 5),
             _c("centre", "Centre", .5, _exp(100, 8000), "hz", "The spout moves from the left to the right.", 5),
             _amt("slope", "Slope", .45, "The cone gets deeper and steeper.", 3)]),
    dict(id="grater", name="Grater", category="effect",
         concept="A bitcrusher: the smooth signal goes through the plate and comes out as separate square pieces.",
         sounds="Grit, buzz and false high tones from fewer bits and a lower sample rate.",
         subject="A cheese grater with a smooth wave on its left and the same wave in chips on its right.",
         style="detailed line art",
         controls=[
             _c("crush", "Crush", .35, _lin(0, 15), "none", "The holes and the chips get bigger and the chips fall on fewer levels.", 5),
             _c("hold", "Hold", .35, _exp(1, 64), "none", "The chips get wider and the plate has fewer holes.", 5),
             _amt("jitter", "Jitter", 0, "The chips scatter and turn.", 3),
             _c("drive", "Drive", .4, _lin(0, 24), "db", "The wave going in gets taller.", 3)]),
    dict(id="vane", name="Vane", category="effect",
         concept="An autopan: the arrow swings in the wind and the sound moves from side to side with it.",
         sounds="The sound moves between left and right, smoothly or in jumps.",
         subject="An arrow weather vane on a tiled roof ridge with lines of wind behind it.",
         style="detailed line art",
         controls=[
             _c("rate", "Rate", .45, _exp(.05, 10), "hz", "The lines of wind have more waves in them.", 4, 2),
             _amt("width", "Width", .65, "The arrow gets longer and reaches further to both sides.", 5),
             _c("centre", "Centre", .5, _lin(-100, 100), "none", "The vane moves along the ridge.", 4),
             _amt("shape", "Shape", 0, "The wind lines change from round waves to square ones.", 3)]),
    dict(id="ladder", name="Ladder", category="effect",
         concept="A ladder low-pass filter: the signal crosses the rungs up to the cutoff and fades out there.",
         sounds="A rounded low-pass filter that whistles at the cutoff when resonance is high.",
         subject="A ladder laid across two sawhorses, with a wave running above its rungs.",
         style="hidden-line 3D",
         controls=[
             _c("cutoff", "Cutoff", .6, _exp(30, 16000), "hz", "The wave runs further along and more rungs light up.", 5),
             _amt("res", "Res", .3, "The wave swings out wide just before it fades.", 4),
             _c("slope", "Slope", 1, dict(kind="enum", labels=[dict(id="db6", label="6dB"), dict(id="db12", label="12dB"), dict(id="db18", label="18dB"), dict(id="db24", label="24dB")]), "none", "The ladder gets more rungs, and the wave stops more sharply.", 4, caption="enumLabel"),
             _c("drive", "Drive", 0, _lin(0, 24), "db", "The wave gets taller along its whole length.", 3)]),
]
