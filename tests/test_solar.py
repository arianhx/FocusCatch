import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from preferences import Preferences
from solar import day_label, gregorian, month_days, solar
from stats import adjacent, bounds, summarize
from storage import Session, Store


class SolarTests(unittest.TestCase):
    def test_nowruz(self):
        for year, expected in [(1402, date(2023, 3, 21)), (1403, date(2024, 3, 20)),
                               (1404, date(2025, 3, 21)), (1405, date(2026, 3, 21))]:
            self.assertEqual(gregorian(year, 1, 1), expected)
            self.assertIn(f"1 Farvardin {year}", day_label(expected, True))
            self.assertEqual(adjacent(expected, "Year", -1, True), expected - timedelta(days=1))

    def test_esfand_lengths(self):
        self.assertEqual(month_days(1402, 12), 29)
        self.assertEqual(month_days(1403, 12), 30)
        self.assertEqual(month_days(1404, 12), 29)
        with self.assertRaises(ValueError):
            gregorian(1402, 12, 30)
        self.assertEqual(gregorian(1403, 12, 30), date(2025, 3, 20))

    def test_month_navigation_and_roundtrips(self):
        for year in (1402, 1403, 1404):
            for month in range(1, 13):
                first, last = bounds(gregorian(year, month, 2), "Month", True)
                self.assertEqual(solar(first).day, 1)
                self.assertEqual(solar(last).day, month_days(year, month))
                self.assertEqual(solar(adjacent(first, "Month", 1, True)).month, month % 12 + 1)
                for n in range((last - first).days + 1):
                    day = first + timedelta(days=n)
                    self.assertEqual(solar(day).togregorian(), day)

    def test_saturday_and_friday_cross_nowruz(self):
        day = date(2025, 3, 21)
        self.assertEqual(bounds(day, "Week", True), (date(2025, 3, 15), day))
        entries = [Session(str(i), "math", day + timedelta(days=i), 60) for i in (-6, -1, 0, 1)]
        week = summarize(entries, day, "Week", True)
        self.assertEqual([v for k, v in week.bars], [60, 0, 0, 0, 0, 60, 60])
        self.assertIn("Esfand 1403", week.label)
        self.assertIn("Farvardin 1404", week.label)
        month = summarize(entries, day - timedelta(days=1), "Month", True)
        self.assertEqual(month.label, "Esfand 1403")
        self.assertEqual(month.bars[-1], ("29–30", 60))
        year = summarize(entries, day, "Year", True)
        self.assertEqual(year.total, 120)
        self.assertEqual(year.bars[0], ("F", 120))
        self.assertEqual(year.by_subject, {"math": 120})

    def test_switch_does_not_mutate_iso_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            store = Store(path)
            store.log(store.save_subject("Math"), gregorian(1403, 12, 30), 42)
            raw = store.path.read_bytes()
            self.assertIn(b"2025-03-20,42,manual", raw)
            for calendar in ("Shamsi", "Gregorian"):
                Preferences(calendar).save(path)
                self.assertEqual(Preferences.load(path).calendar, calendar)
                self.assertEqual(raw, store.path.read_bytes())
