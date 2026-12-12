# JARVIS roadmap

## Android and Command Deck

1. **Mobile first.** Keep the existing Android client and Oracle services. Use bottom navigation on compact windows and a navigation rail with a separate Business Center detail pane on expanded windows. Preserve chat, voice, dialer, Recents, pinned launcher entry, pairing, notifications, Factory Center, and MFA-protected Admin access. Check Samsung portrait and landscape, font scaling and Hebrew RTL. Lenovo tablet and PC Mode require a separate keyboard, mouse and resize acceptance pass before installation.
2. **Mandatory Deck capabilities.** Use the same permission and device selection model for every mode and activation path. Keep the launcher, existing chat, call and notification entry points and desktop Command Center usable. Validate a capability on the target device before presenting its controls as available.

**Unified modes.** A single Mode selector owns layouts, shortcuts, preferences and confirmed entry/exit actions. Preserve Controls and Monitor as views. Sleep display-off and restoration passed from Samsung after the Oracle and worker update. Daily Windows actions require explicit schedule authorization and a foreground Deck in Controls view. Continue the remaining mode-specific actions, automation, Mixer, App Library and locked-PC work in the [mobile master roadmap](docs/mobile/MASTER_CONTINUATION.md).

**Background mode scheduling · pending.** Run approved schedules through Oracle independently of the Android screen or view. Preserve scoped grants, action expiry, duplicate prevention, audit and safe restoration.

**Voice acceptance.** Keep manual capture by default. Windows still needs live global-shortcut, Hebrew, mixed-language, wake-word, standby and acoustic-echo checks. On Android, keep the transcript review gate until a local speech/no-speech detector passes quiet, noisy and bilingual test cases on Samsung. Verify widget and Quick Settings launch, playback interruption and local voices. Sensitive voice-triggered requests require authenticated Owner confirmation and MFA before execution.

| Area | Existing surface | Required next milestone |
| --- | --- | --- |
| JARVIS chat and calls | Native chat, user-started JARVIS voice, handset dialer | Preserve phone behavior and validate agent-initiated calls and two-way decisions. |
| Carrier call recordings | Private import and local transcription. Two-way recording is platform-blocked with JARVIS as default on the tested Samsung. | Revisit when Samsung or Android documents a supported recording interface for a third-party default dialer. Verify consent, two-way audio and private import while JARVIS retains the role. |
| Notifications | Native settings and existing JARVIS notifications | Add permission-scoped task and call notifications with private lock-screen content. |
| Agents and tasks | PhoneBox monitoring and Factory Center jobs | Add task details and scoped management through existing task records. Keep unauthorized remote instructions disabled. |
| Approvals and security | Private Admin Center with mTLS and MFA | Keep step-up enforced for privileged operations and show trusted session/device state. |
| Device selection and network monitoring | Paired identity and Oracle-backed Windows monitoring | Add a granted-device selector and read-only reachability, connection and freshness data. |
| Remote desktop and window/multi-monitor management | Planned | Use a paired Windows session, explicit local consent, view-only default, monitor selection and an auditable end-session control. Require user authorization before interactive input. |
| Per-app audio mixer | Planned | Read and change scoped Windows audio sessions for the selected host. Verify individual app and endpoint changes. |
| Clipboard sync and file transfer | Planned | Use user-initiated transfers with scoped destinations, size bounds, confirmation, audit and replay protection. Preserve clipboard privacy and keep persistent automatic sync opt-in. |
| Macro builder and scheduling | Planned | Build typed recipes from allowlisted actions with dry-run, per-step policies, explicit target devices, durable scheduling, expiration and revocation. Maintain approval controls and an emergency stop. |

3. **Planner, worker and checker.** The [ManyFAI guide](https://manyfai.com/guide) could not be retrieved during review. Treat the requested role pattern as a design input until the upstream guide is available. Start with one synthetic workflow in the existing Agent Router and Skill Fabric. The planner selects allowlisted steps from the current runtime registry. The worker uses an available local model matched to the task. The checker uses independent test evidence and may reject a result. Enforce a shared deadline and token budget, trace reported usage by role, and distinguish missing usage from zero. Route improvements through Harness² baseline, held-out verification, Owner approval and rollback. Keep Claude unavailable until authentication and live model access are verified separately.
4. **Agent handover.** Keep [AGENTS.md](AGENTS.md) authoritative. Claude already imports it through [CLAUDE.md](CLAUDE.md). Reuse task and run IDs, handoff records and worktrees. Record the write owner, Git base, changed paths and next validation step before transfer. Preserve private evidence outside Git and require explicit reassignment before a second agent writes.
5. **Agent-initiated calls.** [AgentRing](https://github.com/mutonby/agentring) documents self-hosted relay, FCM wakeup, LiveKit and a provider adapter with experimental local voice. Adopt the separation between delivery, call state and voice processing. Extend Oracle Device Bus and the current JARVIS voice screen. Require an enrolled target, scoped initiator, expiring single-use invitation, quiet-hours/rate policy and redacted delivery evidence. Verify lock-screen delivery, user answer/decline, microphone consent, two-way voice, provider selection and an explicit confirmation for any task decision. Sensitive actions retain Admin MFA. Use no hosted voice API or duplicate app. Keep [Call4.me](https://call4.me/pricing) as a separate telephone-network candidate. Its current usage requires prepaid credits, so it stays disabled under the zero-spend policy.

## Commercial integration order

**Creative Quality and Provider Benchmarking** will serve Website Factory, Creative Factory, Book Factory, Marketplace Commerce and YouTube Autopilot. Preserve the rejected Nori & Blink prototype for historical evidence and exclude its visuals from production use. Add independent review and approved-asset receipts after the Website Factory milestone, then compare local prototypes before requesting any paid provider test. [Creative production plan](docs/business/CREATIVE_QUALITY_AND_PROVIDER_BENCHMARK.md)

The [Business Master Plan](docs/business/BUSINESS_MASTER_PLAN.md) governs PRE_LAUNCH planning. The [launch roadmap](docs/business/LAUNCH_ROADMAP.md) keeps external activities disabled until the founder's explicitly approved T0 and applicable reviews. [Sprint 02](docs/business/BUSINESS_SPRINT_02_REPORT.md) verified both synthetic website handoffs and local CRM intake. Next, independently review the rendered work and complete artifact/export authorization, retention and commercial enforcement before any external pilot.

1. **Completed** — Merge the December 2 handoff into source and capability records, preserving access limits and prior evidence.
2. **Completed for a static local preview** — Add an expected/actual launch-proof receipt and verify it through Shared chat. Application security controls stay open until a matching local or sandbox surface exists.
3. **Local CRM path verified** — Shared dashboard created a synthetic lead from a verified Website Factory run, then tracked it and scheduled a meeting and follow-up in isolated EspoCRM. Both scoped teams and restart persistence were tested. Next, define production dashboard account-to-team authorization, lead capture and consent retention before any live Meta or calendar integration.
4. **Local contact intake verified** — Website Factory contact forms persist consented leads and modular quote requests in EspoCRM. Before client launch, verify account-to-team authorization, deployment rate limits, privacy and retention, and conversion measurement. Quote approval and recurring billing remain separate.
5. Validate authorized Instagram saves and creator analytics intake, then connect owner performance feedback to existing media planning. Keep all publication behind explicit approval.

See [TOOL_REGISTRY.md](TOOL_REGISTRY.md#integration-lifecycle) for the evidence and scope of each integration.

## Later integration milestones

- **Infrastructure & Cost Monitoring** is backlog only. Track actual Oracle tenancy type, compute shape and allocation, CPU/RAM and storage usage, free quota headroom, and projected and incurred costs. Require a verified zero-incremental-cost budget and explicit approval before any upgrade or paid resource.
- **Neurofeedback startup** is backlog only. Require an independent data store, access policies, secrets, and infrastructure boundary. Keep its health-related and research data outside JARVIS Business Center, CRM, shared memory, analytics, and logs. Scope, consent, retention, review, and zero-cost infrastructure approval are prerequisites.

- Require a desktop and Android acceptance path for each new business capability. Bind both clients to the same tenant grants, verify server-side authorization and redaction, and test that PC-independent reads and approvals work when the Windows worker is off. Keep PC-dependent jobs in Oracle and leave port 8765 on loopback.
- Extend the Factory Center website-check pilot with an approved agency roster and logos, CRM and quote records available in Oracle, projects, services, finances, per-business analytics, authorized artifact downloads, and recoverable worker leases. Keep existing EspoCRM records as the source and define migration and ownership before enabling live management.
- Add Email Automation for personal and commercial Gmail and Outlook. Begin with read-only triage and drafts with independent mailbox consent. Then verify tenant-scoped EspoCRM intake, replay-safe follow-up and an auditable approval gate before any outbound send.

- Review Apify and Composio terms and permissions before considering read-only, tenant-scoped adapters with a hard zero-paid-spend default. Keep external credentials and private exports local.
- Apply the [19 pasted growth requirements](skills/integration-sources.json) to the existing Radar, marketing and media workflows. Begin with authorized owner metrics and a dashboard-native weekly brief with a rights-cleared draft. Verify attribution, denominators, time windows and missing metrics before considering official Insights integrations.
- Evaluate HyperFrames against existing Remotion and review the remaining source candidates through the registry. LTX-Video benchmarking and response latency remain open. Claudex requires Claude Code access. Any Rust component needs a measured hot path and a compatibility benchmark before implementation.

## Final R&D phase · JARVIS Nano

Defer Nano until the commercial and existing JARVIS milestones are complete. Start a clean Rust implementation on `research/jarvis-nano` for that phase. Benchmark cold start and warm response latency against measurable targets before reintegration decisions. No branch, pretrained weights or implementation in the current phase.

## Active milestone · Viral Trend Intelligence

Make a fresh evidence brief a prerequisite for trend-driven media production and social planning. Reuse Skill Fabric, Agent Browser, Marketing Skills and Video Lens. Keep publishing behind the existing separate approval. Trend evidence never grants rights to footage, music, characters, captions or other assets.

The adapter now verifies public Short, Reel and TikTok references and accepts normalized creator-authorized metrics. All six upstream repositories have been reviewed. A dashboard run generated an original video from the initial public attention evidence. Production Reel repurposes approved footage and applies Viral Radar and Video Style Analyzer automatically. Automatic discovery of approved references, live owner analytics validation, native export mapping and broader permitted social coverage remain open. See [STATUS.md](STATUS.md) for live acceptance evidence.

### Upstream review

| Repository | Integration decision to validate |
| --- | --- |
| [viral-scout](https://github.com/disit-tech/viral-scout) | Adopt configurable profiles, creator baselining and snapshot comparison where permitted. Evaluate official collectors separately from paid Apify paths and Claude-dependent synthesis. |
| [last30days-skill](https://github.com/mvanhorn/last30days-skill) | Start with the existing pinned Skill Fabric copy. Review credentialed and browser-backed paths before enabling them. Reuse source attribution and evidence synthesis. |
| [content-skills](https://github.com/vyralcontent/content-skills) | Evaluate MIT hook, script and platform guidance as instruction-only inputs for original briefs. |
| [attract-signal-skill](https://github.com/1GMedia/attract-signal-skill) | Adapt authorized export normalization and content interpretation. Exclude browser-cookie extraction and automatic external document creation. |
| [trendpulse-community](https://github.com/HddMedia/trendpulse-community) | Evaluate its signal schema, velocity and topic clustering. Its TikTok and Instagram adapters are provider-backed placeholders. Reuse useful concepts without deploying a second engine. |
| [Virlo-Agent-Plugin](https://github.com/Virlo-AI/Virlo-Agent-Plugin) | Evaluate its research workflow and taxonomy. Keep hosted MCP disabled until zero-spend and data-use terms are verified. |

### Implementation order and acceptance

1. Define configurable niche profiles for Pokémon, Dragon Ball, Naruto, anime edits, 2010s EDM, Phonk, music, nostalgia and original viral content. Add a local collector with a documented schedule, bounded refresh intervals and a manual run command. Start with the official Google Trends Trending Now RSS feed. Evaluate official YouTube discovery, approved Reddit access, and permitted Instagram and TikTok APIs or authorized exports. Show source availability and access blockers in every report. Use Agent Browser only for public pages where automated access is permitted. Retain data within source-specific limits. YouTube's standard policies restrict aggregation and derived metrics, so require applicable approval before enabling those calculations on its API data. [Google Trends documentation](https://support.google.com/trends/answer/3076011?hl=en-uk) · [YouTube API policy](https://developers.google.com/youtube/terms/developer-policies)
2. Store each observation with source URL, observation timestamp, publication or event timestamp when supplied, measured fields, confidence and history. Compute 24-hour, 7-day and 30-day views only from relevant coverage. Distinguish repeated-snapshot velocity from single-observation totals, label sampled competition and creator outliers, and keep unavailable metrics blank. Separate observed hooks and sounds from inferred creative suggestions. Record the reason for each opportunity rank.
3. Wire ranked briefs into Video Style Analyzer, Video and Reel Factory, Anime Edit, Music and Content Repurposing. Build any missing adapters as part of their integration. Feed the same evidence to Social Media Manager. Add a Viral Radar panel with source links, coverage, history, freshness and a refresh action. Use authorized owner analytics or exports to compare actual publishing performance, keeping platform definitions, time windows and account scope explicit.
4. Verify a scheduled and manual refresh, missing-source handling, ranking, history, dashboard display, rights checks and publishing approval. Generate one original trend-driven video through JARVIS, then save its preview, evidence brief and trace. Pin any integrated upstream files and register each skill and executable adapter in TOOL_REGISTRY.md. Update STATUS.md with actual results.

## Remaining work after the media checkpoint

- Benchmark local LTX-Video 2B distilled on the RTX 3070 with a short vertical clip and repeat runs. Capture model revision and license, wall time, peak VRAM and RAM, native output dimensions, visible action and motion QA. Keep WanGP and AnimateDiff as separate candidates until they pass the same checks.
- Establish cold and warm dashboard response baselines from submission to acknowledgement and first provider output. Record queue, voice, render and QA times separately for media runs. The last Reel trace spent about 68 seconds on narration and 82 seconds on rendering. Use that timing to select the first optimization and rerun the same case.
- Exercise licensed franchise edits, third-party covers and decade or genre crossfades with authorized inputs. The current original edit and audio demos verify the local mechanics. Credit records attribution and requires a separate permission basis.
- Improve consistent tempo matching. The current QA flags mismatches. Recheck artistic quality and caption accuracy across varied episode and Reel topics.
- Extend the verified two- or three-episode Reel batch into unattended local production with bounded workload, recovery and review. Keep trend collection, media production and publication separately controlled.
- Continue source-backed Website Factory reliability and creative review. Keep the Qwen and Gemma fallback independent of ChatGPT plan eligibility and keep project memory private.
- Keep deferred phone work separate. Real Samsung S25+ and PC-off voice acceptance, live Slack and advanced HoloLab work remain in the existing backlog.

## Master Roadmap V4 continuation

The [mobile product specification and Reference A](docs/mobile/MASTER_CONTINUATION.md) extend the existing roadmap. [STATUS.md](STATUS.md#resume-here) records the current acceptance evidence and next action.

### Media Factory provider evaluation

Keep the [five pinned Higgsfield repositories](docs/business/PROVIDER_INTEGRATION_MATRIX.md#mandatory-media-factory-evaluation-pool) in the mandatory pool. Prioritize an isolated Synvia local test when the Windows GPU has room, then compare with the verified ComfyUI image adapter and the existing JARVIS renderer. Use the existing Agent Router and Skill Fabric. Advance an adapter only after keyless offline execution, exact license and asset review, reproducible performance and independent quality checks. Leave wide-trace code untouched until its license is clarified. Paid and hosted capabilities remain disabled.

### Parallel revenue track · PRE_LAUNCH

1. **Website Factory.** Finish bilingual browser QA, rendered-site review and tenant-scoped artifact and export authorization. Rehearse retention and measure time per accepted handoff. Use the existing launch proof and delivery package.
2. **Market evidence.** Refresh competitor offers, publicly observed prices and demand signals. Track dated sources, confidence and gaps in the existing competitor and financial records.
3. **Local Business Discovery.** Use public business sources to prepare verified lead drafts and deduplicate them in EspoCRM. Keep outreach disabled.
4. **Digital Product Factory.** Select two original pilot concepts using demand, rights, production time, support and rework costs. Demonstrate each with private quality acceptance before any launch decision.
5. **Marketplace operations.** Extend existing Discovery, Listing Factory and Business Operations with tested profitability, personalization, fulfillment and refund drafts. Use synthetic orders.
6. **Social Media Intelligence.** Reuse existing trend and analytics capture to plan acquisition and measure evidence. Keep external activation reserved for explicit approval.

Use the existing Agent Router and marketing, SEO and design skills. Evaluate recurring improvements through Harness² where scoped baseline and regression evidence exists. Track labor, failed attempts, compute, licenses and ongoing support in the [financial model](docs/business/FINANCIAL_MODEL.md). The revenue track can progress independently of Command Deck.

### YouTube Factory · private pilot and audience intelligence

Use the [versioned channel profiles](core/capabilities/youtube_autopilot/channel_profiles.json). Pilot AI & Tech Academy first, using runnable tool demonstrations. Validate the other four profiles independently. Little Explorers needs a learning objective and an age-appropriate factual review. Curiosity Lab needs primary-source evidence for each material claim. Story Universe needs its own original world and continuity rules. Nori & Blink requires a replacement visual direction before production; the rejected prototype stays archival.

The first pilot checks a low-cost workflow hypothesis. YouTube reported 5.5 billion US learning and how-to views for June 2025. FreeCodeCamp is an established Python competitor, so test narrow one-task demos before assuming tutorial demand or setting an RPM forecast. SciShow Kids and Class CrunchLabs establish real competition in children's education. General animation, science and fiction still need a dated search and comparable audience samples before committing production time. Track cost per accepted video, including failed attempts, local resource time, asset clearance, review and revisions. [YouTube learning data](https://blog.youtube/news-and-events/youtube-empowering-learning-tools/) · [freeCodeCamp example](https://www.youtube.com/watch?v=kLZgQWjnUz0) · [SciShow Kids](https://www.youtube.com/@SciShowKids) · [Class CrunchLabs](https://blog.youtube/news-and-events/youtube-mark-rober-class-crunchlabs-science-curriculum/)

Next add channel-owned calendars, leased queues, per-channel budgets and a long-form composition. Wire private research, independent creative review and MFA-backed approval through the existing Business Center. Keep publication and monetization disabled. Establish asset rights, originality, factuality, child safety, video-level audience classification and applicable disclosures before enabling any account operations. [Made for Kids audience rules](https://support.google.com/youtube/answer/9527654) · [Altered and synthetic content](https://support.google.com/youtube/answer/14328491) · [Originality and monetization](https://support.google.com/youtube/answer/1311392)

Audience intelligence starts with channel-bound read-only authorization and official Analytics. Record metric units, date windows and eligibility. Track retention, watch time, subscribers, and CTR, returning viewers and RPM only with supported evidence. Keep unavailable values unknown. Made for Kids uses aggregate metrics. For eligible videos, analyze authorized comments as untrusted text without tool permissions, redact personal data and filter duplicates, spam and injection before aggregation. Do not create public replies. Show production time, revenue availability and unit costs in Business Center. Use channel-scoped Harness² hypotheses, independent evaluation, Owner approval and rollback. Promote a reusable improvement only after separate validation across the intended channels. [Analytics metrics](https://developers.google.com/youtube/analytics/metrics) · [Comment threads API](https://developers.google.com/youtube/v3/docs/commentThreads/list)
