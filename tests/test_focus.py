import tempfile
import unittest
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from stats import daily_idle, pending_idle, summarize
from storage import Store, decode, encode


class FocusTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.store = Store(self.root)
        self.sid = self.store.save_subject("Physics")
        self.start = datetime(2026, 1, 1, 23, 59, tzinfo=timezone.utc)
        clock = patch("storage.utc_now", return_value=self.start)
        self.now = clock.start()
        self.addCleanup(clock.stop)
        self.store.start(self.sid)

    def reopen(self):
        self.store = Store(self.root)
        return self.store.load().timer

    def test_running_paused_resume_and_stop_after_restart(self):
        running = self.reopen()
        self.now.return_value += timedelta(seconds=61.75)
        self.store.change_timer(running, "pause")
        self.now.return_value += timedelta(hours=4)
        paused = self.reopen()
        self.assertEqual(paused.seconds(self.now()), 61)
        self.store.change_timer(paused, "resume")
        resumed = self.reopen()
        self.now.return_value += timedelta(seconds=3.5)
        self.store.change_timer(resumed, "stop")
        self.assertIsNone(self.reopen())
        with self.assertRaises(ValueError):
            self.store.change_timer(resumed, "stop")
        entries = list(self.store.load().sessions.values())
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0].seconds, 65)
        self.assertEqual(entries[0].day, self.start.astimezone().date())
        self.assertEqual(entries[0].source, "focus")

    def test_export_omits_live_timer_and_import_keeps_it(self):
        timer = self.reopen()
        exported = self.store.export_csv()
        self.assertIsNone(decode(exported).timer)
        self.store.import_csv(exported)
        self.assertEqual(self.reopen(), timer)

    def test_failed_stop_does_not_lose_timer(self):
        timer = self.reopen()
        self.now.return_value += timedelta(seconds=3)
        with patch("storage.os.replace", side_effect=OSError):
            with self.assertRaises(OSError):
                self.store.change_timer(timer, "stop")
        self.assertEqual(self.reopen(), timer)
        self.assertFalse(self.store.load().sessions)

    def test_conflicting_actions_and_clock_rollback(self):
        timer = self.reopen()
        with self.assertRaises(ValueError):
            self.store.delete_subject(self.sid)
        with self.assertRaises(ValueError):
            self.store.start(self.sid)
        self.now.return_value -= timedelta(seconds=5)
        with self.assertRaises(ValueError):
            self.store.change_timer(timer, "stop")
        self.assertEqual(self.reopen(), timer)

    def test_multiple_pauses_stop_while_paused_and_export(self):
        self.now.return_value += timedelta(seconds=10)
        self.store.change_timer(self.reopen(), "pause")
        self.now.return_value += timedelta(seconds=2.75)
        self.assertEqual(self.reopen().idle_seconds(self.now()), 2)
        self.store.change_timer(self.reopen(), "resume")
        self.now.return_value += timedelta(seconds=5)
        self.assertEqual(self.reopen().idle_seconds(self.now()), 2)
        self.store.change_timer(self.reopen(), "pause")
        self.now.return_value += timedelta(seconds=4.5)
        self.assertEqual(self.reopen().seconds(self.now()), 15)
        self.assertIsNone(decode(self.store.export_csv()).timer)
        self.store.change_timer(self.reopen(), "stop")
        self.now.return_value += timedelta(hours=3)
        data = self.store.load()
        entry = next(iter(data.sessions.values()))
        self.assertEqual(sum(t.total_seconds() for _, t in entry.idle), 7)
        self.assertEqual(entry.seconds, 15)
        other = Store(self.root / "copy")
        self.assertEqual(other.import_csv(self.store.export_csv()), 1)
        self.assertEqual(other.import_csv(self.store.export_csv()), 0)
        self.assertEqual(other.load(), data)
        other.delete_session(entry.id)
        self.assertNotIn(b"idle,", other.path.read_bytes())

    def test_local_midnight_splits_idle_but_not_study(self):
        midnight = datetime(2026, 4, 7).astimezone(timezone.utc)
        day = midnight.astimezone().date()
        self.now.return_value = midnight - timedelta(seconds=20)
        store = Store(self.root / "overnight")
        sid = store.save_subject("History")
        store.start(sid)
        self.now.return_value += timedelta(seconds=15)
        store.change_timer(store.load().timer, "pause")
        self.now.return_value += timedelta(seconds=12)
        paused = store.load().timer
        self.assertEqual(pending_idle(paused, day, self.now()), 7)
        store.change_timer(paused, "stop")
        entries = store.load().sessions.values()
        self.assertEqual(daily_idle(entries, day - timedelta(days=1)), 5)
        self.assertEqual(daily_idle(entries, day), 7)
        self.assertEqual(summarize(entries, day, "Day").count, 0)
        self.assertEqual(summarize(entries, day, "Month").by_subject, {sid: 15})

    def test_legacy_paused_timer_preserves_study_without_inventing_idle(self):
        data = self.store.load()
        data.timer = replace(data.timer, accumulated=timedelta(seconds=23), running_since=None)
        original = encode(data)
        self.assertIn(b"23.000000,focus,paused,\n", original)
        self.store.path.write_bytes(original)
        paused = self.reopen()
        self.assertEqual(encode(self.store.load()), original)
        self.assertEqual(paused.idle_seconds(self.now()), 0)
        self.store.change_timer(paused, "stop")
        saved = next(iter(self.store.load().sessions.values()))
        self.assertEqual(saved.seconds, 23)
        self.assertFalse(saved.idle)
