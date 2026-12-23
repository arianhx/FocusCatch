import os
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import flet as ft

from main import main
from storage import DamagedCSV, Store, decode
from ui import StudyApp


class UpgradeTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.store = Store(self.root / "FocusCatch")
        self.old = Store(self.root / "StudyCatch")
        self.sid = self.old.save_subject("Science", icon="science")
        self.old.log(self.sid, date.today(), 60)
        self.legacy = self.old.path.with_name("studycatch.csv")

    def test_copy_once_and_resume_after_long_sleep(self):
        self.old.start(self.sid)
        self.old.path.rename(self.legacy)
        before = self.legacy.read_bytes()
        self.store.migrate_legacy()
        self.assertEqual(self.store.path.read_bytes(), before)
        timer = Store(self.store.path.parent).load().timer
        self.assertEqual(timer.seconds(timer.running_since + timedelta(hours=10)), 36000)
        self.store.log(self.sid, date.today(), 81)
        self.store.migrate_legacy()
        self.assertEqual(len(self.store.load().sessions), 2)
        self.assertEqual(self.legacy.read_bytes(), before)

    def test_bad_journal_never_replaced(self):
        self.legacy.write_bytes(b"damaged")
        with self.assertRaises(DamagedCSV):
            self.store.migrate_legacy()
        self.assertFalse(self.store.path.exists())
        self.legacy.write_bytes(self.old.export_csv())
        self.store.path.write_bytes(b"bad destination")
        self.store.migrate_legacy()
        with self.assertRaises(DamagedCSV):
            self.store.import_csv(self.old.export_csv())
        self.assertEqual(self.store.path.read_bytes(), b"bad destination")

    def test_backup_failure_aborts_merge_and_backup_keeps_timer(self):
        self.store.start(self.store.save_subject("Art"))
        before = self.store.path.read_bytes()
        backup = self.store.path.parent / "Backups"
        with self.assertRaises(DamagedCSV):
            self.store.import_csv(b"not a journal")
        self.assertFalse(backup.exists())
        with patch("storage.os.replace", side_effect=PermissionError):
            with self.assertRaises(PermissionError):
                self.store.import_csv(self.old.export_csv())
        self.assertEqual(self.store.path.read_bytes(), before)
        self.assertEqual(self.store.import_csv(self.old.export_csv()), 1)
        snapshot, = backup.glob("*.csv")
        self.assertEqual(snapshot.read_bytes(), before)
        self.assertEqual(decode(before).timer, self.store.load().timer)

    async def test_android_private_root_and_fallback(self):
        page = SimpleNamespace(platform=ft.PagePlatform.ANDROID)
        with patch("main.StudyApp") as app, patch("main.ft.StoragePaths") as paths:
            with patch.dict(os.environ, FLET_APP_STORAGE_DATA=str(self.root)):
                await main(page)
                app.assert_called_with(page, self.root / "FocusCatch")
                paths.assert_not_called()
            with patch.dict(os.environ, FLET_APP_STORAGE_DATA=""):
                paths.return_value.get_application_support_directory = AsyncMock(return_value=str(self.root))
                await main(page)
                app.assert_called_with(page, self.root / "data" / "FocusCatch")

    async def test_android_picker_bytes_and_cancellation(self):
        page = SimpleNamespace(platform=ft.PagePlatform.ANDROID)
        app = StudyApp(page, self.store.path.parent)
        app.store, app.message, app.refresh = self.store, Mock(), Mock()
        raw = self.old.export_csv()
        with patch("ui.ft.FilePicker") as picker:
            dialog = picker.return_value
            dialog.pick_files = AsyncMock(side_effect=[None, [SimpleNamespace(bytes=raw)]])
            await app.import_csv(None)
            self.assertFalse(self.store.path.exists())
            await app.import_csv(None)
            self.assertEqual(self.store.path.read_bytes(), raw)
            dialog.save_file = AsyncMock(return_value=None)
            app.message.reset_mock()
            await app.export_csv(None)
            app.message.assert_not_called()
            self.assertEqual(dialog.save_file.await_args.kwargs["src_bytes"], raw)
            dialog.get_directory_path.assert_not_called()
