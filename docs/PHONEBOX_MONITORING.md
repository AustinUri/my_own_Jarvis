# PhoneBox-inspired agent monitoring

The existing Windows **System** workspace has a **Refresh monitoring** button. The Android Companion has an **Agent monitoring** screen. It refreshes while open and stores the low-quota alert threshold on the phone. Alerts are shown on that screen for fresh readings.

Windows reads Codex quota events and recent task states from bounded tails of the 12 newest local logs dated within 30 days. Task counts summarize the most recent explicit state in each inspected log over the last 15 minutes. Claude process presence is reported separately. Automatic Claude task status and quota discovery are unavailable. To display an operator reading, transcribe Claude Code `/usage` to the optional local `%LOCALAPPDATA%/Jarvis/claude-usage.json`. The format below uses fictional values. Omit an unknown field or window.

```json
{
  "observed_at": "2026-12-04T12:00:00Z",
  "primary": {
    "used_percent": 82,
    "window_minutes": 300,
    "resets_at": "2026-12-04T15:00:00Z"
  }
}
```

CPU and RAM come from the Windows host. GPU and VRAM come from the existing NVIDIA resource monitor when available. Windows snapshots become stale after 150 seconds. Quota readings become stale at their reported reset or after 15 minutes. No provider credentials, prompts, session IDs or log paths enter the monitoring payload.

### Oracle activation

After an approved deployment, set `JARVIS_MONITOR_PUBLISHER=uri-windows-management` and list authorized paired phone IDs in `JARVIS_MONITOR_READERS` on Oracle. The Windows Device Bus worker publishes when launched with `JARVIS_MONITOR_PUBLISH=1`, using the existing paired management token file or an explicit `JARVIS_MONITOR_TOKEN_FILE` path. Oracle keeps the last sample in memory. Only the paired publisher can update it, only the publisher and paired allowlisted readers can read it, and bootstrap credentials are rejected. The reader uses the existing HTTPS Oracle connection.

To opt in on an existing Windows installation, run `[Environment]::SetEnvironmentVariable('JARVIS_MONITOR_PUBLISH','1','User')` in PowerShell. The scheduled worker reads this Windows user setting on each publishing cycle when its launch environment has no explicit override. Set it to `0` to stop publishing.

Both interfaces show remote instructions and approvals as disabled. Activating them requires a separately verified Owner/Admin identity, explicit action-specific grants and expiring approval bound to the precise action. This implementation has no remote action endpoint.

### Attribution

The monitoring concepts are adapted from [PhoneBox](https://github.com/ersinkoc/phonebox). JARVIS uses its existing Windows, Android and Oracle components.

MIT License

Copyright (c) 2026 Ersin KOÇ

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
