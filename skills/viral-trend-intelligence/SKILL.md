---
name: viral-trend-intelligence
description: Rank recent public attention signals and pass a sourced creative brief to JARVIS media workflows.
---

Ask Shared chat to refresh Viral Radar or request a trend-driven Video, Reel, Anime Edit or Music draft. Add `trend profile music` or `trend profile anime` to choose a niche. Add `trend platform youtube`, `trend platform instagram` or `trend platform tiktok` to choose the social source for a creative brief. Otherwise the requested workflow supplies an editorial audience and a platform preference. A trend brief can use only original or approved assets.

### Public post references

Paste up to eight canonical YouTube `/shorts/`, Instagram `/reel/` or TikTok `/@creator/video/` URLs into a Radar request. JARVIS checks the official embed endpoint and records any returned title terms that match the profile. Embed responses supply no trend counts. Google search activity and Wikimedia article views are separate secondary observations.

### Authorized measurements

Place normalized creator-owned exports or separately licensed creator snapshots in the ignored `var/viral-trends/social-<profile>.json`. The `permission` value must be `owner-or-licensed-local-analysis`. Use only evidence you are authorized to expose in the local Shared dashboard and its traces. Use pseudonymous creator and dataset IDs where appropriate. Keep credentials and API extracts outside this file. The current intake accepts normalized records and requires manual mapping from each native export format.

The following shape uses illustrative counts and timestamps.

```json
{
  "permission": "owner-or-licensed-local-analysis",
  "posts": [
    {
      "platform": "youtube",
      "url": "https://www.youtube.com/shorts/EXAMPLE_123",
      "topic": "Phonk",
      "dataset": "owner-exports",
      "source_kind": "creator_export",
      "creator": "creator-1",
      "view_definition": "engaged_views",
      "published_at": "2026-11-26T08:00:00+00:00",
      "sound_id": "sound-1",
      "snapshots": [
        { "at": "2026-11-27T08:00:00+00:00", "views": 800 },
        { "at": "2026-11-28T08:00:00+00:00", "views": 1200, "likes": 40, "comments": 5 }
      ]
    }
  ]
}
```

`topic` must match a configured profile topic. Use `creator_licensed` for a separately licensed dataset. Use `views` or `engaged_views` for YouTube, `views` for Instagram and `video_views` for TikTok. Every snapshot uses the `views` field for the configured definition. Likes, comments, shares and sound ID are optional. Use an actual observation time with timezone and consistent cumulative counts. Refresh the matching profile after saving the file.

Radar ranks recent 24-hour velocity within a platform, dataset and view definition. It reports 7- and 30-day changes when comparable endpoints exist. A creator outlier requires at least three comparison posts from the same age band. Sound growth compares adjacent seven-day publication windows inside the supplied sample and requires at least three recent posts from two creators. A sound signal does not establish permission to use the audio. Local review exports omit receipts containing authorized social measurements. Publishing requires separate approval.
