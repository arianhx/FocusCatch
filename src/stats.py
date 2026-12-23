"""Local calendar windows and chart data, independent of Flet and disk I/O."""

import calendar
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Iterable

from solar import FIRST, LAST, MONTHS, day_label, gregorian, month_days, solar, week_label
from focus import SECOND, Timer, completed_idle
from storage import Session

PERIODS = ("Day", "Week", "Month", "Year")


def daily_idle(entries: Iterable[Session], day: date) -> int:
    # A focus session may start on a different day than its pauses.
    return sum(amount // SECOND for entry in entries for local_day, amount in entry.idle
               if local_day == day)


def pending_idle(timer: Timer, day: date, now) -> int:
    return dict(completed_idle(timer.idle_days(now))).get(day, timedelta()) // SECOND


def yesterday_total(entries: Iterable[Session], today: date) -> int:
    yesterday = today - timedelta(days=1)
    return sum(entry.seconds for entry in entries if entry.day == yesterday)


@dataclass(frozen=True)
class Summary:
    label: str
    by_subject: dict[str, int]
    bars: list[tuple[str, int]]
    count: int

    @property
    def total(self):
        return sum(self.by_subject.values())

    def share_groups(self, limit=8):
        """Largest first; keep the full per-subject detail in the last slice."""
        ranked = sorted(self.by_subject.items(), key=lambda item: -item[1])
        if len(ranked) <= limit:
            return [[item] for item in ranked]
        return [[item] for item in ranked[:limit - 1]] + [ranked[limit - 1:]]


def percentage(seconds, total):
    if not total or not seconds:
        return "0%"
    if seconds == total:
        return "100%"
    value = 100 * seconds / total
    if value < 0.1:
        return "<0.1%"
    if value > 99.9:
        return ">99.9%"
    return f"{value:.1f}".removesuffix(".0") + "%"


def bounds(day: date, period: str, shamsi=False):
    if period == "Day":
        return day, day
    if period == "Week":
        start = day.toordinal() - (day.weekday() - (5 if shamsi else 0)) % 7
        low, high = (FIRST, LAST) if shamsi else (date.min, date.max)
        return (date.fromordinal(max(low.toordinal(), start)),
                date.fromordinal(min(high.toordinal(), start + 6)))
    if shamsi:
        value = solar(day)
        year, month = value.year, value.month
        if period == "Month":
            return gregorian(year, month, 1), gregorian(year, month, month_days(year, month))
        if period == "Year":
            return gregorian(year, 1, 1), gregorian(year, 12, month_days(year, 12))
        raise ValueError("Unknown period.")
    if period == "Month":
        return day.replace(day=1), day.replace(day=calendar.monthrange(day.year, day.month)[1])
    if period == "Year":
        return date(day.year, 1, 1), date(day.year, 12, 31)
    raise ValueError("Unknown period.")


def adjacent(day, period, direction, shamsi=False):
    first, last = bounds(day, period, shamsi)
    ordinal = first.toordinal() - 1 if direction < 0 else last.toordinal() + 1
    low, high = (FIRST, LAST) if shamsi else (date.min, date.max)
    return date.fromordinal(ordinal) if low.toordinal() <= ordinal <= high.toordinal() else None


def summarize(entries: Iterable[Session], day: date, period: str, shamsi=False) -> Summary:
    first, last = bounds(day, period, shamsi)
    current = solar(day) if shamsi else day
    if period == "Day":
        label = day_label(day, shamsi)
        labels = ["Manual", "Focus"]
    elif period == "Week":
        label = week_label(first, last, shamsi)
        labels = list("SSMTWTF" if shamsi else "MTWTFSS")
    elif period == "Month":
        label = f"{MONTHS[current.month - 1]} {current.year}" if shamsi else day.strftime("%B %Y")
        length = (last - first).days + 1
        labels = [f"{i}–{min(i + 6, length)}" if i < length else str(i)
                  for i in range(1, length + 1, 7)]
    else:
        label = str(current.year)
        labels = [name[0] for name in MONTHS] if shamsi else list("JFMAMJJASOND")

    totals = {}
    values = [0] * len(labels)
    count = 0
    for entry in entries:
        if not first <= entry.day <= last:
            continue
        count += 1
        sid = entry.subject_id
        totals[sid] = totals.get(sid, 0) + entry.seconds
        if period == "Day":
            index = int(entry.source == "focus")
        elif period == "Week":
            index = (entry.day.weekday() - (5 if shamsi else 0)) % 7
        elif period == "Month":
            index = (entry.day - first).days // 7
        else:
            index = (solar(entry.day) if shamsi else entry.day).month - 1
        values[index] += entry.seconds
    return Summary(label, totals, list(zip(labels, values)), count)
