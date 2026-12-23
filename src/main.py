import os
import sys
from pathlib import Path

import flet as ft

from ui import StudyApp


async def main(page: ft.Page):
    if page.platform == ft.PagePlatform.ANDROID:
        # Both paths resolve inside the Android package, never public Documents.
        private = os.getenv("FLET_APP_STORAGE_DATA")
        root = (Path(private) if private else
                Path(await ft.StoragePaths().get_application_support_directory()) / "data")
    elif sys.platform == "win32":
        root = Path(os.environ["LOCALAPPDATA"])
    elif os.getenv("FLET_APP_STORAGE_DATA"):
        root = Path(os.environ["FLET_APP_STORAGE_DATA"])
    else:
        root = Path(await ft.StoragePaths().get_application_documents_directory())
    StudyApp(page, root / "FocusCatch").mount()


if __name__ == "__main__":
    ft.run(main)
