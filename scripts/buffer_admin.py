"""One-off queue surgery: take episodes out of Buffer and re-plan them.

python scripts/buffer_admin.py plan.json
plan.json: {"hold": ["ep019"], "replan": {"ep024": "2026-12-12T20:30:00+05:30"}}
- hold: delete the episode's scheduled Buffer posts and park it (status "held") until it is re-queued.
- replan: delete its Buffer posts, set a new planned slot and status "rendered" so the next
  render/publish run schedules it there (re-rendered first if its JSON "rev" changed).
"""
import json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "scripts"))
from tf.state import load_queue, save_queue  # noqa: E402
from tf import slots as S  # noqa: E402
from publish_buffer import gql  # noqa: E402

DELETE = "mutation($input: DeletePostInput!) { deletePost(input: $input) { __typename ... on MutationError { message } } }"

def drop_posts(e):
    for p in ("youtube", "instagram"):
        pid = (e.get(p) or {}).get("buffer_post_id")
        if pid:
            try:
                res = gql(DELETE, {"input": {"id": pid}})["deletePost"]
            except Exception as err:   # already gone
                res = {"__typename": "error", "message": str(err)[:120]}
            print(f"  {e['id']} {p}: deleted Buffer post {pid} ({res.get('__typename')}) {res.get('message') or ''}")
        e[p] = {}

def main():
    plan = json.load(open(sys.argv[1]))
    q = load_queue()
    by = {e["id"]: e for e in q["episodes"]}
    for eid in plan.get("hold", []):
        e = by[eid]; drop_posts(e)
        e.update(status="held", planned_slot=None,
                 note="held for the Christmas series; set status to \"rendered\" after Christmas to post")
    for eid in plan.get("kill", []):
        e = by[eid]; drop_posts(e)
        e.update(status="killed", planned_slot=None, note="Christmas series stopped 14 Dec 2026 (low views)")
        print(f"  {eid}: killed")
    for eid in plan.get("requeue", []):
        e = by[eid]
        e.update(status="rendered", planned_slot=None, youtube={}, instagram={})
        e.pop("note", None)
        print(f"  {eid}: back in the queue")
    if plan.get("requeue"):   # give them the next free slots, in order
        rest = {"episodes": [x for x in q["episodes"] if x["id"] not in plan["requeue"]]}
        for eid, t in zip(plan["requeue"], S.next_free(rest, len(plan["requeue"]))):
            by[eid]["planned_slot"] = t.isoformat()
            by[eid]["teaser_mode"] = "tomorrow" if S.is_last_of_day(t) else "today"
            rest["episodes"].append(by[eid])
            print(f"  {eid}: {t.isoformat()}")
    for eid, slot in plan.get("replan", {}).items():
        e = by[eid]; drop_posts(e)
        import datetime as dt
        t = dt.datetime.fromisoformat(slot)
        e.update(status="rendered", planned_slot=slot, teaser_mode="tomorrow" if S.is_last_of_day(t) else "today")
        print(f"  {eid}: planned for {slot} (teaser {e['teaser_mode']})")
    for eid, slot in plan.get("move", {}).items():   # change the time of posts already in Buffer
        e = by[eid]
        t_ = gql('query { __type(name: "UpdatePostInput") { inputFields { name } } }').get("__type")
        if not t_:
            print(f"  {eid}: Buffer's API cannot move a scheduled post; left as it was"); continue
        fields = [f["name"] for f in t_["inputFields"]]
        print("  UpdatePostInput fields:", fields)
        import datetime as dt
        due = dt.datetime.fromisoformat(slot).astimezone(dt.timezone.utc).isoformat().replace("+00:00", "Z")
        for p in ("youtube", "instagram"):
            pid = (e.get(p) or {}).get("buffer_post_id")
            if not pid:
                continue
            inp = {"id": pid, "dueAt": due}
            if "mode" in fields:
                inp["mode"] = "customScheduled"
            if "schedulingType" in fields:
                inp["schedulingType"] = "automatic"
            try:
                res = gql("mutation($input: UpdatePostInput!) { updatePost(input: $input) { __typename ... on MutationError { message } } }",
                          {"input": inp})["updatePost"]
                print(f"  {eid} {p}: moved to {slot}: {res.get('__typename')} {res.get('message') or ''}")
                if not res.get("message"):
                    e[p]["due"] = slot
            except Exception as err:
                print(f"  {eid} {p}: could not move ({err})")
    save_queue(q)

if __name__ == "__main__":
    main()
