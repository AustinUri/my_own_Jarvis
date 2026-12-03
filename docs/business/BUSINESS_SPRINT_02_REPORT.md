# Business Foundation Sprint 02

**3 December 2026 · PRE_LAUNCH · BLOCKED_PENDING_REVIEW.** The local website package has reproducible generation, static handoff and synthetic CRM evidence. Independent creative review, tenant-level authorization for artifacts and exports, customer-data controls and platform-wide commercial enforcement remain open.

## Starting state and changes

`feat/jarvis-unified-core` started at `0e934c3` with its existing tracking reference, a detached secondary checkout at `1f3cd3d`, three stashes, 33 tracked modifications, five pre-existing tracked deletions, and 31 untracked path groups. The Sprint 01 documents and previous Oracle deployment record were read. No changes to Git history, index, stashes, other worktrees or Oracle infrastructure were required. The initial targeted baseline ran 41 tests with 39 passing and two opt-ins skipped.

- Website Factory now includes a separate source ZIP with locked locale builds, assets, provenance, dependency licenses and a portable build. Commercial preview sources use security-patched Vite 6.4.6. Source directory reservation works on the Windows host, and the dashboard exposes the handoff alongside the original static ZIP.
- Existing model input, Image Factory, static React renderer and browser QA were reused. The generator can accept valid shorter local concept outputs with no tagline. The sector extensions render original local illustrations, grounded offerings, about and concept project sections. Observed low contrast in early outputs was corrected, then checked in Chromium. No rendered files were manually changed.
- Existing website intake and Business Center now verify persisted lead identity before reporting success, deduplicate exact replays, store a minimized conversion receipt and restrict fictional site addresses to the reserved .test domain. Origin checks, request size/validation, server price authority and tenant-scoped credentials remain active.
- YouTube Autopilot retains the historical Nori & Blink workflow and rejects automated publication of the founder-rejected prototype. [Creative strategy and benchmark](CREATIVE_QUALITY_AND_PROVIDER_BENCHMARK.md)

## Generated artifacts and QA

| Product | Generation trace | Source handoff and clean build | Rendered screenshots |
| --- | --- | --- | --- |
| Tav Orven Studio | [Trace](../../var/skill-runs/20261203-215050-9aef093d/trace.json) | [Source ZIP](../../var/skill-runs/20261203-215050-9aef093d/website-source.zip) · [Build receipt](../../var/skill-runs/20261203-215050-9aef093d/clean-handoff.json) · [Log](../../var/skill-runs/20261203-215050-9aef093d/clean-handoff.log) | [HE desktop](../../var/skill-runs/20261203-215050-9aef093d/website-qa/desktop.png) · [HE mobile](../../var/skill-runs/20261203-215050-9aef093d/website-qa/mobile.png) · [EN desktop](../../var/skill-runs/20261203-215050-9aef093d/alternate-qa/desktop.png) · [EN mobile](../../var/skill-runs/20261203-215050-9aef093d/alternate-qa/mobile.png) |
| Velonit Spoke Workshop | [Trace](../../var/skill-runs/20261203-215137-87530458/trace.json) | [Source ZIP](../../var/skill-runs/20261203-215137-87530458/website-source.zip) · [Build receipt](../../var/skill-runs/20261203-215137-87530458/clean-handoff.json) · [Log](../../var/skill-runs/20261203-215137-87530458/clean-handoff.log) | [HE desktop](../../var/skill-runs/20261203-215137-87530458/website-qa/desktop.png) · [HE mobile](../../var/skill-runs/20261203-215137-87530458/website-qa/mobile.png) · [EN desktop](../../var/skill-runs/20261203-215137-87530458/alternate-qa/desktop.png) · [EN mobile](../../var/skill-runs/20261203-215137-87530458/alternate-qa/mobile.png) |

Both ZIPs rebuilt with Node 24.16.0 and cached dependencies in separate temporary directories. Both rebuilt language URLs and sampled stylesheet/image requests returned HTTP 200 from an independent loopback static host. The external host and optional managed CRM were not deployed. Each ZIP has 74 locked package entries with declared licenses recorded. A scoped npm audit of the final pinned build returned zero known vulnerabilities. [Dependency audit](../../var/skill-runs/20261203-215050-9aef093d/dependency-audit.json)

Chromium 158 tested six viewports per locale and fixture, including 320×720, 360×800, 390×844, 768×1024, 1440×900 and 1920×1080. All 24 checks groups passed. Direction, language navigation, essential images, no horizontal overflow, labels in the working forms, section anchors, keyboard skip focus, headline hierarchy and selected contrast checks were observed. Lowest sampled hero contrasts were 5.37:1 and 6.78:1. Measured CLS was zero. Recorded loopback LCP ranged 32–396 ms with two samples unavailable. Separate console probes reported no messages or uncaught errors on all four pages. These are local lab results and an engineering check against WCAG 2.2 AA, with screen-reader, full-site a11y, real-user performance and independent creative review outstanding. [WCAG 2.2](https://www.w3.org/TR/WCAG22/)

The live local form tests submitted in English and Hebrew, read the matching CRM records under separate team keys, denied direct reads and writes from the opposite teams, returned one conversion per successful lead after concurrent replays, and returned 503 for unavailable CRM. [Lead, isolation and conversion receipt](../../var/business-crm/website-acceptance-78e97fad.json) · [English form](../../var/business-crm/website-acceptance-78e97fad/alpha-en-form.png) · [Hebrew form](../../var/business-crm/website-acceptance-78e97fad/beta-he-form.png) · [All 20 controls](WEBSITE_PACKAGE_SECURITY.md)

## Reproduction and limits

From the repository root on Windows with the local services, browser and npm cache already available:

```powershell
$env:JARVIS_TEST_WEBSITE_INTAKE='20261203-215050-9aef093d,20261203-215137-87530458'
$env:JARVIS_TEST_MANAGEMENT_ESPO='1'
.\.venv\Scripts\python.exe -m unittest tests.test_website_intake cloud_core.tests.test_management_crm -v
.\.venv\Scripts\python.exe -m unittest tests.test_autopilot tests.test_creative_website tests.test_website_factory tests.test_verified_website tests.test_launch_proof tests.test_integration_lifecycle tests.test_dynamic_skill_workflows cloud_core.tests.test_management cloud_core.tests.test_management_crm
.\.venv\Scripts\python.exe -m scripts.verify_website_handoff var/skill-runs/20261203-215050-9aef093d/website-source.zip var/handoff-recheck.json var/handoff-recheck.log
```

The focused suite ran 71 tests with 69 passed and two opt-ins skipped. The separate live suite ran four and passed all four, including the CRM opt-in. JavaScript syntax, scoped secret-pattern scan and Git whitespace checks passed. Generated files are ignored. Development server and installer code were never exposed publicly. A scoped Vite security upgrade affects generated commercial sources only. [Upstream advisory](https://github.com/vitejs/vite/security/advisories/GHSA-p4f5-76q4-ffq7)

The automated stage sums were 44.377 and 39.444 seconds, with zero paid API spend. Measured handoff builds took about 10.15 seconds each. Human labor, GPU energy and customer acquisition costs remain unmeasured. [Economics](FINANCIAL_MODEL.md) · [Vendor findings](COMPETITOR_INTELLIGENCE.md#sprint-02-website-comparison) · [Samsung test instructions](WEBSITE_PACKAGE_V01.md#samsung-and-windows-evidence)

## Next scoped milestone

Review the actual rendered sites with the founder, including Hebrew copy and visual differentiation. Establish scoped commercial authorization for website artifacts and exports, exercise data retention/deletion, then rerun the denial matrix. Complete the real Samsung test separately and measure active founder time in a repeatable rehearsal. Advance the proposed creative asset and independent review receipt after this website milestone. No commercial approval, outreach, paid generation, commit or push occurred.
