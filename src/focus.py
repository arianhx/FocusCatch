"""A stopwatch driven by UTC timestamps, independent of UI ticks."""

from dataclasses import dataclass, replace
from datetime import date, datetime, time, timedelta, timezone

SECOND = timedelta(seconds=1)
IdleDays = tuple[tuple[date, timedelta], ...]


def add_pause(days: IdleDays, start: datetime, end: datetime) -> IdleDays:
    """Use local calendar midnights, but subtract UTC instants even on DST days."""
    if end < start:
        raise ValueError("The clock moved backwards. Check your device time.")
    totals = dict(days)
    last = end.astimezone().date()
    while start < end:
        day = start.astimezone().date()
        until = end
        if day < last:
            midnight = datetime.combine(day + timedelta(days=1), time.min)
            until = midnight.astimezone(timezone.utc)
        if until <= start:
            raise ValueError("Check your device time zone.")
        totals[day] = totals.get(day, timedelta()) + (until - start)
        start = until
    return tuple(sorted(totals.items()))


def completed_idle(days: IdleDays) -> IdleDays:
    """Keep fractional pauses until stop; carry remainders across midnight."""
    result = []
    carry = timedelta()
    for day, elapsed in days:
        seconds, carry = divmod(elapsed + carry, SECOND)
        if seconds:
            result.append((day, seconds * SECOND))
    return tuple(result)


@dataclass(frozen=True)
class Timer:
    id: str
    subject_id: str
    day: date
    accumulated: timedelta
    running_since: datetime | None
    paused_since: datetime | None = None
    idle: IdleDays = ()

    def elapsed(self, now: datetime):
        if self.running_since is None:
            return self.accumulated
        if now < self.running_since:
            raise ValueError("The clock moved backwards. Check your device time.")
        return self.accumulated + (now - self.running_since)

    def seconds(self, now):
        return self.elapsed(now) // timedelta(seconds=1)

    def pause(self, now):
        if self.running_since is None:
            raise ValueError("Already paused.")
        return replace(self, accumulated=self.elapsed(now), running_since=None, paused_since=now)

    def idle_days(self, now):
        # Legacy paused timers did not save a pause start. Do not invent one.
        if self.paused_since is None:
            return self.idle
        return add_pause(self.idle, self.paused_since, now)

    def idle_seconds(self, now):
        spent = sum((amount for _, amount in self.idle), timedelta())
        if self.paused_since:
            if now < self.paused_since:
                raise ValueError("The clock moved backwards. Check your device time.")
            spent += now - self.paused_since
        return spent // SECOND

    def resume(self, now):
        if self.running_since is not None:
            raise ValueError("Already running.")
        return replace(self, running_since=now, paused_since=None, idle=self.idle_days(now))

    def row(self):
        whole, fraction = divmod(self.accumulated, timedelta(seconds=1))
        seconds = f"{whole}.{fraction.microseconds:06d}"
        since = self.running_since or self.paused_since
        return ["timer", self.id, self.subject_id, "", self.day.isoformat(), seconds,
                "focus", "running" if self.running_since else "paused", since.isoformat() if since else ""]

    @classmethod
    def from_row(cls, uid, sid, day, seconds, status, since):
        whole, fraction = seconds.split(".")
        elapsed = timedelta(seconds=int(whole), microseconds=int(fraction))
        start = datetime.fromisoformat(since) if since else None
        if elapsed < timedelta(0) or (start and start.tzinfo != timezone.utc):
            raise ValueError("Invalid timer.")
        return cls(uid, sid, date.fromisoformat(day), elapsed,
                   start if status == "running" else None, start if status == "paused" else None)


def utc_now():
    return datetime.now(timezone.utc)
