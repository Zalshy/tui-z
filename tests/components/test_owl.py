"""Owl: the mascot's poses, animations, emotes and accessories."""

import pytest
from helpers import pixels

from tui_z import Owl
from tui_z.components.owl import ACCESSORIES, dress, head, headroom
from tui_z.components.sprite import parse_art


@pytest.mark.parametrize("pose", list(Owl.POSES))
def test_owl_poses_share_one_canvas_and_stand_on_the_ground(pose):
    rows = parse_art(Owl.POSES[pose])
    assert (len(rows[0]), len(rows)) == (14, 14)
    assert set(rows[-1]) != {"."} or pose in ("stretch", "surprised+jump", "dance_hop")  # only jumps leave the ground


def test_dance_loops_on_the_beat():
    assert "dance" in Owl.LOOPS
    assert all(seconds <= 0.4 for _, seconds in Owl.ANIMATIONS["dance"])  # no long holds: it keeps moving


def test_emotes_are_one_shots():
    assert Owl.EMOTES and all(e in Owl.ANIMATIONS and e not in Owl.LOOPS for e in Owl.EMOTES)


def test_owl_animations_use_known_poses():
    for name, steps in Owl.ANIMATIONS.items():
        assert steps and all(pose in Owl.POSES and seconds > 0 for pose, seconds in steps), name
    assert len(Owl(pose="land").frames) == 1
    with pytest.raises(ValueError):
        Owl(pose="eagle")
    with pytest.raises(ValueError):
        Owl(animation="hop")  # a one-shot can't be the loop
    with pytest.raises(ValueError):
        Owl().play("fly")


async def test_owl_one_shot_returns_to_the_loop(mount):
    owl = Owl(scale=2)
    async with mount(owl, size=(60, 20)) as (app, pilot):
        assert owl.outer_size == (28, 14)
        owl.play("hop")
        assert (owl.playing, owl.animation, owl.loop) == ("hop", "idle", False)
        for _ in owl.frames:
            owl._advance()
        assert (owl.playing, owl.loop, owl.frame) == ("idle", True, 0)  # back on the idle loop
        owl.play("sleep")
        assert (owl.animation, owl.loop) == ("sleep", True)
        owl._advance()
        assert owl.frame == 1
        assert Owl(mode="octant").cell_size == (7, 4)
        still = Owl(animate=False)
        await app.mount(still)
        assert still._timer is None


@pytest.mark.parametrize("pose", list(Owl.POSES))
def test_owl_poses_render_pixel_for_pixel(pose):
    """Half mode has two pixels a cell, so every pose must come back exactly."""
    owl = Owl(pose=pose)
    color = {k: v.lower() for k, v in Owl.PALETTE.items()}
    key = {v.lower(): k for k, v in Owl.PALETTE.items()}  # one key per color (eye = outline, talon = beak)
    want = ["".join(key[color[ch]] if ch in color else "." for ch in row) for row in parse_art(Owl.POSES[pose])]
    assert pixels(owl.render(), Owl.PALETTE) == want


async def test_owl_loop_change_during_a_one_shot_is_kept(mount):
    owl = Owl()
    async with mount(owl, size=(30, 10)):
        owl.play("wave")
        owl.play("dance")  # a new loop cuts the one-shot short
        assert (owl.playing, owl.animation, owl.loop) == ("dance", "dance", True)
        owl.play("happy")
        for _ in owl.frames:
            owl._advance()
        assert owl.playing == "dance"  # back to the new loop, not idle


@pytest.mark.parametrize("accessory", Owl.ACCESSORIES)
def test_accessories_fit_on_every_pose(accessory):
    """Worn on any pose, an accessory is drawn whole: the headroom makes room
    above the head, and nothing falls off the sides. Only the ground may hide
    some of it, when the owl lands flat."""
    anchor, dy, dx, patch = ACCESSORIES[accessory]
    room = headroom([accessory])
    for pose, art in Owl.POSES.items():
        rows = parse_art(dress(art, [accessory], room))
        assert (len(rows[0]), len(rows)) == (14, 14 + room)
        top, by, bx = head("\n".join(["." * 14] * room + parse_art(art)))  # where the head was, undressed
        y0, x0 = (top if anchor == "head" else by) + dy, bx + dx
        for py, line in enumerate(parse_art(patch)):
            for px, ch in enumerate(line):
                if ch != "." and (y0 + py < len(rows) or pose != "land"):
                    assert 0 <= y0 + py < len(rows) and 0 <= x0 + px < 14, (pose, py, px)
                    assert rows[y0 + py][x0 + px] == ch, (pose, py, px)  # drawn on top


def test_accessory_follows_the_head():
    def hat_rows(pose):
        rows = parse_art(dress(Owl.POSES[pose], ["top_hat"], 2))
        return [y for y, r in enumerate(rows) if "R" in r]  # the hat band
    assert hat_rows("stretch") < hat_rows("rest") < hat_rows("squash") < hat_rows("land")  # up on a hop, down on a squash


async def test_owl_wear(mount):
    owl = Owl()
    assert owl.outfit == () and owl.cell_size == (14, 7)
    with pytest.raises(ValueError):
        Owl(wear=["jetpack"])
    assert Owl(wear="crown").outfit == ("crown",)  # one accessory as a plain string
    async with mount(owl, size=(30, 12)) as (app, pilot):
        owl.wear("monocle", "top_hat")
        assert owl.outfit == ("top_hat", "monocle")  # drawn in a fixed order, whatever the call's
        assert owl.cell_size == (14, 9)  # a hat needs headroom
        assert owl.playing == "idle" and owl.loop
        owl.wear()
        assert owl.outfit == () and owl.cell_size == (14, 7)

        still = Owl(pose="land", wear=["glasses"])
        await app.mount(still)
        assert len(still.frames) == 1 and "A" in "".join(still.frames[0][0])
        still.wear("scarf")
        assert len(still.frames) == 1 and "Q" in "".join(still.frames[0][0])
        still.play("hop")  # a still owl comes to life
        assert still.pose is None and len(still.frames) > 1
        await pilot.pause()
