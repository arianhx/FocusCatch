"""Render a Windows Flet screen in isolation and exit after capturing it."""

import asyncio
import os
import sys
import tempfile
import traceback
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

import flet as ft

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
output = ROOT / "build" / "previews"
stage = sys.argv[1]
success = False


def descendants(control):
    yield control
    for child in getattr(control, "controls", ()):
        yield from descendants(child)
    content = getattr(control, "content", None)
    if isinstance(content, ft.Control):
        yield from descendants(content)


async def exercise(page, folder):
    """Drive real Flet callbacks with disposable Windows application data."""
    from appearance import GOLD
    from flair import FLAIRS
    from main import main
    from storage import Subject
    from ui import StudyApp

    app = StudyApp(page, Path(folder) / "FocusCatch")
    with patch.dict(os.environ, LOCALAPPDATA=folder), patch("main.StudyApp", return_value=app) as factory:
        await main(page)
        factory.assert_called_once_with(page, app.directory)

    async def click(label):
        control = next(c for c in descendants(app.body)
                       if getattr(c, "content", None) == label or c.tooltip == label)
        await control.on_click(None)

    async def submit(label, name=None, icon=None):
        with patch.object(page, "show_dialog", wraps=page.show_dialog) as show:
            await click(label)
            dialog = show.call_args.args[0]
            if name:
                dialog.content.controls[0].value = name
            if icon:
                grid = dialog.content.controls[2]
                cell = next(c for c in grid.controls if c.data == icon)
                await asyncio.sleep(0.3)
                await cell.on_click(None)
                assert [c.data for c in grid.controls if c.bgcolor == GOLD] == [icon]
            await dialog.actions[-1].on_click(None)
        assert not dialog.open
        page.pop_dialog()

    def shown(key):
        return sum(isinstance(c, ft.Icon) and c.icon == FLAIRS[key] for c in descendants(app.body))

    await submit("Add subject", "Physics")
    sid = app.selected
    assert app.data.subjects[sid].icon == "" and b",Physics,,,,active," in app.store.path.read_bytes()
    app.go(3)
    assert shown("") == 1 and not shown("physics")
    await submit("Edit", icon="physics")
    assert app.data.subjects[sid] == Subject(sid, "Physics", icon="physics") and shown("physics") == 1
    app.go(0)
    def face():
        return next((c.src for c in descendants(app.body) if isinstance(c, ft.Image)), None)

    picker = next(c for c in descendants(app.body) if isinstance(c, ft.Dropdown))
    assert picker.leading_icon == picker.options[0].leading_icon == FLAIRS["physics"]
    assert face() == "thinking.png"
    for control in descendants(app.body):
        if isinstance(control, ft.TextField) and control.label == "Min":
            control.value = "25"
    await click("Save session")
    assert next(iter(app.data.sessions.values())).seconds == 1500
    assert face() == "happy.png" and shown("physics") == 1
    page.pop_dialog()
    app.choose_day(date.today() - timedelta(days=1))
    assert face() is None
    app.store.log(sid, app.day, 1500)
    app.refresh()
    app.today()
    assert face() == "thinking.png"
    app.go(1)
    await click("Start")
    assert face() == "thinking.png" and shown("physics") == 1
    await asyncio.sleep(1.3)
    await click("Pause")
    assert app.data.timer.running_since is None
    frozen = app.clock.value
    await asyncio.sleep(1.35)
    assert app.clock.value == frozen and app.idle_label.value != "Idle  00:00:00"
    await click("Resume")
    await click("Stop & save")
    assert app.data.timer is None and len(app.data.sessions) == 3
    assert face() == "happy.png"
    assert app.idle_label.value != "Idle  0m"
    app.go(2)
    app.select_period("Day")
    assert app.idle_label.value != "Idle  0m" and shown("physics") == 1
    app.go(0)
    with patch.object(page, "show_dialog", wraps=page.show_dialog) as show:
        await click("Delete session")
        dialog = show.call_args.args[0]
        mark, name = dialog.content.controls[0].controls
        assert mark.icon == FLAIRS["physics"] and name.value == "Physics"
        await dialog.actions[0].on_click(None)
        assert len(app.store.load().sessions) == 3
    await submit("Delete session")
    assert [s.source for s in app.data.sessions.values()] == ["manual", "manual"]
    assert face() == "thinking.png"
    assert app.idle_label.value == "Idle  0m"
    app.choose_day(date.today() - timedelta(days=1))
    await submit("Delete session")
    app.today()
    assert face() == "happy.png"
    app.local_day = date.today() - timedelta(days=1)
    app.day = app.local_day
    app.rollover(date.today())
    assert app.day == date.today() and face() == "happy.png"
    app.go(3)
    await submit("Edit", "Mechanics")
    assert app.data.subjects[sid] == Subject(sid, "Mechanics", icon="physics")
    await submit("Delete")
    assert app.data.subjects[sid] == Subject(sid, "Mechanics", True, "physics")
    assert len(app.data.sessions) == 1
    app.go(2)
    assert shown("physics") == 1
    for period in ("Week", "Month", "Year", "Day"):
        app.select_period(period)
        page.update()


async def preview(page: ft.Page):
    global success
    try:
        output.mkdir(parents=True, exist_ok=True)
        page.window.width = int(sys.argv[2]) if len(sys.argv) > 2 else 400
        page.window.height = 760
        page.update()
        with tempfile.TemporaryDirectory() as folder:
            if stage == "first":
                from first_screen import main
                main(page)
            elif stage == "flow":
                await exercise(page, folder)
            else:
                from ui import StudyApp
                from storage import Store
                store = Store(Path(folder))
                if stage in ("single", "many"):
                    store.log(store.save_subject("Computer science", icon="code"), date.today(), 3600)
                    if stage == "many":
                        for i in range(1, 15):
                            store.log(store.save_subject(f"Course {i}"), date.today(), i * 45)
                elif stage not in ("empty", "no-stats"):
                    for name, seconds, icon in [("Physics", 2700, "physics"), ("Art history", 1800, "art"),
                                                ("Calculus", 4500, "")]:
                        sid = store.save_subject(name, icon=icon)
                        store.log(sid, date.today(), seconds)
                        if stage in ("stats", "year"):
                            monday = date.today() - timedelta(days=date.today().weekday())
                            for i in range(7):
                                store.log(sid, monday + timedelta(days=i), seconds * (1 + (i * 3) % 5) // 6)
                if stage == "behind":
                    store.log(sid, date.today() - timedelta(days=1), 12000)
                if stage in ("focus", "paused"):
                    store.start(sid)
                    if stage == "paused":
                        await asyncio.sleep(1.1)
                        store.change_timer(store.load().timer, "pause")
                app = StudyApp(page, Path(folder))
                app.mount()
                if len(sys.argv) > 3:
                    from preferences import Preferences
                    mode = sys.argv[3]
                    with patch.object(page, "show_dialog", wraps=page.show_dialog) as show:
                        app.settings()
                        dialog = show.call_args.args[0]
                        dialog.content.controls[1].value = mode
                        dialog.content.controls[2].value = False
                        await dialog.actions[-1].on_click(None)
                    assert Preferences.load(Path(folder)).theme == mode
                    assert Preferences.load(Path(folder)).sounds is False
                    assert page.theme_mode == ft.ThemeMode[mode.upper()]
                if stage == "solar":
                    with patch.object(page, "show_dialog", wraps=page.show_dialog) as show:
                        app.settings()
                        dialog = show.call_args.args[0]
                        dialog.content.controls[0].value = "Shamsi"
                        await dialog.actions[-1].on_click(None)
                        app.choose_day(date(2025, 3, 21))
                        app.calendar()
                        dialog = show.call_args.args[0]
                        async def choose(label):
                            cell = next(c for c in descendants(dialog.content) if c.tooltip == label)
                            await cell.on_click(None)
                        await choose("Previous month")
                        await asyncio.sleep(0.35)
                        await choose("1403/12/30")
                        assert app.day == date(2025, 3, 20)
                        app.go(2)
                        app.select_period("Month")
                elif stage == "icons":
                    # Dialogs live outside the page body, so capture this window's pixels.
                    import ctypes
                    from PIL import ImageGrab
                    ctypes.windll.user32.SetProcessDPIAware()
                    page.window.left, page.window.top, page.window.always_on_top = 40, 40, True
                    app.go(3)
                    app.edit_subject(app.data.active()[-1])
                    page.update()
                    await asyncio.sleep(1.2)
                    scale = ctypes.windll.user32.GetDpiForSystem() / 96
                    box = [round(v * scale) for v in (40, 40, 40 + page.window.width, 40 + page.window.height)]
                    ImageGrab.grab(bbox=box).save(output / "icons-dialog.png")
                    page.pop_dialog()
                elif stage == "subjects":
                    app.go(3)
                elif stage in ("stats", "year", "no-stats", "single", "many"):
                    import flet.canvas as cv
                    app.go(2)
                    if stage == "year":
                        app.select_period("Year")
                    controls = list(descendants(app.body))
                    pies = [c for c in controls if isinstance(c, cv.Canvas)]
                    labels = [c.value for c in controls if isinstance(c, ft.Text)]
                    if stage == "no-stats":
                        assert not pies and "No sessions in this period." in labels
                    elif stage == "single":
                        assert isinstance(pies[0].shapes[0], cv.Circle) and "100%" in labels
                    elif stage == "many":
                        assert len(pies[0].shapes) == 8 and "Other (8)" in labels
                        assert all(f"Course {i}" in labels for i in range(1, 15))
                    else:
                        assert len(pies[0].shapes) == 3
                elif stage == "focus":
                    assert app.nav.selected_index == 1
                    previous = app.clock.value
                    await asyncio.sleep(1.4)
                    assert app.clock.value != previous
                elif stage == "journal":
                    assert len(app.data.sessions) == 3
                    app.edit_subject()
                    await asyncio.sleep(0.25)
                    dialog = page.pop_dialog()
                    assert dialog is not None
                    app.calendar()
                    await asyncio.sleep(0.25)
                    page.pop_dialog()
            body = page.controls.pop()
            body.expand = False
            shot = ft.Screenshot(content=ft.Container(body, bgcolor=page.bgcolor),
                                 expand=True)
            page.add(shot)
            await asyncio.sleep(0.7)
            png = await shot.capture(pixel_ratio=1)
            assert png.startswith(b"\x89PNG")
            suffix = f"-{sys.argv[3]}" if len(sys.argv) > 3 else ""
            (output / f"{stage}{suffix}.png").write_bytes(png)
            print(f"Rendered {stage}: {len(png)} bytes", flush=True)
            success = True
    except Exception:
        traceback.print_exc()
    finally:
        await page.window.destroy()


if __name__ == "__main__":
    ft.run(preview, assets_dir=str(ROOT / "src" / "assets"))
    sys.exit(0 if success else 1)
