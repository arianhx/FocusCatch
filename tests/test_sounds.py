from pathlib import Path
import tempfile
import unittest
from unittest.mock import AsyncMock, Mock, patch
import wave

from preferences import Preferences
from sounds import ASSETS, FocusSounds


class SoundTests(unittest.IsolatedAsyncioTestCase):
    def test_files_and_preferences(self):
        for cue in ("start", "pause", "resume", "stop"):
            with wave.open(str(ASSETS / f"{cue}.wav")) as wav:
                self.assertTrue(0 < wav.getnframes() / wav.getframerate() < 1)
                self.assertGreater(len(set(wav.readframes(wav.getnframes()))), 10)
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)
            (directory / "settings.json").write_text('{"theme":"Dark"}', encoding="utf-8")
            self.assertTrue(Preferences.load(directory).sounds)
            prefs = Preferences("Shamsi", "Dark", False)
            prefs.save(directory)
            self.assertEqual(Preferences.load(directory), prefs)

    async def test_windows_mute_and_missing_device(self):
        windows = Mock(SND_FILENAME=1, SND_ASYNC=2, SND_NODEFAULT=4)
        with patch("sounds.sys.platform", "win32"), patch.dict("sys.modules", winsound=windows):
            sound = FocusSounds(None)
            await sound.play("start", False)
            windows.PlaySound.assert_not_called()
            await sound.play("pause", True)
            windows.PlaySound.assert_called_once_with(str(ASSETS / "pause.wav"), 7)
            windows.PlaySound.side_effect = RuntimeError("No audio device")
            with self.assertLogs("sounds", level="WARNING"):
                await sound.play("resume", True)

    async def test_mobile_service_reused(self):
        import flet_audio
        page = Mock(services=[])
        sound = FocusSounds(page)
        with patch("sounds.sys.platform", "android"), patch.object(flet_audio.Audio, "play", new_callable=AsyncMock) as play:
            await sound.play("stop", True)
            await sound.play("stop", True)
            self.assertEqual(len(page.services), 1)
            self.assertEqual(page.services[0].src, "stop.wav")
            self.assertEqual(play.await_count, 2)
