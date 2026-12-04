# Start JARVIS

## Windows

From the repository root, run the existing setup script on a new workstation. On an already configured workstation, start with the launch command.

```powershell
.\scripts\setup_windows.ps1
.\scripts\run_jarvis.ps1
```

JARVIS serves the tracked Windows interface from `workspace_ui/dist/`. Run `.\scripts\rebuild_workspace.ps1` to check that bundle. The historical React project is archived under `docs/archive/workspace-v25/`.

## Samsung companion

Use the existing Android SDK setup. For a workstation that already has Gradle and the speech artifacts cached, build offline from the repository root.

```powershell
Push-Location android_companion
try { .\gradlew.bat --offline :app:assembleDebug }
finally { Pop-Location }
```

The APK is at `android_companion/app/build/outputs/apk/debug/app-debug.apk`. See the [Samsung voice guide](docs/JARVIS_PHONE_VOICE.md) for speech setup and handset verification.

When checking WhatsApp compose, review the recipient and prepared text on the phone before sending.
