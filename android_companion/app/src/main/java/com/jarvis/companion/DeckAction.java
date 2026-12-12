package com.jarvis.companion;

/** The default Deck catalog. Actions without an adapter stay visible as unavailable. */
enum DeckAction {
    YOUTUBE("YouTube"),
    SPOTIFY("Spotify"),
    APP_LIBRARY("App Library"),
    STEAM("Steam"),
    DISCORD("Discord"),
    OPERA("Opera GX"),
    VS_CODE("VS Code"),
    CODEX("Codex"),
    FILES("Files", "Approved Windows folders and browsing are pending."),
    NOTEPAD("Notepad"),
    REMOTE_PC("Remote PC", "The consented live Windows desktop stream is pending."),
    TOUCHPAD("Touchpad", "Requires an authorized Remote PC input session."),
    KEYBOARD("Keyboard", "Requires an authorized Remote PC input session."),
    AUDIO_MIXER("Audio Mixer"),
    SCREENSHOT("Screenshot", "Selected-monitor capture and approval are pending."),
    MONITORING("Monitoring"),
    TASK_MANAGER("Task Manager", "Scoped Windows process controls are pending."),
    AGENTS("Agents"),
    CLIPBOARD("Clipboard", "Scoped cross-device clipboard transfer is pending."),
    FILE_TRANSFER("File Transfer", "Approved file transfer is pending."),
    SLEEP_PC("Sleep PC", "System suspend requires a separate authorized workflow. Use Sleep mode for display power."),
    LOCK_PC("Lock PC", "Confirmation-protected Windows locking from Deck is pending."),
    LOCKDOWN("Lockdown", "The complete Lockdown policy and Owner recovery are pending."),
    ADD_BUTTON("Add Button");

    final String label;
    final String pending;

    DeckAction(String label) { this(label, null); }

    DeckAction(String label, String pending) {
        this.label = label;
        this.pending = pending;
    }
}
