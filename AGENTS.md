# JARVIS shared engineering rules

## Product and release

- Prioritize profitable, repeatable outcomes. Define the customer problem, acceptance evidence and success metric before adding tools. Measure cost per accepted artifact, including human time, failed attempts, maintenance and provider charges.
- Keep JARVIS in PRE_LAUNCH until official discharge is verified, applicable legal and privacy reviews are complete, and the founder explicitly approves activation. Use synthetic data for internal work. Restrict real customer data, outreach, sales, paid services, payments, invoicing, advertising, publishing and public deployments until their applicable gates are approved.
- Default spend is ₪0. Use local Qwen or Gemma where practical. Distinguish Claude Code running a local model from Anthropic model access. Use each client's supported transport and keep paid fallback disabled absent explicit approval.
- Report readiness with evidence. **PLANNED** describes a design. **IMPLEMENTED** means code exists. **INTERNALLY_VALIDATED** requires real, scoped acceptance with evidence. **BLOCKED_PENDING_REVIEW** names outstanding validation, quality, rights or policy work. **COMMERCIAL_READY** requires the applicable release approvals. Keep a passing technical check separate from human creative approval.

## Agent coordination and Git

- Inspect Git status and affected code before substantial edits. Agree on one write owner per file or workstream. Keep parallel write scopes disjoint, use read-only review where ownership overlaps, and coordinate changes to shared interfaces before editing.
- Keep prompts concise. Give the objective, authoritative files, constraints, test and deliverable. Read the smallest relevant context, load only necessary skill instructions and pass evidence links and file paths in handoffs. The lead agent integrates and verifies the result.
- On handover or low quota, update the existing task record or handoff with the task ID, current write owner, worktree and base commit, exact edited paths, tests and evidence, blockers and the next action. Keep credentials, private prompts and raw transcripts out of the handoff. The receiving agent checks Git status and confirms ownership before writing or staging. An interrupted task still owns its paths until the lead or user reassigns them.
- Use `CLAUDE.md` for Claude-specific commands and keep shared instructions here. Keep Claude work unavailable until subscription authentication and live model access are verified. A provider outage does not change permissions, ownership, budget or release gates.
- Tutor, Review, Architecture and Test roles are read-only unless the user authorizes fixes. Fix may edit and run scoped tests. Phone-triggered agent tasks are read-only by default.
- Preserve unrelated changes, branches, stashes, worktrees and deletions. Review exact paths and staged diffs. Commit, push, delete or restore only with explicit authorization. Keep credentials, private intake links, device data, databases, caches and generated media out of Git. Avoid printing secret values.

## Architecture and verification

- Oracle coordinates shared memory and the Device Bus. Windows runs local inference. Android keeps cloud-supported features available when the PC is off. Keep the core portable across Windows and Linux, with OS-specific code in adapters. Preserve personal/business and tenant isolation.
- Preserve verified Android behavior: contact-to-carrier calling through Device Bus, incoming identity, answer/reject, hang-up, mute, speaker, hold, add/switch/merge calls, conference participants, caller announcements, missed-call briefing on unlock, Oracle caller memory and current pairing.
- Reuse existing code and make the smallest complete change. Run targeted tests, describe failures accurately and distinguish runtime evidence from static inspection. Compile Android changes. Run Python compile/import checks before an authorized cloud restart.
