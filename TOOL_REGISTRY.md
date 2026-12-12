# JARVIS tool and skill registry

Lifecycle reconciled on 2 December 2026. Paths are relative to the JARVIS checkout unless marked otherwise. `~` denotes the user's home directory.

## Integration lifecycle

[The lifecycle manifest](skills/integration-lifecycle.json) records reviewed integration decisions. **Skills & Activity → Integration lifecycle** displays those decisions, the pinned source where known, dependencies, gaps, and linked local evidence. [The harvest lock](skills/harvest-lock.json) supplies received-only records for any source with no reviewed lifecycle entry. The historical count of 157 is an instruction catalog count.

The [mandatory Media Factory evaluation pool](docs/business/PROVIDER_INTEGRATION_MATRIX.md#mandatory-media-factory-evaluation-pool) contains five pinned Higgsfield repositories. Synvia is the priority for a future isolated local benchmark. The pool entries record source review only. The existing ComfyUI and JARVIS media adapters remain the executable local paths.

| Stage | Meaning |
| --- | --- |
| Received | A repository, guide, request, or local capability is recorded. |
| Reviewed | Its purpose, fit, and limits were assessed for the stated use. |
| Approved | The stated use is within a reviewed JARVIS scope. |
| Integrated | An executable implementation is present and connected for that scope. |
| Registered | A route, adapter, or instruction reference can resolve in JARVIS. |
| Runtime-tested | A real JARVIS execution is recorded for the stated scope. |
| Verified | An executable scope has a reviewed passing trace. The dashboard requires the trace and deliverable locally to count it. |
| Rejected | The proposed use or specific output failed acceptance or was excluded. |

Stages are recorded independently. An instruction can be registered and used as guidance. Adapted concepts such as source attribution or hook structure describe what JARVIS reused. Executable rows describe adapters that actually ran. A rejected creative output can have a mechanically passing trace. Usage counts each matching workflow or passed stage mode once per run within the dashboard's recent trace window. Reused steps and missing traces do not add observed executions. A prior verification record remains visible on a fresh clone while its ignored local trace is unavailable.

### Commercial gaps first

**Harness² and Controlled Learning (D02)** is an executable integration for an isolated synthetic ledger workflow. It pins `6868817518876de8fd170c6a8354daca273b6191` and uses upstream sequential recursion with a tool-free loopback LM Studio adapter. Pricing Strategy is reviewed instruction context and has a recorded digest. The Oracle queue keeps owner-approved formatting flags as versioned experiment memory. Training cannot edit prompts outside the experiment, skills, permissions or security policies. Local Admin API, Device Bus and live inference were tested. Oracle deployment and handset sign-in remain pending. [Upstream release](https://github.com/google-research/harness2/tree/6868817518876de8fd170c6a8354daca273b6191) · [Setup and acceptance](docs/JARVIS_ADMIN_CENTER.md#controlled-learning)

**Creative Quality and Provider Benchmarking** is a proposed shared capability. Claude Code with LM Studio is a local-model client path. Higgsfield website, image and motion capabilities are documented externally. No Higgsfield JARVIS runtime result was verified. Nori & Blink is a rejected creative prototype with preserved technical traces. [Creative production plan](docs/business/CREATIVE_QUALITY_AND_PROVIDER_BENCHMARK.md)

**Business Website Package v0.1** verified two local runtime generations, locked bilingual source handoffs, and scoped synthetic browser-to-EspoCRM intake. The confirmation event is persisted only after successful record read-back. Public hosting, commercial authorization and independent creative approval remain outside the verified scope. [Sprint 02 evidence](docs/business/BUSINESS_SPRINT_02_REPORT.md)

**Marketplace Research** is a local Business Operations tool. It reads a dated evidence catalog, calculates configurable ILS scenarios and saves research/compliance drafts through the existing business records API. Browser verification includes recalculation and both draft types. No marketplace login, private demand metrics or account-level eligibility check ran. [Source catalog](cloud_core/app/marketplace_evidence.json) · [Local receipt](var/business-crm/marketplace-browser-proof/receipt.json)

**Factory Center pilot** uses the existing Oracle and Device Bus. An operator requests a website launch check, an authorized approver decides, and Oracle stores approved jobs until the Windows worker connects. Both clients use the same endpoint. It requires a server-owned `JARVIS_MANAGEMENT_CONFIG` JSON file with business and paired-device role grants. The desktop uses a separate enrolled management credential. Bootstrap authentication is rejected for management. The queue persists in SQLite, and passed jobs can expose scoped previews and redacted reports. The two demo workspaces and a live Oracle-to-Windows Factory job were verified on 3 December 2026. The powered-off Samsung acceptance is pending. [Receipt](var/skill-runs/20261203-132057-fbef9a3a/launch-proof.json) · [Oracle readiness](ops/business-crm/ORACLE_READINESS.md)

**Business Foundation Sprint 01** audited the active instruction inventory, integration lifecycles and runtime scope. The commercial activation and provider proposals remain designs. Higgsfield and production WhatsApp have no newly verified JARVIS runtime integration. [Capability audit](docs/business/CURRENT_CAPABILITY_AUDIT.md) · [Provider matrix](docs/business/PROVIDER_INTEGRATION_MATRIX.md)

**Email Automation** is a planned capability for personal and commercial Gmail and Outlook. Scope includes triage, threaded reply drafts, deduplicated EspoCRM lead intake and follow-up drafts or reminders. Personal mail and each business tenant need separate authorization and data scopes. Outbound mail requires explicit approval of the account, recipients and message. Provider connections, delivery and background scheduling are pending. [Lifecycle manifest](skills/integration-lifecycle.json)

1. **Lead automation** — Hila's follow-up identifies lead-source clarity, first WhatsApp response, meeting follow-up and review requests as the first gaps to assess. Business Center now has synthetic CRM workflow evidence. Live WhatsApp Business and delivery remain pending. The supplied Drive URL is indexed as a source. This reconciliation used the pasted follow-up text.
2. **Website delivery and marketing** — Website creation, business research, browser QA and structured marketing each have runtime evidence. Client launch, real lead capture and conversion measurement still need acceptance. The design and marketing packs remain instruction inputs.
3. **Social and media** — Local exports and motion Reels have passing traces. Instagram saves import, native owner-analytics intake, publishing feedback, video-diffusion benchmarking and response latency remain open.

JARVIS Nano is deferred to the final R&D phase. Its implementation will start from scratch in Rust on a separate branch, with measured response latency as the acceptance criterion. [Roadmap](ROADMAP.md)

### December 2 source intake and proof

[Source inventory](skills/integration-sources.json) uses stable source IDs and links them to existing capability IDs. It preserves access notes, the 19 pasted growth requirements and the carousel-image reference. The 115 source records include 72 inaccessible Instagram posts. The checkpoint withholds those URLs and private sharing URLs. Six additional names had no source URL. Access and review status remain separate from runtime evidence. Existing lifecycle rows and historical pins remain in place.

`Verify launch readiness for website run <run-id>` reuses Website Factory's loopback browser audit and adds an asset digest and scoped secret scan. The receipt lists expected and observed results, screenshot paths and 20 security controls with explicit outcomes. The verified scope is the static local preview. Account authorization, live payment processing, data deletion and outbound integration behavior require their own acceptance. [Live proof](var/skill-runs/20261202-151738-6a926ffc/launch-proof.json)

`Run the local WhatsApp lead simulation` verifies synthetic signing, duplicate suppression, consent, follow-up, booking proposals and human handoff. The seven cases passed through the Shared dashboard. There is no transport or persistent lead write. The production WhatsApp Business record stays planned. [Simulation receipt](var/skill-runs/20261202-151947-fb42ffa2/lead-simulation.json)

Business Center uses one local EspoCRM instance on an internal Docker network. Its two API accounts are scoped to their own teams. The Shared dashboard is operated by one local operator who can switch profiles. Twenty and DeskcommCRM remain alternatives in the backlog. [EspoCRM core](https://github.com/espocrm/espocrm) · [EspoCRM API](https://docs.espocrm.com/development/api/) · [Twenty API](https://docs.twenty.com/developers/extend/api) · [DeskcommCRM](https://github.com/melgarafael/DeskcommCRM)

For a fresh local setup, run the following in the repository. The initialization step creates credentials once under the ignored `var/business-crm/` directory. Allow EspoCRM to finish its first installation before provisioning.

```powershell
.\.venv\Scripts\python.exe ops/business-crm/bootstrap.py --init
docker compose -p jarvis-espocrm-local --env-file var/business-crm/compose.env -f ops/business-crm/compose.yaml up -d
.\.venv\Scripts\python.exe ops/business-crm/bootstrap.py
```

Open **Shared → + Business Center**. Select a profile and paste a passed local Website Factory run ID into **Website Factory run**. Use **Import synthetic lead**, then select the lead to update its status, book a local meeting or plan a follow-up. Enter times in UTC. Meetings and follow-ups are CRM records. Live WhatsApp, reminders, calendar availability and customer-facing dashboard accounts remain separate acceptance items.

The actual dashboard acceptance ran seven traced operations, proof of CRM persistence after restarting both lab services, and six permission checks. The saved screenshot shows a local booking and follow-up. Major production controls such as dashboard account separation, real customer data handling and external integrations still require their own security review. [Acceptance](var/skill-runs/20261202-154038-577ef38e/business-acceptance.json) · [Screenshot](var/skill-runs/20261202-154038-577ef38e/business-dashboard.png)

### Local Website Factory contact intake

After provisioning the existing CRM profiles, create `var/business-crm/websites.json` with the reviewed site bindings and catalog. The example fees below are illustrative major currency units. Each site selects the modules it offers and owns a server-side team binding.

```json
{
  "currency": "ILS",
  "catalog": {
    "site-care": {"en": "Website care", "he": "תחזוקת אתר", "one_time": 200, "monthly": 30},
    "lead-intake": {"en": "Lead intake", "he": "קליטת פניות", "one_time": 100, "monthly": 15}
  },
  "sites": {
    "20261128-162547-7ad49108": {"tenant": "alpha", "modules": ["site-care", "lead-intake"]}
  }
}
```

Replace the example key with the passed Website Factory run you want to enable, then open its preview from **Skills & Activity**. JARVIS adds the native Hebrew or English form when it serves that preview. The form supports multiple catalog modules, a manual **CUSTOM** quote request, and client-owned or provider-managed accounts. EspoCRM holds the consent timestamp, selected options and server-calculated one-time and monthly amounts. Business Center lists website inquiries by run and status. Visitor details stay in EspoCRM.

The local endpoint accepts same-origin bounded form submissions at five attempts per site and twelve across the process per minute. Static export ZIPs have no active form. Quote approval, billing, provisioning, live deployment and multi-user dashboard authorization require separate acceptance.

The new browser and CRM acceptance suite passed both cases with synthetic contacts and no external messages. It verified a Hebrew form render, English browser submission, the second site's independent catalog and CRM team, persisted quote fields, input validation and the submission rate limit. [Acceptance receipt](var/business-crm/website-acceptance-ed0c102f.json)

## Workstation orchestration

### PhoneBox-inspired agent monitoring

[PhoneBox](https://github.com/ersinkoc/phonebox) was reviewed and its monitoring concepts were adapted into executable JARVIS Windows and Android views using the existing Oracle pairing. The local collector reads Codex quota events and task states, operator-recorded Claude quotas, Claude process presence and workstation resource measurements. Oracle applies paired-device grants to redacted snapshots. Remote instructions and approvals are disabled. [Activation and MIT attribution](docs/PHONEBOX_MONITORING.md) · [Runtime tests](cloud_core/tests/test_monitoring.py)

### Viral Trend Intelligence

The local `viral-trend-intelligence` adapter runs in Shared chat via `Refresh Viral Radar for trend profile music`. Profiles are defined in `skills/viral-trend-intelligence/profiles.json`. Copy the entire file to `var/viral-trends/profiles.json` to customize it. Run `python -m core.capabilities.viral_trends --profile music --watch` for a six-hour foreground schedule. Snapshot history stays under `var/viral-trends/`.

- **Viral Scout** is restored as an instruction-only supplement pinned at `e3d5ed441f816541f7532d51c2a782d78fb52da2`. JARVIS adapts profile and repeated-snapshot concepts. Paid collectors and upstream automation stay disabled. [Viral Scout](https://github.com/disit-tech/viral-scout)
- **Last30Days** retains its existing pinned instruction file. JARVIS adapts the recent-evidence approach and records the verified instruction digest. The upstream runner and its credentialed collectors stay disabled. [Last30Days](https://github.com/mvanhorn/last30days-skill)
- **Runtime collection** checks operator-supplied Shorts, Reels, and TikTok links on their official embed endpoints. It ranks permitted local creator snapshots together only where platform, dataset and view definitions match. Google Trends RSS and Wikimedia article views remain separate secondary sources. No authenticated platform analytics or Reddit collector is configured. [Input schema and metric definitions](skills/viral-trend-intelligence/SKILL.md) · [Live evidence](var/skill-runs/20261128-212115-391d601f/trend-evidence.json)
- **The four additional repositories** supplied implementation ideas. Content Skills informed the hook and payoff structure. Attract Signal informed normalized evidence and audience-specific briefs. TrendPulse informed snapshot velocity with explicit source boundaries. Virlo informed the separate sound, creator and platform fields. The runtime uses local JARVIS code. It does not run the upstream collectors, cookie extraction, exporters or hosted MCP. [Content Skills](https://github.com/vyralcontent/content-skills) · [Attract Signal](https://github.com/1GMedia/attract-signal-skill) · [TrendPulse](https://github.com/HddMedia/trendpulse-community) · [Virlo](https://github.com/Virlo-AI/Virlo-Agent-Plugin)
- **Verified handoff** uses `Generate an original animated video for Nori and Blink, trend-driven, trend profile music` in Shared chat. The trace records public evidence, local Qwen story generation, rendering and local QA. `Prepare Instagram and YouTube export for run 20261128-210316-64f5e573` produced a local review package containing the source evidence. [Video trace](var/skill-runs/20261128-210316-64f5e573/trace.json) · [Export trace](var/skill-runs/20261128-210815-1609e06a/trace.json)

### Video Style Analyzer

Install the pinned local dependencies with `.\.venv\Scripts\python.exe -m pip install -r requirements-video-style.txt`. Shared chat accepts `Analyze video style from reference run <run-id>` for original JARVIS outputs and `Analyze video style from media project <slug>` for a checksum-backed clip with `analyze` permission. Add `with spoken hook` for voiced references when local whisper.cpp is installed. The reusable JSON profile is the workflow's output. Apply it with `using style profile <analysis-run-id>` in an Original Edit or Reel request. Video Lens contributes the reviewed timestamped-analysis method. The executable adapter decodes with FFmpeg and analyzes locally with OpenCV, PySceneDetect and Librosa. [Skill](skills/video-style-analyzer/SKILL.md) · [Video Lens](https://github.com/kar2phi/video-lens) · [PySceneDetect](https://www.scenedetect.com/docs/) · [Librosa](https://librosa.org/doc/0.11.0/beat.html)

Styled drafts support `diffusion visuals` through the existing SDXL setup. For serial rendering on a dedicated loopback ComfyUI instance shared with LM Studio on the same GPU, use `--lowvram --cache-none --disable-smart-memory`, `JARVIS_COMFYUI_PROFILE=compact` and `JARVIS_COMFYUI_SERIAL_OFFLOAD=1`. The opt-in setting unloads cached models between image requests and still checks RAM and VRAM before inference.

### Reel Factory

Production requests use `Repurpose reference run <run-id> as a reel` or `Create a reel from media project <slug>`. The runtime applies Viral Radar and Video Style Analyzer automatically and verifies subject motion, approved action cues, word captions and a 1080 × 1920 MP4. Add `illustrated draft` to request a still-image 720 × 1280 preview. [Rights and cue format](skills/reel-factory/SKILL.md)

LTX-Video 2B distilled, WanGP and AnimateDiff are evaluation candidates. This checkpoint has no verified local video-diffusion backend. For latency work, use the per-stage `duration_ms` values in workflow traces and measure dashboard acknowledgement and provider first output separately. The latest motion Reel trace records about 68 seconds for Kokoro and 82 seconds for Remotion. [Production trace](var/skill-runs/20261128-221040-3104c54a/trace.json) · [Benchmark acceptance criteria](ROADMAP.md#remaining-work-after-the-media-checkpoint)

Shared chat routes explicit reel requests to local Qwen, Image Factory, Piper or Kokoro, Whisper and Remotion. The trace distinguishes pinned upstream guidance from executable adapters. The three Remotion definitions are supplemental to the 157 historical definitions. Executed Reel verification covers a 720 × 1280 H.264/AAC MP4 with caption timing from the generated audio. [Dashboard proof](var/skill-runs/20261128-160855-4349e6fd/trace.json) · [Official skills](https://github.com/remotion-dev/skills) · [Remotion Free License eligibility](https://www.remotion.dev/docs/license/faq)

On a fresh installation, run `python scripts/restore_skill_harvest.py`. Create `var/reel-deps`, copy the two package manifests from `core/capabilities/reel_renderer` into it, then run `npm ci --prefix var/reel-deps --no-audit --no-fund`. Install Remotion's headless browser with `node core/capabilities/reel_renderer/render.cjs (Resolve-Path var/reel-deps).Path --install-browser` in PowerShell. The default voice uses the existing Piper configuration. Put local whisper.cpp and its base GGML model under `third_party/whisper.cpp`. For optional Kokoro, use a Python 3.10–3.13 environment at `var/reel-deps/kokoro/runtime` with `kokoro-onnx==0.6.0` and place the checksum-pinned model and voices under `var/reel-deps/kokoro`. [Kokoro weights](https://huggingface.co/hexgrad/Kokoro-82M) · [Kokoro ONNX assets](https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.1) · [Whisper](https://github.com/ggml-org/whisper.cpp) · [Piper voice](https://huggingface.co/rhasspy/piper-voices/tree/main/en/en_US/lessac/medium)

### Anime Edit Factory

The edit adapter reads a project under `var/media-inbox/<slug>`. Each `rights.json` asset record uses `file`, `sha256`, `authorization` (`owned` or `licensed`), `scope` (containing `edit`), `credit` and `evidence`. Include exactly one audio track and at least one visual. The checks establish local scope and file integrity. The owner's permission evidence supplies the legal basis. FFmpeg edits supported visual files against measured peaks and writes an MP4 and timing receipt. Request an original edit to use generated Image Factory art and an original soundtrack. [Dashboard proof](var/skill-runs/20261128-160852-dbda6eef/trace.json)

### Music Factory

Shared chat routes original music, explicit procedural drafts and authorized music projects. The default adapter calls an owner-operated ACE-Step 1.5 loopback REST server from `JARVIS_ACESTEP_URL`. The DiT-only standard profile checks for 4 GiB free NVIDIA VRAM and 4 GiB free RAM. This RTX 3070 passed with `JARVIS_ACESTEP_PROFILE=offload` and ACE-Step's `ACESTEP_OFFLOAD_TO_CPU=true`, `ACESTEP_OFFLOAD_DIT_TO_CPU=true` and `ACESTEP_INIT_LLM=false`. Preload the public weights before the first dashboard run. A single authorized track can use the cover task with optional Demucs separation, and two to four local authorized tracks can use the FFmpeg crossfade path. Enter genre, decade, BPM and duration in the brief. [Phonk dashboard proof](var/skill-runs/20261128-162424-87cf49ea/trace.json) · [Live ACE-Step proof](var/skill-runs/20261128-163154-ce97e49a/trace.json) · [ACE-Step API](https://github.com/ace-step/ACE-Step-1.5/blob/main/docs/en/API.md) · [MIT model card](https://huggingface.co/ACE-Step/Ace-Step1.5)

For separated stems and beat analysis, use a Python 3.12 environment at `var/music-deps/demucs` with CPU PyTorch/torchaudio 2.5.1, Demucs 4.0.1 and Librosa 0.11.0. Store the official `955717e8-8726e21a.th` checkpoint under `var/music-deps/demucs-models`. The runtime verifies its SHA-256. [Demucs](https://github.com/facebookresearch/demucs) · [Librosa](https://librosa.org/doc/0.11.0/generated/librosa.beat.beat_track.html)

An actual dashboard ACE-Step request passed in 43.5 seconds after loading from the local checkpoint cache. Tempo matching varies by generation. The master report records a review flag when the estimated BPM differs from the request by more than 8%. [ACE-Step dashboard trace](var/skill-runs/20261128-163543-481bb360/trace.json) · [Tempo review](var/master-plan-review/ace-tempo/master-qa.json)

### Local Social Media Manager

Use `Prepare Instagram and YouTube export for run <ID>` for a passed local video. Use `Prepare music distribution for run <ID>` or `Prepare a digital music product for run <ID>` for a music master. The ZIP includes local media, draft metadata and available credits. Music distribution includes square draft cover art, and a digital product also includes an MP3 sample. Supplied media requires explicit `export` scope. The existing dashboard shows prepared packages in Skills & Activity. [Reel export](var/skill-runs/20261128-161332-3f4f7284/trace.json) · [Distribution export](var/skill-runs/20261128-161700-62ae4369/trace.json)

To generate a bounded illustrated series, ask `Create a reel series about illustrated draft topic one | illustrated draft topic two`. Each episode invokes Reel Factory and keeps its own trace and MP4. An earlier live two-episode run completed with one Kokoro voice and one Piper voice. [Historical series proof](var/skill-runs/20261128-162814-948603ac/trace.json)

### Image Factory

`core/capabilities/image_factory.py` is the shared image runtime. Website Factory composes the asset prompt from the approved or fictional facts, offering names and selected design. The default route draws a labeled local illustration. Requesting a licensed image uses bounded Wikimedia Commons discovery with creator and license metadata. Requesting diffusion requires a configured loopback ComfyUI endpoint and the official SDXL checkpoint. Each successful mode produces browser-ready 480px and 960px WebPs and saves source, license, seed or query, processor details, duration, image QA and content digests. [Skill](skills/image-factory/SKILL.md)

| Runtime or model | Assessment |
| --- | --- |
| Local procedural illustration | Available and exercised from a real dashboard website request. It generates decorative illustrations and retains technical QA evidence. |
| Wikimedia Commons | Actual retrieval verified with CC BY-SA 4.0 attribution. A resized image retains its applicable license and the site displays its creator, source, license and crop notice. Rights outside the file license require separate review. |
| Stable Diffusion XL via ComfyUI | Live local inference verified on RTX 3070 8 GiB and ComfyUI 0.46.0. The compact profile uses 768 × 512 and 18 steps, with measured free-memory preflight and official checkpoint SHA-256 verification. Commercial use is subject to the model's restrictions. [Run receipt](var/sdxl-local/runs/20261128-175814/provenance.json) · [SDXL license](https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0/blob/main/LICENSE.md) · [ComfyUI routes](https://docs.comfy.org/development/comfyui-server/comms_routes) |
| FLUX.1 schnell | Apache-2.0 commercial option evaluated. No compatible local checkpoint stack or tested FLUX adapter is available here. [FLUX.1 schnell model card](https://huggingface.co/black-forest-labs/FLUX.1-schnell) |
| FLUX.1 dev | Its weights carry non-commercial terms, with separate terms for generated outputs. The commercial factory excludes this model. [FLUX.1 dev model card](https://huggingface.co/black-forest-labs/FLUX.1-dev) |
| Open Generative AI | Its local sd.cpp and optional Wan2GP paths were reviewed. No duplicate app, paid integration or external generation service added. [Upstream project](https://github.com/Anil-matcha/Open-Generative-AI) |

Website production, video covers, Reel visuals, original Anime Edit plates and Music covers call this runtime. Reel and original Anime Edit support the `diffusion visuals` request flag. Video scene animation continues using its existing renderer.

For the verified compact profile, start the official ComfyUI NVIDIA portable server on `127.0.0.1:8189` with `--disable-all-custom-nodes --cache-none --reserve-vram 0.5`. Set `JARVIS_COMFYUI_URL=http://127.0.0.1:8189`, `JARVIS_COMFYUI_PROFILE=compact` and `JARVIS_COMFYUI_SDXL_CHECKPOINT` to the official base file in its checkpoint directory before launching JARVIS. Ask Website Factory for a `diffusion image`. ComfyUI DynamicVRAM was active during the verified run.

The live Clay Current dashboard run built a new site from local Qwen copy and a runtime-produced illustration, then verified the delivered ZIP against the provenance digest. A second live dashboard run generated a video and a separate cover through the shared runtime. The receipts are local review artifacts. [Website run](var/skill-runs/20261128-102240-351caa54/trace.json) · [Video run](var/skill-runs/20261128-102433-cda5aae5/trace.json)

The November 28 repair adds `workflow_inputs.py` for source-backed business briefs, explicitly fictional copy, locale records and validated marketing JSON. The workflow records raw model attempts locally. The artifact route in `workspace/server.py` serves allowlisted files from a run, and the native dashboard opens resolved local files and folders. Retry reuses completed stage outputs and creates a new trace linked to the failed run.

Website inputs accept a business name plus an official HTTPS URL, or a name for local search. Ambiguous identity produces a request for the source URL. Explicit fictional and bilingual instructions control concept labels and linked Hebrew RTL and English LTR pages. Private builds keep their indexing and publishing protections.

The Providers panel distinguishes ChatGPT OAuth catalog discovery from live Responses API completion, tests Qwen and Gemma independently, and provides separate English and Hebrew ChatGPT smoke actions. Both probes completed with the owner's plan after accepting the observed `text/plain` event stream. Plan inference is gated by the current user's cost confirmation and official OAuth grant. [Live receipt](var/sdxl-local/chatgpt-live.json) · [OpenAI model and inference guide](https://developers.openai.com/siwc/token-sharing-open-source/models-and-inference)

The Shared conversation uses `core/capabilities/router.py::workstation_workflow` to select an explicit workflow. `workflows.py::runtime_plan` orders allowlisted steps and specifies their prerequisites. `skill_composer.py::classify_harvest` classifies all 157 definitions by namespaced ID, source, task tags and bounded upstream dependency declarations. A missing declaration means the dependency review is open. Harvest metadata never registers a command. `orchestration.py::RUNTIME_SKILLS` identifies the separate executable adapters and their local dependencies.

- The composer loads only the reviewed instructions for the selected advisory step. Names are qualified by pack, duplicate references are deduplicated, and the model receives bounded excerpts as untrusted reference text. Approved facts and runtime contracts take priority. Website design changes are limited to a validated template section order.
- The existing dashboard exposes **+ Skills & Activity**. Its catalog shows the instruction IDs and task tags. It shows real workflow traces with step status, duration, artifact paths, failures and token counts when provided. Full traces are under `var/skill-runs/<id>/trace.json`. Workstation workflow turns and artifact paths are excluded from Oracle conversation mirroring.
- Site builds use reviewed facts, local npm installation in offline mode, the existing commercial renderer and real Chromium QA. Business research checks explicitly selected public sources and flags claims without a text match. Marketing assembles two experiments from an allowlist of zero-cost options ranked by local Qwen. The coding adapter checks syntax and patch applicability before returning a proposed improvement in a review directory.
- Open-ended animation defaults to local Qwen and surfaces failed generation. Only an explicit offline-library request selects curated content in the workstation workflow. The native LM Studio request disables reasoning, caps generated output and records model token usage. Existing CLI auto mode retains its documented offline fallback and records the reason.
- Reel, Anime Edit and Music now have executable callbacks and passing local evidence. WhatsApp Business remains a reserved workflow without an adapter. No uploader or paid endpoint was added.

Try these requests in Shared conversation.

- `Build a professional Hebrew mobile business website for Elias Motors`
- `Generate an original animated video for Nori and Blink`
- `Research and verify Elias Motors business facts`
- `Audit Elias Motors website for SEO, design and functionality`
- `Review and improve code in core/capabilities/status.py`
- `Draft a marketing plan for Elias Motors`

The attached review facts for Elias Motors are already in the repo. For another business with an approved record, give its `skills/website-factory/examples/<business>/facts.json` path. An audit selects the latest build for the same record. To run the full browser proof, set `JARVIS_TEST_SKILL_WORKSTATION=1` and run `python -m unittest discover -s tests -p test_dynamic_skill_workflows.py -v` with Chrome, Agent Browser, the npm cache, Qwen and Piper available.

[STATUS.md](STATUS.md) links the live workflow traces and deliverables. The local [catalog snapshot](var/skill-runs/catalog.json) includes all namespaced classifications and the separate adapter map. The Windows activation retry and idempotency change passed an isolated Desktop-path check with all seven first-party definitions.

## What the counts mean

- **Historical harvest:** 157 indexed `SKILL.md` files, 157 distinct SHA-256 digests, 157 distinct source/name pairs and 156 distinct names. The 20-source lock includes three repositories harvested as runtime metadata or architecture references with zero skills. All 157 files passed the indexed-size check and matched byte for byte in the older `~/Desktop/Jarvis-unified` checkout. There are zero missing historical entries.
- **Project-owned skills:** seven tracked definitions under `skills/`. All seven are registered. Catalog and isolated activation were tested for each. The source ZIP mentioned in the request was unavailable among local attachments and archives checked. Seven matches the number of tracked project definitions.
- **Other local definitions:** 15 copies in each of `.claude/skills/` and `.agents/skills/`, one FastAPI dependency skill in `.venv/Lib/site-packages/fastapi/.agents/skills/fastapi/SKILL.md`, and one restored Dogfood definition in the ignored pack cache. The repository scan includes hidden and ignored directories. It yielded 196 paths after restoration or 202 including six generated activation-test copies (174 distinct SHA-256 digests in either count).
- **External host skills:** `~/.agents` had 2, `~/.claude` had 59, and `~/.codex` had 59 definitions. The scanned `~/.cagent` and `~/.config` trees had none. `~/.cursor` and `~/.gemini` were absent. External installations are outside the harvest. The combined snapshot recorded 322 paths, 289 distinct digests and 24 duplicate-content groups, including the test copies. Exact paths and checksums are in `var/tool-registry-verification/file-inventory.json`.

The historical index is `.jarvis/skill-fabric/packs/_skill-index.json`. Its provenance lock is `.jarvis/skill-fabric/packs/_sources.lock.json` (14 November 2026). `.jarvis/skill-fabric/active.json` lists 13 Claude copies, all present and identical to the corresponding harvested definitions. The same 13 destinations exist under `.agents/skills/`, with five adapted copies (UI/UX Pro Max, Brand, Design System, Marketing Copywriting and CRO). Both repository host folders also contain Agent Browser and Israel Site Scout. `skills-lock.json` is a separate one-entry installer lock for Agent Browser and its commit differs from the historical harvest's Agent Browser metadata pin.

**Name collision:** `marketing-skills/skills/seo-audit/SKILL.md` and `seo-audit/skills/seo-audit/SKILL.md` inside the harvest both declare `seo-audit` and have different content. Resolve them as `marketing-skills/seo-audit` (instructions) and `seo-audit/seo-audit` (standalone upstream skill with a runtime requirement). The two repository host copies of Agent Browser also differ. Those copies and the harvest originals were preserved.

## Earlier skill audit and integration evidence

| Entry | Integration and evidence |
| --- | --- |
| `youtube-video-factory` | **Callable desktop agent action.** `agent/jarvis_agent.py::process` recognized an explicit request, rendered an MP4 using Piper/FFmpeg in an isolated library, and returned the real path. The skill audit subsequently passed. See `var/tool-registry-verification/var/youtube_autopilot/creative_drafts/renders/nori-5d80db32a5ac.mp4`. The offline writer has 14 curated plots. A separate attempt to write a new story with the installed local Qwen model failed during the model request. |
| `youtube-video-factory` · AI & Tech Academy pilot | **Runtime-tested offline.** The `youtube-pilot` workflow used local Qwen, a verified Python example, Piper, Whisper, Remotion and FFmpeg to produce a private vertical MP4 and review receipt. Independent creative review, the four remaining category adapters, long-form production and external YouTube integrations are pending. [Trace](var/skill-runs/20261212-123039-a8d7f9bb/trace.json) |
| `website-factory` | **Callable local CLI and Shared workflow.** `core.capabilities.website_factory` generated the commercial build, and `core.capabilities.website_review` passed 51 real Chrome checks across three layouts. The Shared workflow accepts new fictional or researched businesses. Client launch validation remains open. |
| `israel-site-scout` | **Registered manual skill and callable local CLI.** `core.capabilities.lead_discovery` audited the public Elias Motors homepage with the Agent Browser adapter and returned `review_required`. It reported a page read. No lead absence, outreach, or publication was recorded. |
| `code-review`, `code-tutor`, `project-memory`, `claude-code-local` | **Registered manual instructions.** Catalog and isolated activation verified. The existing Cloud Claude router, desktop coding tools and memory features have their own entry points. This registration adds no new tool execution or memory write. |
| `agent-browser` | **Callable read adapter.** `core.capabilities.browser_runtime.read_page` was exercised by Site Scout, and the browser CLI was exercised by Website Factory. The capability retains its existing setup-required policy for external activation. `agent-browser/dogfood` resolves to the restored workflow instructions. The scripted local reviewer is the independently verified browser execution path. |
| UI/UX Pro Max, Impeccable, Marketing Skills, Humanizer, Anti-Slop | **Prompt inputs and design tools.** The bounded Website Factory composer loads selected instructions by exact registry ID. Its regression tests pass. Coding-agent use, UI/UX Pro Max's search and the Impeccable CLI critique were also observed in the website sprint. They confer no chat tool, publishing access, or permission to execute bundled commands. |
| Standalone SEO Audit, Video Lens, Last30Days, Claude-Mem | **Manual/setup required.** SEO Audit principles were applied in the local website review. The standalone CLI was unavailable. Video Lens informed timestamped video review. Its Apple Silicon Whisper path and YouTube transcript workflow were unevaluated at runtime. Last30Days and Claude-Mem were not exercised live. |
| `find-skills`, Anthropic Skills, Vercel Agent Skills, Scrapling RAG | **Catalog or architecture reference.** External host copies of Find Skills exist. No JARVIS invocation or auto-install dispatcher is registered for these packs. |
| Caveman, T3 Code, OpenMausBot, Astryx, Sure | **Disabled or quarantined** in the capability registry. Some have copies or references on disk. |
| Orbit Call Me | **External host installation.** Located under both `~/.agents/skills/orbit-call-me-phone/` and `~/.claude/skills/orbit-call-me-phone/`. Outside the 20-source harvest and not a callable JARVIS phone integration. |

`core/capabilities/registry.py` records known capabilities, `status.py` applies setup/disable policy, `router.py` selects capability names, and `activator.py` catalogs or copies instruction files. `tools/registry.py::ToolRegistry` defines actual LLM-exposed desktop operations. `core/capabilities/workflows.py` contains planning sequences and runtime plans executed by `orchestration.py`. Cloud and Android retain separate execution paths.

## Backlog reconciliation

The local backlog is `.jarvis/skill-fabric/registry.md`, supplemented by `core/capabilities/workflows.py`, `docs/NEXT_VALIDATION.md` and the README. Every listed harvest family is represented in the lock. The composed website workflow references all available design/marketing instructions, including prospecting and competitor profiling. Its missing Dogfood reference was restored as described below. `marketingskills`, `seo-audit-skill`, `anthropics-skills` and `scrapling-rag` are backlog spellings of `marketing-skills`, `seo-audit`, `anthropic-skills` and `scrapling-rag-reference`.

Skills IL, Codebase Untangler, REA and Google Stitch are evaluation backlog entries outside the historical harvest, with no verified JARVIS adapter. SupoClip and Open Generative AI were evaluated in the video sprint. SupoClip documents local Whisper and Ollama for post-production clipping. Open Generative AI documents local still-image generation and a separate GPU runtime for video. Neither is required for the current animated draft engine. FreeLLMAPI remains a provider experiment with no active adapter verified. No evidence of a separate exhaustive approval list was found in the inspected local manifests.

### Restored Dogfood instructions

Recovered exactly three Markdown files from the Agent Browser installer lock's [original commit](https://github.com/vercel-labs/agent-browser/tree/4605d82cfc20dbd051f57a631b5b7130e32141a5/skill-data/dogfood). Each download matched the upstream Git tree blob ID. The catalog checks all three SHA-256 digests before exposing the workflow. Base path `.jarvis/skill-fabric/packs/agent-browser/skill-data/dogfood/`.

| File | Upstream Git blob ID |
| --- | --- |
| `SKILL.md` | `ac81a14017d8cd387cbdfacbd569b99ae25c2fff` |
| `references/issue-taxonomy.md` | `c3edbe5733bf6d530e545dd5f597f84c72855f2b` |
| `templates/dogfood-report-template.md` | `a7732a409f13d3cc27d6abbf9d280793d1b88b35` |

From a fresh checkout, run `python scripts/restore_skill_harvest.py`, followed by `python -m scripts.audit_skill_inventory`. The tracked `skills/harvest-lock.json` pins 20 repository revisions and SHA-256 for all 1,761 restored files, including the three Dogfood files. A clean network restore and the local `--from-cache` route both passed. Dogfood is supplemental to the 157-entry historical index. Verify its discovery with `python -m core.capabilities.activator catalog agent-browser`. Restoring the catalog imports upstream files as data. Only the reviewed JARVIS adapters have runtime permissions.

## Git and tests

- The reproducible checkpoint on `feat/jarvis-unified-core` includes first-party definitions, the Agent Browser installer lock, the hash-pinned historical lock and restore tests.
- Local pack contents, activation/audit output, `.agents/` and repository Claude copies are kept outside the checkpoint. The restoration manifest is the portable source for the historical catalog.
- The historical inventory verification passed 157/157 files. All 42 skill and browser workflow tests passed, as did both live entry-point checks in the table. All seven first-party definitions activated twice successfully in isolated Windows temporary storage. An earlier run under the repository's Desktop path hit a Windows permission error renaming the staged Project Memory directory. Activation into the repository's real host directory remains unverified. Use `python -m scripts.audit_skill_inventory` and `python -m core.capabilities.activator catalog <capability>` to reproduce the local checks.

## Historical source pins and exact skill paths

Paths below are relative to `.jarvis/skill-fabric/packs/`. The audit inventory records each file's SHA-256.

### impeccable · 1

`pbakaus/impeccable@1995764b4936f2bfbf4eb719cb37b384a45ceacb` · ready-skill

- `impeccable/plugin/skills/impeccable/SKILL.md`

### ui-ux-pro-max · 7

`nextlevelbuilder/ui-ux-pro-max-skill@6ae86f61f520d6ca229d2f40e070410638c908c5` · ready-skill

- `ui-ux-pro-max/.claude/skills/banner-design/SKILL.md`
- `ui-ux-pro-max/.claude/skills/brand/SKILL.md`
- `ui-ux-pro-max/.claude/skills/design/SKILL.md`
- `ui-ux-pro-max/.claude/skills/design-system/SKILL.md`
- `ui-ux-pro-max/.claude/skills/slides/SKILL.md`
- `ui-ux-pro-max/.claude/skills/ui-styling/SKILL.md`
- `ui-ux-pro-max/.claude/skills/ui-ux-pro-max/SKILL.md`

### ponytail · 1

`DietrichGebert/ponytail@96608e078b2d5ea607c5c3b8b5a54d1c1fba6846` · ready-skill

- `ponytail/skills/ponytail/SKILL.md`

### humanizer · 1

`blader/humanizer@b48c832f0f809c1b5658edbb838c2521b72f2413` · ready-skill

- `humanizer/SKILL.md`

### grill-me · 1

`RobMitt/grill-me-skill@31d61d68fc406f8cc2a944b4b10e6f23877720f1` · ready-skill

- `grill-me/SKILL.md`

### anti-slop · 6

`miqdadbadjuber/anti-slop@35b54dc660aa7d11428ee62c5788ad36bc18ac3c` · ready-skill

- `anti-slop/skills/antislop/SKILL.md`
- `anti-slop/skills/antislop-code/SKILL.md`
- `anti-slop/skills/antislop-copywriting/SKILL.md`
- `anti-slop/skills/antislop-human/SKILL.md`
- `anti-slop/skills/antislop-layoutmobile/SKILL.md`
- `anti-slop/skills/antislop-ui/SKILL.md`

### diagram-design · 1

`cathrynlavery/diagram-design@f6db0decea96de66b901331a0f79a8d4b147ebae` · ready-skill

- `diagram-design/skills/diagram-design/SKILL.md`

### caveman-skills · 22

`JuliusBrussee/caveman@b4ee71d557d96e3cbc14f88fa6e953a1362865f5` · ready-skill

- `caveman-skills/skills/cavecrew/SKILL.md`
- `caveman-skills/skills/caveman/SKILL.md`
- `caveman-skills/skills/caveman-commit/SKILL.md`
- `caveman-skills/skills/caveman-compress/SKILL.md`
- `caveman-skills/skills/caveman-discover/SKILL.md`
- `caveman-skills/skills/caveman-evidence-review/SKILL.md`
- `caveman-skills/skills/caveman-explore/SKILL.md`
- `caveman-skills/skills/caveman-help/SKILL.md`
- `caveman-skills/skills/caveman-learn/SKILL.md`
- `caveman-skills/skills/caveman-manage/SKILL.md`
- `caveman-skills/skills/caveman-optimize/SKILL.md`
- `caveman-skills/skills/caveman-review/SKILL.md`
- `caveman-skills/skills/caveman-setup/SKILL.md`
- `caveman-skills/skills/caveman-stats/SKILL.md`
- `caveman-skills/skills/investigate-first/SKILL.md`
- `caveman-skills/skills/lean-build/SKILL.md`
- `caveman-skills/skills/megacave/SKILL.md`
- `caveman-skills/skills/migration/SKILL.md`
- `caveman-skills/skills/safe-refactor/SKILL.md`
- `caveman-skills/skills/surgical-patch/SKILL.md`
- `caveman-skills/skills/ultracave/SKILL.md`
- `caveman-skills/skills/verify-and-stop/SKILL.md`

### superpowers · 31

`obra/superpowers-skills@cdcd624ad3fd8026deb692e565351854569798dd` · ready-skill

- `superpowers/skills/collaboration/brainstorming/SKILL.md`
- `superpowers/skills/collaboration/receiving-code-review/SKILL.md`
- `superpowers/skills/problem-solving/collision-zone-thinking/SKILL.md`
- `superpowers/skills/testing/condition-based-waiting/SKILL.md`
- `superpowers/skills/debugging/defense-in-depth/SKILL.md`
- `superpowers/skills/collaboration/dispatching-parallel-agents/SKILL.md`
- `superpowers/skills/collaboration/executing-plans/SKILL.md`
- `superpowers/skills/collaboration/finishing-a-development-branch/SKILL.md`
- `superpowers/skills/meta/gardening-skills-wiki/SKILL.md`
- `superpowers/skills/using-skills/SKILL.md`
- `superpowers/skills/problem-solving/inversion-exercise/SKILL.md`
- `superpowers/skills/problem-solving/meta-pattern-recognition/SKILL.md`
- `superpowers/skills/architecture/preserving-productive-tensions/SKILL.md`
- `superpowers/skills/meta/pulling-updates-from-skills-repository/SKILL.md`
- `superpowers/skills/collaboration/remembering-conversations/SKILL.md`
- `superpowers/skills/collaboration/requesting-code-review/SKILL.md`
- `superpowers/skills/debugging/root-cause-tracing/SKILL.md`
- `superpowers/skills/problem-solving/scale-game/SKILL.md`
- `superpowers/skills/meta/sharing-skills/SKILL.md`
- `superpowers/skills/problem-solving/simplification-cascades/SKILL.md`
- `superpowers/skills/collaboration/subagent-driven-development/SKILL.md`
- `superpowers/skills/debugging/systematic-debugging/SKILL.md`
- `superpowers/skills/testing/test-driven-development/SKILL.md`
- `superpowers/skills/testing/testing-anti-patterns/SKILL.md`
- `superpowers/skills/meta/testing-skills-with-subagents/SKILL.md`
- `superpowers/skills/research/tracing-knowledge-lineages/SKILL.md`
- `superpowers/skills/collaboration/using-git-worktrees/SKILL.md`
- `superpowers/skills/debugging/verification-before-completion/SKILL.md`
- `superpowers/skills/problem-solving/when-stuck/SKILL.md`
- `superpowers/skills/collaboration/writing-plans/SKILL.md`
- `superpowers/skills/meta/writing-skills/SKILL.md`

### last30days · 1

`mvanhorn/last30days-skill@f0876504bdfcada40fcf5a4a3ada014c9408b9ed` · ready-skill

- `last30days/skills/last30days/SKILL.md`

### video-lens · 1

`kar2phi/video-lens@a354e82174531835c63b5afcb66d455e09cc6d34` · ready-skill

- `video-lens/skills/video-lens/SKILL.md`

### marketing-skills · 53

`coreyhaines31/marketingskills@1f837447b20bb6f0e72d87b80ece1c221c362c7d` · ready-skill-library

- `marketing-skills/skills/ab-testing/SKILL.md`
- `marketing-skills/skills/ad-creative/SKILL.md`
- `marketing-skills/skills/ads/SKILL.md`
- `marketing-skills/skills/ai-seo/SKILL.md`
- `marketing-skills/skills/analytics/SKILL.md`
- `marketing-skills/skills/aso/SKILL.md`
- `marketing-skills/skills/attribution/SKILL.md`
- `marketing-skills/skills/churn-prevention/SKILL.md`
- `marketing-skills/skills/co-marketing/SKILL.md`
- `marketing-skills/skills/cold-email/SKILL.md`
- `marketing-skills/skills/community-marketing/SKILL.md`
- `marketing-skills/skills/competitor-profiling/SKILL.md`
- `marketing-skills/skills/competitors/SKILL.md`
- `marketing-skills/skills/content-strategy/SKILL.md`
- `marketing-skills/skills/conversion-tracking/SKILL.md`
- `marketing-skills/skills/copy-editing/SKILL.md`
- `marketing-skills/skills/copywriting/SKILL.md`
- `marketing-skills/skills/cro/SKILL.md`
- `marketing-skills/skills/customer-research/SKILL.md`
- `marketing-skills/skills/directory-submissions/SKILL.md`
- `marketing-skills/skills/emails/SKILL.md`
- `marketing-skills/skills/events/SKILL.md`
- `marketing-skills/skills/free-tools/SKILL.md`
- `marketing-skills/skills/image/SKILL.md`
- `marketing-skills/skills/influencer-marketing/SKILL.md`
- `marketing-skills/skills/launch/SKILL.md`
- `marketing-skills/skills/lead-magnets/SKILL.md`
- `marketing-skills/skills/link-building/SKILL.md`
- `marketing-skills/skills/marketing-council/SKILL.md`
- `marketing-skills/skills/marketing-ideas/SKILL.md`
- `marketing-skills/skills/marketing-loops/SKILL.md`
- `marketing-skills/skills/marketing-plan/SKILL.md`
- `marketing-skills/skills/marketing-psychology/SKILL.md`
- `marketing-skills/skills/offers/SKILL.md`
- `marketing-skills/skills/onboarding/SKILL.md`
- `marketing-skills/skills/paywalls/SKILL.md`
- `marketing-skills/skills/popups/SKILL.md`
- `marketing-skills/skills/pricing/SKILL.md`
- `marketing-skills/skills/product-marketing/SKILL.md`
- `marketing-skills/skills/programmatic-seo/SKILL.md`
- `marketing-skills/skills/prospecting/SKILL.md`
- `marketing-skills/skills/public-relations/SKILL.md`
- `marketing-skills/skills/referrals/SKILL.md`
- `marketing-skills/skills/reverse-engineer-marketing/SKILL.md`
- `marketing-skills/skills/revops/SKILL.md`
- `marketing-skills/skills/sales-enablement/SKILL.md`
- `marketing-skills/skills/schema/SKILL.md`
- `marketing-skills/skills/seo-audit/SKILL.md`
- `marketing-skills/skills/signup/SKILL.md`
- `marketing-skills/skills/site-architecture/SKILL.md`
- `marketing-skills/skills/sms/SKILL.md`
- `marketing-skills/skills/social/SKILL.md`
- `marketing-skills/skills/video/SKILL.md`

### pricing-strategy · 1

`mohitagw15856/pm-claude-skills@e0009a385c480fb0b5687e7412df67c7c64f7cee` · ready-skill

- `pricing-strategy/skills/pricing-strategy/SKILL.md`

### vercel-agent-skills · 9

`vercel-labs/agent-skills@1a2c79d4e6c4a2283dc2c614b6538cbe1ed5ca62` · ready-skill-library

- `vercel-agent-skills/skills/deploy-to-vercel/SKILL.md`
- `vercel-agent-skills/skills/vercel-cli-with-tokens/SKILL.md`
- `vercel-agent-skills/skills/composition-patterns/SKILL.md`
- `vercel-agent-skills/skills/vercel-optimize/SKILL.md`
- `vercel-agent-skills/skills/react-best-practices/SKILL.md`
- `vercel-agent-skills/skills/react-native-skills/SKILL.md`
- `vercel-agent-skills/skills/react-view-transitions/SKILL.md`
- `vercel-agent-skills/skills/web-design-guidelines/SKILL.md`
- `vercel-agent-skills/skills/writing-guidelines/SKILL.md`

### find-skills · 1

`vercel-labs/skills@b716f9dc2ba36b6aa8f0080615e5a3a6caeac63b` · ready-skill

- `find-skills/skills/find-skills/SKILL.md`

### anthropic-skills · 19

`anthropics/skills@2c5958ecac7cee2b583967a2c4981d0f4a75c579` · catalog-only

- `anthropic-skills/skills/academy-guide/SKILL.md`
- `anthropic-skills/skills/algorithmic-art/SKILL.md`
- `anthropic-skills/skills/brand-guidelines/SKILL.md`
- `anthropic-skills/skills/canvas-design/SKILL.md`
- `anthropic-skills/skills/claude-api/SKILL.md`
- `anthropic-skills/skills/discernment-nudge/SKILL.md`
- `anthropic-skills/skills/doc-coauthoring/SKILL.md`
- `anthropic-skills/skills/docx/SKILL.md`
- `anthropic-skills/skills/frontend-design/SKILL.md`
- `anthropic-skills/skills/internal-comms/SKILL.md`
- `anthropic-skills/skills/mcp-builder/SKILL.md`
- `anthropic-skills/skills/pdf/SKILL.md`
- `anthropic-skills/skills/pptx/SKILL.md`
- `anthropic-skills/skills/skill-creator/SKILL.md`
- `anthropic-skills/skills/slack-gif-creator/SKILL.md`
- `anthropic-skills/skills/theme-factory/SKILL.md`
- `anthropic-skills/skills/web-artifacts-builder/SKILL.md`
- `anthropic-skills/skills/webapp-testing/SKILL.md`
- `anthropic-skills/skills/xlsx/SKILL.md`

### agent-browser · 0

`vercel-labs/agent-browser@f18b8bb5275ea2be22fca5e6856886827468f41e` · external-runtime

### claude-mem · 0

`thedotmack/claude-mem@0c488b54e761d7f6f4091b3a6e1958712f13b19d` · external-runtime

### seo-audit · 1

`seo-skills/seo-audit-skill@4a69dc96d2e7c9da32c6bab84d8773dbc58f9f75` · external-runtime-plus-skill

- `seo-audit/skill/SKILL.md`

### scrapling-rag-reference · 0

`Tharanika-R-Git/Website-rag-using-scrapling@c2b06e771443ee66ec3bc8236af9ef6b70d90e79` · architecture-reference
