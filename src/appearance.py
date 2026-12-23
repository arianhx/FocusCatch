"""Material color roles follow platform changes without rebuilding forms."""

import flet as ft

INK = ft.Colors.ON_SURFACE
MUTED = ft.Colors.ON_SURFACE_VARIANT
CARD = ft.Colors.SURFACE_CONTAINER_LOWEST
HERO = "#282529"
GOLD = "#FFD164"
WHITE = "#FFFFFF"


def theme(dark):
    return ft.Theme(
        use_material3=True,
        color_scheme_seed="#EFAC29",
        color_scheme=ft.ColorScheme(
            primary=GOLD if dark else "#805000",
            on_primary="#352300" if dark else WHITE,
            primary_container="#553F1C" if dark else "#FFEBBC",
            on_primary_container="#FFE4A2" if dark else "#442D00",
            surface="#171619" if dark else "#F7F5F1",
            surface_container_lowest="#242326" if dark else WHITE,
            surface_container_highest="#413E42" if dark else "#EDE9E2",
            on_surface="#FAF6EE" if dark else "#27242A",
            on_surface_variant="#C8C2B9" if dark else "#635F5A",
            outline="#999389" if dark else "#857F76",
            outline_variant="#484449" if dark else "#DFDAD0",
        ),
    )


def configure(page, mode="System"):
    page.title = "FocusCatch"
    page.theme = theme(False)
    page.dark_theme = theme(True)
    page.theme_mode = ft.ThemeMode[mode.upper()]
    page.bgcolor = ft.Colors.SURFACE
    page.padding = 0
    page.horizontal_alignment = ft.CrossAxisAlignment.CENTER


def brand():
    return ft.Row([
        ft.Image(src="icon.png", width=42, height=42, exclude_from_semantics=True),
        ft.Text("FocusCatch", size=23, weight=ft.FontWeight.BOLD, color=INK,
                style=ft.TextStyle(letter_spacing=-0.7)),
    ])
