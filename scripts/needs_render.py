"""Quick check, standard library only: is any episode waiting to be rendered?

An episode needs rendering when it is not in the queue yet, or when its "rev" changed after it
was rendered (status still "rendered"). Prints ids only, because job logs may be public.
"""
import glob, json, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def waiting():
    try:
        q = json.load(open(os.path.join(ROOT, "state", "queue.json")))
    except FileNotFoundError:
        q = {"episodes": []}
    entries = {e["id"]: e for e in q["episodes"]}
    out = []
    for f in sorted(glob.glob(os.path.join(ROOT, "episodes", "ep*.json"))):
        ep = json.load(open(f))
        old = entries.get(ep["id"])
        if old is None or (ep.get("rev") and ep.get("rev") != old.get("rev") and old.get("status") == "rendered"):
            out.append(ep["id"])
    return out

if __name__ == "__main__":
    ids = waiting()
    print(f"Waiting to render: {', '.join(ids) if ids else 'none'}")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as fh:
            fh.write(f"need={'true' if ids else 'false'}\n")
