"""`Owl`: the tui-z mascot, a 14x14 pixel-art owl (14 columns, 7 rows).

    Owl()                         # idle: blinks, looks around, hops now and then
    Owl(animation="calm")         # another loop: only blinks now and then (also "sleep", "dance")
    owl.play("wave")              # a one-shot: plays once, then back to the loop
    owl.play("sleep")             # a looping animation replaces the loop
    owl.play("love")              # an emote: happy love surprised confused angry sad
    Owl(pose="land")              # one still frame: one of Owl.POSES
    Owl(wear=["top_hat", "monocle"])  # accessories: one of Owl.ACCESSORIES each
    owl.wear("cap")               # change outfit; owl.wear() takes everything off
    Owl(mode="octant")            # 4 pixels per cell: a 7x4-cell owl (see Sprite)

Animations are in `Owl.ANIMATIONS`; the loops are `Owl.LOOPS`.

The design keeps it cute: a wide head with a big forehead
and big ears, dark shiny eyes with one highlight pixel, a tiny beak, few
markings, and a soft body that weighs down like a flour sack. Motion is bouncy:
long holds, quick moves, and squash and stretch on every hop.

The palette is hue-shifted (shadows lean plum, lights lean yellow) and the
outline is a dark plum rather than black, so the owl sits on light and dark
themes alike.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import ClassVar

from .sprite import Frame, Sprite, paint, parse_art

PALETTE: dict[str, str] = {
    "O": "#2b1d2e",  # outline
    "D": "#6b3f3a",  # dark feather: ear tufts, wings
    "F": "#a0643c",  # feather
    "L": "#e8c38f",  # light feather: eye sockets, belly
    "P": "#2b1d2e",  # eye
    "H": "#fff6e0",  # eye highlight
    "B": "#f2a531",  # beak
    "T": "#f2a531",  # talons
    "C": "#e88a7a",  # blush
    "Z": "#9aa6cc",  # sleep z
    "R": "#e8506e",  # emote: heart, anger mark
    "Y": "#ffd257",  # emote: ! ? sparkle
    "E": "#7fb8ea",  # emote: tear
    "N": "#b48cff",  # dance: music note
    # accessories
    "K": "#4a3f5e",  # hat, frames, headphones
    "W": "#6e6488",  # their light side
    "U": "#4f86e0",  # cap, headphone cups
    "V": "#2f5aa8",  # cap brim
    "Q": "#b03050",  # dark red: bow knot, scarf stripes
    "G": "#f5c542",  # gold: monocle, crown
    "A": "#c48a1c",  # dark gold
    "S": "#cfe3ff",  # lens glint
}

# Every pose shares one 14x14 canvas and stands on its bottom row, so swapping
# frames moves only what should move. Rows 0-2 are headroom for hops and z's.
REST = """
..............
..............
..............
..O........O..
..ODO....ODO..
..ODFOOOOFDO..
..OFLLFFLLFO..
..OLHPLLHPLO..
..OLPPLLPPLO..
.OCLPPBBPPLCO.
.ODFLLLLLLFDO.
.ODFFLLLLFFDO.
..OFFLLLLFFO..
...OTOOOOTO...
"""
SQUASH = """
..............
..............
..............
..............
..............
..............
..OO......OO..
.ODDOOOOOODDO.
.OFLLLFFLLLFO.
.OLLHPLLHPLLO.
OCLLPPBBPPLLCO
ODFLLLLLLLLFDO
OFFFLLLLLLFFFO
.OOTOOOOOOTOO.
"""
STRETCH = """
..O........O..
..ODO....ODO..
..ODFOOOOFDO..
..OFFFFFFFFO..
..OFLLFFLLFO..
..OLHPLLHPLO..
..OLPPLLPPLO..
..OCPPBBPPCO..
..ODLLLLLLDO..
..ODLLLLLLDO..
...OFLLLLFO...
....OOOOOO....
....T....T....
..............
"""
LAND = """
..............
..............
..............
..............
..............
..............
..............
..............
..OO......OO..
.ODDOOOOOODDO.
OLLLPPLLPPLLLO
OCLLLLBBLLLLCO
ODFFLLLLLLFFDO
.OOTOOOOOOTOO.
"""
# Right wing raised, then lowered a little: alternate them to wave.
WAVE_UP = """
..............
..............
..............
..O........O..
..ODO....ODO..
..ODFOOOOFDOO.
..OFLLFFLLFODO
..OLHPLLHPLODO
..OLPPLLPPLODO
.OCLPPBBPPLCDO
.ODFLLLLLLFFO.
.ODFFLLLLFFFO.
..OFFLLLLFFO..
...OTOOOOTO...
"""
WAVE_DOWN = """
..............
..............
..............
..O........O..
..ODO....ODO..
..ODFOOOOFDO..
..OFLLFFLLFO..
..OLHPLLHPLOO.
..OLPPLLPPLODO
.OCLPPBBPPLCDO
.ODFLLLLLLFDDO
.ODFFLLLLFFFO.
..OFFLLLLFFO..
...OTOOOOTO...
"""
# The head turns one pixel; the body stays, so a shoulder shows.
LOOK_LEFT = """
..............
..............
..............
.O........O...
.ODO....ODO...
.ODFOOOOFDO...
.OFLLFFLLFO...
.OLHPLLHPLO...
.OLPPLLPPLOO..
.OCPPBBPPLLCO.
.ODFLLLLLLFDO.
.ODFFLLLLFFDO.
..OFFLLLLFFO..
...OTOOOOTO...
"""
LOOK_RIGHT = """
..............
..............
..............
...O........O.
...ODO....ODO.
...ODFOOOOFDO.
...OFLLFFLLFO.
...OLHPLLHPLO.
..OOLPPLLPPLO.
.OCLLPPBBPPCO.
.ODFLLLLLLFDO.
.ODFFLLLLFFDO.
..OFFLLLLFFO..
...OTOOOOTO...
"""
SHUT = "LL\nPP\nLL"  # a closed eye: a lid line across the middle
Z_SMALL = "Z"
Z_MID = "ZZ\nZZ"
Z_BIG = "ZZZZ\n..Z.\n.Z..\nZZZZ"


def eyes(art: str, left: str, right: str | None = None) -> str:
    """Repaint both eyes (2x3 each, rows 7-9); `right` defaults to `left`."""
    return paint(paint(art, 7, 4, left), 7, 8, left if right is None else right)


def shut_eyes(art: str) -> str:
    return eyes(art, SHUT)


def shift(art: str, dx: int) -> str:
    """The whole pose moved `dx` pixels sideways (for a shake)."""
    rows = parse_art(art)
    return "\n".join((("." * dx + r)[: len(r)] if dx >= 0 else (r + "." * -dx)[-dx:]) for r in rows)


def mirror(art: str) -> str:
    """The pose flipped left to right (eye highlights flip too: use it on shut eyes)."""
    return "\n".join(r[::-1] for r in parse_art(art))


def halves(left: str, right: str) -> str:
    """The left half of one pose next to the right half of another."""
    return "\n".join(a[: len(a) // 2] + b[len(b) // 2 :] for a, b in zip(parse_art(left), parse_art(right)))


def breathe(art: str) -> str:
    """Breathing in a sleep: the head sinks one pixel (drops the row above the eyes)."""
    rows = parse_art(art)
    return "\n".join(["." * len(rows[0]), *rows[:6], *rows[7:]])


BLINK = shut_eyes(REST)
SLEEP = BLINK
SLEEP_IN = breathe(BLINK)

POSES: dict[str, str] = {
    "rest": REST, "blink": BLINK, "squash": SQUASH, "stretch": STRETCH, "land": LAND,
    "look_left": LOOK_LEFT, "look_right": LOOK_RIGHT, "wave_up": WAVE_UP, "wave_down": WAVE_DOWN,
    "sleep": SLEEP, "sleep_in": SLEEP_IN,
}

type Step = tuple[str, float]  # (pose, seconds)

# One-shots. Long holds and quick, snappy moves: the hop lands into a squash.
HOP: list[Step] = [("squash", 0.12), ("stretch", 0.2), ("land", 0.1), ("squash", 0.1), ("rest", 0.3)]
WAVE: list[Step] = [*[("wave_up", 0.18), ("wave_down", 0.18)] * 3, ("rest", 0.3)]
LOOK: list[Step] = [("look_left", 0.7), ("rest", 0.15), ("look_right", 0.7), ("rest", 0.3)]
# Loops. Sleep: eyes shut, breathing, with a z rising above the right ear.
POSES["sleep_in+z1"] = paint(SLEEP_IN, 3, 12, Z_SMALL)
POSES["sleep_in+z2"] = paint(SLEEP_IN, 1, 11, Z_MID)
POSES["sleep_in+z3"] = paint(SLEEP_IN, 0, 10, Z_BIG)
SLEEP_LOOP: list[Step] = [("sleep", 0.9), ("sleep_in+z1", 0.7), ("sleep_in+z2", 0.7), ("sleep_in+z3", 0.7),
                          ("sleep", 0.9)]
IDLE: list[Step] = [
    ("rest", 1.8), ("blink", 0.12), ("rest", 1.4), *LOOK, ("rest", 1.0), *HOP,
    ("rest", 1.6), ("blink", 0.12), ("rest", 0.18), ("blink", 0.12),
]
# --------------------------------------------------------------------------- #
# Emotes: one-shots that pair a face and a motion with an icon above the right
# ear (cols 11-13, rows 0-4: clear of the ear in every pose they use).
# --------------------------------------------------------------------------- #

ANGRY_EYES = ("PL\nPP\nPP", "LP\nPP\nPP")  # inner top corner cut: brows slant down to the middle
SAD_EYES = ("LH\nPP\nPP", "HL\nPP\nPP")  # outer top corner cut, a wet shine inside: worried
HEART_SMALL, HEART, HEART_BIG = "R", "R.R\nRRR\n.R.", "RR.RR\nRRRRR\n.RRR.\n..R.."
BANG = "Y\nY\n.\nY"
QUESTION = "YYY\n..Y\n.Y.\n...\n.Y."
ANGER = "R.R\n...\nR.R"
SPARKLE_SMALL, SPARKLE = "Y", ".Y.\nYYY\n.Y."

CONTENT = BLINK  # eyes shut, at peace
ANGRY = eyes(REST, *ANGRY_EYES)
SAD = breathe(eyes(REST, *SAD_EYES))  # the head droops too
POSES.update({
    "happy": paint(CONTENT, 0, 11, SPARKLE),
    "happy+sparkle": paint(CONTENT, 1, 12, SPARKLE_SMALL),
    "love+heart1": paint(CONTENT, 2, 12, HEART_SMALL),
    "love+heart2": paint(CONTENT, 1, 11, HEART),
    "love+heart3": paint(breathe(CONTENT), 0, 9, HEART_BIG),  # breathing in: the ear drops out of the heart's way
    "surprised+jump": paint(STRETCH, 0, 12, BANG),
    "surprised": paint(REST, 0, 12, BANG),
    "surprised+blink": paint(BLINK, 0, 12, BANG),
    "confused": paint(REST, 0, 11, QUESTION),
    "confused+look": paint(LOOK_LEFT, 0, 11, QUESTION),
    "angry": paint(ANGRY, 0, 11, ANGER),
    "angry+left": paint(shift(ANGRY, -1), 0, 11, ANGER),
    "angry+right": paint(shift(ANGRY, 1), 0, 11, ANGER),
    "sad": SAD,
    "sad+tear1": paint(SAD, 10, 4, "E"),
    "sad+tear2": paint(SAD, 11, 4, "E"),
    "sad+tear3": paint(SAD, 12, 4, "E"),
})
HAPPY: list[Step] = [
    ("squash", 0.1), ("stretch", 0.18), ("land", 0.1), ("happy+sparkle", 0.3),
    ("squash", 0.1), ("stretch", 0.18), ("land", 0.1), ("happy", 0.6), ("rest", 0.2),
]
LOVE: list[Step] = [
    ("love+heart1", 0.15), ("love+heart2", 0.45), ("love+heart3", 0.45),
    ("love+heart2", 0.45), ("love+heart3", 0.45), ("rest", 0.2),
]
SURPRISED: list[Step] = [
    ("squash", 0.06), ("surprised+jump", 0.2), ("surprised", 0.7), ("surprised+blink", 0.1), ("surprised", 0.6),
    ("rest", 0.2),
]
CONFUSED: list[Step] = [
    ("confused", 0.4), ("confused+look", 0.7), ("confused", 0.3), ("confused+look", 0.7), ("confused", 0.4),
    ("rest", 0.2),
]
ANGRY_SHAKE: list[Step] = [
    ("angry", 0.3), *[("angry+left", 0.05), ("angry+right", 0.05)] * 3, ("angry", 0.6),
    *[("angry+left", 0.05), ("angry+right", 0.05)] * 2, ("angry", 0.4), ("rest", 0.2),
]
SAD_TEAR: list[Step] = [
    ("sad", 0.5), ("sad+tear1", 0.3), ("sad+tear2", 0.3), ("sad+tear3", 0.3), ("sad", 0.7), ("rest", 0.2),
]
EMOTES: dict[str, list[Step]] = {
    "happy": HAPPY, "love": LOVE, "surprised": SURPRISED, "confused": CONFUSED, "angry": ANGRY_SHAKE, "sad": SAD_TEAR,
}

# A quiet loop for an owl that keeps you company without pulling the eye:
# it only blinks, now and then.
CALM: list[Step] = [("rest", 4.5), ("blink", 0.15), ("rest", 3.8), ("blink", 0.12), ("rest", 0.2), ("blink", 0.12)]

# --------------------------------------------------------------------------- #
# Dance: eyes shut in joy, swinging a wing up and leaning away from it, a
# bounce on every beat, and a cheer with both wings up. A note pops on the
# side the owl leans away from, where the ear has moved out of the way.
# --------------------------------------------------------------------------- #

NOTE = ".NN\n.N.\nNN.\nNN."  # an eighth note
RIGHT_WING_UP = shut_eyes(WAVE_UP)
SQUASH_SHUT = paint(paint(SQUASH, 9, 4, "LL\nPP"), 9, 8, "LL\nPP")  # squashed eyes are 2 rows, 2 lower
LEFT_WING_UP = mirror(RIGHT_WING_UP)
POSES.update({
    "dance_left": paint(shift(RIGHT_WING_UP, -1), 0, 11, NOTE),  # leans left, right wing up
    "dance_right": paint(shift(LEFT_WING_UP, 1), 0, 0, NOTE),  # leans right, left wing up
    "dance_bounce": SQUASH_SHUT,
    "dance_cheer": paint(paint(halves(LEFT_WING_UP, RIGHT_WING_UP), 0, 0, SPARKLE), 0, 11, SPARKLE),
    "dance_hop": paint(paint(STRETCH, 5, 4, SHUT), 5, 8, SHUT),  # the hop's eyes sit two rows higher
})
BEAT = 0.25  # 120 bpm, half a beat per move
DANCE: list[Step] = [
    *[("dance_left", BEAT), ("dance_bounce", BEAT / 2), ("dance_right", BEAT), ("dance_bounce", BEAT / 2)] * 2,
    ("dance_cheer", BEAT * 1.5), ("dance_bounce", BEAT / 2), ("dance_hop", BEAT), ("land", BEAT / 2),
    ("dance_bounce", BEAT / 2),
]

ANIMATIONS: dict[str, list[Step]] = {
    "idle": IDLE, "calm": CALM, "sleep": SLEEP_LOOP, "dance": DANCE, "hop": HOP, "wave": WAVE, "look": LOOK,
    **EMOTES,
}
LOOPS = frozenset({"idle", "calm", "sleep", "dance"})


# --------------------------------------------------------------------------- #
# Accessories: worn over every pose. Each is drawn relative to the head, which
# is found in each pose from the beak (2 pixels, only ever in the face):
#   "head"  row = the top of the head above the beak (hats sit on it)
#   "face"  row = the beak's row (the eyes end on it; glasses, ties)
# and the column is the beak's left pixel. So a hat bobs with every squash,
# hop and head turn, in every animation, with no extra frames. Only the ground
# cuts them: a scarf's tail when the owl lands flat.
# --------------------------------------------------------------------------- #

type Accessory = tuple[str, int, int, str]  # (anchor, rows from it, columns from it, art)

ACCESSORIES: dict[str, Accessory] = {
    "top_hat": ("head", -5, -2, """
        .KKKK.
        .KKKW.
        .KKKW.
        .RRRR.
        KKKKKK"""),
    "cap": ("head", -2, -4, """
        ....UUUU..
        ...UUUUUU.
        VVVUUUUUUU"""),
    "party_hat": ("head", -6, -1, """
        ..H.
        ..N.
        .NG.
        .GN.
        NNGN"""),
    "crown": ("head", -3, -2, """
        G.GG.G
        GGGGGG
        AGRRGA"""),
    "headphones": ("head", -4, -5, """
        ...KKKKKK...
        ..K......K..
        .K........K.
        .K........K.
        .K........K.
        UU........UU
        UU........UU
        UU........UU"""),
    "glasses": ("face", -3, -3, """
        .AA..AA.
        A..AA..A
        A..GG..A
        A......A
        .AA..AA."""),
    "sunglasses": ("face", -2, -3, """
        KKKKKKKK
        KSKK.KSK
        .KK..KK."""),
    "monocle": ("face", -3, 1, """
        .GG.
        G..G
        G..G
        ...G
        .GG.
        ...A
        ....A"""),
    "bow_tie": ("face", 1, -1, """
        R..R
        RQQR
        R..R"""),
    "scarf": ("face", 1, -5, """
        RRQRRQRRQRR.
        ..........QR
        ..........RQ"""),
    "flower": ("head", -3, -5, """
        .R.
        RGR
        .R."""),
}
WEAR_ORDER = tuple(ACCESSORIES)  # drawn in this order: later ones on top


def head(art: str) -> tuple[int, int, int]:
    """(top of the head, beak row, beak column) of a pose."""
    rows = parse_art(art)
    by, bx = next((y, x) for y, r in enumerate(rows) for x, c in enumerate(r) if c == "B")
    top = min((y for y in range(by) if rows[y][bx] == "O"), default=by)
    return top, by, bx


def dress(art: str, wear: Sequence[str], headroom: int = 0) -> str:
    """A pose with accessories on, and `headroom` empty rows added above it."""
    rows = parse_art(art)
    art = "\n".join(["." * len(rows[0])] * headroom + rows)
    top, by, bx = head(art)
    for name in WEAR_ORDER:
        if name in wear:
            anchor, dy, dx, patch = ACCESSORIES[name]
            art = paint(art, (top if anchor == "head" else by) + dy, bx + dx, patch)
    return art


def headroom(wear: Sequence[str]) -> int:
    """Rows to add above every pose so the accessories fit in all of them."""
    need = 0
    for art in POSES.values():
        top, by, _ = head(art)
        for name in wear:
            anchor, dy, _, _ = ACCESSORIES[name]
            need = max(need, -((top if anchor == "head" else by) + dy))
    return need


class Owl(Sprite):
    """The tui-z mascot. Loops `animation` (default "idle"); `play(name)` runs
    another animation. `pose` shows one still frame instead. `wear` puts on
    accessories (`Owl.ACCESSORIES`), which follow the head in every pose."""

    POSES: ClassVar[dict[str, str]] = POSES
    ANIMATIONS: ClassVar[dict[str, list[Step]]] = ANIMATIONS
    EMOTES: ClassVar[tuple[str, ...]] = tuple(EMOTES)
    LOOPS: ClassVar[frozenset[str]] = LOOPS
    ACCESSORIES: ClassVar[tuple[str, ...]] = WEAR_ORDER
    PALETTE: ClassVar[dict[str, str]] = PALETTE

    def __init__(self, cls: str = "", *, animation: str = "idle", pose: str | None = None,
                 wear: Sequence[str] = (), mode: str = "half", scale: int = 1, animate: bool = True,
                 id: str | None = None) -> None:
        if pose is not None and pose not in self.POSES:
            raise ValueError(f"unknown owl pose {pose!r}; use one of {', '.join(self.POSES)}")
        self._check(animation, loop=True)
        self.pose = pose
        self.animation = animation  # the loop
        self.playing = animation  # what is on screen now
        self._outfit(wear)
        frames = [self._art(pose)] if pose else self._frames(animation)
        super().__init__(frames, self.PALETTE, cls, mode=mode, scale=scale, animate=animate,
                         id=id)

    @property
    def outfit(self) -> tuple[str, ...]:
        """The accessories the owl has on."""
        return self._wearing

    def wear(self, *accessories: str) -> None:
        """Change outfit: `owl.wear("top_hat", "monocle")`; `owl.wear()` takes everything off."""
        self._outfit(accessories)
        if self.pose:
            self.set_frames(self._art(self.pose))
        else:
            self.play(self.playing)

    def _outfit(self, wear: Sequence[str]) -> None:
        if isinstance(wear, str):
            wear = (wear,)
        unknown = [a for a in wear if a not in ACCESSORIES]
        if unknown:
            raise ValueError(f"unknown owl accessory {unknown[0]!r}; use one of {', '.join(ACCESSORIES)}")
        self._wearing = tuple(a for a in WEAR_ORDER if a in wear)
        self._headroom = headroom(self._wearing)
        self._dressed: dict[str, str] = {}

    def _art(self, pose: str) -> str:
        if pose not in self._dressed:
            art = self.POSES[pose]
            self._dressed[pose] = dress(art, self._wearing, self._headroom) if self._wearing else art
        return self._dressed[pose]

    def _check(self, name: str, loop: bool = False) -> None:
        if name not in self.ANIMATIONS:
            raise ValueError(f"unknown owl animation {name!r}; use one of {', '.join(self.ANIMATIONS)}")
        if loop and name not in self.LOOPS:
            raise ValueError(f"{name!r} plays once; loop one of {', '.join(sorted(self.LOOPS))}")

    def _frames(self, name: str) -> list[Frame]:
        return [(self._art(pose), seconds) for pose, seconds in self.ANIMATIONS[name]]

    def play(self, name: str) -> None:
        """Play an animation: a loop replaces the current loop, a one-shot plays
        once and then the loop resumes."""
        self._check(name)
        self.pose = None  # a still owl comes to life
        self.playing = name
        if name in self.LOOPS:
            self.animation = name
        self.set_frames(self._frames(name), loop=name in self.LOOPS)

    def animation_finished(self) -> None:
        self.play(self.animation)
