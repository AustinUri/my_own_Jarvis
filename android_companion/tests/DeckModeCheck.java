package com.jarvis.companion;

import java.time.LocalDateTime;

/** Dependency-free check for the Android Deck registry. Run with assertions enabled. */
public final class DeckModeCheck {
    public static void main(String[] args) {
        assert DeckMode.values().length == 23; // Eighteen original modes, four additions and General.
        assert DeckAction.values().length == 24;
        assert DeckAction.APP_LIBRARY.pending == null;
        assert DeckAction.REMOTE_PC.pending != null;
        assert DeckMode.WORK.allowsShortcut("notepad");
        assert DeckMode.PERSONAL.allowsShortcut("youtube");
        assert DeckMode.CONTENT_CREATOR.allowsShortcut("steam");
        assert DeckMode.TRADING.surface == DeckMode.Surface.MONITORING;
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
        LocalDateTime morning = LocalDateTime.of(2026, 12, 11, 7, 30);
        long day = morning.toLocalDate().toEpochDay();
        assert DeckMode.scheduleWindow(morning, 7 * 60, 8 * 60) == day;
        assert DeckMode.scheduleWindow(morning, 8 * 60, 9 * 60) == Long.MIN_VALUE;
        assert DeckMode.scheduleWindow(morning.withHour(22), 22 * 60, 8 * 60) == day;
        assert DeckMode.scheduleWindow(morning, 22 * 60, 8 * 60) == day - 1;
        assert DeckMode.scheduleWindow(morning.withHour(8), 22 * 60, 8 * 60) == Long.MIN_VALUE;
        assert DeckMode.scheduleWindow(morning, 480, 480) == Long.MIN_VALUE;
        assert !DeckMode.scheduleExitExpired(morning.withHour(8).withMinute(1), day, 420, 480);
        assert DeckMode.scheduleExitExpired(morning.withHour(8).withMinute(3), day, 420, 480);
        assert !DeckMode.scheduleExitExpired(morning.withHour(8).withMinute(1), day - 1, 1320, 480);
        System.out.println("Deck registry checks passed.");
    }
}
