---
name: reel-factory
description: Generate private vertical reels with local narration, timed captions and Remotion.
---

Use Shared chat to ask `Repurpose reference run <Video Factory run ID> as a reel` or `Create a reel from media project <slug>`. Production uses at least five moving source shots, checks residual motion after compensating for camera movement, then verifies motion and at least four visible cuts in the rendered 1080 × 1920 MP4. Viral Radar and Video Style Analyzer run automatically. Add `with Kokoro` or use the configured Piper voice. Local Whisper times individual caption words.

For a media project, give each used video `edit` and `analyze` scope in the existing `rights.json` manifest. Add `export` scope only when the license permits export. Put `reel-scenes.json` alongside it with `title` and a `scenes` array containing 5–16 reviewed entries. Each entry has `file`, `start` and `end` in seconds, a visible `action`, a short `description` and approved English `narration` for that exact interval. Intervals may not overlap and must be one to nine seconds long. The engine preserves the approved narration and footage association. Review the frames against the descriptions when preparing authorization and cues.

Use `illustrated draft` explicitly for a still-image concept. The draft pipeline produces a 720 × 1280 preview and reports it as nonproduction. Standalone video diffusion from a text request is pending a locally benchmarked backend.

Keep all files local. Review the visuals, narration and captions before sharing. Only use imagery, voices and scripts cleared for the intended use. The local Remotion workflow requires eligibility for its Free License.
