# Tiny Fables engine

The render and posting engine for Tiny Fables, a daily animated fable on YouTube Shorts and Instagram Reels.

This repo holds code only. Scripts, the story bible, the posting queue and the finished videos live in a
private repo that each job checks out at run time with the `CONTENT_TOKEN` secret. Job logs print episode
ids only, and nothing is uploaded as a workflow artifact.

## Workflows

| Workflow | When | What it does |
|---|---|---|
| Daily scripts | 17:47 IST (backups 19:17, 20:47) | Writes the next 3 scripts and opens a pull request in the private repo; merges it and starts a render when auto-approve is on |
| Watch for new scripts | hourly | Starts a render when an episode is new or was edited |
| Render videos | from the two above, or by hand | Renders, stores the MP4s in the private repo's "videos" release, schedules them in Buffer |
| Publish | 19:53 IST | Safety net that fills free posting slots |
| Queue admin | by hand | Applies a plan file from the private repo's `state/` |
| Restyle | by hand | Re-renders scheduled episodes and swaps the video in Buffer |

## Secrets

`CONTENT_TOKEN` (fine-grained token for the private repo: Contents and Pull requests, read and write),
`ANTHROPIC_API_KEY`, `BUFFER_API_KEY`, `BUFFER_YOUTUBE_CHANNEL_ID`, `BUFFER_INSTAGRAM_CHANNEL_ID`.
Optional: `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN` post YouTube through the YouTube API instead of Buffer.
Run **Check keys** to confirm they are set and work.
