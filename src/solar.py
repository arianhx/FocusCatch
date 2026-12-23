"""Convert only at the calendar boundary. Journal dates remain datetime.date."""

from datetime import date

import jdatetime

MONTHS = tuple(jdatetime.date(1400, 1, 1).j_months)


def month_days(year, month):
    if month == 12:
        return 30 if jdatetime.date(year, 1, 1).isleap() else 29
    return 31 if month <= 6 else 30


def gregorian(year, month, day):
    return jdatetime.date(year, month, day).togregorian()


FIRST = gregorian(jdatetime.MINYEAR, 1, 1)
LAST = gregorian(jdatetime.MAXYEAR, 12, month_days(jdatetime.MAXYEAR, 12))


def solar(day: date):
    return jdatetime.date.fromgregorian(date=day)


def day_label(day: date, shamsi=False):
    if not shamsi:
        return day.strftime("%a, %d %b %Y")
    value = solar(day)
    return f"{day:%a}, {value.day} {MONTHS[value.month - 1]} {value.year}"


def week_label(first, last, shamsi):
    if not shamsi:
        return f"{first:%d %b} – {last:%d %b %Y}"
    start, end = solar(first), solar(last)
    left = f"{start.day} {MONTHS[start.month - 1]}"
    if start.year != end.year:
        left += f" {start.year}"
    return f"{left} – {end.day} {MONTHS[end.month - 1]} {end.year}"
