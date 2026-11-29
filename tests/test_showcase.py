"""The showcase demo runs, and shows every exported component."""

import importlib.util
from pathlib import Path

import pytest
from components.examples import ABSTRACT, exported_components

from tui_z import (
    Button,
    Checkbox,
    Dialog,
    NotificationCenter,
    Owl,
    RadioGroup,
    Select,
    Sidebar,
    TabView,
    Toast,
    ToastStack,
)

SHOWCASE = Path(__file__).parent.parent / "demos" / "showcase.py"


@pytest.fixture(scope="module")
def showcase_module():
    spec = importlib.util.spec_from_file_location("showcase", SHOWCASE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


async def test_showcase_uses_every_component(showcase_module):
    app = showcase_module.Showcase()
    async with app.run_test(size=(200, 60)) as pilot:
        await pilot.pause(0.5)
        await pilot.press("t")  # a toast: Toast + ToastStack
        await pilot.press("d")  # a dialog
        await pilot.pause()
        seen = {type(w) for w in app.query("*")} | {type(w) for w in app.screen.query("*")} | {type(app.screen)}
        missing = {c for c in exported_components() | (ABSTRACT - {app.__class__}) if not any(
            issubclass(s, c) for s in seen)}
        assert not missing, f"add these to demos/showcase.py: {sorted(c.__name__ for c in missing)}"
        assert isinstance(app.screen, Dialog)
        await pilot.press("escape")
        await pilot.pause()


async def test_showcase_interactions(showcase_module):
    app = showcase_module.Showcase()
    async with app.run_test(size=(200, 60)) as pilot:
        await pilot.pause(0.3)
        tabs = app.query_one("#tabs", TabView)
        for key, tab in zip("12345678", [t[0] for t in showcase_module.TABS]):
            await pilot.press(key)
            assert tabs.active == tab
        assert not app.on_dashboard  # live updates pause off the dashboard

        await pilot.press("4")
        app._press_toast_burst()  # 5 toasts, at most TW_TOAST_MAX on screen
        await pilot.pause()
        stack = app.screen.query_one(ToastStack)
        assert len(stack.toasts) == app.TW_TOAST_MAX
        app._toast_from_form()
        app._press_toast_repeat()
        await pilot.pause()
        assert stack.toasts[0].count == 2  # the repeat merged into the newest toast (top: first)

        inbox = app.query_one("#inbox", Sidebar)
        await pilot.press("i")
        await pilot.pause()
        assert not inbox.collapsed and app.query_one("#center", NotificationCenter).unread == 0

        app._press_dialog_delete()
        await pilot.pause()
        await pilot.press("enter")  # the focused button is "Delete"
        await pilot.pause()
        assert any(t.title == "Deleted" for t in app.screen.query(Toast))


async def test_showcase_mascot_controls(showcase_module):
    app = showcase_module.Showcase()
    app.live = False
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        app._tick_owls()  # the example owls are on a hidden tab: left alone
        assert all(app.query_one(f"#{i}", Owl).playing == "idle" for i, _ in showcase_module.OWL_EXAMPLES)

        await pilot.press("8")
        await pilot.pause()
        owl = app.query_one("#stage-owl", Owl)
        assert owl.playing == "dance" and owl.is_on_screen

        app.query_one("#owl-loop", RadioGroup).index = showcase_module.OWL_LOOPS.index("sleep")
        await pilot.pause()
        assert (owl.playing, owl.animation) == ("sleep", "sleep")

        app.query_one("#owl-once", Select).value = "wave"
        await pilot.click(next(b for b in app.query(Button) if b.name == "owl-play"))
        await pilot.pause()
        assert (owl.playing, owl.animation) == ("wave", "sleep")
        assert "'sleep'" in str(app.query_one("#owl-note").render())

        for accessory in ("monocle", "top_hat"):  # the Wear checkboxes dress the stage owl
            await pilot.click(app.query_one(f"#wear-{accessory}", Checkbox))
            await pilot.pause()
        assert owl.outfit == ("top_hat", "monocle") and owl.cell_size == (14, 9)
        await pilot.click(app.query_one("#wear-top_hat", Checkbox))
        await pilot.pause()
        assert owl.outfit == ("monocle",)

        app._tick_owls()  # the example cards replay their emote while on screen
        assert app.query_one("#owl-welcome", Owl).playing == "wave"


@pytest.mark.parametrize("size", [(80, 24), (120, 40), (200, 60)])
async def test_sidebar_owl_is_fully_visible(showcase_module, size):
    app = showcase_module.Showcase()
    app.live = False
    async with app.run_test(size=size) as pilot:
        await pilot.pause()
        owl = app.query_one("#sidebar-owl", Owl)
        assert owl.region.size == owl.cell_size and app.screen.region.contains_region(owl.region)


async def test_owl_timer_survives_the_screen_going_away(showcase_module):
    """The emote timer can fire while the app shuts down (seen on a slow CI runner)."""
    app = showcase_module.Showcase()
    app.live = False
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        await app.query_one("#tabs", TabView).remove()  # what teardown does: the widgets go, the timer stays
        await pilot.pause()
        app._tick_owls()  # no NoMatches
