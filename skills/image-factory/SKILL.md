---
name: image-factory
description: Produce and verify illustrative image assets inside the local JARVIS workflow.
---

# Image Factory

Shared conversation website requests invoke Image Factory automatically. JARVIS drafts the image brief from the site's facts, content and design, then produces a local procedural illustration. It does not represent a real business location or employee. Add “licensed image of” and a quoted public subject to request Wikimedia Commons discovery. Source, creator, applicable license and crop attribution travel with the website. If eligible material cannot be found, the stage fails with an explanation.

For a diffusion request, specify “with diffusion images”. That path requires an owner-operated ComfyUI process at a loopback address and the official SDXL base checkpoint. Set `JARVIS_COMFYUI_URL` and `JARVIS_COMFYUI_SDXL_CHECKPOINT` to that server and its local weights. The factory checks available resources and the published checkpoint SHA-256 before submitting its fixed graph. Unsupported configurations are reported as failures.

The video workflow uses the same factory for an episode cover. The Reel, Anime and Music consumer IDs are available to the shared image runtime. Their production workflows still need executable adapters. Image provenance and derivative hashes appear under `var/skill-runs/<run>/images/`.
