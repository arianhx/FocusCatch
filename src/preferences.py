"""Device-local display preferences, deliberately separate from the journal."""

import json
import os
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path

CALENDARS = ("Gregorian", "Shamsi")
THEMES = ("System", "Light", "Dark")


@dataclass(frozen=True)
class Preferences:
    calendar: str = "Gregorian"
    theme: str = "System"
    sounds: bool = True

    @property
    def shamsi(self):
        return self.calendar == "Shamsi"

    @classmethod
    def load(cls, directory: Path):
        try:
            data = json.loads((directory / "settings.json").read_text(encoding="utf-8"))
        except (FileNotFoundError, ValueError):
            return cls()
        if not isinstance(data, dict):
            return cls()
        calendar = data.get("calendar")
        theme = data.get("theme")
        sounds = data.get("sounds")
        return cls(calendar if calendar in CALENDARS else cls.calendar,
                   theme if theme in THEMES else cls.theme,
                   sounds if isinstance(sounds, bool) else cls.sounds)

    def save(self, directory: Path):
        tmp = tempfile.NamedTemporaryFile(dir=directory, delete=False)
        try:
            with tmp:
                tmp.write(json.dumps(asdict(self)).encode())
            os.replace(tmp.name, directory / "settings.json")
        finally:
            Path(tmp.name).unlink(missing_ok=True)
