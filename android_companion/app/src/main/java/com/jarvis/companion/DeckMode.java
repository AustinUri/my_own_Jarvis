package com.jarvis.companion;

import java.util.Arrays;
import java.util.Collections;
import java.util.HashSet;
import java.util.Set;
import java.time.LocalDateTime;
import java.time.LocalDate;

/** Local Deck behavior. The Windows worker and Oracle still authorize each action. */
enum DeckMode {
    GENERAL("General", "All current Deck controls.", 30, true, null, true),
    PERSONAL("Personal", "Personal layout and shortcuts.", 30, true, null, true),
    WORK("Work", "Work layout and shortcuts.", 30, true, Surface.BUSINESS, true),
    CONTENT_CREATOR("Content Creator", "Media controls and creator shortcuts.", 30, true, null, true),
    TRADING("Trading", "Trading layout and Windows monitoring.", 15, false, Surface.MONITORING, true),
    GAMING("Gaming", "Steam and hardware readings. Game discovery and FPS need Windows providers.",
            15, true, null, true, "steam"),
    DEVELOPER("Developer", "Open Agent Monitoring. IDE, terminal and project commands need scoped Windows actions.",
            30, false, Surface.MONITORING, true, "notepad"),
    BUSINESS("Business", "Open the paired Business Center. PRE_LAUNCH restrictions still apply.",
            30, false, Surface.BUSINESS, true),
    LEARNING("Learning", "Needs an Android learning workspace with progress access.", 0, false, null, false),
    ENTERTAINMENT("Entertainment", "YouTube and Windows media keys. Opera GX exposes a browser session.",
            30, true, null, true, "youtube", "mute", "previous", "play-pause", "next"),
    SYSTEM("System", "Windows resource readings, Calculator and Notepad. System management needs scoped actions.",
            15, false, Surface.MONITORING, true, "calculator", "notepad"),
    FOCUS("Focus", "Run a local focus timer with Windows shortcuts hidden.",
            0, false, null, true),
    SLEEP("Sleep", "Quiet Deck with explicit Windows display controls.",
            0, false, null, true),
    AWAY("Away", "Open paired device monitoring. Interactive Windows commands are hidden in this mode.",
            60, false, Surface.MONITORING, true),
    MEETING("Meeting", "Audio Mixer for existing endpoints. Meeting, calendar and camera controls need dedicated adapters.",
            60, true, null, true),
    PRESENTATION("Presentation", "Needs authenticated slide and monitor controls.", 0, false, null, false),
    MAINTENANCE("Maintenance", "Open paired diagnostics. Updates and backups need an approved maintenance workflow.",
            60, false, Surface.MONITORING, true),
    RECOVERY("Recovery", "Open the Owner-protected Admin Center. Recovery operations require supported runbooks.",
            60, false, Surface.ADMIN, true),
    PRIVACY("Privacy", "Needs runtime controls for sharing and listening.", 0, false, null, false),
    POWER_SAVING("Power Saving", "Fewer Deck refreshes. Check, apply or restore the Windows power plan.",
            120, false, null, true),
    AGENT_CONTROL("Agent Control", "Open live agent monitoring. Remote agent changes need Owner permissions.",
            30, false, Surface.MONITORING, true),
    LOCKDOWN("Lockdown", "Needs the complete policy, authorized Windows locking and MFA recovery.",
            0, false, null, false),
    CUSTOM("Custom", "Choose the Deck shortcuts and refresh interval. Changes stay on this device.",
            30, true, null, true, "calculator", "notepad");

    enum Surface {
        BUSINESS("Open Business Center"), MONITORING("Open Agent Monitoring"), ADMIN("Open Admin Center");

        final String label;
        Surface(String label) { this.label = label; }
    }

    final String label;
    final String detail;
    final int refreshSeconds;
    final boolean mixer;
    final Surface surface;
    final boolean supported;
    final Set<String> shortcuts;

    DeckMode(String label, String detail, int refreshSeconds, boolean mixer, Surface surface,
            boolean supported, String... shortcuts) {
        this.label = label;
        this.detail = detail;
        this.refreshSeconds = refreshSeconds;
        this.mixer = mixer;
        this.surface = surface;
        this.supported = supported;
        this.shortcuts = Collections.unmodifiableSet(new HashSet<>(Arrays.asList(shortcuts)));
    }

    static DeckMode fromStored(String name) {
        DeckMode mode = definition(name, GENERAL);
        return mode.supported ? mode : GENERAL;
    }

    static DeckMode definition(String name, DeckMode fallback) {
        if (name != null) {
            for (DeckMode mode : values()) {
                if (mode.name().equals(name)) return mode;
            }
        }
        return fallback;
    }

    boolean allowsShortcut(String shortcut) {
        return supported && (this == GENERAL || this == CUSTOM || this == PERSONAL || this == WORK
                || this == CONTENT_CREATOR || this == TRADING || shortcuts.contains(shortcut));
    }

    static long scheduleWindow(LocalDateTime now, int start, int end) {
        if (start < 0 || start >= 1440 || end < 0 || end >= 1440 || start == end) return Long.MIN_VALUE;
        int minute = now.getHour() * 60 + now.getMinute();
        long day = now.toLocalDate().toEpochDay();
        if (start < end) return minute >= start && minute < end ? day : Long.MIN_VALUE;
        if (minute >= start) return day;
        return minute < end ? day - 1 : Long.MIN_VALUE;
    }

    static boolean scheduleExitExpired(LocalDateTime now, long window, int start, int end) {
        if (window == Long.MIN_VALUE || start < 0 || start >= 1440 || end < 0 || end >= 1440) return true;
        return now.isAfter(LocalDate.ofEpochDay(window).plusDays(end < start ? 1 : 0)
                .atStartOfDay().plusMinutes(end + 2L));
    }
}
