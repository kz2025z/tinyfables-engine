"""Schedule rendered episodes on YouTube Shorts and Instagram Reels through Buffer's API.

Usage:
  python scripts/publish_buffer.py --list-channels        # first-time setup: shows your channel ids
  python scripts/publish_buffer.py --days 1               # schedule the next 3 episodes for tomorrow
  python scripts/publish_buffer.py --days 1 --dry-run     # show what would be scheduled

Environment:
  BUFFER_API_KEY                 personal API key from https://publish.buffer.com/settings/api
  BUFFER_YOUTUBE_CHANNEL_ID      from --list-channels (leave empty to skip YouTube)
  BUFFER_INSTAGRAM_CHANNEL_ID    from --list-channels (leave empty to skip Instagram)
  TF_SLOTS                       daily posting times, default "07:30,12:30,19:30"
  TF_TZ                          time zone for the slots, default "Asia/Kolkata"
Videos are read from out/ (the workflow downloads them from the "videos" GitHub release first).
"""
import argparse, base64, datetime as dt, json, os, re, subprocess, sys, time
from zoneinfo import ZoneInfo

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from tf.state import load_queue, save_queue  # noqa: E402
from tf import slots as S  # noqa: E402
import youtube_api as YT  # noqa: E402

API = "https://api.buffer.com"
UPLOADS = "https://uploads.buffer.com/uploads"
FOOTER = os.environ.get("TF_FOOTER", "\n\n🌳 Welcome to Banyan Town, where every Tiny Fable hides a lesson for real life.\nNew animated fable every day. One minute, one lesson.\n\n📺 Watch the full series: https://www.youtube.com/playlist?list=PLe9_9XMKyS0Q\n\nMeet the cast: Fen the fox, Tiku the crow, Bholu the elephant, Zip the monkey, Pavo the peacock and Shelly the tortoise.\n\n📚 Books from the fables: https://link.amazon/B0gazHpE2\nAs an Amazon Associate I earn from qualifying purchases.")
IG_BOOKS = os.environ.get("TF_IG_BOOKS", "\n\n📚 Books from the fables: link in bio")

def channel_env(name):
    """A Buffer channel id from the environment. Accepts a pasted channel address too: keeps the 24-character id."""
    v = os.environ.get(name, "").strip()
    m = re.search(r"/channels/([0-9a-f]{24})", v) or re.search(r"\b([0-9a-f]{24})\b", v)
    return m.group(1) if m else v

def key():
    k = os.environ.get("BUFFER_API_KEY")
    if not k:
        sys.exit("BUFFER_API_KEY is not set")
    return k

def gql(query, variables=None):
    r = requests.post(API, json={"query": query, "variables": variables or {}},
                      headers={"Authorization": f"Bearer {key()}", "Content-Type": "application/json"}, timeout=60)
    if r.status_code == 429:
        time.sleep(int(r.headers.get("Retry-After", "30")))
        return gql(query, variables)
    r.raise_for_status()
    data = r.json()
    if data.get("errors"):
        raise RuntimeError(json.dumps(data["errors"], indent=1))
    return data["data"]

def organization_id():
    oid = os.environ.get("BUFFER_ORGANIZATION_ID")
    if oid:
        return oid
    d = gql("query { account { organizations { id name } } }")
    orgs = d["account"]["organizations"]
    if not orgs:
        sys.exit("No Buffer organization found on this account")
    return orgs[0]["id"]

def list_channels():
    oid = organization_id()
    d = gql("query($input: ChannelsInput!) { channels(input: $input) { id name displayName service } }",
            {"input": {"organizationId": oid}})
    print(f"Organization id: {oid}\n")
    for c in d["channels"]:
        print(f"{c['service']:<12} {c.get('displayName') or c['name']:<30} id: {c['id']}")
    print("\nAdd the YouTube and Instagram ids as GitHub secrets BUFFER_YOUTUBE_CHANNEL_ID and BUFFER_INSTAGRAM_CHANNEL_ID.")

def upload_video(path, oid):
    size = os.path.getsize(path)
    if size > 95 * 1024 * 1024:
        sys.exit(f"{path} is larger than the 95 MB single-request limit")
    meta = ",".join(f"{k} {base64.b64encode(v.encode()).decode()}" for k, v in
                    (("filename", os.path.basename(path)), ("organizationId", oid)))
    with open(path, "rb") as fh:
        r = requests.post(UPLOADS, data=fh, timeout=600, headers={
            "Authorization": f"Bearer {key()}", "Tus-Resumable": "1.0.0",
            "Content-Type": "application/offset+octet-stream", "Upload-Length": str(size), "Upload-Metadata": meta})
    if r.status_code not in (200, 201):
        raise RuntimeError(f"upload failed {r.status_code}: {r.text[:300]}")
    asset = r.json()
    aid = asset["id"]
    for _ in range(60):  # wait until Buffer has processed the video
        if asset.get("status") in (None, "ready"):
            return aid
        if asset.get("status") == "failed":
            raise RuntimeError(f"Buffer could not process {path}")
        time.sleep(5)
        d = gql("query($input: AssetsInput!) { assets(input: $input) { edges { node { id status } } } }",
                {"input": {"organizationId": oid, "ids": [aid]}})
        edges = d["assets"]["edges"]
        asset = edges[0]["node"] if edges else asset
    raise RuntimeError("timed out waiting for Buffer to process the video")

CREATE = """mutation($input: CreatePostInput!) {
  createPost(input: $input) {
    ... on PostActionSuccess { post { id dueAt } }
    ... on MutationError { message }
  }
}"""

def create_post(channel_id, text, asset_id, due, metadata):
    d = gql(CREATE, {"input": {"channelId": channel_id, "text": text, "schedulingType": "automatic",
                               "mode": "customScheduled", "dueAt": due, "assets": [{"video": {"id": asset_id}}],
                               "metadata": metadata}})
    res = d["createPost"]
    if res.get("message"):
        raise RuntimeError(res["message"])
    return res["post"]["id"]

def ensure_local(file):
    path = os.path.join(ROOT, "out", file)
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        subprocess.run(["gh", "release", "download", "videos", "--pattern", file, "--dir", os.path.dirname(path), "--clobber"], check=True)
    return path

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list-channels", action="store_true")
    ap.add_argument("--days", type=int, default=1, help="how many days of slots to fill")
    ap.add_argument("--start", default="today", help="kept for compatibility; slots are planned at render time")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    if a.list_channels:
        return list_channels()

    q = load_queue()
    yt_ch = channel_env("BUFFER_YOUTUBE_CHANNEL_ID")
    if YT.enabled():
        yt_ch = ""   # YouTube goes straight through the YouTube API; Buffer posts Instagram only
        youtube_direct(q)
    ig_ch = channel_env("BUFFER_INSTAGRAM_CHANNEL_ID")
    pending = [e for e in q["episodes"] if e.get("status") == "rendered"]
    if not pending:
        print("Nothing to schedule: no rendered episodes waiting. Approve more scripts.")
        return
    # each episode keeps the slot planned at render time (its teaser was worded for it) if still possible
    horizon = dt.datetime.now(S.tz()) + dt.timedelta(days=a.days)
    used = {S.key(e[p]["due"]) for e in q["episodes"] for p in ("youtube", "instagram") if e.get(p, {}).get("due")}
    plan = []
    for e in pending:
        ps = dt.datetime.fromisoformat(e["planned_slot"]) if e.get("planned_slot") else None
        ok = ps and ps > dt.datetime.now(S.tz()) + dt.timedelta(minutes=20) and S.key(ps) not in used
        if not ok:
            free = S.next_free({"episodes": []}, 1, 20, extra_taken=used)
            ps = free[0] if free else None
            if ps is not None:
                print(f"  {e['id']}: planned slot missed, moved to {ps:%a %d %b %H:%M} (teaser wording may not match)")
        if ps is None or ps > horizon:
            continue
        used.add(S.key(ps))
        plan.append((e, ps))
    if not plan:
        print(f"No episodes fall within the next {a.days} day(s).")
        return
    oid = None if a.dry_run else organization_id()
    for entry, when in plan:
        ep = json.load(open(os.path.join(ROOT, "episodes", f"{entry['id']}.json")))
        due = when.astimezone(dt.timezone.utc).isoformat().replace("+00:00", "Z")
        yt = ep.get("youtube", {}); ig = ep.get("instagram", {})
        tz_ = ep.get("teaser") or {}
        ttext = re.sub(r"^(tomorrow|next( up)?|up next|coming up( later today)?|later today)\s*[:,\-]?\s*", "", str(tz_.get("text", "")), flags=re.I)
        tline = ("\n\nTomorrow: " if entry.get("teaser_mode", "tomorrow") == "tomorrow" else "\n\nLater today: ") + ttext if ttext else ""
        print(f"{when:%a %d %b %H:%M}  {entry['id']}")
        if a.dry_run:
            continue
        asset = upload_video(ensure_local(entry["file"]), oid)
        if YT.enabled() and not entry.get("youtube", {}).get("video_id"):
            youtube_one(entry, ep, when, tline)
        if yt_ch and not entry.get("youtube", {}).get("buffer_post_id"):
            try:
                pid = create_post(yt_ch, (yt.get("description") or "") + tline + FOOTER, asset, due, {"youtube": {
                    "title": (yt.get("title") or ep["title"])[:100], "type": "short", "privacy": "public",
                    "categoryId": "1", "madeForKids": False, "notifySubscribers": True}})
                entry["youtube"] = {"buffer_post_id": pid, "due": when.isoformat()}
            except RuntimeError as err:
                if "maximum number of posts" not in str(err) and "limit" not in str(err).lower():
                    raise
                # Buffer's free plan allows only 2 YouTube posts per 24 hours: post this one on Instagram only
                print(f"  {entry['id']}: YouTube daily limit reached, Instagram only")
                entry["youtube"] = {"skipped": "buffer youtube daily limit", "due": None}
        if ig_ch:
            pid = create_post(ig_ch, (ig.get("caption") or yt.get("description") or ep["title"]) + tline + IG_BOOKS, asset, due,
                              {"instagram": {"type": "reel", "shouldShareToFeed": True}})
            entry["instagram"] = {"buffer_post_id": pid, "due": when.isoformat()}
        entry["status"] = "scheduled"
        save_queue(q)  # save after every episode so a failure never double-posts
    left = len([e for e in q["episodes"] if e.get("status") == "rendered"])
    print(f"Done. {left} rendered episode(s) still waiting.")

SERIES_PLAYLIST = "Santa's Snow Globe | Christmas Story (Watch in Order)"

def youtube_one(entry, ep, when, tline):
    yt = ep.get("youtube", {})
    try:
        vid = YT.schedule_short(ensure_local(entry["file"]), yt.get("title") or ep["title"],
                                (yt.get("description") or "") + tline + FOOTER, when)
    except Exception as err:
        print(f"  {entry['id']}: YouTube API upload failed: {err}")
        return
    entry["youtube"] = {"video_id": vid, "url": f"https://youtube.com/shorts/{vid}", "due": when.isoformat()}
    print(f"  {entry['id']}: scheduled on YouTube directly ({vid})")
    if ep.get("series"):
        try:
            YT.add_to_playlist(YT.playlist_id(SERIES_PLAYLIST), vid)
        except Exception as err:
            print(f"  playlist: {err}")

def youtube_direct(q):
    """Upload to YouTube any already-scheduled episode whose YouTube post was skipped or is missing."""
    now = dt.datetime.now(S.tz())
    for e in q["episodes"]:
        y = e.get("youtube") or {}
        if e.get("status") != "scheduled" or y.get("video_id") or y.get("buffer_post_id") or y.get("url"):
            continue
        due = (e.get("instagram") or {}).get("due") or e.get("planned_slot")
        if not due or dt.datetime.fromisoformat(due) < now + dt.timedelta(minutes=20):
            continue
        ep = json.load(open(os.path.join(ROOT, "episodes", f"{e['id']}.json")))
        tz_ = ep.get("teaser") or {}
        ttext = re.sub(r"^(tomorrow|next( up)?|up next|coming up( later today)?|later today)\s*[:,\-]?\s*", "", str(tz_.get("text", "")), flags=re.I)
        tline = ("\n\nTomorrow: " if e.get("teaser_mode", "tomorrow") == "tomorrow" else "\n\nLater today: ") + ttext if ttext else ""
        youtube_one(e, ep, dt.datetime.fromisoformat(due), tline)
        save_queue(q)

if __name__ == "__main__":
    main()
