# Repository cleanup A01.2

Checkpoint `abf715d`. The local audit in `var/cleanup-a012/` contains recursive directory sizes, the top 50 files and directories, declared manifests, installed Python and Node package inventories, and model or large binary candidates. Directory totals are inclusive. Checkout totals count NTFS hard-linked files once, exclude the A01.2 audit folder, and leave junctions and symlinks untraversed.

## Runtime reachability

| Entry point | Dependencies and cleanup decision |
| --- | --- |
| Windows desktop | `scripts/run_jarvis.ps1 → main.py → workspace.launcher → workspace_ui/dist`. Main also exposes Private AI and an explicit legacy route. Keep `.venv`, the tracked bundle, and the legacy launcher. |
| Windows worker and Oracle | The running JARVIS Cloud Client scheduled task references `cloud_client/windows_device.py`. Oracle's recorded release uses `cloud_core/app/main.py`, scoped management and the private EspoCRM containers. Keep standalone cloud and worker manifests. Deployment configuration was reviewed locally. |
| Android | Gradle reads the pinned Whisper AAR and Small Q5 model from `var/phone-speech-deps`. Keep those inputs, the independent dialer and Device Bus, and the current APK. Desktop Whisper under `third_party` serves separate voice/media paths. |
| Image and music | Image Factory selects its local ComfyUI endpoint and SDXL checkpoint from configuration. Music Factory uses the owner-operated ACE-Step endpoint and directly launches the pinned CPU Demucs environment for stems and analysis. Keep the vendor runtimes, interpreters, model-bearing directories, and separate GPU/CPU stacks. |
| Reel and style analysis | The renderer resolves Remotion and React from `var/reel-deps/node_modules`. Kokoro uses its own Python environment. Video Style Analyzer loads OpenCV, Librosa and PySceneDetect lazily. The source-adjacent Reel Node directory contained only generated Webpack cache files. |
| Website and skills | Website Factory keeps its exact scaffold pins and browser adapters. Orchestration selects workflows dynamically. The skill restore lock pins the harvest and supplements. Codex and Claude use both host activation paths. Related design and marketing skills serve different workflow stages and remain independently addressable. |
| Conversation Intelligence and pilots | The Conversation Story app calls `semantic_engine`. `content_engine` has no tracked caller found, but its standalone analysis differs and may be used by unfinished work. Keep it pending confirmation. Old Next builds and experiments may support local demos or recovery. |

## Changes and recovery

- Moved the ACE-Step and ComfyUI download archives, their source tarballs, the Remotion skills tarball, and the A01 recovery folder to `../JARVIS-Recovery/A01.2-abf715d/` relative to the checkout. All archive paths and SHA-256 checks are in the local manifest. Both 7z files matched their declared lengths and header checksums despite the `.part` suffixes. The installed runtimes and checkpoints stayed in place.
- Removed six regenerable Webpack cache files after checking that no Reel render was active and that Remotion still resolved from the installed runtime. A later render may rebuild that cache.
- Desktop management and Windows monitoring now share one redirect-rejection handler in the existing cloud client. Both retain their own authentication, destinations and timeout logic. Local consolidation did not require a runtime or package upgrade.

## Items requiring review

The source-only ComfyUI tree and its separate Python environment may be used for manual rollback. The UV/wheel cache and the media interpreter have separate roles and may be needed for offline recovery. Retain them pending owner confirmation. The model-bearing ACE-Step source tree, both vendor Git checkouts, the generated Next prototype and older local reports were also retained. Release work requires separate live acceptance.

## Verification

Equivalent pre/post suites each had 109 passes and one skip for opt-in EspoCRM. Both Windows bundle and Qt Chromium checks passed with GPU fallback warnings. Both cached Android debug builds passed. Each offline restore verified 157 indexed skills and 1,768 pinned files from 22 repositories. The post-cleanup dependency check reported no broken requirements.
