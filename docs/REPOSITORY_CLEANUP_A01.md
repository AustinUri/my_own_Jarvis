# Repository cleanup A01

Checkpoint `b8b5bff`. The local inventory originally under `var/cleanup-a01/` classifies each enumerated path as KEEP, MERGE, DELETE, ARCHIVE, or REVIEW. A01.2 moved that folder to the sibling recovery archive. The inventories include the detached worktree and changed paths from all three stashes. The repository scan records static filename references. The cleanup decisions also checked the Windows launcher, server bundle paths, the Website Factory scaffold, Android build instructions, skill activation, and the restore manifests. A missing static reference by itself was insufficient grounds for removal. [Archive location](REPOSITORY_CLEANUP_A01_2.md)

## Tracked cleanup

- Archived the React/Vite prototype and its original package manifest under [workspace-v25](archive/workspace-v25/). The active Windows bundle remains in `workspace_ui/dist/`. Seven prototype-only npm dependency declarations left the active manifest. The six exact dependencies consumed by the existing Website Factory scaffold remain pinned. No packages were uninstalled.
- Removed three legacy Android wrapper paths whose bytes match scripts already in [build_scripts](archive/build_scripts/). The two unique v29 wrappers are archived there. [Start JARVIS](../START_HERE.md) points at the current Android Gradle project.

## Local cleanup and recovery

- Removed 5,288 checksum-matching files from three disposable restore-check copies and 330 first-party Python bytecode files. The canonical skill packs, divergent files, and acceptance records remain in place.
- Consolidated 75 byte-identical files across eight matching skill folders using NTFS hard links. Claude and Codex retain their existing paths. A deliberate host-specific edit should replace that host's file from an independent copy. In-place edits to a shared inode affect both paths. The existing activator replaces folders using separate copies. The remaining host paths include divergent adaptations and separately retained families.
- The local recovery folder contains a verified Git bundle, the checkpoint source ZIP, `working-preimage.zip` with exact pre-cleanup file hashes, and `scratch-restore-preimage.zip` with a relative-path-to-digest map. Restore from copies of these archives when investigating. The restore drill extracted the original workspace manifest and matched its SHA-256. Private data, installed runtimes, generated deliverables, and the detached worktree were preserved in place. The backup covers the files selected for cleanup and the checkpoint source.

## Verification

Baseline regression had 56 passes and one skip. Post-cleanup regression had 109 passes and one skip, including additional Website Factory coverage. Both offline Android builds passed. The Windows zero-build runtime bundle and JavaScript syntax passed, and the opt-in Qt Chromium test passed separately with GPU fallback warnings. Both cached restores verified 157 indexed definitions and 1,768 pinned files from 22 repositories. The active build dependencies and installed model runtimes still require their existing independent maintenance.
