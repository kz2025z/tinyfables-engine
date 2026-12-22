"""Render every approved episode that hasn't been rendered yet.

Usage:  python scripts/render_batch.py [--only ep002] [--out out]
Writes MP4s to out/ and records them in state/queue.json (status "rendered").
"""
import argparse, datetime as dt, glob, json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from tf.engine import render_episode  # noqa: E402
from tf.state import load_queue, save_queue  # noqa: E402
from tf import slots  # noqa: E402

def slug(s):
    keep = "".join(c if c.isalnum() or c in " -" else "" for c in s)
    return "-".join(keep.split())[:60]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="render just this episode id")
    ap.add_argument("--out", default=os.path.join(ROOT, "out"))
    ap.add_argument("--force", action="store_true", help="re-render even if already in the queue")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    q = load_queue()
    done = {e["id"] for e in q["episodes"]}
    entries = {e["id"]: e for e in q["episodes"]}
    keep_slot = {}
    files = sorted(glob.glob(os.path.join(ROOT, "episodes", "ep*.json")))
    rendered = []
    todo = []
    for f in files:
        ep = json.load(open(f))
        if a.only and ep["id"] != a.only:
            continue
        old = entries.get(ep["id"])
        if old and ep.get("rev") and ep.get("rev") != old.get("rev") and old.get("status") == "rendered":
            keep_slot[ep["id"]] = old.get("planned_slot")   # edited after rendering: render again, same slot
        elif ep["id"] in done and not a.force:
            continue
        todo.append(ep)
    # plan a posting slot for each new episode, in order, so the teaser wording fits the slot
    new = [t for t in todo if t["id"] not in keep_slot]
    q_plan = {"episodes": [e for e in q["episodes"] if e["id"] not in {t["id"] for t in new}]}
    planned = iter(slots.next_free(q_plan, len(new)))
    for ep in todo:
        if ep["id"] in keep_slot:
            ks = keep_slot[ep["id"]]
            slot = dt.datetime.fromisoformat(ks) if ks else None
        else:
            slot = next(planned, None)
        ep["teaser_mode"] = "tomorrow" if (slot is None or slots.is_last_of_day(slot)) else "today"
        # new renders end with the hero asking for a subscribe (videos already made stay as they are)
        ep["subscribe_end"] = os.environ.get("TF_SUBSCRIBE_END", "1") != "0"
        name = f"{ep['id']}-{slug(ep['title'])}.mp4"
        when = f"{slot:%a %d %b %H:%M}" if slot else "unplanned"
        print(f"Rendering {ep['id']}  (slot {when}, teaser: {ep['teaser_mode']})", flush=True)  # ids only: job logs may be public
        info = render_episode(ep, os.path.join(a.out, name))
        entry = {"id": ep["id"], "title": ep["title"], "file": name, "duration": info["duration"],
                 "rendered_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "status": "rendered",
                 "planned_slot": slot.isoformat() if slot else None, "teaser_mode": ep["teaser_mode"],
                 "youtube": {}, "instagram": {}, "rev": ep.get("rev")}
        q["episodes"] = [e for e in q["episodes"] if e["id"] != ep["id"]] + [entry]
        q["episodes"].sort(key=lambda e: e["id"])
        save_queue(q)
        rendered.append(name)
    print(f"Rendered {len(rendered)} episode(s)")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as fh:
            fh.write(f"count={len(rendered)}\n")

if __name__ == "__main__":
    main()
