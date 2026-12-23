"""Windows entry point. The optional installation check only runs in a sandbox."""

import asyncio
import os
from pathlib import Path
import sys
import tempfile
import traceback

import flet as ft

from flair import FLAIRS
from main import main
from sounds import ASSETS


def descendants(control):
    yield control
    for child in getattr(control, "controls", ()):
        yield from descendants(child)
    child = getattr(control, "content", None)
    if isinstance(child, ft.Control):
        yield from descendants(child)


async def check_install(page):
    root = Path(os.environ["LOCALAPPDATA"]).resolve()
    if root.parent != Path(tempfile.gettempdir()).resolve() or not root.name.startswith("FocusCatch-test-"):
        await page.window.destroy()
        return
    try:
        for name in ("happy.png", "thinking.png", "rainy.png", "start.wav",
                     "pause.wav", "resume.wav", "stop.wav"):
            if not (ASSETS / name).is_file():
                raise RuntimeError(f"Missing packaged asset: {name}")
        await main(page)
        controls = list(descendants(page.controls[0]))
        picker = next(c for c in controls if isinstance(c, ft.Dropdown))
        if len(picker.options) != 1 or picker.options[0].text != "Package test":
            raise RuntimeError("Expected the temporary journal.")
        if not picker.leading_icon == picker.options[0].leading_icon == FLAIRS["cat"]:
            raise RuntimeError("Expected the saved subject icon.")
        if sys.argv[1] == "--check-save":
            minutes = next(c for c in controls if isinstance(c, ft.TextField) and c.label == "Min")
            save = next(c for c in controls if isinstance(c, ft.FilledButton) and c.content == "Save session")
            minutes.value = "7"
            await save.on_click(None)
        if not any(isinstance(c, ft.Text) and c.value == "7m" for c in descendants(page.controls[0])):
            raise RuntimeError("The saved session was not displayed.")
        if not any(isinstance(c, ft.Image) and c.src == "happy.png" for c in descendants(page.controls[0])):
            raise RuntimeError("Expected the happy cat for today's saved time.")
        await asyncio.sleep(0.4)
        (root / sys.argv[1][2:]).write_text("OK", encoding="utf-8")
    except Exception:
        (root / "error.txt").write_text(traceback.format_exc(), encoding="utf-8")
    finally:
        await page.window.destroy()


if __name__ == "__main__":
    checking = sys.argv[1:] in (["--check-save"], ["--check-reopen"])
    ft.run(check_install if checking else main)
