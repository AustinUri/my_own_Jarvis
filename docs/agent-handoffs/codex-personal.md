# Codex personal workstream

## CODX-DECK-MACROS-2026-12-12

- **Owner:** Codex. **Branch:** `agent/codex-personal`. **Base:** `e6978b7`.
- **Worktree:** `C:/Users/austi/.codex/worktrees/codex-personal/my_own_Jarvis`. Claude has a separate worktree on `agent/claude-revenue`.
- **Ownership:** Original collaboration registry was checked read-only. The shared, ignored claim is `var/collaboration/claims/codex-personal-deck-macros.json` in the primary workspace. It records the exact paths, including this separate handoff. Check it and the original registry before reassigning the scope. The companion claims directory uses `claims.lock` for exclusive writes and publishes complete JSON atomically.
- **Changed paths:** `CommandDeckView.java` and `DeckMacro.java` under `android_companion/app/src/main/java/com/jarvis/companion/`. `android_companion/app/src/main/res/values/jarvis_phone.xml`. `android_companion/app/src/main/res/values-he/jarvis_phone.xml`. `android_companion/tests/DeckMacroCheck.java`. This handoff.
- **Behavior:** Each Mode can save a macro of up to six existing allowlisted actions, in order. The editor can add, move or remove steps. A confirmation lists the order. Existing two-step settings still load. Invalid saved actions fail closed. Each dispatch still uses the authenticated Device Bus, checks current Mode and awaits acknowledgment before the next step.
- **Verification:** `DeckModeCheck`, `DeckMacroCheck`, `git diff --check` and offline `:app:assembleDebug` passed. Gradle used one worker. It packaged the existing unstripped native libraries and reported deprecation notes. Local build location is `android_companion/app/build/outputs/apk/debug/app-debug.apk`.
- **OWNER_ACCEPTANCE_PENDING:** Verify real button editing, cancellation, order, per-Mode isolation, exact partial failure feedback and Device Bus execution from Samsung. Acknowledgment does not prove the physical action occurred. No ADB, installation, device change, shared runtime change, merge or deployment occurred. PRE_LAUNCH remains in force.
