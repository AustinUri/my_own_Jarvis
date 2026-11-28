# JARVIS development status

Reviewed on 28 November 2026 on `feat/jarvis-unified-core`. This checkpoint adds the verified provider, website and media workflows to the earlier Android and skill restoration checkpoint. Local previews and receipts remain in the workspace.

## Resume here

- The media workflows, bilingual website build, ChatGPT plan inference and local SDXL and ACE-Step inference have live evidence below. Reel series and the export queue are local. Unattended recurring production, authorized franchise footage and third-party remix acceptance remain open. ACE-Step requires hardware headroom and tempo review.
- Viral Trend Intelligence is pending. The six upstream repositories were reviewed for fit. Work stopped before implementation, source credentials, scheduling or a trend-driven render. Start with the numbered steps in [ROADMAP.md](ROADMAP.md). First add a permitted collector and configurable profiles, then verify history and metrics before connecting generation and the dashboard.
- Exclude local credentials, caches, models, generated media and the five pre-existing Android build-script deletions from this checkpoint. Use [TOOL_REGISTRY.md](TOOL_REGISTRY.md) for the verified local runtime setup.

## Development plan milestone 1

- The official ChatGPT Responses route returned framed events with HTTP 200 and a `text/plain` media type. JARVIS now parses that stream while checking the terminal completion event. With the owner's extra-credit setting confirmed off, `gpt-6.2-sol` completed separate English and Hebrew probes. [Live receipt](var/sdxl-local/chatgpt-live.json)
- Image Factory ran the pinned SDXL base checkpoint through local ComfyUI 0.46.0 and CUDA on the RTX 3070. The compact profile generated a native 768 × 512 image in 49.7 seconds end to end, including checksum validation and both WebP sizes. ComfyUI reported 33.2 seconds for its graph. [Image](var/sdxl-local/runs/20261128-175814/image-960.webp) · [Provenance](var/sdxl-local/runs/20261128-175814/provenance.json)
- Website Factory now accepts a verified redirect between the apex domain and `www`, uses the requested city when researching, and handles punctuation in business names. Earlier bilingual attempts timed out in Qwen. The writer now requests compact locale records together, preserves explicit brand names, and returns a retryable failure when generation fails.
- A new private Design Museum site completed from its public source and passed the production browser checks. Casa Cielo, an explicitly fictional Netanya restaurant, completed from one compact Qwen response. The output contains Hebrew RTL and English LTR pages with the same brand, and the production browser audit passed 51 checks. [Design Museum](.jarvis/website-demos/20261128-161331-09f88570/commercial-preview/dist/index.html) · [Casa Cielo Hebrew](.jarvis/website-demos/20261128-162547-7ad49108/commercial-preview/dist/index.html) · [Casa Cielo English](.jarvis/website-demos/20261128-162547-7ad49108/commercial-preview/dist/alternate/index.html) · [Trace](var/skill-runs/20261128-162547-7ad49108/trace.json)

## Development plan milestone 2

- Shared chat generated a 16.2-second balcony basil Reel from a local Qwen script, three Image Factory illustrations, Piper narration and Whisper captions. Remotion 4.0.547 encoded 720 × 1280 H.264 with AAC. The run records execution and three selected upstream Remotion instruction definitions. [Reel](var/skill-runs/20261128-160855-4349e6fd/reel.mp4) · [Trace](var/skill-runs/20261128-160855-4349e6fd/trace.json) · [QA](var/skill-runs/20261128-160855-4349e6fd/reel-qa.json)
- The first run exposed an overly tight visual-description limit. After adjustment the same dashboard request completed. A later 19.5-second Reel used the checksum-verified Kokoro ONNX voice, local Whisper and new botanical artwork. [Kokoro Reel](var/skill-runs/20261128-162815-df724c93/reel.mp4) · [Trace](var/skill-runs/20261128-162815-df724c93/trace.json)

## Development plan milestone 3

- A real dashboard request created a 12-second original motion edit using illustrated landscape plates and an original bass/percussion track. Eight cuts follow measured onset peaks. FFmpeg verified local playback, and the timeline retains its source SHA-256 digests. [MP4](var/skill-runs/20261128-162424-8747d946/anime-edit.mp4) · [Timeline](var/skill-runs/20261128-162424-8747d946/edit-timeline.json) · [Trace](var/skill-runs/20261128-162424-8747d946/trace.json)
- Pokémon, Dragon Ball and Naruto footage and music are pending permission evidence. The private edit adapter accepts locally supplied media backed by a project manifest with hashes, the rights basis and attribution.

## Development plan milestone 4

- Shared chat produced an original procedural Phonk draft with synthesized bass and percussion, a stereo 24-bit master, image provenance and cover art. The latest run measured 18 seconds and a −4.5 dBFS peak. Librosa detected 42 beats at 143.55 BPM. Demucs produced vocal and accompaniment stems from the earlier JARVIS master on CPU. [WAV](var/skill-runs/20261128-162424-87cf49ea/master.wav) · [Trace](var/skill-runs/20261128-162424-87cf49ea/trace.json) · [Cover](var/skill-runs/20261128-162424-87cf49ea/images/image-960.webp)
- The local `acestep-v15-turbo` model completed 12-second EDM drafts on the RTX 3070 with CPU offload. The first cold request outlasted the earlier deadline while downloading weights. Two browser attempts hit the resource preflight. An isolated dashboard retry with cached weights finished in 43.5 seconds, including mastering, Librosa analysis and cover. The 125 BPM dashboard request measured 83.35 BPM and needs tempo review. A separate warm run measured 123.05 BPM from a 125 BPM brief. [Dashboard EDM WAV](var/skill-runs/20261128-163543-481bb360/master.wav) · [Trace](var/skill-runs/20261128-163543-481bb360/trace.json) · [Tempo review](var/master-plan-review/ace-tempo/master-qa.json) · [Separate warm run](var/skill-runs/20261128-163154-ce97e49a/master.wav)
- Authorized single-track covers and two- to four-track crossfades are available for owner-supplied rights-scoped inputs. The current installation verified Demucs on original JARVIS audio. Third-party remix inputs await permission evidence.

## Development plan milestone 5

- Prepared the same Reel for Instagram and YouTube in one local package. A music run produced a local distribution master/cover package and a separate digital product package with an MP3 sample. Skills & Activity lists prepared ZIPs and displays completed-stage progress. [Reel ZIP](var/skill-runs/20261128-161332-3f4f7284/export.zip) · [Distribution ZIP](var/skill-runs/20261128-161700-62ae4369/export.zip) · [Digital product ZIP](var/skill-runs/20261128-161456-df01637c/export.zip)
- One dashboard request generated two distinct Reel episodes sequentially. The first used Kokoro, the second Piper, and each had its own script, Whisper captions, render and trace. The production command supports two or three topics. Unattended recurring production and external publication are outside the verified workflows. [Series manifest](var/skill-runs/20261128-162814-948603ac/series.json) · [Trace](var/skill-runs/20261128-162814-948603ac/trace.json)

The focused regression suite ran 100 tests with 99 passing and one live-browser opt-in skipped in that invocation. The live dashboard verified the website, Reel series, original edit, Phonk, ACE-Step EDM and export packages separately. Node syntax and scoped credential and Git whitespace checks passed. The skill restore verified 157 historical definitions and 1,766 pinned files from 21 repositories.

## Earlier Image Factory verification

- The shared runtime produces local illustrations, finds license-qualified Commons images, and accepts an opt-in loopback SDXL/ComfyUI configuration. Website Factory now orders image production after facts and design and before the build. Video Factory uses it for covers. Reel, Anime and Music have shared image consumer IDs and still need their production adapters.
- Hardware probing found an RTX 3070 with 8 GiB VRAM and about 32 GiB system RAM. At a live discovery check 637 MiB VRAM and 1,805 MiB RAM were free. No diffusion server or model was verified as installed. The SDXL path checks resource headroom and the published official checkpoint digest before running. It has not been exercised end to end on this computer.
- Live licensed discovery fetched an original attributed to Eric Polk under CC BY-SA 4.0 and produced two WebP variants. [Receipt](var/image-factory-verification/commons-sharealike/provenance.json) · [Original and license](https://commons.wikimedia.org/wiki/File:Teco_pottery_-_vase_-_HNT.jpg).
- A new **Clay Current** ceramic studio site was requested through Shared chat. Local Qwen generated copy, and JARVIS rendered the illustration in 362 ms. The runtime logged that it used the reviewed template order after rejecting the model's layout output. The production build passed 51 browser checks. The browser opened the dashboard preview and the test matched the ZIP image's SHA-256 to the provenance record. [Website](.jarvis/website-demos/20261128-102240-351caa54/commercial-preview/dist/index.html) · [Desktop](var/skill-runs/20261128-102240-351caa54/website-qa/desktop.png) · [Mobile](var/skill-runs/20261128-102240-351caa54/website-qa/mobile.png) · [Trace](var/skill-runs/20261128-102240-351caa54/trace.json) · [Provenance](var/skill-runs/20261128-102240-351caa54/images/provenance.json)
- A separate dashboard request completed local Qwen story generation, Piper/FFmpeg rendering, mechanical QA and shared cover generation. The cover took 250 ms. Human creative review remains open. [MP4](var/youtube_autopilot/creative_drafts/renders/nori-7d638e3480ed.mp4) · [Trace](var/skill-runs/20261128-102433-cda5aae5/trace.json) · [Cover provenance](var/skill-runs/20261128-102433-cda5aae5/images/provenance.json)

## Checkpoint verification

- `python scripts/restore_skill_harvest.py` restores 157 indexed skill definitions and 1,761 pinned files from 20 public repositories. A clean destination was tested from GitHub and a second clean destination was verified from the local cache. The restore checks SHA-256 and preserves differing files in an existing destination.
- The focused Python suite passed 154 tests with two opt-in skips. The separate live dashboard suite passed four tests, and the restore and Oracle phone regression suites passed three each.
- A clean Git source export restored the skill cache, imported the factory, provider, dashboard and Oracle modules, and passed 22 targeted tests. JavaScript syntax checks and scoped Git whitespace and credential checks passed.
- The Android debug build passed with all 35 Gradle tasks rerun and the three pinned speech downloads verified. The Samsung S25+ Hebrew/English voice and incoming invitation flows still need real-device and PC-off verification. The machine-specific SDK properties file stays on disk and is excluded from the tracked tree. Five out-of-scope Android build-script deletions remain local. The source checkpoint excludes APKs, speech weights, private run receipts and generated media.

## Workflow failure repairs

- The reported Website Factory trace stopped before design because the facts adapter required a known dossier. The adapter now generates a private evidence file from explicit public sources, runs name discovery through the existing SearXNG path when needed, and creates separate Hebrew and English static pages for bilingual requests. Unconfirmed real facts are withheld. Explicit fictional concepts are labeled in both locales and carry no made-up contact information.
- The reported marketing trace contained token counts and a validation error but no saved model response. The current workflow records each raw attempt in the local output directory, validates a bounded JSON plan and returns validation feedback to local Qwen for at most three attempts. The objective, audience, tactics and metrics come from the model.
- Skills & Activity now links website pages, previews, ZIPs, other artifacts and the output directory. It traces stage progress and exposes retry where a request was saved. The retry creates a linked run and reuses successful checkpoints. Historical traces missing the original request require resubmission.
- ChatGPT OAuth and model discovery reached the official endpoint and listed ten models. The current process lacked zero-spend confirmation. Neither Hebrew nor English ChatGPT inference was attempted. The provider panel separates model discovery, local provider responses and ChatGPT inference tests. The separate [Qwen connection test](var/skill-runs/repair-qwen-connection.txt) returned `READY`.

Verified website outputs from actual dashboard requests:

- [Fictional Netanya restaurant, Hebrew](.jarvis/website-demos/20261128-100301-1d09aa57/commercial-preview/dist/index.html) and [English](.jarvis/website-demos/20261128-100301-1d09aa57/commercial-preview/dist/alternate/index.html). [Trace](var/skill-runs/20261128-100301-1d09aa57/trace.json) · [ZIP](var/skill-runs/20261128-100301-1d09aa57/website.zip).
- [Efendi Hotel private preview](.jarvis/website-demos/20261128-100514-6d3b5152/commercial-preview/dist/index.html), built from its public site without a pre-existing facts file. Name-only lookup returned no verified candidate in the available search results and asked for the official URL. [Source evidence](var/skill-runs/20261128-100514-6d3b5152/source-review.json) · [Trace](var/skill-runs/20261128-100514-6d3b5152/trace.json).

## Dynamic skill orchestration — verified in the dashboard

The Shared conversation now routes six supported workflows through the existing router, composer, workstation runtime and tools. The Skills & Activity widget displays the 157-definition instruction catalog and the actual run history. Each trace records selected instruction IDs and hashes, ordered adapter prerequisites, artifacts, elapsed time, failures and token counts when the local provider supplies them.

| Live request | Deliverable | Trace |
| --- | --- | --- |
| Build the Hebrew Elias Motors website | [Production HTML](.jarvis/website-demos/20261128-093612-22c7c206/commercial-preview/dist/index.html), [mobile](var/skill-runs/20261128-093612-22c7c206/website-qa/mobile.png), [desktop](var/skill-runs/20261128-093612-22c7c206/website-qa/desktop.png) | [Build and 51 browser checks](var/skill-runs/20261128-093612-22c7c206/trace.json) |
| Generate an original animated video | [The Glow Snail MP4](var/youtube_autopilot/creative_drafts/renders/nori-df252e64620d.mp4), [storyboard](var/skill-runs/20261128-093652-0c3df86e/video-storyboard.jpg) | [Qwen, render and audit](var/skill-runs/20261128-093652-0c3df86e/trace.json) |
| Research and verify business facts | [Two public sources](var/skill-runs/20261128-093603-3a42e8be/business-evidence.json), four text matches and seven manual-review claims | [Research](var/skill-runs/20261128-093603-3a42e8be/trace.json) |
| Audit SEO, design and functionality | [Chromium report](var/skill-runs/20261128-093634-8724c10b/website-qa/report.json), [manual-review notes](var/skill-runs/20261128-093634-8724c10b/recommendations.md) | [Audit](var/skill-runs/20261128-093634-8724c10b/trace.json) |
| Review and improve `core/capabilities/status.py` | [Checked patch](var/skill-runs/20261128-093651-870eb9b4/improvement.diff), [syntax and review report](var/skill-runs/20261128-093651-870eb9b4/code-review.json) | [Code review](var/skill-runs/20261128-093651-870eb9b4/trace.json) |
| Draft a marketing plan | [Two zero-cost experiments](var/skill-runs/20261128-093933-0ea2c779/marketing.md) | [Marketing](var/skill-runs/20261128-093933-0ea2c779/trace.json) |

- Native local Qwen generated *The Glow Snail* with 314 input, 306 output and zero reasoning tokens. The 26.6-second episode passed the six-scene Piper/FFmpeg audit. The previous compatible writer logged a generic request failure and discarded the transport detail. The workstation now uses the native reasoning-off path and reports failures. A real request against an unavailable loopback writer [stopped without creating an episode](var/skill-runs/qwen-unavailable-proof.json).
- The targeted regression run passed 184 tests. The one opt-in test skipped in that run passed separately with six real dashboard requests. A follow-up run verified the stricter zero-cost marketing options and the [Skills & Activity panel](var/skill-runs/dashboard-skills.png). The original Qt Chromium private conversation regression passed. All seven first-party skills activated twice in a fresh Desktop directory after adding bounded Windows rename retries and an unchanged-copy fast path.
- Website and video drafts remain private and require human review before publication. Research reports evidence and flags paraphrases. The code patch passed `git apply --check` and is available for review. Reel, Anime Edit, Music and WhatsApp Business have reserved workflow IDs and need their own execution adapters.

## Skill registry audit — verified

All 157 historical skill files matched the independent local checkout byte for byte. Restored the missing Agent Browser Dogfood instructions from the installer lock's pinned upstream commit. Registered the five remaining first-party definitions. Site Scout performed a live read with Agent Browser, and the JARVIS agent handled a cartoon request and returned an audited MP4. Exact paths, source pins, duplicate evidence and integration status are in [TOOL_REGISTRY.md](TOOL_REGISTRY.md).

## Website Factory commercial milestone — verified

- Elias Motors uses the reusable static commercial renderer with verified Hebrew RTL copy and service groups, self-hosted Hebrew type, a responsive licensed workshop photo, mobile call links and structured AutoRepair data. The photo is labeled as illustrative.
- Review package: `.jarvis/website-demos/elias-motors-client-review/elias-motors-static.zip`. Open `commercial-preview/dist/index.html` or serve that directory on localhost. Chrome screenshots and its report are under `qa/`.
- Vite production build, 53 website tests and 7 browser-workflow tests passed. Chrome passed 51 checks across 320px, 390px and desktop, including keyboard and section navigation, verified phone/schema, layout, CSP and local requests. Chrome also opened the static page directly from disk with the stylesheet, photo and Hebrew font loaded. The static output totals 129,894 bytes. Browser QA applies the SEO Audit checks and Agent Browser. The UI/UX Pro Max, Impeccable, Marketing Skills, Humanizer and Anti-Slop reviews informed layout and copy. The scoped scan did not find common credential markers in sprint files.
- The owner can review this privately. Publishing, indexing, final public URL and any newer business details require owner sign-off.

## Video Factory animation milestone — rendered and checked

- The existing rig gained a hand-to-ear listening pose, a held hover for Blink, a timed expression change, a painted stone hollow, and eased wide shots. The local writer receives a clearer story arc and the renderer's expanded vocabulary. The same rig and validation serve curated and local model stories.
- Preview: `var/youtube_autopilot/listening-game-final/creative_drafts/renders/nori-e5c1657ca967.mp4`. The adjacent `listening-game-storyboard.jpg` shows frames from the encoded MP4. The 32.7-second, 720×1280 episode uses local Piper narration and six verified audio cues, including pebble impacts and the listening reaction. Both initial render QA and the skill audit passed across all six scenes. Human creative approval is pending.
- All 33 video tests and seven first-party skill/router tests passed. Three additional offline skill runs returned distinct validated scripts. Offline generation has fourteen curated plots, and duplicate checks prevent reuse in the same library. The local writer favors less-used featured props when starting a fresh story. A live script request to local Qwen failed during inference. Open-ended local AI generation is still unverified.
- Video Lens informed the timestamped review. Its bundled Whisper fallback targets Apple Silicon and its workflow expects a YouTube URL. SupoClip documents local Whisper and Ollama for extracting clips from existing footage. Open Generative AI documents local sd.cpp for stills and a separate CUDA/ROCm Wan2GP install for video. The sprint kept the existing Piper/FFmpeg rig and added no external runtime. [SupoClip](https://github.com/FujiwaraChoki/supoclip) · [Open Generative AI](https://github.com/Anil-matcha/Open-Generative-AI)

## Completed and verified

| Area | Working changes and evidence |
| --- | --- |
| Factory imports | The existing local-provider changes in `agent/provider.py` and `services/local_ai_runtime.py` supply the model selection and inference methods used by the committed composer and Website Factory. The proposed first patch includes both together. The factories import from a fresh snapshot with that patch applied. |
| Desktop dashboard | The private frame uses Qt byte arrays for response headers and opens the request body before reading. The existing Control Center hosts Shared and Private chat, collection selection, and the Providers and Memory panels. The real Qt Chromium regression uses synthetic questions and answers. The setup guide now points to those controls. |
| Website Factory and skills | Verified business facts, commercial React prerendering, portable static output, browser review, Hebrew RTL and the automation worksheet. The Elias Motors demo passed 33 browser checks across three widths in the previous review. A production rebuild matched the saved ZIP. The worksheet passed 16 Chrome checks. Owner approval is pending. |
| Video Factory and routing | Jointed characters, illustrated sets, prop interaction, frame-timed Piper narration and sound effects, and local draft QA. The 30.4-second preview passed the six-scene mechanical audit. The first-party skill routes explicit animation draft requests. Human artistic approval is pending. |
| Memory and packaging | Private conversation import and retrieval are scoped to the desktop user and selected project. Oracle and private memory share the text tokenizer. The Oracle context regression checks the single system message required by the local model path. Pillow and the first-party skill documentation are included. |

## Partially working and remaining blockers

- ChatGPT sign-in and model discovery were verified earlier. Live ChatGPT inference awaits the owner's zero-extra-cost confirmation. Qwen answered previously, and LM Studio advertised both Qwen and Gemma. An end-to-end Gemma answer remains unverified.
- Oracle health and Android carrier controls have prior live verification. A fresh Samsung and PC-off test is outstanding. Five earlier Android build-script deletions remain outside the proposed commits.
- Live Slack integration, advanced phone and HoloLab work remain open. The Shared dashboard now dispatches Website Factory requests and enforces the loopback Host and Origin checks. Full live coverage of the provider refresh edge case remains open.
- Orbit Call Me is an external Claude Code installation. Phone pairing and the requested Instagram import remain pending.

## Verification in this pass

- Offline regression suites passed 300 tests. The default run skipped two opt-in browser tests.
- The opt-in Qt Chromium test passed separately. It covered the Shared draft, project-scoped Private reply, isolation, Providers, Memory and switching back to Shared. Qt emitted GPU fallback warnings in the headless environment.
- The patch series applied in order to a fresh copy of the committed tree. Factory imports and 69 targeted factory, provider, dashboard and video tests passed from that copy.

## Earlier commit review

The proposed sequence under `var/sprint-review/` contains the factory runtime fix, Website Factory and worksheet, the desktop/video integration, and this status report. The JSON manifest lists the exact files and SHA-256 digest of each patch. Runtime files, local skill caches, unrelated installer scripts, local notes and the pre-existing Android script deletions are outside the proposed set. The actual repository index is empty.

The scoped secret scan checks proposed files and the five outgoing commits for common credential formats and sensitive filenames. An earlier history scan checked 3,042 eligible text blobs. Generated data, ignored configuration, and unrelated untracked files sit outside the proposed commit set.
