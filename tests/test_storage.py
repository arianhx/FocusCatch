import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

from storage import DamagedCSV, Store, manual_seconds


class StorageTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.store = Store(Path(directory.name))
        self.sid = self.store.save_subject('Math, "جبر"')
        self.day = date(2024, 2, 29)

    def test_rename_delete_recreate(self):
        self.store.log(self.sid, self.day, 3605)
        self.store.save_subject("Algebra", self.sid)
        self.store.delete_subject(self.sid)
        second = self.store.save_subject("Algebra")
        data = self.store.load()
        self.assertNotEqual(second, self.sid)
        self.assertEqual(data.subjects[self.sid].name, "Algebra")
        self.assertEqual([s.id for s in data.active()], [second])
        self.assertEqual(next(iter(data.sessions.values())).subject_id, self.sid)
        self.assertIn(b"2024-02-29,3605,manual", self.store.path.read_bytes())
        with self.assertRaises(ValueError):
            self.store.log(self.sid, self.day, 30)

    def test_icon_survives_rename_delete_and_import(self):
        before = self.store.path.read_bytes()
        self.assertEqual(self.store.load().subjects[self.sid].icon, "")
        self.store.save_subject("Math", self.sid, "math")
        self.store.save_subject("Algebra", self.sid)
        self.assertEqual(self.store.load().subjects[self.sid].icon, "math")
        for bad in ("Math", "a b", "=1", "x" * 17):
            with self.assertRaises(ValueError):
                self.store.save_subject("Algebra", self.sid, bad)
        other = Store(self.store.path.parent / "copy")
        other.import_csv(before)
        other.import_csv(self.store.export_csv())
        self.assertEqual(other.load().subjects[self.sid].icon, "")
        self.store.save_subject("Algebra", self.sid, "")
        self.assertIn(f"subject,{self.sid},,Algebra,,,,active,\n".encode(), self.store.path.read_bytes())
        science = self.store.save_subject("Science", icon="science")
        self.store.delete_subject(science)
        self.assertEqual(self.store.load().subjects[science].icon, "science")
        self.assertIn(b",science,deleted,", self.store.path.read_bytes())
        raw = self.store.path.read_bytes()
        self.store.path.write_bytes(raw.replace(b",science,deleted,", b",Science,deleted,"))
        with self.assertRaises(DamagedCSV):
            self.store.load()

    def test_reused_validation_never_hides_file_changes(self):
        self.store.log(self.sid, self.day, 60)
        saved = self.store.path.read_bytes()
        loaded = self.store.load()
        loaded.sessions.clear()
        loaded.subjects.clear()
        self.assertEqual(len(self.store.load().sessions), 1)
        self.assertEqual(self.store.export_csv(), saved)
        Store(self.store.path.parent).log(self.sid, self.day, 120)
        self.assertEqual([s.seconds for s in self.store.load().sessions.values()], [60, 120])
        self.store.log(self.sid, self.day, 180)
        self.assertEqual([s.seconds for s in Store(self.store.path.parent).load().sessions.values()],
                         [60, 120, 180])
        self.store.path.write_bytes(saved[:-1])
        with self.assertRaises(DamagedCSV):
            self.store.load()
        self.store.path.write_bytes(saved)
        self.assertEqual(len(self.store.load().sessions), 1)
        with patch("storage.decode", side_effect=AssertionError("validated twice")):
            self.assertEqual(len(self.store.load().sessions), 1)

    def test_invalid_input(self):
        for name in ("", "  ", 'MATH, "جبر"', "=1", "x\ny", "x" * 61):
            with self.assertRaises(ValueError):
                self.store.save_subject(name)
        for values in [("", "", ""), ("-1", "", ""), ("1.5", "", ""),
                       ("0", "60", ""), ("24", "0", "1")]:
            with self.assertRaises(ValueError):
                manual_seconds(*values)
        self.assertEqual(manual_seconds("2", "1", "5"), 7265)

    def test_import_is_additive_and_idempotent(self):
        self.store.log(self.sid, self.day, 60)
        other = Store(self.store.path.parent / "copy")
        raw = self.store.export_csv()
        self.assertEqual(other.import_csv(raw), 1)
        self.assertEqual(other.export_csv(), raw)
        other.save_subject("Local name", self.sid)
        self.assertEqual(other.import_csv(raw), 0)
        self.assertEqual(other.load().subjects[self.sid].name, "Local name")

    def test_never_overwrite_corrupt_file(self):
        self.store.log(self.sid, self.day, 60)
        good = self.store.export_csv()
        for bad in (b"", b"\xff", good[:-4], good.split(b"session,")[0],
                    good.replace(b",60,", b",61,"), good + b"extra"):
            self.store.path.write_bytes(bad)
            with self.assertRaises(DamagedCSV):
                self.store.save_subject("Science")
            with self.assertRaises(DamagedCSV):
                self.store.import_csv(good)
            self.assertEqual(self.store.path.read_bytes(), bad)
        self.store.path.write_bytes(good)
        with self.assertRaises(DamagedCSV):
            self.store.import_csv(b"bad")
        self.assertEqual(self.store.path.read_bytes(), good)

    def test_failed_replace_keeps_previous_snapshot(self):
        previous = self.store.export_csv()
        with patch("storage.os.replace", side_effect=PermissionError):
            with self.assertRaises(PermissionError):
                self.store.log(self.sid, self.day, 60)
        self.assertEqual(self.store.export_csv(), previous)

    def test_delete_by_id_on_any_date_preserves_duplicates_and_timer(self):
        self.store.start(self.sid)
        timer = self.store.load().timer
        for offset in (-1, 0, 1):
            day = date.today() + timedelta(days=offset)
            self.store.log(self.sid, day, 90)
            self.store.log(self.sid, day, 90)
            entries = self.store.load().sessions
            uid = next(reversed(entries))
            self.store.delete_session(uid)
            del entries[uid]
            with self.assertRaises(ValueError):
                self.store.delete_session(uid)
            self.assertEqual(self.store.load().sessions, entries)
            self.assertEqual(self.store.load().timer, timer)
