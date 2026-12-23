"""Read-only check of the real Windows journal. Prints a summary, writes nothing."""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from storage import decode

path = Path(os.environ["LOCALAPPDATA"]) / "FocusCatch" / "focuscatch.csv"
data = decode(path.read_bytes())
print(f"Valid: {path} ({path.stat().st_size} bytes)")
for subject in data.subjects.values():
    state = "deleted" if subject.archived else "active"
    print(f"  {subject.name}: icon {subject.icon or 'default book'}, {state}")
print(f"  {len(data.sessions)} sessions, timer {'running or paused' if data.timer else 'not active'}")
