"""Flet presentation and interactions for FocusCatch."""

import asyncio
import math
import weakref
from datetime import date, datetime
from pathlib import Path
from uuid import uuid4

import flet as ft
import flet.canvas as cv

from appearance import CARD, GOLD, HERO, INK, MUTED, WHITE, brand, configure
from flair import chooser, flair
from focus import utc_now
from preferences import CALENDARS, THEMES, Preferences
from solar import FIRST, LAST, day_label
from solar_picker import show_picker
from sounds import FocusSounds
from stats import PERIODS, adjacent, daily_idle, pending_idle, percentage, summarize, yesterday_total
from storage import Store, manual_seconds

RED = ft.Colors.ERROR
PIE_COLORS = ("#EEAB30", "#438BDC", "#20A589", "#D96A79",
              "#9677D8", "#D37939", "#319DBD", "#8893A5")


def clock_digits(seconds):
    hours, rest = divmod(seconds, 3600)
    return f"{hours:02d}:{rest // 60:02d}:{rest % 60:02d}"


def duration(seconds):
    h, rest = divmod(seconds, 3600)
    m, s = divmod(rest, 60)
    return " ".join(f"{n}{unit}" for n, unit in [(h, "h"), (m, "m"), (s, "s")] if n) or "0m"


def reaction(today, yesterday):
    if today > yesterday:
        return "happy", f"You beat yesterday by {duration(today - yesterday)}. Nice work!"
    if today == 0:
        return "thinking", "Start small. What can you learn in five minutes?"
    if today == yesterday:
        return "thinking", "You matched yesterday. Keep that rhythm going!"
    return "rainy", "Every minute counts. Try one more short session."


def title(value):
    return ft.Text(value, size=20, weight=ft.FontWeight.W_600, color=INK,
                   style=ft.TextStyle(letter_spacing=-0.4))


def note(value):
    return ft.Text(value, size=14, color=MUTED)


def card(*controls, color=CARD):
    return ft.Container(
        ft.Column(list(controls), spacing=16, horizontal_alignment=ft.CrossAxisAlignment.STRETCH),
        bgcolor=color, padding=18, border_radius=24,
    )


def columns(left, right):
    return ft.ResponsiveRow([
        ft.Container(left, col={"xs": 12, "md": 6}),
        ft.Container(right, col={"xs": 12, "md": 6}),
    ], spacing=16, run_spacing=16)


def button(text, icon, click):
    return ft.FilledButton(text, icon=icon, on_click=click, height=48, bgcolor=GOLD, color=HERO,
                           style=ft.ButtonStyle(text_style=ft.TextStyle(size=16, weight=ft.FontWeight.W_600)))


def symbol(icon):
    return ft.Container(ft.Icon(icon, size=19, color=ft.Colors.ON_PRIMARY_CONTAINER),
                        padding=9, bgcolor=ft.Colors.PRIMARY_CONTAINER, border_radius=13)


def named(subject, text, expand=False, **style):
    """A subject's small flair icon followed by its name."""
    return ft.Row([ft.Icon(flair(subject), size=20, color=ft.Colors.PRIMARY),
                   ft.Text(text, expand=True, **style)], spacing=8, expand=expand)


def subject_breakdown(summary, subjects):
    total = summary.total
    if not total:
        return card(title("By subject"), note("No sessions in this period."))

    groups = summary.share_groups(len(PIE_COLORS))
    angle = -math.pi / 2
    size = 160
    shapes, rows = [], []
    for color, group in zip(PIE_COLORS, groups):
        seconds = sum(value for _, value in group)
        sweep = math.tau * seconds / total
        paint = ft.Paint(color=color)
        if len(groups) == 1:
            shapes.append(cv.Circle(x=size / 2, y=size / 2, radius=size / 2, paint=paint))
        else:
            shapes.append(cv.Arc(x=0, y=0, width=size, height=size, start_angle=angle,
                                 sweep_angle=sweep, use_center=True, paint=paint))
        angle += sweep
        if len(group) > 1:
            rows.append(ft.Row([
                ft.Container(width=12, height=12, bgcolor=color, border_radius=6),
                ft.Text(f"Other ({len(group)})", expand=True, weight=ft.FontWeight.W_600, color=INK),
                note(percentage(seconds, total)),
            ]))
        for sid, value in group:
            sub = subjects[sid]
            label = sub.name + (" · Deleted" if sub.archived else "")
            rows.append(ft.Column([
                ft.Row([
                    ft.Container(width=12, height=12, bgcolor=color, border_radius=6),
                    named(sub, label, expand=True, size=16, color=INK),
                    ft.Text(percentage(value, total), color=INK, weight=ft.FontWeight.W_600),
                ], spacing=8),
                ft.Row([ft.ProgressBar(value=value / total, expand=True, bar_height=7,
                                       border_radius=4, color=color,
                                       bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST),
                        ft.Text(duration(value), size=14, color=MUTED)]),
            ], spacing=3))
    pie = cv.Canvas(shapes=shapes, width=size, height=size)
    return card(title("By subject"), ft.Row([pie], alignment=ft.MainAxisAlignment.CENTER), *rows)


def action(callback, *args):
    async def handle(e):
        callback(*args)
    return handle


class StudyApp:
    def __init__(self, page, directory):
        self.page = page
        self.directory = directory
        self.sounds = FocusSounds(page)
        self.day = date.today()
        self.local_day = self.day
        self.period = "Week"
        self.selected = None
        self.clock = None
        self.body = ft.Column(expand=True, scroll=ft.ScrollMode.AUTO, spacing=16,
                              horizontal_alignment=ft.CrossAxisAlignment.STRETCH)
        self.nav = ft.NavigationBar(
            destinations=[
                ft.NavigationBarDestination(icon=ft.Icons.CALENDAR_MONTH_OUTLINED,
                                            selected_icon=ft.Icons.CALENDAR_MONTH, label="Journal"),
                ft.NavigationBarDestination(icon=ft.Icons.TIMER_OUTLINED,
                                            selected_icon=ft.Icons.TIMER, label="Focus"),
                ft.NavigationBarDestination(icon=ft.Icons.BAR_CHART_ROUNDED, label="Stats"),
                ft.NavigationBarDestination(icon=ft.Icons.AUTO_STORIES_OUTLINED,
                                            selected_icon=ft.Icons.AUTO_STORIES_ROUNDED, label="Subjects"),
            ],
            selected_index=0, on_change=self.navigate, bgcolor=CARD,
            indicator_color=ft.Colors.PRIMARY_CONTAINER, height=72,
        )

    def mount(self):
        try:
            self.store = Store(self.directory)
            self.store.migrate_legacy()
            self.preferences = Preferences.load(self.directory)
            configure(self.page, self.preferences.theme)
            self.refresh()
            if self.data.timer:
                self.go(1)
        except (ValueError, OSError) as exc:
            configure(self.page)
            self.page.add(ft.SafeArea(ft.Container(ft.Column([
                brand(), title("Journal unavailable"), ft.Text(str(exc), color=RED),
                note("Keep the original file. Restore a known-good copy before reopening."),
                ft.Text(str(self.directory), selectable=True),
            ], scroll=ft.ScrollMode.AUTO), padding=20), expand=True))
            return
        header = ft.Row([
            ft.Container(brand(), expand=True),
            ft.IconButton(ft.Icons.SETTINGS_OUTLINED, tooltip="Settings", on_click=action(self.settings)),
        ], spacing=0)
        self.page.add(ft.SafeArea(ft.Container(
            ft.Column([header, self.body,
                       ft.Container(self.nav, border_radius=22, clip_behavior=ft.ClipBehavior.ANTI_ALIAS)],
                      spacing=16,
                      horizontal_alignment=ft.CrossAxisAlignment.STRETCH),
            padding=ft.Padding.symmetric(horizontal=16, vertical=14), width=980,
        ), expand=True))
        self.page.on_resize = self.resize
        self.page.run_task(self.tick)

    def settings(self):
        calendar = ft.Dropdown(label="Calendar", value=self.preferences.calendar,
                               options=[ft.DropdownOption(key=name) for name in CALENDARS])
        theme = ft.Dropdown(label="Appearance", value=self.preferences.theme,
                            options=[ft.DropdownOption(key=name) for name in THEMES])
        sounds = ft.Switch(label="Focus sounds", value=self.preferences.sounds)
        error = ft.Text(color=RED, visible=False)

        async def apply(e):
            prefs = Preferences(calendar.value, theme.value, sounds.value)
            try:
                prefs.save(self.directory)
            except OSError as exc:
                error.value, error.visible = str(exc), True
                return
            self.preferences = prefs
            self.page.theme_mode = ft.ThemeMode[prefs.theme.upper()]
            if prefs.shamsi and not FIRST <= self.day <= LAST:
                self.day = date.today()
            self.page.pop_dialog()
            self.render()
            self.page.update()

        def transfer(handler):
            async def run(e):
                self.page.pop_dialog()
                await handler(e)
            return run

        self.page.show_dialog(ft.AlertDialog(
            title=title("Settings"), scrollable=True, inset_padding=16,
            content=ft.Column([
                calendar, theme, sounds, ft.Divider(),
                note("Backups include subjects and saved sessions. Stop Focus first to include it."),
                ft.TextButton("Export backup", icon=ft.Icons.FILE_DOWNLOAD_OUTLINED,
                              on_click=transfer(self.export_csv)),
                ft.TextButton("Import backup", icon=ft.Icons.FILE_UPLOAD_OUTLINED,
                              on_click=transfer(self.import_csv)),
                note("Import merges new entries and keeps a private copy of your current journal."),
                error,
            ], tight=True, spacing=12, width=320, horizontal_alignment=ft.CrossAxisAlignment.STRETCH),
            actions=[ft.TextButton("Cancel", on_click=action(self.page.pop_dialog)),
                     ft.FilledButton("Apply", on_click=apply)],
        ))

    def message(self, text):
        # Dialog updates can suppress Flet's end-of-event page refresh.
        self.page.update()
        self.page.show_dialog(ft.SnackBar(ft.Text(text)))

    async def navigate(self, e):
        self.render()

    def go(self, index):
        self.nav.selected_index = index
        self.render()

    def refresh(self):
        self.data = self.store.load()
        active = self.data.active()
        if self.selected not in [s.id for s in active]:
            self.selected = active[0].id if active else None
        self.render()

    def render(self):
        self.clock = None
        self.idle_label = None
        view = [self.journal, self.focus, self.statistics, self.subjects][self.nav.selected_index]
        self.body.controls = view()

    def commit(self, operation, success, dialog_error=None, *, cue=None):
        try:
            operation()
            self.refresh()
        except (ValueError, OSError) as exc:
            if dialog_error is None:
                self.message(str(exc))
            else:
                dialog_error.value = str(exc)
                dialog_error.visible = True
            return
        if dialog_error is not None:
            self.page.pop_dialog()
        self.message(success)
        if cue:
            self.page.run_task(self.sounds.play, cue, self.preferences.sounds)

    def focus_action(self, cue, operation, message):
        async def handle(e):
            self.commit(operation, message, cue=cue)
        return handle

    async def import_csv(self, e):
        try:
            files = await ft.FilePicker().pick_files(with_data=True, allow_multiple=False)
            if not files:
                return
            item = files[0]
            raw = item.bytes
            if raw is None and item.path:
                raw = Path(item.path).read_bytes()
            added = self.store.import_csv(raw or b"")
            self.refresh()
            self.message(f"Backup merged. New sessions: {added}.")
        except (ValueError, OSError, ft.FletException) as exc:
            self.message(str(exc))

    async def export_csv(self, e):
        try:
            raw = self.store.export_csv()
            name = f"FocusCatch-{date.today()}-{uuid4().hex[:8]}.csv"
            picker = ft.FilePicker()
            if self.page.platform == ft.PagePlatform.ANDROID:
                saved = await picker.save_file(file_name=name, src_bytes=raw)
                if not saved:
                    return
            else:
                folder = await picker.get_directory_path(dialog_title="Choose a backup folder")
                if not folder:
                    return
                with (Path(folder) / name).open("xb") as backup:
                    backup.write(raw)
            self.message(f"Exported {name}")
        except (ValueError, OSError, ft.FletException) as exc:
            self.message(str(exc))

    def edit_subject(self, sub=None, delete=False):
        field = ft.TextField(label="Subject name", value=sub.name if sub else "",
                             max_length=60, autofocus=True)
        icons = chooser(sub.icon if sub else "")
        error = ft.Text(color=RED, visible=False)
        heading = "Delete subject?" if delete else "Edit subject" if sub else "Add subject"

        def save():
            if delete:
                self.store.delete_subject(sub.id)
            else:
                self.selected = self.store.save_subject(field.value, sub.id if sub else None, icons.data)

        submit = action(self.commit, save, "Subject deleted." if delete else "Subject saved.", error)
        field.on_submit = submit
        self.page.show_dialog(ft.AlertDialog(
            title=title(heading), modal=True, scrollable=True, inset_padding=16,
            content=ft.Column(
                [ft.Text(f"Remove {sub.name}? Its study history will stay in your journal."), error]
                if delete else [field, note("Icon"), icons, error],
                tight=True, width=340),
            actions=[
                ft.TextButton("Cancel", on_click=action(self.page.pop_dialog)),
                ft.FilledButton("Delete" if delete else "Save", bgcolor=RED if delete else GOLD,
                                color=ft.Colors.ON_ERROR if delete else HERO, on_click=submit),
            ],
        ))

    def subjects(self):
        items = [
            ft.Row([
                symbol(flair(s)), ft.Text(s.name, expand=True, color=INK, size=16),
                ft.IconButton(ft.Icons.EDIT_OUTLINED, tooltip="Edit", on_click=action(self.edit_subject, s)),
                ft.IconButton(ft.Icons.DELETE_OUTLINE, tooltip="Delete", icon_color=RED,
                              on_click=action(self.edit_subject, s, True)),
            ], spacing=6) for s in self.data.active()
        ]
        return [columns(
            card(title("Subjects"), note("A new name or icon updates your history. Deleting keeps past sessions."),
                 button("Add subject", ft.Icons.ADD, action(self.edit_subject))),
            card(title("Active subjects"), *(items or [note("No subjects yet.")])),
        )]

    def choose_day(self, day):
        self.day = day
        self.render()

    def today(self):
        self.choose_day(date.today())

    def calendar(self):
        if self.preferences.shamsi:
            show_picker(self.page, self.day, self.choose_day)
            return

        async def selected(e):
            if e.control.value:
                value = e.control.value
                self.choose_day(value.date() if isinstance(value, datetime) else value)
        self.page.show_dialog(ft.DatePicker(value=self.day, first_date=date(1, 1, 1),
                                           last_date=date.max, on_change=selected))

    def date_row(self, period, label):
        def arrow(delta, icon, hint):
            target = adjacent(self.day, period, delta, self.preferences.shamsi)
            return ft.IconButton(icon, icon_color=WHITE, tooltip=hint, disabled=target is None,
                                 on_click=action(self.choose_day, target))
        return ft.Row([
            arrow(-1, ft.Icons.CHEVRON_LEFT, f"Previous {period.lower()}"),
            ft.TextButton(label, expand=True, style=ft.ButtonStyle(color=WHITE),
                          tooltip="Choose date", on_click=action(self.calendar)),
            arrow(1, ft.Icons.CHEVRON_RIGHT, f"Next {period.lower()}"),
        ], spacing=0)

    def total_row(self, total):
        return ft.Row([
            ft.Text(duration(total), size=34, color=GOLD, weight=ft.FontWeight.BOLD, expand=True,
                    style=ft.TextStyle(letter_spacing=-0.6)),
            ft.TextButton("Today", style=ft.ButtonStyle(color=WHITE), on_click=action(self.today)),
        ])

    def subject_picker(self):
        subjects = self.data.subjects

        async def change(e):
            self.selected = e.control.value
            e.control.leading_icon = flair(subjects[self.selected])
        return ft.Dropdown(
            label="Subject", value=self.selected, on_select=change, width=1000,
            border=ft.OutlineInputBorder(border_radius=14),
            leading_icon=flair(subjects[self.selected]),
            options=[ft.DropdownOption(key=s.id, text=s.name, leading_icon=flair(s))
                     for s in self.data.active()],
        )

    def empty_subjects(self):
        return card(title("What are you studying?"), note("Choose a name to start your journal."),
                    button("Add subject", ft.Icons.ADD, action(self.edit_subject)))

    def manual_form(self):
        if not self.selected:
            return self.empty_subjects()
        picker = self.subject_picker()
        fields = [ft.TextField(label=label, hint_text="0", expand=True,
                               border=ft.OutlineInputBorder(border_radius=14),
                               keyboard_type=ft.KeyboardType.NUMBER)
                  for label in ("Hrs", "Min", "Sec")]
        day = self.day

        def save():
            seconds = manual_seconds(*(f.value or "" for f in fields))
            self.store.log(picker.value, day, seconds)

        return card(title("Log study time"), picker, ft.Row(fields, spacing=8),
                    button("Save session", ft.Icons.CHECK_ROUNDED, action(self.commit, save, "Session saved.")))

    def confirm_delete_session(self, entry):
        subject = self.data.subjects[entry.subject_id]
        error = ft.Text(color=RED, visible=False)
        self.page.show_dialog(ft.AlertDialog(
            title=title("Delete session?"), modal=True, scrollable=True, inset_padding=16,
            content=ft.Column([
                named(subject, subject.name, size=17, weight=ft.FontWeight.W_600),
                note(day_label(entry.day, self.preferences.shamsi)),
                ft.Text(f"{entry.source.title()} · {duration(entry.seconds)}"),
                ft.Text("This also removes its idle time.", visible=bool(entry.idle), color=MUTED),
                error,
            ], tight=True, width=320),
            actions=[
                ft.TextButton("Cancel", on_click=action(self.page.pop_dialog)),
                ft.FilledButton("Delete", bgcolor=RED, color=ft.Colors.ON_ERROR,
                                on_click=action(self.commit, lambda: self.store.delete_session(entry.id),
                                                "Session deleted.", error)),
            ],
        ))

    def idle_text(self):
        timer = self.data.timer
        try:
            now = utc_now()
            if self.clock:
                seconds = timer.idle_seconds(now) if timer else 0
                return f"Idle  {clock_digits(seconds)}"
            extra = pending_idle(timer, self.day, now) if timer else 0
            return f"Idle  {duration(self.saved_idle + extra)}"
        except ValueError:
            return "Idle · Check clock"

    def idle_row(self):
        self.saved_idle = daily_idle(self.data.sessions.values(), self.day)
        self.idle_label = ft.Text(self.idle_text(), size=15, color=WHITE)
        return ft.Row([ft.Icon(ft.Icons.PAUSE_CIRCLE_OUTLINE, size=18, color=GOLD),
                       self.idle_label], spacing=7)

    def journal_header(self, total):
        date_nav = self.date_row("Day", day_label(self.day, self.preferences.shamsi))
        if self.day != date.today():
            return card(date_nav, self.total_row(total), self.idle_row(), color=HERO)
        yesterday = yesterday_total(self.data.sessions.values(), self.day)
        face, message = reaction(total, yesterday)
        return card(
            date_nav,
            ft.Row([
                ft.Column([
                    ft.Text(duration(total), size=34, color=GOLD, weight=ft.FontWeight.BOLD),
                    self.idle_row(),
                ], spacing=4, expand=True),
                ft.Image(src=f"{face}.png", height=80, width=80, fit=ft.BoxFit.CONTAIN,
                         exclude_from_semantics=True),
            ]),
            ft.Text(message, color=WHITE, size=15),
            color=HERO,
        )

    def journal(self):
        entries = [s for s in self.data.sessions.values() if s.day == self.day]
        rows = []
        for entry in reversed(entries):
            sub = self.data.subjects[entry.subject_id]
            rows.append(ft.Row([
                symbol(flair(sub)),
                ft.Column([ft.Text(sub.name, size=16, color=INK),
                           note(entry.source.title() + (" · Deleted" if sub.archived else ""))],
                          spacing=2, expand=True),
                ft.Text(duration(entry.seconds), color=INK, weight=ft.FontWeight.W_600, max_width=88),
                ft.IconButton(ft.Icons.DELETE_OUTLINE, tooltip="Delete session", icon_color=MUTED,
                              on_click=action(self.confirm_delete_session, entry)),
            ], spacing=6))
        total = sum(x.seconds for x in entries)
        header = self.journal_header(total)
        if not rows:
            rows = [note("No sessions on this day.")]
        return [columns(
            ft.Column([header, self.manual_form()], spacing=16),
            card(title("Sessions"), *rows),
        )]

    def clock_text(self):
        try:
            elapsed = self.data.timer.seconds(utc_now()) if self.data.timer else 0
        except ValueError:
            return "Check clock"
        return clock_digits(elapsed)

    def rollover(self, today):
        previous = self.local_day
        self.local_day = today
        if self.day == previous:
            self.day = today
        if self.nav.selected_index in (0, 2):
            self.render()
            self.page.update()

    async def tick(self):
        # The page outlives its native session briefly during window shutdown.
        session = weakref.ref(self.page.session)
        while session() is not None:
            await asyncio.sleep(0.25)
            if session() is None:
                return
            today = date.today()
            if today != self.local_day:
                self.rollover(today)
            timer = self.data.timer
            if not timer:
                continue
            label = self.idle_label if timer.paused_since else self.clock
            if label:
                text = self.idle_text() if timer.paused_since else self.clock_text()
                if text != label.value:
                    label.value = text
                    label.update()

    def clock_size(self):
        width = min(620, (self.page.width or 360) - 32)
        digits = max(8, len(self.clock_text()))
        return max(24, min(92, (width - 48) / (digits * 0.55)))

    async def resize(self, e):
        if self.clock:
            self.clock.size = self.clock_size()

    def focus(self):
        timer = self.data.timer
        self.clock = ft.Text(self.clock_text(), size=self.clock_size(), color=WHITE,
                             no_wrap=True, text_align=ft.TextAlign.CENTER, weight=ft.FontWeight.BOLD,
                             style=ft.TextStyle(height=1.12, letter_spacing=-1.5))
        state = "Ready to focus"
        if timer:
            state = "Focusing" if timer.running_since else "Paused"
            sub = self.data.subjects[timer.subject_id]
            command = "pause" if timer.running_since else "resume"
            icon = ft.Icons.PAUSE_ROUNDED if timer.running_since else ft.Icons.PLAY_ARROW_ROUNDED

            def stop():
                self.store.change_timer(timer, "stop")
                self.day = timer.day
                self.nav.selected_index = 0

            tools = card(
                ft.Row([symbol(flair(sub)), ft.Column([
                    title(sub.name), note(day_label(timer.day, self.preferences.shamsi)),
                ], spacing=2, expand=True)]),
                button(command.title(), icon, self.focus_action(
                    command, lambda: self.store.change_timer(timer, command),
                    "Paused." if timer.running_since else "Resumed.")),
                ft.OutlinedButton("Stop & save", icon=ft.Icons.STOP, height=48,
                                  on_click=self.focus_action("stop", stop, "Focus session saved.")),
            )
        elif self.selected:
            picker = self.subject_picker()
            tools = card(picker,
                         button("Start", ft.Icons.PLAY_ARROW_ROUNDED, self.focus_action(
                             "start", lambda: self.store.start(picker.value), "Focus started.")))
        else:
            tools = self.empty_subjects()
        self.idle_label = ft.Text(self.idle_text(), size=17, color=GOLD)
        banner = ft.Container(
            ft.Column([
                ft.Image(src="thinking.png" if timer and timer.running_since else "focus.png",
                         height=108, fit=ft.BoxFit.CONTAIN, exclude_from_semantics=True),
                ft.Text(state, size=17, weight=ft.FontWeight.W_600, color=GOLD),
                self.clock,
                self.idle_label,
            ], spacing=8, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
            gradient=ft.LinearGradient(begin=ft.Alignment.TOP_LEFT, end=ft.Alignment.BOTTOM_RIGHT,
                                       colors=["#3C3531", HERO, "#211F26"]),
            padding=ft.Padding.symmetric(vertical=16, horizontal=12),
            alignment=ft.Alignment.CENTER, border_radius=26,
        )
        return [ft.Row([ft.Container(
            ft.Column([banner, tools], spacing=16, horizontal_alignment=ft.CrossAxisAlignment.STRETCH),
            width=620, expand=True, expand_loose=True, max_width=620,
        )], alignment=ft.MainAxisAlignment.CENTER)]

    def select_period(self, period):
        self.period = period
        self.render()

    def statistics(self):
        summary = summarize(self.data.sessions.values(), self.day, self.period, self.preferences.shamsi)
        selector = ft.Container(ft.Row([
            ft.Container(
                ft.Text(period, size=14, weight=ft.FontWeight.W_600,
                        color=HERO if self.period == period else INK),
                bgcolor=GOLD if self.period == period else CARD, border_radius=14,
                height=44, expand=True, alignment=ft.Alignment.CENTER, ink=True,
                on_click=action(self.select_period, period),
            ) for period in PERIODS
        ], spacing=2), padding=4, bgcolor=CARD, border_radius=18)
        peak = max(value for _, value in summary.bars) or 1
        bars = []
        for label, value in summary.bars:
            bars.append(ft.Container(
                ft.Column([
                    ft.Container(width=28, height=max(4, 90 * value / peak), border_radius=6,
                                 bgcolor=GOLD if value else "#726C74"),
                    ft.Text(label, color=WHITE, size=12, text_align=ft.TextAlign.CENTER),
                ], spacing=7, horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    alignment=ft.MainAxisAlignment.END),
                expand=True, tooltip=f"{label}: {duration(value)}",
            ))
        chart = card(
            self.date_row(self.period, summary.label), self.total_row(summary.total),
            ft.Row(bars, height=122, spacing=3, vertical_alignment=ft.CrossAxisAlignment.END),
            ft.Text(f"{summary.count} session{'s' if summary.count != 1 else ''}",
                    color=WHITE, size=14),
            *([self.idle_row()] if self.period == "Day" else []), color=HERO,
        )
        breakdown = subject_breakdown(summary, self.data.subjects)
        return [selector, columns(chart, breakdown)]
