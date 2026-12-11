package com.jarvis.companion;

import android.app.Activity;
import android.app.AlertDialog;
import android.app.TimePickerDialog;
import android.content.Context;
import android.content.SharedPreferences;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.view.Gravity;
import android.view.View;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;

import org.json.JSONArray;
import org.json.JSONObject;

import java.time.LocalDateTime;
import java.time.LocalTime;
import java.time.format.DateTimeFormatter;
import java.time.format.FormatStyle;
import java.util.HashSet;
import java.util.Set;
import java.util.function.Consumer;

final class CommandDeckView {
    private static final String[] ACTIONS = {"calculator", "notepad", "youtube", "steam", "mute", "previous", "play-pause", "next"};
    private static final String[] LABELS = {"Calculator", "Notepad", "YouTube", "Steam", "Mute", "Previous", "Play / pause", "Next"};
    private static final int[] ICONS = {android.R.drawable.ic_menu_sort_by_size, android.R.drawable.ic_menu_edit,
            android.R.drawable.ic_media_play, android.R.drawable.ic_menu_compass, android.R.drawable.ic_lock_silent_mode,
            android.R.drawable.ic_media_previous, android.R.drawable.ic_media_play, android.R.drawable.ic_media_next};

    private final Activity activity;
    private final LinearLayout root;
    private final PhoneApiClient api;
    private final Consumer<DeckMode.Surface> openSurface;
    private final SharedPreferences settings;
    private final TextView status;
    private final TextView outcome;
    private final LinearLayout grid;
    private final LinearLayout media;
    private final TextView mediaTitle;
    private final Button runMacroButton;
    private final Button editMacroButton;
    private final Button editButtons;
    private final Button modeButton;
    private final Button profileButton;
    private final Button viewButton;
    private final Button mixerButton;
    private final Button modeSurface;
    private final TextView modeDetail;
    private final TextView metrics;
    private final TextView[] metricValues = new TextView[4];
    private final Set<String> available = new HashSet<>();
    private boolean busy;
    private boolean refreshing;
    private volatile boolean active;
    private String host = "Checking Windows…";
    private boolean hostReady;
    private JSONObject lastSample;
    private final Runnable poll = this::refresh;
    private final Runnable focusTick = this::renderModeDetails;
    private DeckMode displayedMode;
    private final Runnable scheduleTick = new Runnable() {
        @Override public void run() {
            if (!active) return;
            if (mode() != displayedMode) {
                render();
                scheduleRefresh();
            }
            if (settings.contains("scheduleMode")) root.postDelayed(this, 10_000);
        }
    };

    CommandDeckView(Activity activity, LinearLayout root, PhoneApiClient api,
                    Consumer<DeckMode.Surface> openSurface, Runnable openMixer) {
        this.activity = activity;
        this.root = root;
        this.api = api;
        this.openSurface = openSurface;
        settings = activity.getSharedPreferences("jarvis_deck", Context.MODE_PRIVATE);
        status = line(root, host, 14);
        status.setAccessibilityLiveRegion(TextView.ACCESSIBILITY_LIVE_REGION_POLITE);
        outcome = line(root, "", 13);
        outcome.setVisibility(View.GONE);
        outcome.setAccessibilityLiveRegion(TextView.ACCESSIBILITY_LIVE_REGION_POLITE);
        LinearLayout bar = new LinearLayout(activity);
        root.addView(bar);
        profileButton = control(bar, "Profile", this::chooseProfile);
        modeButton = control(bar, "Mode", this::chooseMode);
        viewButton = control(bar, "View", this::chooseView);
        modeDetail = line(root, "", 14);
        modeDetail.setPadding(dp(4), dp(4), dp(4), dp(8));
        LinearLayout modeOptions = new LinearLayout(activity);
        root.addView(modeOptions);
        control(modeOptions, "Mode settings", this::configureMode);
        DeckPowerControls power = new DeckPowerControls(activity, api, message -> {
            outcome.setVisibility(View.VISIBLE);
            outcome.setText(message);
        }, this::reason);
        modeSurface = control(modeOptions, "", () -> {
            if (monitorOnly()) return;
            DeckMode current = mode();
            if (current == DeckMode.FOCUS) focusTimer();
            else if (current == DeckMode.POWER_SAVING) power.open();
            else if (current.surface != null) this.openSurface.accept(current.surface);
        });
        LinearLayout shortcuts = new LinearLayout(activity);
        root.addView(shortcuts);
        editButtons = control(shortcuts, "Edit buttons", () -> chooseSlot());
        control(shortcuts, "Refresh", this::refresh);
        mixerButton = openMixer == null ? null : control(shortcuts, "Audio Mixer", () -> {
            if (!monitorOnly() && mode().mixer) openMixer.run();
        });
        LinearLayout macros = new LinearLayout(activity);
        root.addView(macros);
        runMacroButton = control(macros, "Run macro", this::reviewMacro);
        editMacroButton = control(macros, "Edit macro", () -> chooseMacroStep(-1));
        grid = new LinearLayout(activity);
        grid.setOrientation(LinearLayout.VERTICAL);
        root.addView(grid);
        metrics = line(root, "Windows metrics unavailable", 13);
        metrics.setPadding(0, dp(12), 0, dp(12));
        LinearLayout strip = new LinearLayout(activity);
        root.addView(strip);
        String[] hardware = {"CPU", "RAM", "GPU", "VRAM"};
        for (int i = 0; i < hardware.length; i++) {
            LinearLayout card = new LinearLayout(activity);
            card.setOrientation(LinearLayout.VERTICAL);
            card.setPadding(dp(8), dp(7), dp(8), dp(8));
            card.setBackground(tileBackground());
            LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(0, -2, 1);
            params.setMargins(dp(3), 0, dp(3), 0);
            strip.addView(card, params);
            line(card, hardware[i], 12);
            metricValues[i] = line(card, "—", 17);
        }
        mediaTitle = line(root, activity.getString(R.string.deck_media_global), 15);
        mediaTitle.setPadding(0, dp(12), 0, 0);
        mediaTitle.setTypeface(Typeface.DEFAULT_BOLD);
        media = new LinearLayout(activity);
        media.setBaselineAligned(false);
        root.addView(media);
        render();
    }

    void refresh() {
        root.removeCallbacks(poll);
        if (refreshing) return;
        refreshing = true;
        new Thread(() -> {
            JSONObject catalog = new JSONObject();
            JSONObject sample = null;
            String connectionFailure = "";
            boolean metricsDenied = false;
            try { catalog = api.commandDeck(null); }
            catch (PhoneApiClient.DeckResponseException error) { connectionFailure = error.reason; }
            catch (Exception error) { connectionFailure = "network"; }
            try { sample = api.monitoring(); }
            catch (PhoneApiClient.DevicePermissionException error) { metricsDenied = true; }
            catch (Exception error) { }
            JSONObject response = catalog;
            JSONObject monitoring = sample;
            String failure = connectionFailure;
            boolean denied = metricsDenied;
            activity.runOnUiThread(() -> {
                refreshing = false;
                if (activity.isFinishing() || activity.isDestroyed()) return;
                available.clear();
                JSONArray actions = response.optJSONArray("actions");
                if (actions != null) for (int i = 0; i < actions.length(); i++) available.add(actions.optString(i));
                String state = response.optString("status");
                hostReady = "ready".equals(state);
                host = hostReady ? activity.getString(R.string.deck_host_ready)
                        : reason(failure.isEmpty() ? response.optString("reason",
                                "locked".equals(state) ? "lockdown" : "worker-disconnected") : failure);
                status.setText(host);
                JSONObject values = monitoring == null ? null : monitoring.optJSONObject("sample");
                boolean fresh = values != null && "fresh".equals(monitoring.optString("status"));
                if (denied) lastSample = null;
                if (values != null) lastSample = values;
                else values = lastSample;
                if (values != null) {
                    double used = values.optDouble("vram_used_mb"), total = values.optDouble("vram_total_mb");
                    String timestamp = localTime(values.optString("sampled_at"), fresh);
                    metrics.setText(activity.getString(fresh ? R.string.deck_metrics_live : R.string.deck_metrics_last)
                            + (timestamp.isEmpty() ? "" : " · " + timestamp));
                    metricValues[0].setText(percent(values.optDouble("cpu")));
                    metricValues[1].setText(percent(values.optDouble("ram")));
                    metricValues[2].setText(percent(values.optDouble("gpu")));
                    metricValues[3].setText(percent(total > 0 ? used * 100 / total : Double.NaN));
                } else {
                    metrics.setText(R.string.deck_metrics_missing);
                    for (TextView value : metricValues) value.setText("—");
                }
                render();
                scheduleRefresh();
            });
        }, "jarvis-deck-read").start();
    }

    private String localTime(String iso, boolean fresh) {
        try {
            java.util.Date time = java.util.Date.from(java.time.Instant.parse(iso));
            String clock = android.text.format.DateFormat.getTimeFormat(activity).format(time);
            return fresh ? clock : android.text.format.DateFormat.getDateFormat(activity).format(time) + " " + clock;
        } catch (java.time.format.DateTimeParseException ignored) {
            return "";
        }
    }

    private String reason(String value) {
        return activity.getString(switch (value) {
            case "not-paired" -> R.string.deck_error_pair;
            case "device-rejected" -> R.string.deck_error_credential;
            case "not-granted" -> R.string.deck_error_grant;
            case "not-configured", "catalog-unsupported", "invalid-worker-response" -> R.string.deck_error_update;
            case "lockdown" -> R.string.deck_error_lockdown;
            case "no-active-console", "desktop-unavailable", "desktop-locked" -> R.string.deck_error_desktop;
            case "worker-disconnected" -> R.string.deck_error_worker;
            case "catalog-timeout" -> R.string.deck_error_timeout;
            case "network" -> R.string.deck_error_network;
            case "rate-limited" -> R.string.deck_error_rate;
            case "expired" -> R.string.deck_error_expired;
            case "unconfirmed" -> R.string.deck_error_unconfirmed;
            case "not-installed-or-unsupported", "launch-failed" -> R.string.deck_error_install;
            default -> R.string.deck_error_action;
        });
    }

    void setActive(boolean active) {
        if (this.active == active) return;
        this.active = active;
        if (active) {
            render();
            scheduleTick.run();
            refresh();
        } else {
            root.removeCallbacks(poll);
            root.removeCallbacks(focusTick);
            root.removeCallbacks(scheduleTick);
        }
    }

    private String percent(double value) {
        return Double.isFinite(value) ? Math.round(value) + "%" : "—";
    }

    private int profile() {
        return settings.getInt("profile", 0);
    }

    private int slot(int index) {
        return settings.getInt("profile-" + profile() + "-slot-" + index, profile() == 0 ? index : 3 - index);
    }

    private void chooseProfile() {
        new AlertDialog.Builder(activity).setTitle("Deck profile")
                .setSingleChoiceItems(new String[]{"Work", "Personal"}, profile(), (dialog, which) -> {
                    settings.edit().putInt("profile", which).apply();
                    dialog.dismiss();
                    render();
                }).show();
    }

    private void chooseMode() {
        DeckMode[] modes = DeckMode.values();
        String[] labels = new String[modes.length];
        for (int i = 0; i < modes.length; i++) {
            labels[i] = modes[i].label + (canActivate(modes[i]) ? "" : " · Unavailable");
        }
        new AlertDialog.Builder(activity).setTitle("Operational mode")
                .setSingleChoiceItems(labels, mode().ordinal(), (dialog, which) -> {
                    dialog.dismiss();
                    DeckMode selected = modes[which];
                    if (!canActivate(selected)) {
                        String reason = selected == DeckMode.MEETING && mixerButton == null
                                ? "Needs the Windows Audio Mixer integration." : selected.detail;
                        new AlertDialog.Builder(activity).setTitle(selected.label).setMessage(reason)
                                .setPositiveButton(android.R.string.ok, null).show();
                        return;
                    }
                    SharedPreferences.Editor edit = settings.edit().putString("operationMode", selected.name());
                    long window = scheduledWindow();
                    if (window != Long.MIN_VALUE) edit.putLong("overrideWindow", window);
                    if (selected != DeckMode.FOCUS) edit.remove("focusUntil");
                    edit.apply();
                    render();
                    scheduleRefresh();
                }).show();
    }

    private DeckMode mode() {
        long window = scheduledWindow();
        if (window != Long.MIN_VALUE && settings.getLong("overrideWindow", Long.MIN_VALUE) != window) {
            DeckMode scheduled = DeckMode.fromStored(settings.getString("scheduleMode", ""));
            if (canActivate(scheduled)) return scheduled;
        }
        DeckMode saved = DeckMode.fromStored(settings.getString("operationMode", DeckMode.GENERAL.name()));
        return canActivate(saved) ? saved : DeckMode.GENERAL;
    }

    private long scheduledWindow() {
        if (!settings.contains("scheduleMode")) return Long.MIN_VALUE;
        return DeckMode.scheduleWindow(LocalDateTime.now(), settings.getInt("scheduleStart", -1),
                settings.getInt("scheduleEnd", -1));
    }

    private boolean canActivate(DeckMode mode) {
        return mode.supported && (mode != DeckMode.MEETING || mixerButton != null);
    }

    private void scheduleRefresh() {
        root.removeCallbacks(poll);
        int seconds = refreshSeconds(mode());
        if (active && seconds > 0) root.postDelayed(poll, seconds * 1000L);
    }

    private int refreshSeconds(DeckMode current) {
        return settings.getInt("mode-" + current.name() + "-refresh", current.refreshSeconds);
    }

    private void configureMode() {
        DeckMode current = mode();
        String prefix = "mode-" + current.name();
        new AlertDialog.Builder(activity).setTitle(current.label + " settings")
                .setItems(new String[]{"Automatic refresh", "Visible shortcuts", "Daily mode schedule",
                        "Reset mode settings"}, (dialog, which) -> {
                    if (which == 0) {
                        int[] seconds = {15, 30, 60, 120, 0};
                        new AlertDialog.Builder(activity).setTitle("Automatic refresh")
                                .setItems(new String[]{"Every 15 seconds", "Every 30 seconds", "Every minute",
                                        "Every two minutes", "Manual refresh only"}, (picker, selected) -> {
                                    settings.edit().putInt(prefix + "-refresh", seconds[selected]).apply();
                                    renderModeDetails();
                                    scheduleRefresh();
                                }).show();
                    } else if (which == 1) {
                        configureShortcuts(current, prefix);
                    } else if (which == 2) {
                        configureSchedule(current);
                    } else {
                        SharedPreferences.Editor edit = settings.edit().remove(prefix + "-refresh");
                        for (String action : ACTIONS) edit.remove(prefix + "-" + action);
                        edit.apply();
                        render();
                        scheduleRefresh();
                    }
                }).show();
    }

    private void configureSchedule(DeckMode target) {
        String summary = target.label + " will become active during the chosen hours whenever Deck is open. "
                + "The prior mode returns after the window. Choosing a mode manually overrides the current window.";
        AlertDialog.Builder dialog = new AlertDialog.Builder(activity).setTitle("Daily mode schedule")
                .setMessage(summary).setNegativeButton(android.R.string.cancel, null)
                .setPositiveButton("Set hours", (confirmation, button) -> pickScheduleStart(target));
        if (settings.contains("scheduleMode")) {
            dialog.setNeutralButton("Remove schedule", (confirmation, button) -> {
                settings.edit().remove("scheduleMode").remove("scheduleStart").remove("scheduleEnd")
                        .remove("overrideWindow").apply();
                root.removeCallbacks(scheduleTick);
                render();
                scheduleRefresh();
            });
        }
        dialog.show();
    }

    private void pickScheduleStart(DeckMode target) {
        int start = settings.getInt("scheduleStart", 9 * 60);
        boolean clock24 = android.text.format.DateFormat.is24HourFormat(activity);
        TimePickerDialog picker = new TimePickerDialog(activity, (view, hour, minute) -> {
            int first = hour * 60 + minute;
            int end = settings.getInt("scheduleEnd", 17 * 60);
            TimePickerDialog finish = new TimePickerDialog(activity, (input, endHour, endMinute) -> {
                int last = endHour * 60 + endMinute;
                if (first == last) {
                    outcome.setText("Choose different start and end times.");
                    outcome.setVisibility(View.VISIBLE);
                    return;
                }
                settings.edit().putString("scheduleMode", target.name()).putInt("scheduleStart", first)
                        .putInt("scheduleEnd", last).remove("overrideWindow").apply();
                root.removeCallbacks(scheduleTick);
                render();
                scheduleRefresh();
                scheduleTick.run();
            }, end / 60, end % 60, clock24);
            finish.setTitle("Schedule end");
            finish.show();
        }, start / 60, start % 60, clock24);
        picker.setTitle("Schedule start");
        picker.show();
    }

    private void configureShortcuts(DeckMode current, String prefix) {
        java.util.ArrayList<Integer> permitted = new java.util.ArrayList<>();
        java.util.ArrayList<String> labels = new java.util.ArrayList<>();
        for (int i = 0; i < ACTIONS.length; i++) {
            if (current.allowsShortcut(ACTIONS[i])) {
                permitted.add(i);
                labels.add(LABELS[i]);
            }
        }
        if (permitted.isEmpty()) {
            new AlertDialog.Builder(activity).setMessage("This mode does not expose Windows shortcuts.")
                    .setPositiveButton(android.R.string.ok, null).show();
            return;
        }
        boolean[] selected = new boolean[permitted.size()];
        for (int i = 0; i < selected.length; i++) selected[i] = showsShortcut(current, permitted.get(i));
        new AlertDialog.Builder(activity).setTitle("Visible shortcuts")
                .setMultiChoiceItems(labels.toArray(new String[0]), selected, (dialog, index, enabled) -> selected[index] = enabled)
                .setNegativeButton(android.R.string.cancel, null)
                .setPositiveButton("Save", (dialog, which) -> {
                    SharedPreferences.Editor edit = settings.edit();
                    for (int i = 0; i < selected.length; i++) {
                        edit.putBoolean(prefix + "-" + ACTIONS[permitted.get(i)], selected[i]);
                    }
                    edit.apply();
                    render();
                }).show();
    }

    private boolean showsShortcut(DeckMode mode, int index) {
        return mode.allowsShortcut(ACTIONS[index]) && settings.getBoolean("mode-" + mode.name() + "-" + ACTIONS[index],
                mode != DeckMode.CUSTOM || mode.shortcuts.contains(ACTIONS[index]));
    }

    private boolean monitorOnly() {
        return settings.getBoolean("monitorMode", false);
    }

    private void chooseView() {
        boolean monitor = monitorOnly();
        new AlertDialog.Builder(activity).setTitle("Deck view")
                .setSingleChoiceItems(new String[]{"Controls", "Monitor"}, monitor ? 1 : 0, (dialog, mode) -> {
                    settings.edit().putBoolean("monitorMode", mode == 1).apply();
                    dialog.dismiss();
                    render();
                }).show();
    }

    private void chooseSlot() {
        String[] slots = new String[4];
        for (int i = 0; i < slots.length; i++) slots[i] = LABELS[slot(i)];
        new AlertDialog.Builder(activity).setTitle("Choose a button").setItems(slots, (dialog, which) ->
                new AlertDialog.Builder(activity).setTitle("Choose its Windows action")
                        .setItems(new String[]{LABELS[0], LABELS[1], LABELS[2], LABELS[3]}, (picker, action) -> {
                            settings.edit().putInt("profile-" + profile() + "-slot-" + which, action).apply();
                            render();
                        }).show()).show();
    }

    private String macroKey() {
        return "profile-" + profile() + "-macro";
    }

    private void chooseMacroStep(int first) {
        String[] choices = LABELS.clone();
        new AlertDialog.Builder(activity).setTitle(first < 0 ? "First macro action" : "Second macro action")
                .setItems(choices, (dialog, action) -> {
                    if (first < 0) chooseMacroStep(action);
                    else settings.edit().putInt(macroKey(), first * ACTIONS.length + action).apply();
                }).setNegativeButton(android.R.string.cancel, null).show();
    }

    private void reviewMacro() {
        if (busy || settings.getBoolean("monitorMode", false)) return;
        int macro = settings.getInt(macroKey(), -1);
        if (macro < 0) {
            chooseMacroStep(-1);
            return;
        }
        int first = macro / ACTIONS.length;
        int second = macro % ACTIONS.length;
        if (!enabled(first) || !enabled(second)) {
            status.setText("A macro action is unavailable. Edit the macro or reconnect to Windows.");
            return;
        }
        new AlertDialog.Builder(activity).setTitle("Run two Windows actions?")
                .setMessage(LABELS[first] + "\n" + LABELS[second])
                .setPositiveButton("Run", (dialog, which) -> execute(first, second))
                .setNegativeButton(android.R.string.cancel, null).show();
    }

    private void render() {
        boolean monitor = monitorOnly();
        DeckMode mode = mode();
        displayedMode = mode;
        profileButton.setText("Profile\n" + (profile() == 0 ? "Work" : "Personal"));
        modeButton.setText("Mode\n" + mode.label);
        viewButton.setText("View\n" + (monitor ? "Monitor" : "Controls"));
        renderModeDetails();
        boolean hasShortcuts = false;
        for (int i = 0; i < ACTIONS.length; i++) hasShortcuts |= showsShortcut(mode, i);
        runMacroButton.setVisibility(!monitor && hasShortcuts ? View.VISIBLE : View.GONE);
        editMacroButton.setVisibility(!monitor && hasShortcuts ? View.VISIBLE : View.GONE);
        editButtons.setVisibility(!monitor && mode == DeckMode.GENERAL ? View.VISIBLE : View.GONE);
        runMacroButton.setEnabled(!busy);
        modeButton.setEnabled(!busy);
        if (mixerButton != null) mixerButton.setVisibility(!monitor && mode.mixer ? View.VISIBLE : View.GONE);
        boolean showGrid = false;
        boolean showMedia = false;
        for (int i = 0; i < 4; i++) showGrid |= showsShortcut(mode, i);
        for (int i = 4; i < ACTIONS.length; i++) showMedia |= showsShortcut(mode, i);
        grid.setVisibility(!monitor && showGrid ? View.VISIBLE : View.GONE);
        showMedia &= !monitor;
        mediaTitle.setVisibility(showMedia ? View.VISIBLE : View.GONE);
        media.setVisibility(showMedia ? View.VISIBLE : View.GONE);
        if (monitor) return;
        grid.removeAllViews();
        line(grid, "Windows shortcuts", 17).setTypeface(Typeface.DEFAULT_BOLD);
        int columns = activity.getResources().getConfiguration().screenWidthDp >= 560 ? 4 : 2;
        LinearLayout row = null;
        Set<Integer> shown = new HashSet<>();
        for (int i = 0; i < 8; i++) {
            int index = i < 4 ? slot(i) : i - 4;
            if (!showsShortcut(mode, index)
                    || (i >= 4 && (mode == DeckMode.GENERAL || shown.contains(index)))) continue;
            if (row == null || row.getChildCount() == columns) {
                row = new LinearLayout(activity);
                row.setBaselineAligned(false);
                grid.addView(row);
            }
            addAction(row, index, true);
            shown.add(index);
        }
        media.removeAllViews();
        for (int i = 4; i < ACTIONS.length; i++) if (showsShortcut(mode, i)) addAction(media, i, false);
    }

    private void renderModeDetails() {
        root.removeCallbacks(focusTick);
        DeckMode current = mode();
        long remaining = settings.getLong("focusUntil", 0L) - System.currentTimeMillis();
        boolean focus = current == DeckMode.FOCUS;
        int secondsBetweenUpdates = refreshSeconds(current);
        String detail = current.detail + "\n" + (secondsBetweenUpdates == 0
                ? "Manual refresh" : "Refresh every " + secondsBetweenUpdates + " seconds");
        if (settings.contains("scheduleMode")) {
            DeckMode target = DeckMode.fromStored(settings.getString("scheduleMode", ""));
            int start = settings.getInt("scheduleStart", 0), end = settings.getInt("scheduleEnd", 0);
            DateTimeFormatter clock = DateTimeFormatter.ofLocalizedTime(FormatStyle.SHORT);
            detail += "\nDaily " + target.label + " · " + LocalTime.of(start / 60, start % 60).format(clock)
                    + "–" + LocalTime.of(end / 60, end % 60).format(clock);
            long window = scheduledWindow();
            if (window != Long.MIN_VALUE && settings.getLong("overrideWindow", Long.MIN_VALUE) == window) {
                detail += " · Overridden";
            }
        }
        if (focus && remaining > 0) {
            long seconds = (remaining + 999) / 1000;
            detail = detail + "\n" + String.format(java.util.Locale.getDefault(), "%d:%02d remaining",
                    seconds / 60, seconds % 60);
            if (active) root.postDelayed(focusTick, 1000);
        } else if (focus && settings.contains("focusUntil")) {
            detail += "\nFocus session finished.";
        }
        modeDetail.setText(detail);
        modeSurface.setVisibility(!monitorOnly() && (focus || current == DeckMode.POWER_SAVING
                || current.surface != null) ? View.VISIBLE : View.GONE);
        if (focus) modeSurface.setText(remaining > 0 ? "Stop timer" : "Start timer");
        else if (current == DeckMode.POWER_SAVING) modeSurface.setText("Windows power plan");
        else if (current.surface != null) modeSurface.setText(current.surface.label);
    }

    private void focusTimer() {
        if (settings.getLong("focusUntil", 0L) > System.currentTimeMillis()) {
            settings.edit().remove("focusUntil").apply();
            renderModeDetails();
            return;
        }
        int[] minutes = {5, 15, 25, 50};
        new AlertDialog.Builder(activity).setTitle("Focus duration")
                .setItems(new String[]{"5 minutes", "15 minutes", "25 minutes", "50 minutes"}, (dialog, which) -> {
                    settings.edit().putLong("focusUntil", System.currentTimeMillis() + minutes[which] * 60_000L).apply();
                    renderModeDetails();
                }).show();
    }

    private void addAction(LinearLayout row, int index, boolean tile) {
        boolean enabled = enabled(index);
        String label = !tile && index == 6 ? "Play" : LABELS[index];
        String disabled = activity.getString(hostReady ? R.string.deck_tile_missing : R.string.deck_tile_disabled);
        Button button = control(row, label + (enabled || !tile ? "" : "\n" + disabled),
                () -> execute(index));
        button.setEnabled(enabled && !busy);
        button.setContentDescription(LABELS[index] + (enabled ? "" : ". " + (hostReady ? disabled : host)));
        button.setTextColor(enabled ? 0xffeef8ff : 0xffa4bac9);
        if (tile) {
            button.setCompoundDrawablesWithIntrinsicBounds(0, ICONS[index], 0, 0);
            button.setMinHeight(dp(88));
        }
    }

    private boolean enabled(int index) {
        return !monitorOnly() && showsShortcut(mode(), index) && available.contains(ACTIONS[index]);
    }

    private void execute(int... steps) {
        if (busy) return;
        for (int index : steps) if (!enabled(index)) return;
        busy = true;
        render();
        outcome.setVisibility(View.VISIBLE);
        outcome.setText(steps.length == 1 ? activity.getString(R.string.deck_action_sending, LABELS[steps[0]])
                : activity.getString(R.string.deck_macro_sending));
        new Thread(() -> {
            String feedback;
            int count = 0;
            try {
                for (int index : steps) {
                    if (!active) throw new IllegalStateException("Deck is closed.");
                    if (monitorOnly() || !showsShortcut(mode(), index)) {
                        throw new IllegalStateException("The current mode no longer allows this action.");
                    }
                    JSONObject reply = api.commandDeck(new JSONObject().put("action", ACTIONS[index]));
                    if (!reply.optBoolean("ok") || !ACTIONS[index].equals(reply.optString("action"))
                            || !"acknowledged".equals(reply.optString("state"))) {
                        throw new PhoneApiClient.DeckResponseException("unconfirmed");
                    }
                    count++;
                }
                feedback = steps.length == 1 ? activity.getString(R.string.deck_action_ack, LABELS[steps[0]])
                        : activity.getString(R.string.deck_macro_ack);
            } catch (PhoneApiClient.DeckResponseException error) {
                feedback = steps.length > 1 ? activity.getString(R.string.deck_macro_partial, count, steps.length,
                        reason(error.reason)) : reason(error.reason);
            } catch (IllegalStateException error) {
                feedback = (steps.length > 1 ? count + " of " + steps.length + " accepted. " : "") + error.getMessage();
            } catch (Exception error) {
                feedback = reason("unconfirmed");
            }
            String message = feedback;
            activity.runOnUiThread(() -> {
                if (activity.isFinishing() || activity.isDestroyed()) return;
                busy = false;
                render();
                outcome.setText(message);
            });
        }, "jarvis-deck-command").start();
    }

    private Button control(LinearLayout row, String label, Runnable action) {
        Button button = new Button(activity);
        button.setAllCaps(false);
        button.setText(label);
        button.setTextColor(0xffeef8ff);
        button.setTextSize(13);
        button.setPadding(dp(5), dp(7), dp(5), dp(7));
        button.setMinHeight(dp(50));
        button.setBackground(tileBackground());
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(0, -2, 1);
        params.setMargins(dp(3), dp(5), dp(3), dp(5));
        row.addView(button, params);
        button.setOnClickListener(view -> action.run());
        return button;
    }

    private GradientDrawable tileBackground() {
        GradientDrawable background = new GradientDrawable();
        background.setColor(0xff162538);
        background.setCornerRadius(dp(12));
        background.setStroke(dp(1), 0xff2b475e);
        return background;
    }

    private TextView line(LinearLayout parent, String label, int size) {
        TextView view = new TextView(activity);
        view.setText(label);
        view.setTextColor(0xffaef0fa);
        view.setTextSize(size);
        view.setGravity(Gravity.START);
        parent.addView(view);
        return view;
    }

    private int dp(int value) {
        return Math.round(value * activity.getResources().getDisplayMetrics().density);
    }
}
