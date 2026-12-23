"""Run two independent GUI processes with a disposable Windows journal."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from preferences import Preferences
from storage import Store


def check():
    exe = Path(os.environ["LOCALAPPDATA"]) / "Programs" / "FocusCatch" / "FocusCatch.exe"
    with tempfile.TemporaryDirectory(prefix="FocusCatch-test-") as folder:
        root = Path(folder) / "FocusCatch"
        legacy = Store(Path(folder) / "StudyCatch")
        sid = legacy.save_subject("Package test", icon="cat")
        original = legacy.path.read_bytes()
        old_file = legacy.path.with_name("studycatch.csv")
        legacy.path.rename(old_file)
        preferences = Preferences("Shamsi", "Light")
        preferences.save(old_file.parent)
        env = dict(os.environ, LOCALAPPDATA=folder)
        env.pop("PYTHONPATH", None)
        def launch(check):
            subprocess.run([exe, f"--{check}"], cwd=folder, env=env, check=True, timeout=90)
            error = Path(folder) / "error.txt"
            if error.exists():
                raise AssertionError(error.read_text(encoding="utf-8"))
            assert (Path(folder) / check).read_text(encoding="utf-8") == "OK"

        launch("check-save")
        store = Store(root)
        data = store.load()
        assert Preferences.load(root) == preferences
        assert [(s.subject_id, s.seconds) for s in data.sessions.values()] == [(sid, 420)]
        assert data.subjects[sid].icon == "cat"
        print("Validated the 420-second CSV entry. Checking display on relaunch.", flush=True)
        launch("check-reopen")
        assert store.load() == data
        assert old_file.read_bytes() == original
        print("Packaged save and reopen passed.")


if __name__ == "__main__":
    check()
