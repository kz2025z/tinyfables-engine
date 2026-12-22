"""Check that the repo's keys are set and work. Prints ok / missing / failed only, never a value."""
import os, sys, requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "scripts"))

bad = 0
def say(name, ok, note=""):
    global bad
    bad += 0 if ok else 1
    print(f"{name:<28} {'ok' if ok else 'PROBLEM'} {note}")

for k in ("ANTHROPIC_API_KEY", "BUFFER_API_KEY", "BUFFER_YOUTUBE_CHANNEL_ID", "BUFFER_INSTAGRAM_CHANNEL_ID"):
    say(k + " set", bool(os.environ.get(k, "").strip()))

r = requests.get("https://api.anthropic.com/v1/models", timeout=30,
                 headers={"x-api-key": os.environ.get("ANTHROPIC_API_KEY", ""), "anthropic-version": "2023-06-01"})
say("Anthropic key works", r.status_code == 200, f"(HTTP {r.status_code})")

try:
    import publish_buffer as PB
    oid = PB.organization_id()
    chans = PB.gql("query($input: ChannelsInput!) { channels(input: $input) { id service } }",
                   {"input": {"organizationId": oid}})["channels"]
    by = {c["id"]: c["service"] for c in chans}
    say("Buffer key works", True)
    say("YouTube channel id", by.get(os.environ.get("BUFFER_YOUTUBE_CHANNEL_ID", "").strip()) == "youtube")
    say("Instagram channel id", by.get(os.environ.get("BUFFER_INSTAGRAM_CHANNEL_ID", "").strip()) == "instagram")
except SystemExit as e:
    say("Buffer key works", False, str(e))
except Exception as e:
    say("Buffer key works", False, type(e).__name__)

if os.environ.get("YT_REFRESH_TOKEN") and os.environ.get("YT_CLIENT_ID"):
    print("note: YT_* keys are set, so YouTube will post through the YouTube API instead of Buffer")
sys.exit(1 if bad else 0)
