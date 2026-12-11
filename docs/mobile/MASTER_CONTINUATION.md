# JARVIS — Master Continuation & Product Completion

**Visual references.** [Reference A — Samsung Mobile](reference-a-samsung.png) is the visual target. Its counters and provider states are sample data. Reference B covers the Lenovo Command Station and awaits a separate attachment.

Continue the existing JARVIS project on `feat/jarvis-unified-core`.

Resume from the latest actual repository state. The last reported checkpoint was `d184f47`, but newer changes may exist. Preserve completed work and uncommitted changes.

Save this specification and the attached visual references as permanent repository requirements. Update the existing Master Roadmap V4, STATUS, task records and acceptance criteria. Do not replace existing project documentation unnecessarily.

Execute the following work incrementally. Do not stop after producing a plan.

## PHASE 1 — Android UX and reliability

Complete the premium JARVIS dark/cyan visual system using the attached references.

- Clear navigation, real application icons, readable typography, consistent cards and comfortable touch targets.
- Hebrew/English and RTL support.
- Proper loading, empty, offline and error states.
- Never display unexplained "Unavailable". Report the actual cause and available resolution.
- Distinguish command sent, acknowledged, executed, verified and failed.
- Fix intermittent blank screens and connectivity regressions.

Redesign Business Center around actual user workflows, not raw EspoCRM entities:

- Customers and Sales.
- Website Factory: create, edit, track and approve requests.
- Marketplace Discovery, listings, products, orders and profitability.
- Digital Products and Media.
- Finance.
- Legal and Compliance.
- Agent Workforce.

Connect existing backend capabilities. Clearly identify genuinely unimplemented functions.

Preserve tenant isolation, Owner approvals and PRE_LAUNCH restrictions.

## PHASE 2 — Command Deck

Build a real customizable Stream Deck replacement, not a navigation menu.

### Default action catalog

1. YouTube — open in Opera GX on Windows.
2. Spotify — launch and open independent media controls.
3. App Library — discover installed apps/games and add shortcuts.
4. Steam — launch Steam and select installed games.
5. Discord — launch or focus.
6. Opera GX — launch or focus.
7. VS Code — launch and select authorized projects.
8. Codex — open the client or active task.
9. Files — browse and open authorized folders.
10. Notepad — launch or open selected text files.
11. Remote PC — live desktop, monitor selection and remote input. Permanently accessible in normal modes; stream only on demand.
12. Touchpad — cursor movement, clicks, scrolling and dragging.
13. Keyboard — Hebrew/English input and keyboard shortcuts.
14. Audio Mixer — master and per-app audio controls.
15. Screenshot — capture and view the selected monitor.
16. Monitoring — CPU, GPU, RAM, VRAM, storage, network and connection status.
17. Task Manager — processes, resource usage and safe controls.
18. Agents — tasks, status, quotas, logs, controls and approvals.
19. Clipboard — authorized cross-device copy/paste.
20. File Transfer — authorized bidirectional transfers.
21. Sleep PC — confirmation-protected Windows sleep.
22. Lock PC — lock the workstation.
23. Lockdown — existing Owner security mechanisms with MFA.
24. Add Button — validated no-code action builder.

Remove Fortnite from the defaults. Replace Chrome with Opera GX. Do not artificially limit the number of custom buttons.

### Application discovery

Fix Steam and other unavailable application actions at their root cause.

Use Windows Registry, Start Menu shortcuts, registered protocols, installed application identifiers and validated executable discovery. Synchronize actual capabilities through Oracle.

Do not require manual executable paths when discovery is possible.

Verify actual launches from Samsung, not merely command acknowledgments.

### Customization

Implement searchable Action Library, editable buttons, actual app icons, sizes, colors, folders, pages, drag-and-drop, mode layouts, visual Macro Builder and workflow scheduling.

Add Button must use typed actions and validated parameter forms with selectable supported targets.

Allow registered applications, approved folders, HTTP/HTTPS URLs, supported keyboard actions, media controls, registered skills, agents, macros and security actions.

No arbitrary shell commands, executable uploads, unrestricted filesystem access or authentication bypass.

Validate every macro step. Enforce permissions, expiration, duplicate prevention, confirmations and audit logs. Never silently execute stale commands when Windows reconnects.

### Mandatory capabilities

All 17 remain required:

Remote Desktop, per-app Audio Mixer, Window Manager, Multi-Monitor Control, Clipboard Sync, File Transfer, Notification Center, Call Center, Agent Manager, Task Manager, Approval Center, Security Center, Network Monitor, Macro Builder, Workflow Scheduler, Device Selector and JARVIS Chat.

Unsupported capabilities remain pending, not completed placeholders.

## PHASE 3 — Media and remote desktop

Fix global Play/Pause affecting Spotify and YouTube simultaneously.

Use Windows GSMTC for independent media sessions and Windows Core Audio for per-application audio.

Provide player selection, playback state, track information, supported Play/Pause/Next/Previous/Seek, individual volume and mute, master volume, microphone controls and supported audio-device selection.

Separate explicitly labeled global controls from individual controls.

Test Spotify and YouTube playing simultaneously. Pausing or muting either must not unintentionally affect the other. Report browser-session limitations accurately.

Remote Desktop must support monitor selection, touchpad, keyboard, window management and safe authenticated input.

Avoid focus stealing, unsolicited desktop interaction and unnecessary continuous streaming. Never bypass Windows login or secure desktop protections.

## PHASE 4 — Modes and activation

Use one Mode selector for operational behavior, application shortcuts, layout, preferences and automation. Retain Controls and Monitor as independent views. Keep Owner, Admin and Guest authentication and grants in the existing security layer.

Preserve the existing 18 operational modes and General. Add four built-in modes:

- Personal — personal shortcuts and layout.
- Work — work layout, shortcuts and Business Center.
- Content Creator — creator shortcuts and media controls.
- Trading — trading shortcuts and Windows monitoring.

Continue the original mode capabilities:

- Gaming — game shortcuts, communications and performance.
- Developer — coding tools, projects and agent monitoring.
- Business — CRM and commercial workflows.
- Learning — VibeWise and coding education.
- Entertainment — media and playback.
- System — Windows management.
- Focus — configurable distraction reduction.
- Sleep — quiet Deck and confirmed Windows display off/on through the paired worker. Complete the dimmed clock, alarm and notification controls, separately authorized PC sleep, workload handling and supported Wake-on-LAN.
- Away — remote access, alerts and approvals.
- Meeting — supported audio/video controls.
- Presentation — slide and monitor controls.
- Maintenance — authorized diagnostics and maintenance.
- Recovery — service health and authorized recovery.
- Privacy — sensitive information protection.
- Power Saving — safe resource reduction.
- Agent Control — agent tasks, quotas and logs.
- Lockdown — security restrictions.
- Custom — user-defined layouts and actions.

Support explicit manual entry and exit actions, custom creation, editing, duplication and deletion. Migrate existing profile slots, macros, names and default behavior while retaining legacy settings for recovery. Daily schedules apply layout and preferences while Deck is open. Configured Windows actions require separate authorization in the schedule dialog, Controls view and the existing paired-device grant. Missed commands expire. Add optional foreground-application-based suggestions and reversible settings as supported. Mode selection never changes authentication, grants or Owner/MFA policy.

Activation methods:

- Android navigation entry.
- Home-screen widgets.
- Quick Settings tile.
- Voice activation.
- Optional landscape auto-activation.
- Optional always-on dashboard while charging.

Samsung normally has system auto-rotate disabled. Preserve Portrait, Landscape and Automatic settings, manual fullscreen toggle, saved preferences and orientation restoration on exit. Never change global rotation settings.

## PHASE 5 — Security and Lockdown

Inspect the existing implementation before extending it.

Explain in-app the differences between Lock PC, Lockdown, Privacy, Emergency Stop, Approvals and Admin Center.

Use the existing Owner identity, MFA, private Admin HTTPS, device certificates and scoped permissions.

Do not require a separate Owner account.

Security levels:

1. Privacy — lock/hide sensitive information.
2. Lockdown — restrict remote commands, safely pause agents and automation, lock Windows where authorized.
3. Emergency — revoke selected suspicious sessions and freeze risky operations.

Preserve Oracle, audit evidence and authorized recovery.

Provide an impact preview, clear active state, persistent security restrictions, Owner/MFA recovery and safe deactivation.

No automatic deletion, indiscriminate revocation, authentication bypass or Oracle shutdown.

Do not activate live Lockdown, shutdown or disruptive security actions during testing without Owner authorization.

Test recovery and lockout prevention in an isolated environment first.

## PHASE 6 — Lenovo Tab K11

The Lenovo is intended to become the permanent JARVIS Command Station beside the Windows PC.

Known device details:

- Lenovo Tab K11.
- MediaTek Helio G88 / Mali-G52 MC2.
- ARM64.
- 8GB RAM.
- 128GB storage.
- 11-inch, 1920×1200, 90Hz display.
- Reported system update version: 17.0.172.
- Frequently used in Android PC Mode.
- NO SIM CARD. Wi-Fi connectivity only for current use.
- Not connected, installed or enrolled in JARVIS yet.

Use the same Android application with adaptive layouts. Do not create an unrelated tablet application.

Implement a tablet Command Station with:

- Resizable Command Deck, Remote PC, agent monitoring and JARVIS chat panels.
- Multi-panel layouts and customizable workspace presets.
- Standard tablet mode and Android PC Mode.
- Keyboard, mouse and touch.
- Resizable windows and multitasking.
- Optional persistent dashboard while charging.
- Efficient rendering, networking and memory usage.
- Independent device pairing, certificate enrollment and permissions.
- Simultaneous Samsung and Lenovo connectivity.
- Synchronized preferences through Oracle.

Detect screen/window dimensions and actual device capabilities at runtime.

Lenovo must connect independently to Oracle over Wi-Fi. Do not require Samsung or Windows for cloud-only functions.

Hide unsupported cellular controls. Samsung remains responsible for carrier calls and SMS. Evaluate future authorized Samsung-to-Lenovo relay through TwinDesk, subject to Android platform limitations.

Keep heavy AI inference on Windows or Oracle.

Prepare Lenovo installation, enrollment and verification instructions. Do not install or enroll it until explicitly authorized by the Owner.

## PHASE 7 — Agent coordination and intelligence

Unify Codex and Claude instructions through AGENTS.md and CLAUDE.md imports where supported.

Reuse existing project context, task ownership, Git worktrees, handoff records and shared skills. Prevent conflicting edits.

Implement resumable handoffs when agents become unavailable or their quotas expire.

Claude remains unavailable until authenticated. Do not simulate an active connection or spend money.

Evaluate ManyFAI:
https://manyfai.com/guide

Adapt planner-worker-checker architecture to the existing Agent Router, Codex, Claude when available, Qwen and Gemma.

Implement capability-aware Advisor/Executor routing, independent QA, task-specific token budgets, context compression and controlled Harness² improvements.

Do not rebuild existing Harness² infrastructure. Preserve approved-version, verification and rollback behavior.

Redesign Agent Workforce with structured cards, real quotas, tasks, statuses, current activity, logs and supported controls.

## PHASE 8 — VibeWise

Evaluate and integrate:
https://github.com/nykooi1/vibe-wise

Verify licensing and compatibility.

Implement an optional personal coding tutor in JARVIS and Codex:

- Hebrew/English beginner-friendly explanations.
- Explain what, why, where and expected results.
- Guided command execution and debugging.
- Code and architecture walkthroughs.
- Interactive exercises and knowledge checks.
- Persistent learning progress.
- Learning, Guided and Execution modes.

Reuse existing Skill Fabric, Agent Router and memory.

Never record credentials in learning history.

## PHASE 9 — Agent calls and cross-device communication

Evaluate AgentRing:
https://agentring.io/

Implement secure agent-initiated Internet calls and notifications through existing JARVIS Android and Oracle infrastructure.

Support locked-screen incoming calls where permitted, two-way voice, agent identity, task briefings, decisions and notification fallback.

Use rate limits, quiet hours, device permissions and explicit Owner authorization for sensitive actions.

Evaluate Call4.me separately for future telephone-network integration:
https://call4.me/

Do not purchase numbers, credits, subscriptions or paid APIs. Verify actual costs and Israel compatibility before proposing external telephone integration.

Support both Samsung and Wi-Fi-only Lenovo.

## PHASE 10 — Resource management

Extend PhoneBox with reliable live and last-known metrics, timestamps and supported process-level resource attribution.

Explain high RAM/VRAM usage and identify actual consumers.

Evaluate safe local-model unloading, resource budgets and reversible Gaming/Sleep/Developer resource profiles.

Never terminate unrelated applications or active tasks automatically.

## Execution and acceptance

Prioritize Phases 1–6 and core agent coordination before expanding unrelated features.

Continue other Master Roadmap V4 tasks afterward. Preserve all previous requirements, including ECC, Superpowers, Hermes evaluation, CLI Anything and business revenue tracks.

Keep the deferred physical Windows-off Samsung test pending until Owner coordination. Do not shut down Windows independently.

For every component:

1. Implement actual functionality.
2. Run targeted regression tests.
3. Perform live end-to-end verification where possible.
4. Capture actual Samsung portrait/landscape screenshots.
5. Compare against visual references.
6. Record independent functional and visual QA evidence.
7. Obtain Owner acceptance before marking fully completed.
8. Commit and push scoped changes.

Track separate states: Pending, In Progress, Blocked, Implemented, Verified and Owner Accepted.

Preserve Oracle, CRM, MFA, branding, startup, voice synchronization, device pairing and existing functionality.

Zero additional spending. No paid APIs. No external publishing. No commercial launch before formal authorization.

Conserve tokens: read only relevant context, avoid repeated repository-wide audits and duplicated documentation, and checkpoint progress before quota exhaustion.

Maintain one persistent next-action record so that the instruction "Continue working" resumes the next unfinished task without repeating completed work.

Do not stop at cosmetic improvements or claim completion based only on builds, mocked data, placeholders or command acknowledgments.

Begin implementation from the highest-priority unfinished task.
