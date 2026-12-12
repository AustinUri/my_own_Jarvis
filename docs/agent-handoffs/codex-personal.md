# Codex personal workstream

## CODX-DECK-MACROS-2026-12-12

- **Owner:** Codex. **Branch:** `agent/codex-personal`. **Base:** `e6978b7`.
- **Worktree:** `C:/Users/austi/.codex/worktrees/codex-personal/my_own_Jarvis`. Claude has a separate worktree on `agent/claude-revenue`.
- **Ownership:** Original collaboration registry was checked read-only. The shared, ignored claim is `var/collaboration/claims/codex-personal-deck-macros.json` in the primary workspace. It records the exact paths, including this separate handoff. Check it and the original registry before reassigning the scope. The companion claims directory uses `claims.lock` for exclusive writes and publishes complete JSON atomically.
- **Changed paths:** `CommandDeckView.java` and `DeckMacro.java` under `android_companion/app/src/main/java/com/jarvis/companion/`. `android_companion/app/src/main/res/values/jarvis_phone.xml`. `android_companion/app/src/main/res/values-he/jarvis_phone.xml`. `android_companion/tests/DeckMacroCheck.java`. This handoff.
- **Behavior:** Each Mode can save a macro of up to six existing allowlisted actions, in order. The editor can add, move or remove steps. A confirmation lists the order. Existing two-step settings still load. Invalid saved actions fail closed. Each dispatch still uses the authenticated Device Bus, checks current Mode and awaits acknowledgment before the next step.
- **Verification:** `DeckModeCheck`, `DeckMacroCheck`, `git diff --check` and offline `:app:assembleDebug` passed. Gradle used one worker. It packaged the existing unstripped native libraries and reported deprecation notes. Local build location is `android_companion/app/build/outputs/apk/debug/app-debug.apk`.
- **OWNER_ACCEPTANCE_PENDING:** Verify real button editing, cancellation, order, per-Mode isolation, exact partial failure feedback and Device Bus execution from Samsung. Acknowledgment does not prove the physical action occurred. No ADB, installation, device change, shared runtime change, merge or deployment occurred. PRE_LAUNCH remains in force.

## CODX-DECK-APP-LIBRARY-2026-12-12

- **Owner:** Codex. **Branch:** `agent/codex-personal`. **Base:** `ed12d2b`. Same isolated worktree.
- **Ownership:** Separate atomic record in the primary workspace at `var/collaboration/claims/codex-personal-app-library.json`. Exact source path is `android_companion/app/src/main/java/com/jarvis/companion/DeckAppLibrary.java`. The existing Codex claim covers this handoff.
- **Behavior:** Refresh retries the inventory in place and keeps search and category. Prior results are labeled while a scan is pending or unavailable. Missing catalog payloads preserve the prior list. Permission denial or Emergency Stop clears it. An unconfirmed launch asks the user to check the PC before trying again.
- **Verification:** Offline `:app:assembleDebug` and `git diff --check` passed. Gradle used one worker and emitted an existing deprecation notice.
- **OWNER_ACCEPTANCE_PENDING:** In Samsung App Library, search and switch category, attempt Refresh after a timeout, verify the prior-result label and then confirm refresh restores the list without clearing search. Live launch and focus checks remain separate. No ADB, device change, deployment, merge or paid service occurred.
