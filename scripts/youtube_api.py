"""Schedule Tiny Fables Shorts directly on YouTube (YouTube Data API v3), without Buffer.

Each episode is uploaded as private with a publishAt time, so YouTube itself publishes it at its slot.
Needs three repository secrets (one-time setup, see README "YouTube API"):
  YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN
Used by publish_buffer.py when YT_REFRESH_TOKEN is set (Buffer then posts Instagram only).
"""
import datetime as dt
import json
import os

import requests

TOKEN_URL = "https://oauth2.googleapis.com/token"
UPLOAD_URL = "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status"
API = "https://www.googleapis.com/youtube/v3"

def enabled():
    return bool(os.environ.get("YT_REFRESH_TOKEN") and os.environ.get("YT_CLIENT_ID"))

_tok = {}
def token():
    if _tok.get("exp", 0) > dt.datetime.now().timestamp() + 60:
        return _tok["t"]
    r = requests.post(TOKEN_URL, data={"client_id": os.environ["YT_CLIENT_ID"],
                                       "client_secret": os.environ.get("YT_CLIENT_SECRET", ""),
                                       "refresh_token": os.environ["YT_REFRESH_TOKEN"],
                                       "grant_type": "refresh_token"}, timeout=30)
    r.raise_for_status()
    d = r.json()
    _tok.update(t=d["access_token"], exp=dt.datetime.now().timestamp() + d.get("expires_in", 3600))
    return _tok["t"]

def schedule_short(path, title, description, when, tags=None):
    """Upload `path` and schedule it to go public at `when` (aware datetime). Returns the video id."""
    publish_at = when.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    body = {"snippet": {"title": title[:100], "description": description[:4900], "categoryId": "1",
                        "tags": tags or [], "defaultLanguage": "en"},
            "status": {"privacyStatus": "private", "publishAt": publish_at, "selfDeclaredMadeForKids": False,
                       "containsSyntheticMedia": False}}
    size = os.path.getsize(path)
    h = {"Authorization": f"Bearer {token()}", "Content-Type": "application/json; charset=UTF-8",
         "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(size)}
    r = requests.post(UPLOAD_URL, headers=h, data=json.dumps(body), timeout=60)
    if r.status_code >= 300:
        raise RuntimeError(f"YouTube upload init failed {r.status_code}: {r.text[:400]}")
    with open(path, "rb") as fh:
        r2 = requests.put(r.headers["Location"], data=fh, timeout=1800,
                          headers={"Authorization": f"Bearer {token()}", "Content-Type": "video/mp4"})
    if r2.status_code >= 300:
        raise RuntimeError(f"YouTube upload failed {r2.status_code}: {r2.text[:400]}")
    vid = r2.json()["id"]
    st = r2.json().get("status", {})
    if st.get("privacyStatus") == "private" and not st.get("publishAt"):
        print("  warning: YouTube kept the video private without a publish time (unverified API project?)")
    return vid

def playlist_id(title):
    """Find (or create, public) a playlist on the channel with this title."""
    h = {"Authorization": f"Bearer {token()}"}
    page = None
    while True:
        r = requests.get(f"{API}/playlists", headers=h, timeout=30,
                         params={"part": "snippet", "mine": "true", "maxResults": 50, **({"pageToken": page} if page else {})})
        r.raise_for_status()
        for it in r.json().get("items", []):
            if it["snippet"]["title"] == title:
                return it["id"]
        page = r.json().get("nextPageToken")
        if not page:
            break
    r = requests.post(f"{API}/playlists?part=snippet,status", headers={**h, "Content-Type": "application/json"}, timeout=30,
                      data=json.dumps({"snippet": {"title": title, "description": "Watch in order."},
                                       "status": {"privacyStatus": "public"}}))
    r.raise_for_status()
    return r.json()["id"]

def add_to_playlist(pid, vid):
    r = requests.post(f"{API}/playlistItems?part=snippet", timeout=30,
                      headers={"Authorization": f"Bearer {token()}", "Content-Type": "application/json"},
                      data=json.dumps({"snippet": {"playlistId": pid, "resourceId": {"kind": "youtube#video", "videoId": vid}}}))
    if r.status_code >= 300:
        print(f"  could not add to playlist: {r.text[:200]}")
