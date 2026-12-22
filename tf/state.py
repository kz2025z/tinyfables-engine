"""The posting queue kept in state/queue.json (committed back to the repo by the workflows)."""
import json, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QUEUE = os.path.join(ROOT, "state", "queue.json")

def load_queue():
    if os.path.exists(QUEUE):
        return json.load(open(QUEUE))
    return {"episodes": []}

def save_queue(q):
    os.makedirs(os.path.dirname(QUEUE), exist_ok=True)
    with open(QUEUE, "w") as fh:
        json.dump(q, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
