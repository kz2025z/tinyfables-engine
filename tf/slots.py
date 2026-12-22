"""Posting slots: which time each episode goes out, shared by the renderer and the publisher.

The renderer plans a slot for every new episode so the teaser can say "Tomorrow" on the day's last
video and "Later today" on the others. The publisher then uses that planned slot.
"""
import datetime as dt
import os
from zoneinfo import ZoneInfo

def tz():
    return ZoneInfo(os.environ.get("TF_TZ", "Asia/Kolkata"))

def slot_list():
    return [s.strip() for s in os.environ.get("TF_SLOTS", "07:30,12:30,19:30").split(",") if s.strip()]

def slots_from(start_date, days, min_lead_minutes=20):
    """All slot datetimes from start_date for `days` days that are still far enough in the future."""
    z = tz()
    now = dt.datetime.now(z)
    out = []
    for d in range(days):
        day = start_date + dt.timedelta(days=d)
        for s in slot_list():
            hh, mm = map(int, s.split(":"))
            t = dt.datetime(day.year, day.month, day.day, hh, mm, tzinfo=z)
            if t > now + dt.timedelta(minutes=min_lead_minutes):
                out.append(t)
    return out

def is_last_of_day(t):
    """True when no regular slot comes later the same day (so the next video is tomorrow)."""
    hh, mm = map(int, slot_list()[-1].split(":"))
    return (t.hour, t.minute) >= (hh, mm)

def taken(queue):
    """Slot strings already used by scheduled/published episodes or planned for rendered ones."""
    used = set()
    for e in queue["episodes"]:
        for p in ("youtube", "instagram"):
            if e.get(p, {}).get("due"):
                used.add(_norm(e[p]["due"]))
        if e.get("planned_slot") and e.get("status") in ("rendered", "scheduled"):
            used.add(_norm(e["planned_slot"]))
    return used

def _norm(s):
    return dt.datetime.fromisoformat(s).astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M")

def next_free(queue, count, lead_minutes=45, extra_taken=()):
    """The next `count` free slots after the last booked one.

    New episodes always go after everything already booked (never into an earlier gap), so each
    episode still airs right after the one whose teaser promised it.
    """
    used = taken(queue) | set(extra_taken)
    last = max(used) if used else ""
    today = dt.datetime.now(tz()).date()
    free = [t for t in slots_from(today, 30, lead_minutes)
            if _norm(t.isoformat()) not in used and _norm(t.isoformat()) > last]
    return free[:count]

def key(t):
    return _norm(t.isoformat() if hasattr(t, "isoformat") else t)
