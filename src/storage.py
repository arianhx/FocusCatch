"""Validated FocusCatch CSV snapshots. No UI or platform dependencies."""

import csv
import hashlib
import io
import os
import re
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from pathlib import Path
from uuid import uuid4

from focus import IdleDays, SECOND, Timer, completed_idle, utc_now


class DamagedCSV(ValueError):
    pass


@dataclass(frozen=True)
class Subject:
    id: str
    name: str
    archived: bool = False
    icon: str = ""  # Optional flair key. The UI decides how to draw it.


@dataclass(frozen=True)
class Session:
    id: str
    subject_id: str
    day: date
    seconds: int
    source: str = "manual"
    idle: IdleDays = ()


@dataclass
class Journal:
    subjects: dict[str, Subject] = field(default_factory=dict)
    sessions: dict[str, Session] = field(default_factory=dict)
    timer: Timer | None = None

    def active(self):
        return sorted((s for s in self.subjects.values() if not s.archived),
                      key=lambda s: s.name.casefold())

    def require_active(self, sid):
        if sid not in self.subjects or self.subjects[sid].archived:
            raise ValueError("Choose an active subject.")

    def check_name(self, name, sid=None):
        if not 1 <= len(name) <= 60 or not name.isprintable() or name != name.strip():
            raise ValueError("Use a subject name of 1 to 60 printable characters.")
        if name[0] in "=+-@":
            raise ValueError("For CSV safety, start the name without =, +, - or @.")
        if any(s.id != sid and s.name.casefold() == name.casefold() for s in self.active()):
            raise ValueError(f'An active subject called "{name}" already exists.')


def check_icon(icon: str) -> str:
    if icon and not re.fullmatch("[a-z]{1,16}", icon):
        raise ValueError("Choose one of the listed icons.")
    return icon


def manual_seconds(hours: str, minutes: str, seconds: str) -> int:
    values = [v.strip() or "0" for v in (hours, minutes, seconds)]
    if not all(re.fullmatch(r"[0-9]{1,2}", v) for v in values):
        raise ValueError("Use whole numbers for hours, minutes and seconds.")
    h, m, s = map(int, values)
    total = h * 3600 + m * 60 + s
    if m >= 60 or s >= 60 or not 1 <= total <= 86400:
        raise ValueError("Enter 1 second to 24 hours. Minutes and seconds must be 0–59.")
    return total


HEADER = ["type", "id", "subject_id", "name", "date", "seconds", "source", "status", "started_at"]
IDENTIFIER = re.compile("[0-9a-f]{32}")


def encode(data: Journal) -> bytes:
    buf = io.StringIO(newline="")
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(HEADER)

    def write_idle(owner):
        for day, elapsed in owner.idle:
            whole, fraction = divmod(elapsed, SECOND)
            seconds = f"{whole}.{fraction.microseconds:06d}" if fraction else str(whole)
            writer.writerow(["idle", owner.id, owner.subject_id, "", day.isoformat(),
                             seconds, "focus", "", ""])

    for sub in data.subjects.values():
        status = "deleted" if sub.archived else "active"
        writer.writerow(["subject", sub.id, "", sub.name, "", "", sub.icon, status, ""])
    for item in data.sessions.values():
        writer.writerow(["session", item.id, item.subject_id, "", item.day.isoformat(),
                         item.seconds, item.source, "", ""])
        write_idle(item)
    if data.timer:
        writer.writerow(data.timer.row())
        write_idle(data.timer)
    # A footer detects truncation even at a perfectly valid row boundary.
    digest = hashlib.sha256(buf.getvalue().encode()).hexdigest()
    writer.writerow(["sha256", digest, "", "", "", "", "", "", ""])
    return buf.getvalue().encode()


def decode(raw: bytes) -> Journal:
    data = Journal()
    seen = set()
    idle = {}
    try:
        rows = csv.reader(io.StringIO(raw.decode("utf-8"), newline=""), strict=True)
        if next(rows) != HEADER:
            raise ValueError("Unexpected header.")
        for kind, uid, sid, name, day, secs, source, status, started in rows:
            if kind == "sha256":
                break
            if kind == "idle":
                if uid not in seen or not re.fullmatch(r"\d{1,5}(\.\d{6})?", secs):
                    raise ValueError("Invalid idle record.")
                whole, _, fraction = secs.partition(".")
                amount = timedelta(seconds=int(whole), microseconds=int(fraction or 0))
                if not timedelta() < amount <= timedelta(hours=48):
                    raise ValueError("Invalid idle duration.")
                slices = idle.setdefault(uid, {})
                slices[date.fromisoformat(day)] = amount
                continue
            if not IDENTIFIER.fullmatch(uid) or uid in seen:
                raise ValueError("Invalid or duplicate ID.")
            seen.add(uid)
            if kind == "subject":
                archived = status == "deleted"
                if archived:
                    Journal().check_name(name)
                else:
                    data.check_name(name)
                data.subjects[uid] = Subject(uid, name, archived, check_icon(source))
            elif kind == "session":
                if sid not in data.subjects or source not in ("manual", "focus"):
                    raise ValueError("Invalid study session.")
                if not 0 < int(secs) <= (86400 if source == "manual" else 10**12):
                    raise ValueError("Invalid session duration.")
                data.sessions[uid] = Session(uid, sid, date.fromisoformat(day), int(secs), source)
            elif kind == "timer":
                data.require_active(sid)
                data.timer = Timer.from_row(uid, sid, day, secs, status, started)
            else:
                raise ValueError("Unknown record.")
        for uid, days in idle.items():
            parts = tuple(sorted(days.items()))
            if data.timer and data.timer.id == uid:
                data.timer = replace(data.timer, idle=parts)
            elif uid in data.sessions and data.sessions[uid].source == "focus":
                if completed_idle(parts) != parts:
                    raise ValueError("Saved idle time must be in whole seconds.")
                data.sessions[uid] = replace(data.sessions[uid], idle=parts)
            else:
                raise ValueError("Idle time must belong to a focus session.")
        # Also checks unused fields, canonical ISO dates, footer and trailing bytes.
        if encode(data) != raw:
            raise ValueError("Missing or incorrect checksum.")
    except (ValueError, StopIteration, csv.Error, OverflowError) as exc:
        raise DamagedCSV("Invalid or damaged FocusCatch CSV. No data was written.") from exc
    return data


@contextmanager
def write_lock(path: Path):
    """Keep two instances from replacing each other's validated snapshot."""
    with path.open("a+b") as handle:
        handle.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield  # Closing the handle releases the lock even on failure.


def write_snapshot(path: Path, payload: bytes, before: bytes | None = None):
    """Publish only complete files. Call under the journal lock."""
    tmp = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    temp_path = Path(tmp.name)
    try:
        with tmp:
            tmp.write(payload)
            tmp.flush()
            os.fsync(tmp.fileno())
        try:
            current = path.read_bytes()
        except FileNotFoundError:
            current = None
        if current != before:
            raise ValueError("The file changed during saving. Reopen FocusCatch.")
        os.replace(temp_path, path)
    finally:
        temp_path.unlink(missing_ok=True)


class Store:
    def __init__(self, directory: Path):
        directory.mkdir(parents=True, exist_ok=True)
        self.path = directory / "focuscatch.csv"
        self._valid = None  # The last validated (bytes, Journal) pair.

    def migrate_legacy(self):
        """Copy the previous app's snapshot once, without touching the originals."""
        old = self.path.parent.parent / "StudyCatch"
        if self.path.exists() or not old.is_dir():
            return
        with write_lock(self.path.with_suffix(".lock")):
            if self._raw() is not None:
                return
            source = old / "studycatch.csv"
            raw = source.read_bytes() if source.exists() else None
            if raw is not None:
                decode(raw)
            settings = self.path.parent / "settings.json"
            if not settings.exists() and (old / settings.name).is_file():
                write_snapshot(settings, (old / settings.name).read_bytes())
            if raw is not None:
                write_snapshot(self.path, raw)

    def _raw(self):
        try:
            return self.path.read_bytes()
        except FileNotFoundError:
            return None

    def _decode(self, raw):
        """Validate each distinct snapshot once. Identical bytes reuse that result."""
        if raw is None:
            return Journal()
        if self._valid is None or self._valid[0] != raw:
            self._valid = raw, decode(raw)
        data = self._valid[1]  # Records are immutable, so callers get their own dicts.
        return Journal(dict(data.subjects), dict(data.sessions), data.timer)

    def load(self):
        return self._decode(self._raw())

    @contextmanager
    def _edit(self, *, backup=False):
        with write_lock(self.path.with_suffix(".lock")):
            before = self._raw()
            data = self._decode(before)
            yield data
            payload = encode(data)
            checked = decode(payload)
            if backup and before is not None:
                folder = self.path.parent / "Backups"
                folder.mkdir(exist_ok=True)
                name = f"before-import-{utc_now():%Y%m%d-%H%M%S}-{uuid4().hex[:8]}.csv"
                write_snapshot(folder / name, before)
            if payload == before:
                return
            write_snapshot(self.path, payload, before)
            self._valid = payload, checked

    def save_subject(self, name, sid=None, icon=None):
        """Add or rename a subject. An icon of None keeps the current one."""
        name = name.strip()
        with self._edit() as data:
            if sid is not None:
                data.require_active(sid)
                if icon is None:
                    icon = data.subjects[sid].icon
            data.check_name(name, sid)
            sid = sid or uuid4().hex
            data.subjects[sid] = Subject(sid, name, icon=check_icon(icon or ""))
        return sid

    def delete_subject(self, sid):
        with self._edit() as data:
            data.require_active(sid)
            if data.timer and data.timer.subject_id == sid:
                raise ValueError("Stop this subject’s focus session first.")
            data.subjects[sid] = replace(data.subjects[sid], archived=True)

    def log(self, sid, day, seconds):
        if type(day) is not date or type(seconds) is not int or not 1 <= seconds <= 86400:
            raise ValueError("Select a day and a duration from 1 second to 24 hours.")
        with self._edit() as data:
            data.require_active(sid)
            uid = uuid4().hex
            data.sessions[uid] = Session(uid, sid, day, seconds)

    def delete_session(self, uid):
        with self._edit() as data:
            if uid not in data.sessions:
                raise ValueError("This session no longer exists.")
            del data.sessions[uid]

    def start(self, sid):
        with self._edit() as data:
            data.require_active(sid)
            if data.timer:
                raise ValueError("A focus session is already in progress.")
            now = utc_now()
            data.timer = Timer(uuid4().hex, sid, now.astimezone().date(), timedelta(), now)

    def change_timer(self, expected: Timer, command: str):
        with self._edit() as data:
            if not expected or data.timer != expected:
                raise ValueError("Session already changed. Reopen FocusCatch.")
            now = utc_now()
            if command == "pause":
                data.timer = expected.pause(now)
            elif command == "resume":
                data.timer = expected.resume(now)
            elif command == "stop":
                seconds = expected.seconds(now)
                if seconds < 1:
                    raise ValueError("Record at least one second before stopping.")
                data.sessions[expected.id] = Session(expected.id, expected.subject_id,
                                                     expected.day, seconds, "focus",
                                                     completed_idle(expected.idle_days(now)))
                data.timer = None
            else:
                raise ValueError("Unknown focus command.")

    def export_csv(self):
        data = self.load()
        data.timer = None  # A second device must not resume the same timer.
        return encode(data)

    def import_csv(self, raw: bytes):
        incoming = decode(raw)
        if incoming.timer:
            raise ValueError("Import an exported backup, not a live timer file.")
        with self._edit(backup=True) as data:
            old_count = len(data.sessions)
            for sub in incoming.subjects.values():
                if sub.id not in data.subjects:
                    if not sub.archived:
                        data.check_name(sub.name)
                    data.subjects[sub.id] = sub
            for uid, entry in incoming.sessions.items():
                if uid in data.sessions and data.sessions[uid] != entry:
                    raise ValueError("Conflicting session IDs. Nothing imported.")
                data.sessions[uid] = entry
            return len(data.sessions) - old_count
