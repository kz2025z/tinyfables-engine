"""Re-render episodes that are already scheduled, and swap the new video into their Buffer posts.

The posting time, caption, title and teaser wording stay exactly as they are; only the video changes.
Episodes whose posting time has already passed are skipped.

Usage: python scripts/restyle.py ep006,ep007,ep008 [--dry-run]
"""
import argparse, datetime as dt, json, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from tf.state import load_queue, save_queue  # noqa: E402
from tf.engine import render_episode  # noqa: E402
import publish_buffer as B  # noqa: E402

EDIT = """mutation($input: EditPostInput!) {
  editPost(input: $input) {
    ... on PostActionSuccess { post { id dueAt } }
    ... on MutationError { message }
  }
}"""


def edit_video(post_id, asset_id):
    d = B.gql(EDIT, {"input": {"id": post_id, "assets": [{"video": {"id": asset_id}}]}})
    res = d["editPost"]
    if res.get("message"):
        raise RuntimeError(res["message"])
    return res["post"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", help="comma-separated episode ids, e.g. ep006,ep007")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    ids = [x.strip() for x in a.ids.split(",") if x.strip()]
    q = load_queue()
    by_id = {e["id"]: e for e in q["episodes"]}
    now = dt.datetime.now(dt.timezone.utc)
    oid = None if a.dry_run else B.organization_id()
    out_dir = os.path.join(ROOT, "out")
    os.makedirs(out_dir, exist_ok=True)
    done = 0
    for eid in ids:
        entry = by_id.get(eid)
        if not entry or not entry.get("file"):
            print(f"{eid}: not rendered or not in the queue, skipping")
            continue
        posts = {svc: entry.get(svc, {}) for svc in ("youtube", "instagram")}
        due = [dt.datetime.fromisoformat(p["due"]) for p in posts.values() if p.get("due")]
        if due and min(due) <= now + dt.timedelta(minutes=10):
            print(f"{eid}: posts at {min(due)}, too soon or already out, skipping")
            continue
        ep = json.load(open(os.path.join(ROOT, "episodes", f"{eid}.json")))
        ep["teaser_mode"] = entry.get("teaser_mode", "tomorrow")
        path = os.path.join(out_dir, entry["file"])
        print(f"{eid}: rendering (style {os.environ.get('TF_STYLE', 'crayon')})", flush=True)
        render_episode(ep, path)
        if a.dry_run:
            print(f"{eid}: dry run, not touching Buffer")
            continue
        asset = B.upload_video(path, oid)
        for svc, p in posts.items():
            if p.get("buffer_post_id"):
                post = edit_video(p["buffer_post_id"], asset)
                print(f"{eid}: swapped video on {svc} post {post['id']} (due {post['dueAt']})", flush=True)
        entry["style"] = os.environ.get("TF_STYLE", "crayon")
        entry["restyled_at"] = now.isoformat(timespec="seconds")
        save_queue(q)
        if os.environ.get("GH_TOKEN"):
            subprocess.run(["gh", "release", "upload", "videos", path, "--clobber"], check=False)
        done += 1
    print(f"Re-styled {done} episode(s)")


if __name__ == "__main__":
    main()
