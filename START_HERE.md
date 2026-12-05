# Start JARVIS

## Windows

From the repository root, run the existing setup script on a new workstation. On an already configured workstation, start with the launch command.

```powershell
.\scripts\setup_windows.ps1
.\scripts\run_jarvis.ps1
```

JARVIS serves the tracked Windows interface from `workspace_ui/dist/`. Run `.\scripts\rebuild_workspace.ps1` to check that bundle. The historical React project is archived under `docs/archive/workspace-v25/`.

Run `.\scripts\enable_away_mode.ps1 -StartNow` to register the desktop tray and existing Oracle Device Bus worker under your Windows account. Use an administrator PowerShell opened from that same account if Windows denies the update to an existing task. Add `-RestartWorker` alongside `-StartNow` to apply settings to a worker that is already running. Both tasks start at sign-in, use the existing virtual environment and user credentials, restart after failures, and run on battery. Closing JARVIS intentionally from its tray exits the desktop normally. Use `.\scripts\disable_away_mode.ps1` to disable desktop startup separately.

See `%LOCALAPPDATA%\Jarvis\desktop-startup.log` and `worker-startup.log` for redacted startup and recovery events. The desktop serves its health check at `http://127.0.0.1:8765/api/health`. The worker checks the Oracle handshake and retries after network failures. A logged-out or powered-off PC leaves Oracle available for cloud-supported phone functions.

## Samsung companion

Use the existing Android SDK setup. For a workstation that already has Gradle and the speech artifacts cached, build offline from the repository root.

```powershell
Push-Location android_companion
try { .\gradlew.bat --offline :app:assembleDebug }
finally { Pop-Location }
```

The APK is at `android_companion/app/build/outputs/apk/debug/app-debug.apk`. See the [Samsung voice guide](docs/JARVIS_PHONE_VOICE.md) for speech setup and handset verification.

When checking WhatsApp compose, review the recipient and prepared text on the phone before sending.
