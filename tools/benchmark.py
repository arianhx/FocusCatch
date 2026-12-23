"""Time journal actions on a large temporary journal. Never touches real data."""

import sys
import tempfile
import time
from datetime import date, timedelta
from pathlib import Path
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from stats import daily_idle, summarize, yesterday_total
from storage import Journal, Session, Store, Subject, encode


def timed(call, repeat=5):
    best = float("inf")
    for _ in range(repeat):
        start = time.perf_counter()
        call()
        best = min(best, time.perf_counter() - start)
    return best * 1000


def measure(count):
    with tempfile.TemporaryDirectory() as folder:
        data = Journal()
        subjects = [uuid4().hex for _ in range(6)]
        for number, sid in enumerate(subjects):
            data.subjects[sid] = Subject(sid, f"Subject {number}")
        today = date.today()
        for number in range(count):  # Eight sessions a day, ending today.
            uid = uuid4().hex
            day = today - timedelta(days=(count - number) // 8)
            data.sessions[uid] = Session(uid, subjects[number % 6], day, 1500 + number % 900,
                                         "focus" if number % 3 else "manual")
        store = Store(Path(folder))
        store.path.write_bytes(encode(data))
        size = store.path.stat().st_size / 1024
        opened = timed(lambda: Store(Path(folder)).load(), 3)
        store.load()

        def act():  # What the app does for Save session: write, then reload.
            store.log(subjects[0], today, 600)
            store.load()

        saved = timed(act)
        entries = store.load().sessions.values()

        def draw():  # The scans behind the Journal and the Stats year view.
            [s for s in entries if s.day == today]
            yesterday_total(entries, today)
            daily_idle(entries, today)
            summarize(entries, today, "Year")

        print(f"{count:>7} sessions {size:6.0f} KB | open {opened:5.0f} ms | "
              f"save + refresh {saved:5.0f} ms | screen totals {timed(draw):4.0f} ms")


if __name__ == "__main__":
    for count in (1_000, 10_000, 30_000):
        measure(count)
