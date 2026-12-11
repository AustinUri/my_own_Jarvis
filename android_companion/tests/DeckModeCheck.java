package com.jarvis.companion;

/** Dependency-free check for the Android Deck registry. Run with assertions enabled. */
public final class DeckModeCheck {
    public static void main(String[] args) {
        assert DeckMode.values().length == 19; // Eighteen requested modes plus the existing General workspace.
        assert DeckMode.fromStored("GAMING") == DeckMode.GAMING;
        assert DeckMode.fromStored("LOCKDOWN") == DeckMode.GENERAL;
        assert DeckMode.fromStored("unknown") == DeckMode.GENERAL;
        assert DeckMode.GAMING.allowsShortcut("steam");
        assert !DeckMode.GAMING.allowsShortcut("youtube");
        assert !DeckMode.FOCUS.allowsShortcut("steam");
        assert !DeckMode.SLEEP.allowsShortcut("notepad");
        assert DeckMode.SLEEP.refreshSeconds == 0;
        assert DeckMode.POWER_SAVING.refreshSeconds > DeckMode.GENERAL.refreshSeconds;
        assert DeckMode.CUSTOM.allowsShortcut("youtube");
        assert !DeckMode.PRIVACY.supported;
        assert DeckMode.BUSINESS.surface == DeckMode.Surface.BUSINESS;
        assert DeckMode.RECOVERY.surface == DeckMode.Surface.ADMIN;
        System.out.println("Deck registry checks passed.");
    }
}
