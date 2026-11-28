---
name: video-style-analyzer
description: Measure an authorized local video's pacing and audiovisual style, then apply the derived settings to an original edit or Reel.
---

Use Shared chat. `Analyze video style from reference run <run-id>` reads a passed, original JARVIS video. `Analyze video style from media project <slug>` reads the single video in a rights-checked project. Give the source asset `analyze` scope in `var/media-inbox/<slug>/rights.json` and record its SHA-256, owner or license evidence, and credit. Downloading or uploading footage requires a separate workflow.

Video Lens supplies the timestamped review method. FFmpeg decodes a bounded local proxy, PySceneDetect detects cuts, OpenCV measures optical flow and color, and Librosa measures beats and onsets. For voiced references, add `with spoken hook` to transcribe the first three seconds through local Whisper. Review the `style-profile.json` output. Opening action and brightness changes are measured cues. Spoken hook meaning, specific effects and the artist's intent require review.

Append `using style profile <analysis-run-id>` to an Original Edit or Reel request. The profile passes measured pacing, movement, grading and rhythm to the creative workflow. Existing asset authorization still applies. The reference footage and audio are used for analysis only. For higher fidelity portrait stills, also request `diffusion visuals` with the local Image Factory configured.
