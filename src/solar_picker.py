"""Saturday-first Solar Hijri month picker for Flet."""

from datetime import date, timedelta

import flet as ft

from solar import FIRST, LAST, MONTHS, gregorian, month_days, solar


def show_picker(page, selected, choose):
    initial = solar(selected)
    year, month = initial.year, initial.month
    content = ft.Column(width=342, tight=True, spacing=4)

    def move(offset):
        async def change(e):
            nonlocal year, month
            year, index = divmod(year * 12 + month - 1 + offset, 12)
            month = index + 1
            draw()
            content.update()
        return change

    def pick(day):
        async def select(e):
            page.pop_dialog()
            choose(day)
            page.update()
        return select

    def draw():
        start = gregorian(year, month, 1)
        end = gregorian(year, month, month_days(year, month))

        def arrow(icon, label, offset, disabled):
            return ft.IconButton(icon, tooltip=label, on_click=move(offset), disabled=disabled)

        def centered(text):
            return ft.Text(text, text_align=ft.TextAlign.CENTER, expand=True, size=14)

        content.controls = [
            ft.Row([
                arrow(ft.Icons.KEYBOARD_DOUBLE_ARROW_LEFT, "Previous year", -12,
                      year == solar(FIRST).year),
                centered(str(year)),
                arrow(ft.Icons.KEYBOARD_DOUBLE_ARROW_RIGHT, "Next year", 12,
                      year == solar(LAST).year),
            ]),
            ft.Row([
                arrow(ft.Icons.CHEVRON_LEFT, "Previous month", -1, start == FIRST),
                centered(MONTHS[month - 1]),
                arrow(ft.Icons.CHEVRON_RIGHT, "Next month", 1, end == LAST),
            ]),
            ft.Row([centered(s) for s in ("Sa", "Su", "Mo", "Tu", "We", "Th", "Fr")], spacing=0),
        ]
        cells = [ft.Container(expand=True) for _ in range((start.weekday() - 5) % 7)]
        for n in range(1, (end - start).days + 2):
            day = start + timedelta(days=n - 1)
            cells.append(ft.Container(
                ft.Text(str(n), color=ft.Colors.ON_PRIMARY if selected == day else ft.Colors.ON_SURFACE,
                        weight=ft.FontWeight.BOLD if day == date.today() else ft.FontWeight.NORMAL),
                bgcolor=ft.Colors.PRIMARY if selected == day else None,
                alignment=ft.Alignment.CENTER, height=40, expand=True, border_radius=16,
                ink=True, on_click=pick(day), tooltip=f"{year}/{month:02d}/{n:02d}",
            ))
        cells.extend(ft.Container(expand=True) for _ in range(-len(cells) % 7))
        content.controls.extend(ft.Row(cells[i:i + 7], spacing=0) for i in range(0, len(cells), 7))

    draw()
    page.show_dialog(ft.AlertDialog(
        content=content, scrollable=True, inset_padding=14, content_padding=14,
        actions=[ft.TextButton("Today", on_click=pick(date.today())),
                 ft.TextButton("Cancel", on_click=lambda e: page.pop_dialog())],
    ))
