"""Small standalone device check, also supplies the app's shared styling."""

from datetime import date, timedelta

import flet as ft

INK = "#172D37"
MUTED = "#566C75"
PAPER = "#F2F6F6"
TEAL = "#006C61"
MINT = "#B7F2D8"
WHITE = "#FFFFFF"


def configure(page: ft.Page):
    page.title = "FocusCatch"
    page.theme_mode = ft.ThemeMode.LIGHT
    page.theme = ft.Theme(color_scheme_seed=TEAL)
    page.bgcolor = PAPER
    page.padding = 0
    page.horizontal_alignment = ft.CrossAxisAlignment.CENTER


def brand():
    return ft.Row([
        ft.Container(ft.Icon(ft.Icons.AUTO_STORIES_ROUNDED, color=MINT, size=23),
                     padding=9, bgcolor=INK, border_radius=13),
        ft.Text("FocusCatch", size=23, weight=ft.FontWeight.BOLD, color=INK),
    ])


def main(page: ft.Page):
    configure(page)
    day = date.today()
    label = ft.Text(day.strftime("%A, %d %b %Y"), size=20, color=WHITE)

    def move(delta):
        def click(e):
            nonlocal day
            day += timedelta(days=delta)
            label.value = day.strftime("%A, %d %b %Y")
        return click

    page.add(ft.SafeArea(ft.Container(
        ft.Column([
            brand(),
            ft.Container(ft.Column([
                ft.Text("Study day", color=MINT),
                label,
                ft.Row([
                    ft.IconButton(ft.Icons.ARROW_BACK, icon_color=WHITE,
                                  tooltip="Previous day", on_click=move(-1)),
                    ft.IconButton(ft.Icons.ARROW_FORWARD, icon_color=WHITE,
                                  tooltip="Next day", on_click=move(1)),
                ]),
            ]), padding=22, bgcolor=INK, border_radius=20),
        ], spacing=20, scroll=ft.ScrollMode.AUTO),
        padding=20, width=580,
    ), expand=True))


if __name__ == "__main__":
    ft.run(main)
