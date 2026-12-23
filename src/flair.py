"""Subject flair: the saved key, its Material icon and the chooser grid."""

import flet as ft

from appearance import GOLD, HERO, INK

# The empty key is the default book, so journals without icons stay unchanged.
# Keys are saved in the CSV: add new ones freely, but never rename or remove one.
FLAIRS = {
    "": ft.Icons.AUTO_STORIES_OUTLINED,
    "reading": ft.Icons.MENU_BOOK_OUTLINED,
    "writing": ft.Icons.EDIT_NOTE,
    "language": ft.Icons.TRANSLATE,
    "math": ft.Icons.CALCULATE_OUTLINED,
    "formula": ft.Icons.FUNCTIONS,
    "science": ft.Icons.SCIENCE_OUTLINED,
    "biology": ft.Icons.BIOTECH_OUTLINED,
    "physics": ft.Icons.BOLT_OUTLINED,
    "space": ft.Icons.ROCKET_LAUNCH_OUTLINED,
    "nature": ft.Icons.ECO_OUTLINED,
    "health": ft.Icons.MEDICAL_SERVICES_OUTLINED,
    "code": ft.Icons.CODE,
    "computer": ft.Icons.COMPUTER_OUTLINED,
    "engineering": ft.Icons.ENGINEERING_OUTLINED,
    "design": ft.Icons.ARCHITECTURE,
    "history": ft.Icons.HISTORY_EDU_OUTLINED,
    "civics": ft.Icons.ACCOUNT_BALANCE_OUTLINED,
    "law": ft.Icons.GAVEL_OUTLINED,
    "geography": ft.Icons.PUBLIC,
    "economics": ft.Icons.TRENDING_UP,
    "mind": ft.Icons.PSYCHOLOGY_OUTLINED,
    "art": ft.Icons.PALETTE_OUTLINED,
    "music": ft.Icons.MUSIC_NOTE_OUTLINED,
    "sport": ft.Icons.FITNESS_CENTER,
    "exam": ft.Icons.QUIZ_OUTLINED,
    "school": ft.Icons.SCHOOL_OUTLINED,
    "idea": ft.Icons.LIGHTBULB_OUTLINE,
    "star": ft.Icons.STAR_BORDER_ROUNDED,
    "cat": ft.Icons.PETS,
}
CELL, GAP, PER_ROW = 44, 8, 5  # Five columns fit a 360-wide phone dialog.


def flair(subject):
    """A key saved by a newer version falls back to the book."""
    return FLAIRS.get(subject.icon, FLAIRS[""])


def chooser(selected=""):
    """A tappable icon grid. `data` holds the chosen key."""
    grid = ft.Row(wrap=True, spacing=GAP, run_spacing=GAP, data=selected,
                  width=PER_ROW * CELL + (PER_ROW - 1) * GAP)

    def paint():
        for cell in grid.controls:
            chosen = cell.data == grid.data
            cell.bgcolor = GOLD if chosen else ft.Colors.SURFACE_CONTAINER_HIGH
            cell.content.color = HERO if chosen else INK

    def pick(key):
        async def handle(e):
            grid.data = key
            paint()
            grid.update()
        return handle

    grid.controls = [
        ft.Container(ft.Icon(icon, size=20), data=key, width=CELL, height=CELL, border_radius=13,
                     alignment=ft.Alignment.CENTER, ink=True, tooltip=(key or "book").title(),
                     on_click=pick(key))
        for key, icon in FLAIRS.items()
    ]
    paint()
    return grid
