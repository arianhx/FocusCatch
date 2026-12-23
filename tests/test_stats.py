import unittest
from datetime import date

from stats import PERIODS, adjacent, bounds, percentage, summarize
from storage import Session


class StatisticsTests(unittest.TestCase):
    def test_subject_shares_and_small_slices(self):
        day = date(2025, 3, 21)
        entries = [Session("1", "top", day, 36000)]
        self.assertEqual(summarize([], day, "Day").share_groups(), [])
        self.assertEqual(summarize(entries, day, "Day").share_groups(), [[("top", 36000)]])
        self.assertEqual(percentage(1, 1), "100%")
        self.assertEqual(percentage(1, 36001), "<0.1%")
        self.assertEqual(percentage(36000, 36001), ">99.9%")
        self.assertEqual(percentage(1, 3), "33.3%")
        entries += [Session(str(i), str(i), day, i) for i in range(2, 22)]
        entries.append(Session("x", "outside", date(2021, 3, 21), 100))
        for shamsi in (True, False):
            for period in PERIODS:
                summary = summarize(entries, day, period, shamsi)
                groups = summary.share_groups()
                self.assertEqual(len(groups), 8)
                self.assertEqual(len(groups[-1]), 14)
                self.assertEqual(dict(item for group in groups for item in group), summary.by_subject)
                self.assertNotIn("outside", summary.by_subject)

    def test_week_starts_monday_across_year_boundary(self):
        day = date(2025, 1, 1)
        self.assertEqual(bounds(day, "Week"), (date(2024, 12, 30), date(2025, 1, 5)))
        self.assertEqual(adjacent(day, "Week", 1), date(2025, 1, 6))
        self.assertEqual(adjacent(day, "Month", -1), date(2024, 12, 31))
        self.assertEqual(adjacent(date.max, "Year", 1), None)

    def test_totals_chart_and_subjects(self):
        leap = date(2024, 2, 29)
        entries = [
            Session("a", "math", date(2023, 12, 31), 1000),
            Session("b", "art", date(2024, 2, 1), 100),
            Session("c", "math", leap, 45),
            Session("d", "art", leap, 25, "focus"),
            Session("e", "math", date(2024, 3, 1), 50),
            Session("f", "deleted", date(2024, 12, 31), 10),
        ]
        for period, expected in [("Day", 70), ("Week", 120), ("Month", 170), ("Year", 230)]:
            summary = summarize(entries, leap, period)
            self.assertEqual(summary.total, expected)
            self.assertEqual(sum(n for _, n in summary.bars), expected)
        self.assertEqual(summarize(entries, leap, "Day").bars, [("Manual", 45), ("Focus", 25)])
        self.assertEqual(summarize(entries, leap, "Month").bars[-1], ("29", 70))
        self.assertEqual(summarize(entries, leap, "Year").by_subject,
                         {"math": 95, "art": 125, "deleted": 10})
        self.assertEqual(summarize([], leap, "Week").total, 0)
