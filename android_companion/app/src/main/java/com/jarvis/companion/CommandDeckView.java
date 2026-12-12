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
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.TextView;

import org.json.JSONArray;
import org.json.JSONObject;

import java.time.LocalDateTime;
import java.time.LocalTime;
import java.time.format.DateTimeFormatter;
import java.time.format.FormatStyle;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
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
    private final DeckModes modes;
    private final DeckAppLibrary appLibrary;
    private final LinearLayout appPins;
    private final Button appLibraryButton;
    private final Button remotePcButton;
    private final Button gamingSteam;
    private final Button gamingDiscord;
    private final Button gamingMonitoring;
    private final TextView status;
    private final TextView outcome;
    private final LinearLayout grid;
    private final LinearLayout media;
    private final TextView mediaTitle;
    private final Button runMacroButton;
    private final Button editMacroButton;
    private final Button editButtons;
    private final Button modeButton;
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
    private volatile long deckSession;
    private String host = "Checking Windows…";
    private boolean hostReady;
    private JSONObject lastSample;
    private final Runnable poll = this::refresh;
    private final Runnable focusTick = this::renderModeDetails;
    private String displayedMode;
    private final Runnable scheduleTick = new Runnable() {
        @Override public void run() {
            if (!active) return;
            if (!selection().id().equals(displayedMode)) {
                render();
                scheduleRefresh();
            }
            runScheduledTransition();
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
        modes = new DeckModes(settings);
        status = line(root, host, 14);
        status.setAccessibilityLiveRegion(TextView.ACCESSIBILITY_LIVE_REGION_POLITE);
        outcome = line(root, "", 13);
        outcome.setVisibility(View.GONE);
        outcome.setAccessibilityLiveRegion(TextView.ACCESSIBILITY_LIVE_REGION_POLITE);
        LinearLayout bar = new LinearLayout(activity);
        root.addView(bar);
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
            else if (current == DeckMode.SLEEP) displayControls();
            else if (current.surface != null) this.openSurface.accept(current.surface);
        });
        LinearLayout shortcuts = new LinearLayout(activity);
        root.addView(shortcuts);
        editButtons = control(shortcuts, "Edit buttons", () -> chooseSlot());
        control(shortcuts, "Refresh", this::refresh);
        mixerButton = openMixer == null ? null : control(shortcuts, "Audio Mixer", () -> {
            if (!monitorOnly() && mode().mixer) openMixer.run();
        });
        appLibrary = new DeckAppLibrary(activity, api, modes, settings,
                this::allowsApps, this::render, this::showOutcome, this::runCatalogAction);
        LinearLayout library = new LinearLayout(activity);
        root.addView(library);
        appLibraryButton = control(library, "App Library", appLibrary::show);
        control(library, "Actions", appLibrary::showDefaults);
        remotePcButton = control(library, "Remote PC", () -> runCatalogAction(DeckAction.REMOTE_PC));
        LinearLayout gaming = new LinearLayout(activity);
        root.addView(gaming);
        gamingSteam = control(gaming, "Installed Steam games", appLibrary::showGames);
        gamingDiscord = control(gaming, "Discord", () -> runCatalogAction(DeckAction.DISCORD));
        gamingMonitoring = control(gaming, "Monitoring", () -> runCatalogAction(DeckAction.MONITORING));
        appPins = new LinearLayout(activity);
        appPins.setOrientation(LinearLayout.VERTICAL);
        root.addView(appPins);
        LinearLayout macros = new LinearLayout(activity);
        root.addView(macros);
        runMacroButton = control(macros, activity.getString(R.string.deck_macro_run), this::reviewMacro);
        editMacroButton = control(macros, activity.getString(R.string.deck_macro_edit), this::editMacro);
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
            case "display-request-failed" -> R.string.deck_error_display_request;
            case "not-installed-or-unsupported", "launch-failed" -> R.string.deck_error_install;
            case "deck-closed" -> R.string.deck_error_closed;
            case "mode-changed" -> R.string.deck_error_mode_changed;
            default -> R.string.deck_error_action;
        });
    }

    void setActive(boolean active) {
        if (this.active == active) return;
        if (!active) deckSession++;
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

    private int slot(int index) {
        return modes.slot(selection(), index);
    }

    private void chooseMode() {
        List<DeckModes.Mode> choices = modes.list();
        String[] labels = new String[choices.size()];
        for (int i = 0; i < labels.length; i++) {
            DeckModes.Mode choice = choices.get(i);
            labels[i] = choice.label() + (canActivate(choice.behavior()) ? "" : " · Limited");
        }
        new AlertDialog.Builder(activity).setTitle("Mode")
                .setSingleChoiceItems(labels, choices.indexOf(selection()), (dialog, which) -> {
                    dialog.dismiss();
                    DeckModes.Mode selected = choices.get(which);
                    if (!canActivate(selected.behavior())) {
                        new AlertDialog.Builder(activity).setTitle(selected.label()).setMessage(selected.behavior().detail)
                                .setPositiveButton("Use limited mode", (notice, button) -> selectMode(selected))
                                .setNegativeButton(android.R.string.cancel, null).show();
                    } else selectMode(selected);
                }).setNeutralButton("New mode", (dialog, which) -> editModeName(null, false))
                .setPositiveButton("Manage active", (dialog, which) -> manageMode()).show();
    }

    private void manageMode() {
        DeckModes.Mode current = selection();
        AlertDialog.Builder builder = new AlertDialog.Builder(activity).setTitle(current.label());
        List<String> labels = new ArrayList<>(List.of("Rename", "Duplicate"));
        List<Runnable> actions = new ArrayList<>(List.of(() -> editModeName(current, false),
                () -> editModeName(current, true)));
        if (current.id().startsWith("custom-")) {
            labels.add("Delete mode");
            actions.add(() -> new AlertDialog.Builder(activity).setTitle("Delete " + current.label() + "?")
                    .setMessage("This removes the custom mode, its layout and any schedule that selects it.")
                    .setNegativeButton(android.R.string.cancel, null).setPositiveButton("Delete", (dialog, which) -> {
                        if (current.id().equals(settings.getString("scheduleMode", ""))
                                && settings.contains("schedulePendingExit")) {
                            showOutcome("Finish this mode’s scheduled exit before deleting it.");
                            return;
                        }
                        modes.delete(current);
                        render();
                        scheduleRefresh();
                    }).show());
        }
        builder.setItems(labels.toArray(new String[0]), (dialog, which) -> actions.get(which).run()).show();
    }

    private void editModeName(DeckModes.Mode current, boolean duplicate) {
        EditText input = new EditText(activity);
        input.setSingleLine();
        input.setHint("Mode name");
        if (current != null && !duplicate) input.setText(current.label());
        AlertDialog dialog = new AlertDialog.Builder(activity)
                .setTitle(current == null ? "New mode" : duplicate ? "Duplicate mode" : "Rename mode")
                .setView(input).setNegativeButton(android.R.string.cancel, null).setPositiveButton("Save", null).show();
        dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(view -> {
            if (!modes.save(input.getText().toString(), current, duplicate)) {
                input.setError("Enter a unique name with 1–40 characters.");
                return;
            }
            dialog.dismiss();
            render();
            if (current == null || duplicate) chooseMode();
        });
    }

    private void selectMode(DeckModes.Mode selected) {
        if (busy) return;
        DeckModes.Mode current = selection();
        List<String> commands = new ArrayList<>();
        if (!monitorOnly() && !selected.id().equals(current.id())) {
            String exit = transitionAction(current, "exit");
            String enter = transitionAction(selected, "enter");
            if (!exit.isEmpty()) commands.add(exit);
            if (!enter.isEmpty()) commands.add(enter);
        }
        if (commands.isEmpty()) {
            persistMode(selected);
            if (monitorOnly() && (!transitionAction(current, "exit").isEmpty()
                    || !transitionAction(selected, "enter").isEmpty()))
                showOutcome("Monitor view changed the layout. Switch to Controls to run Windows actions.");
            return;
        }
        StringBuilder summary = new StringBuilder();
        for (String command : commands) summary.append(actionLabel(command)).append('\n');
        AlertDialog.Builder confirmation = new AlertDialog.Builder(activity).setTitle("Switch to " + selected.label() + "?")
                .setMessage(summary.toString())
                .setNegativeButton(android.R.string.cancel, null)
                .setPositiveButton("Run and switch", (dialog, which) -> runModeActions(commands, selected, () -> {
                    if (commands.contains(settings.getString("schedulePendingExit", "")))
                        settings.edit().remove("schedulePendingExit").apply();
                }));
        if (!commands.contains("display-off"))
            confirmation.setNeutralButton("Switch layout only", (dialog, which) -> persistMode(selected));
        confirmation.show();
    }

    private void persistMode(DeckModes.Mode selected) {
        SharedPreferences.Editor edit = settings.edit().putString("operationMode", selected.id());
        long window = scheduledWindow();
        if (window != Long.MIN_VALUE) edit.putLong("overrideWindow", window);
        edit.apply();
        render();
        scheduleRefresh();
    }

    private DeckModes.Mode selection() {
        long window = scheduledWindow();
        if (window != Long.MIN_VALUE && settings.getLong("overrideWindow", Long.MIN_VALUE) != window) {
            return modes.get(settings.getString("scheduleMode", ""));
        }
        return modes.get(settings.getString("operationMode", "GENERAL"));
    }

    private DeckMode mode() {
        return selection().behavior();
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
        return settings.getInt(DeckModes.key(selection().id(), "refresh"), current.refreshSeconds);
    }

    private void configureMode() {
        DeckMode current = mode();
        DeckModes.Mode selectedMode = selection();
        String prefix = DeckModes.key(selectedMode.id(), "");
        new AlertDialog.Builder(activity).setTitle(selectedMode.label() + " settings")
                .setItems(new String[]{"Automatic refresh", "Visible shortcuts", "Daily mode schedule",
                        "Entry action", "Exit action", "Grid layout", "Reset mode settings"}, (dialog, which) -> {
                    if (which == 0) {
                        int[] seconds = {15, 30, 60, 120, 0};
                        new AlertDialog.Builder(activity).setTitle("Automatic refresh")
                                .setItems(new String[]{"Every 15 seconds", "Every 30 seconds", "Every minute",
                                        "Every two minutes", "Manual refresh only"}, (picker, selected) -> {
                                    settings.edit().putInt(prefix + "refresh", seconds[selected]).apply();
                                    renderModeDetails();
                                    scheduleRefresh();
                                }).show();
                    } else if (which == 1) {
                        configureShortcuts(current, prefix);
                    } else if (which == 2) {
                        configureSchedule(selectedMode);
                    } else if (which == 3 || which == 4) {
                        configureTransition(selectedMode, which == 3 ? "enter" : "exit");
                    } else if (which == 5) {
                        new AlertDialog.Builder(activity).setTitle("Grid layout")
                                .setItems(new String[]{"Adaptive", "Two columns", "Single column"}, (picker, selected) -> {
                                    settings.edit().putInt(prefix + "columns", selected == 0 ? 0 : selected == 1 ? 2 : 1).apply();
                                    render();
                                }).show();
                    } else {
                        SharedPreferences.Editor edit = settings.edit().remove(prefix + "refresh")
                                .remove(prefix + "enter").remove(prefix + "exit").remove(prefix + "columns");
                        for (String action : ACTIONS) edit.remove(prefix + "" + action);
                        edit.apply();
                        render();
                        scheduleRefresh();
                    }
                }).show();
    }

    private List<String> transitionOptions(DeckModes.Mode mode, String phase) {
        List<String> commands = new ArrayList<>();
        commands.add("");
        if (mode.behavior() == DeckMode.SLEEP) {
            commands.add("enter".equals(phase) ? "display-off" : "display-on");
        } else {
            for (int i = 0; i < 4; i++) {
                if (mode.behavior().allowsShortcut(ACTIONS[i])) commands.add(ACTIONS[i]);
            }
        }
        return commands;
    }

    private String transitionAction(DeckModes.Mode mode, String phase) {
        String action = settings.getString(DeckModes.key(mode.id(), phase), "");
        return transitionOptions(mode, phase).contains(action) ? action : "";
    }

    private void configureTransition(DeckModes.Mode mode, String phase) {
        List<String> actions = transitionOptions(mode, phase);
        String[] labels = new String[actions.size()];
        for (int i = 0; i < labels.length; i++) labels[i] = actionLabel(actions.get(i));
        new AlertDialog.Builder(activity).setTitle("enter".equals(phase) ? "Entry action" : "Exit action")
                .setSingleChoiceItems(labels, actions.indexOf(transitionAction(mode, phase)), (dialog, which) -> {
                    settings.edit().putString(DeckModes.key(mode.id(), phase), actions.get(which)).apply();
                    dialog.dismiss();
                    renderModeDetails();
                }).setNegativeButton(android.R.string.cancel, null).show();
    }

    private String actionLabel(String action) {
        if ("display-off".equals(action)) return "Turn off Windows displays";
        if ("display-on".equals(action)) return "Wake Windows displays";
        for (int i = 0; i < 4; i++) if (ACTIONS[i].equals(action)) return "Open " + LABELS[i];
        return "No Windows action";
    }

    private void displayControls() {
        if (!available.contains("display-off") || !available.contains("display-on")) {
            showOutcome("Display controls need the updated Oracle Deck service and an unlocked Windows worker.");
            return;
        }
        new AlertDialog.Builder(activity).setTitle("Windows displays")
                .setMessage("Your Windows sleep settings still apply. Move the mouse or use the keyboard to wake the displays locally.")
                .setNeutralButton("Wake displays", (dialog, which) -> runModeActions(List.of("display-on"), null))
                .setPositiveButton("Turn displays off", (dialog, which) -> runModeActions(List.of("display-off"), null))
                .setNegativeButton(android.R.string.cancel, null).show();
    }

    private void showOutcome(String message) {
        outcome.setVisibility(View.VISIBLE);
        outcome.setText(message);
    }

    private void runModeActions(List<String> commands, DeckModes.Mode selected) {
        runModeActions(commands, selected, null);
    }

    private void runModeActions(List<String> commands, DeckModes.Mode selected, Runnable onAccepted) {
        if (busy || !active || monitorOnly()) return;
        for (String action : commands) {
            if (!available.contains(action)) {
                showOutcome(actionLabel(action) + " is unavailable. Refresh Deck or choose a layout-only switch.");
                return;
            }
        }
        busy = true;
        render();
        showOutcome("Waiting for Windows…");
        new Thread(() -> {
            int completed = 0;
            String message;
            try {
                for (String action : commands) {
                    if (!active || monitorOnly()) throw new PhoneApiClient.DeckResponseException("unconfirmed");
                    JSONObject reply = api.commandDeck(new JSONObject().put("action", action));
                    if (!reply.optBoolean("ok") || !action.equals(reply.optString("action"))
                            || !"acknowledged".equals(reply.optString("state"))) {
                        throw new PhoneApiClient.DeckResponseException("unconfirmed");
                    }
                    completed++;
                }
                message = commands.stream().anyMatch(action -> action.startsWith("display-"))
                        ? "Windows accepted the display request." : "Windows accepted the mode actions.";
            } catch (PhoneApiClient.DeckResponseException failure) {
                message = completed + " of " + commands.size() + " accepted. " + reason(failure.reason);
            } catch (Exception failure) {
                message = completed + " of " + commands.size() + " accepted. " + reason("unconfirmed");
            }
            int count = completed;
            String result = message;
            activity.runOnUiThread(() -> {
                if (activity.isFinishing() || activity.isDestroyed()) return;
                busy = false;
                if (count == commands.size() && onAccepted != null) onAccepted.run();
                if (count == commands.size() && selected != null) persistMode(selected);
                else render();
                showOutcome(result);
            });
        }, "jarvis-deck-transition").start();
    }

    private void configureSchedule(DeckModes.Mode target) {
        if (settings.contains("schedulePendingExit")) {
            showOutcome("Finish the current scheduled exit before editing or removing its schedule.");
            return;
        }
        String summary = target.label() + " will become active during the chosen hours whenever Deck is open. "
                + "The prior mode returns after the window. You can authorize the listed Windows actions after choosing hours. "
                + "Choosing a mode manually overrides the current window.";
        AlertDialog.Builder dialog = new AlertDialog.Builder(activity).setTitle("Daily mode schedule")
                .setMessage(summary).setNegativeButton(android.R.string.cancel, null)
                .setPositiveButton("Set hours", (confirmation, button) -> pickScheduleStart(target));
        if (settings.contains("scheduleMode")) {
            dialog.setNeutralButton("Remove schedule", (confirmation, button) -> {
                settings.edit().remove("scheduleMode").remove("scheduleStart").remove("scheduleEnd")
                        .remove("overrideWindow").remove("scheduleEntryAction").remove("scheduleExitAction")
                        .remove("scheduleAttempt").apply();
                root.removeCallbacks(scheduleTick);
                render();
                scheduleRefresh();
            });
        }
        dialog.show();
    }

    private void pickScheduleStart(DeckModes.Mode target) {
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
                String entry = transitionAction(target, "enter"), exit = transitionAction(target, "exit");
                if (entry.isEmpty() && exit.isEmpty()) saveSchedule(target, first, last, "", "");
                else new AlertDialog.Builder(activity).setTitle("Authorize scheduled Windows actions?")
                        .setMessage("Runs only while Deck is open in Controls view on the paired PC.\n"
                                + "Entry: " + actionLabel(entry) + "\nExit: " + actionLabel(exit))
                        .setNegativeButton(android.R.string.cancel, null)
                        .setNeutralButton("Layout only", (dialog, button) -> saveSchedule(target, first, last, "", ""))
                        .setPositiveButton("Authorize schedule",
                                (dialog, button) -> saveSchedule(target, first, last, entry, exit)).show();
            }, end / 60, end % 60, clock24);
            finish.setTitle("Schedule end");
            finish.show();
        }, start / 60, start % 60, clock24);
        picker.setTitle("Schedule start");
        picker.show();
    }

    private void saveSchedule(DeckModes.Mode target, int start, int end, String entry, String exit) {
        settings.edit().putString("scheduleMode", target.id()).putInt("scheduleStart", start)
                .putInt("scheduleEnd", end).putString("scheduleEntryAction", entry)
                .putString("scheduleExitAction", exit).remove("overrideWindow").remove("scheduleAttempt").apply();
        root.removeCallbacks(scheduleTick);
        render();
        scheduleRefresh();
        scheduleTick.run();
    }

    private void runScheduledTransition() {
        if (busy || monitorOnly() || !settings.contains("scheduleMode")) return;
        long window = scheduledWindow();
        long attempted = settings.getLong("scheduleAttempt", Long.MIN_VALUE);
        boolean windowActive = window != Long.MIN_VALUE
                && settings.getLong("overrideWindow", Long.MIN_VALUE) != window;
        String pending = settings.getString("schedulePendingExit", "");
        if (!pending.isEmpty() && (!windowActive || attempted != window)) {
            int start = settings.getInt("scheduleStart", -1);
            int end = settings.getInt("scheduleEnd", -1);
            if (DeckMode.scheduleExitExpired(LocalDateTime.now(), attempted, start, end)) {
                settings.edit().remove("schedulePendingExit").apply();
                showOutcome("Scheduled exit expired. Run " + actionLabel(pending) + " manually if needed.");
                return;
            }
            if (!available.contains(pending)) {
                if (!refreshing) refresh();
                return;
            }
            if (!settings.edit().remove("schedulePendingExit").commit()) {
                showOutcome("Could not save the scheduled exit. No Windows action was sent.");
                return;
            }
            runModeActions(List.of(pending), null, null);
            return;
        }
        if (!windowActive || attempted == window) return;
        DeckModes.Mode target = modes.get(settings.getString("scheduleMode", ""));
        String entry = settings.getString("scheduleEntryAction", "");
        String exit = settings.getString("scheduleExitAction", "");
        if (entry.isEmpty() && exit.isEmpty()) return;
        if ((!entry.isEmpty() && !entry.equals(transitionAction(target, "enter")))
                || (!exit.isEmpty() && !exit.equals(transitionAction(target, "exit")))) {
            showOutcome("Scheduled Windows actions changed. Authorize the schedule again in Mode settings.");
            return;
        }
        if ((!entry.isEmpty() && !available.contains(entry)) || (!exit.isEmpty() && !available.contains(exit))) {
            showOutcome("Scheduled Windows action unavailable. Waiting for the paired Windows worker.");
            if (!refreshing) refresh();
            return;
        }
        SharedPreferences.Editor receipt = settings.edit().putLong("scheduleAttempt", window);
        // A lost display-off receipt can still leave a monitor dark.
        if (!exit.isEmpty() && (entry.isEmpty() || "display-on".equals(exit))) receipt.putString("schedulePendingExit", exit);
        if (!receipt.commit()) {
            showOutcome("Could not save the schedule receipt. No Windows action was sent.");
            return;
        }
        if (!entry.isEmpty()) runModeActions(List.of(entry), null, () -> {
            if (!exit.isEmpty()) settings.edit().putString("schedulePendingExit", exit).apply();
        });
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
                        edit.putBoolean(prefix + ACTIONS[permitted.get(i)], selected[i]);
                    }
                    edit.apply();
                    render();
                }).show();
    }

    private boolean showsShortcut(DeckMode mode, int index) {
        return mode.allowsShortcut(ACTIONS[index]) && settings.getBoolean(DeckModes.key(selection().id(), ACTIONS[index]),
                mode != DeckMode.CUSTOM || mode.shortcuts.contains(ACTIONS[index]));
    }

    private boolean monitorOnly() {
        return settings.getBoolean("monitorMode", false);
    }

    private boolean allowsApps() {
        if (!active || monitorOnly()) return false;
        return switch (mode()) {
            case FOCUS, SLEEP, AWAY, LOCKDOWN, PRIVACY -> false;
            default -> mode().supported;
        };
    }

    private void runCatalogAction(DeckAction action) {
        if (monitorOnly()) return;
        if (action.pending != null) {
            new AlertDialog.Builder(activity).setTitle(action.label + " · Unavailable")
                    .setMessage(action.pending).setPositiveButton(android.R.string.ok, null).show();
            return;
        }
        switch (action) {
            case APP_LIBRARY -> appLibrary.show();
            case AUDIO_MIXER -> {
                if (mixerButton != null && mode().mixer) mixerButton.performClick();
                else showOutcome("The Audio Mixer is unavailable in this mode.");
            }
            case MONITORING, AGENTS -> openSurface.accept(DeckMode.Surface.MONITORING);
            case ADD_BUTTON -> appLibrary.show();
            case YOUTUBE, STEAM, NOTEPAD -> {
                int index = action == DeckAction.YOUTUBE ? 2 : action == DeckAction.STEAM ? 3 : 1;
                if (enabled(index)) execute(index);
                else if (allowsApps() && action != DeckAction.YOUTUBE)
                    appLibrary.launchNamed(action == DeckAction.STEAM ? "Steam" : "Notepad");
                else showOutcome(action.label + " is unavailable in this mode or on the paired Windows host.");
            }
            case SPOTIFY, DISCORD, OPERA, VS_CODE, CODEX -> {
                if (!allowsApps()) {
                    showOutcome("This mode limits Windows application launches.");
                    return;
                }
                switch (action) {
                    case SPOTIFY -> appLibrary.launchNamed("Spotify");
                    case DISCORD -> appLibrary.launchNamed("Discord");
                    case OPERA -> appLibrary.launchNamed("Opera GX");
                    case VS_CODE -> appLibrary.launchNamed("Visual Studio Code", "VS Code");
                    case CODEX -> appLibrary.launchNamed("Codex");
                    default -> { }
                }
            }
            default -> { }
        }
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
                            settings.edit().putInt(DeckModes.key(selection().id(), "slot-" + which), action).apply();
                            render();
                        }).show()).show();
    }

    private void editMacro() {
        if (busy || monitorOnly()) return;
        String id = selection().id();
        String key = DeckModes.key(id, "macro");
        List<Integer> steps = new ArrayList<>();
        for (int action : DeckMacro.decode(settings.getAll().get(key), ACTIONS)) steps.add(action);
        List<Integer> allowed = new ArrayList<>();
        DeckMode mode = mode();
        for (int action = 0; action < ACTIONS.length; action++) {
            if (showsShortcut(mode, action)) allowed.add(action);
        }
        showMacroEditor(key, steps, allowed);
    }

    private void showMacroEditor(String key, List<Integer> steps, List<Integer> allowed) {
        String[] names = new String[steps.size()];
        for (int i = 0; i < steps.size(); i++) names[i] = (i + 1) + ". " + LABELS[steps.get(i)];
        AlertDialog.Builder editor = new AlertDialog.Builder(activity)
                .setTitle(activity.getString(R.string.deck_macro_editor_title, steps.size(), DeckMacro.MAX_STEPS))
                .setItems(names, (dialog, index) -> editMacroAction(key, steps, allowed, index))
                .setPositiveButton(R.string.deck_macro_save, (dialog, which) ->
                        settings.edit().putString(key, DeckMacro.encode(steps, ACTIONS)).apply())
                .setNegativeButton(android.R.string.cancel, null);
        if (steps.size() < DeckMacro.MAX_STEPS && !allowed.isEmpty()) {
            editor.setNeutralButton(R.string.deck_macro_add_action, (dialog, which) -> {
                String[] labels = allowed.stream().map(action -> LABELS[action]).toArray(String[]::new);
                new AlertDialog.Builder(activity).setTitle(R.string.deck_macro_choose_action)
                        .setItems(labels, (picker, action) -> {
                            steps.add(allowed.get(action));
                            showMacroEditor(key, steps, allowed);
                        }).setNegativeButton(android.R.string.cancel, (picker, ignored) ->
                                showMacroEditor(key, steps, allowed)).show();
            });
        }
        editor.show();
    }

    private void editMacroAction(String key, List<Integer> steps, List<Integer> allowed, int index) {
        List<String> choices = new ArrayList<>();
        List<Runnable> changes = new ArrayList<>();
        if (index > 0) {
            choices.add(activity.getString(R.string.deck_macro_move_earlier));
            changes.add(() -> java.util.Collections.swap(steps, index, index - 1));
        }
        if (index + 1 < steps.size()) {
            choices.add(activity.getString(R.string.deck_macro_move_later));
            changes.add(() -> java.util.Collections.swap(steps, index, index + 1));
        }
        choices.add(activity.getString(R.string.deck_macro_remove_action));
        changes.add(() -> steps.remove(index));
        new AlertDialog.Builder(activity).setTitle(LABELS[steps.get(index)])
                .setItems(choices.toArray(new String[0]), (dialog, choice) -> {
                    changes.get(choice).run();
                    showMacroEditor(key, steps, allowed);
                }).setNegativeButton(android.R.string.cancel, (dialog, which) ->
                        showMacroEditor(key, steps, allowed)).show();
    }

    private void reviewMacro() {
        if (busy || monitorOnly()) return;
        String id = selection().id();
        int[] steps = DeckMacro.decode(settings.getAll().get(DeckModes.key(id, "macro")), ACTIONS);
        if (steps.length == 0) {
            editMacro();
            return;
        }
        StringBuilder review = new StringBuilder();
        for (int index : steps) {
            if (!enabled(index)) {
                status.setText(activity.getString(R.string.deck_macro_action_unavailable, LABELS[index]));
                return;
            }
            if (review.length() > 0) review.append('\n');
            review.append(LABELS[index]);
        }
        new AlertDialog.Builder(activity).setTitle(R.string.deck_macro_confirm)
                .setMessage(review)
                .setPositiveButton(R.string.deck_macro_execute, (dialog, which) -> {
                    if (id.equals(selection().id())) execute(steps);
                    else status.setText(R.string.deck_macro_review_again);
                }).setNegativeButton(android.R.string.cancel, null).show();
    }

    private void render() {
        boolean monitor = monitorOnly();
        DeckMode mode = mode();
        displayedMode = selection().id();
        modeButton.setText("Mode\n" + selection().label());
        viewButton.setText("View\n" + (monitor ? "Monitor" : "Controls"));
        renderModeDetails();
        boolean hasShortcuts = false;
        for (int i = 0; i < ACTIONS.length; i++) hasShortcuts |= showsShortcut(mode, i);
        runMacroButton.setVisibility(!monitor && hasShortcuts ? View.VISIBLE : View.GONE);
        editMacroButton.setVisibility(!monitor && hasShortcuts ? View.VISIBLE : View.GONE);
        editButtons.setVisibility(!monitor && hasShortcuts ? View.VISIBLE : View.GONE);
        runMacroButton.setEnabled(!busy);
        editMacroButton.setEnabled(!busy);
        modeButton.setEnabled(!busy);
        appLibraryButton.setVisibility(monitor ? View.GONE : View.VISIBLE);
        remotePcButton.setVisibility(allowsApps() ? View.VISIBLE : View.GONE);
        gamingSteam.setVisibility(!monitor && mode == DeckMode.GAMING ? View.VISIBLE : View.GONE);
        gamingDiscord.setVisibility(!monitor && mode == DeckMode.GAMING ? View.VISIBLE : View.GONE);
        gamingMonitoring.setVisibility(!monitor && mode == DeckMode.GAMING ? View.VISIBLE : View.GONE);
        ((View) appLibraryButton.getParent()).setVisibility(monitor ? View.GONE : View.VISIBLE);
        appPins.setVisibility(monitor ? View.GONE : View.VISIBLE);
        if (!monitor) appLibrary.renderPins(appPins, selection().id());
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
        int columns = settings.getInt(DeckModes.key(selection().id(), "columns"), 0);
        if (columns == 0) columns = activity.getResources().getConfiguration().screenWidthDp >= 560 ? 4 : 2;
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
        String focusKey = DeckModes.key(selection().id(), "focusUntil");
        long remaining = settings.getLong(focusKey, 0L) - System.currentTimeMillis();
        boolean focus = current == DeckMode.FOCUS;
        int secondsBetweenUpdates = refreshSeconds(current);
        String detail = current.detail + "\n" + (secondsBetweenUpdates == 0
                ? "Manual refresh" : "Refresh every " + secondsBetweenUpdates + " seconds");
        if (settings.contains("scheduleMode")) {
            DeckModes.Mode target = modes.get(settings.getString("scheduleMode", ""));
            int start = settings.getInt("scheduleStart", 0), end = settings.getInt("scheduleEnd", 0);
            DateTimeFormatter clock = DateTimeFormatter.ofLocalizedTime(FormatStyle.SHORT);
            detail += "\nDaily " + target.label() + " · " + LocalTime.of(start / 60, start % 60).format(clock)
                    + "–" + LocalTime.of(end / 60, end % 60).format(clock);
            long window = scheduledWindow();
            if (window != Long.MIN_VALUE && settings.getLong("overrideWindow", Long.MIN_VALUE) == window) {
                detail += " · Overridden";
            }
            if (!settings.getString("scheduleEntryAction", "").isEmpty()
                    || !settings.getString("scheduleExitAction", "").isEmpty()) {
                detail += "\nWindows actions authorized · Controls view only";
            }
        }
        if (focus && remaining > 0) {
            long seconds = (remaining + 999) / 1000;
            detail = detail + "\n" + String.format(java.util.Locale.getDefault(), "%d:%02d remaining",
                    seconds / 60, seconds % 60);
            if (active) root.postDelayed(focusTick, 1000);
        } else if (focus && settings.contains(focusKey)) {
            detail += "\nFocus session finished.";
        }
        modeDetail.setText(detail);
        modeSurface.setVisibility(!monitorOnly() && (focus || current == DeckMode.POWER_SAVING || current == DeckMode.SLEEP
                || current.surface != null) ? View.VISIBLE : View.GONE);
        if (focus) modeSurface.setText(remaining > 0 ? "Stop timer" : "Start timer");
        else if (current == DeckMode.POWER_SAVING) modeSurface.setText("Windows power plan");
        else if (current == DeckMode.SLEEP) modeSurface.setText("Windows displays");
        else if (current.surface != null) modeSurface.setText(current.surface.label);
    }

    private void focusTimer() {
        String key = DeckModes.key(selection().id(), "focusUntil");
        if (settings.getLong(key, 0L) > System.currentTimeMillis()) {
            settings.edit().remove(key).apply();
            renderModeDetails();
            return;
        }
        int[] minutes = {5, 15, 25, 50};
        new AlertDialog.Builder(activity).setTitle("Focus duration")
                .setItems(new String[]{"5 minutes", "15 minutes", "25 minutes", "50 minutes"}, (dialog, which) -> {
                    settings.edit().putLong(key, System.currentTimeMillis() + minutes[which] * 60_000L).apply();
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
        String modeId = selection().id();
        long session = deckSession;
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
                    if (!active || deckSession != session) {
                        throw new PhoneApiClient.DeckResponseException("deck-closed");
                    }
                    if (!modeId.equals(selection().id()) || monitorOnly() || !showsShortcut(mode(), index)) {
                        throw new PhoneApiClient.DeckResponseException("mode-changed");
                    }
                    JSONObject reply = api.commandDeck(new JSONObject().put("action", ACTIONS[index]));
                    if (!reply.optBoolean("ok") || !ACTIONS[index].equals(reply.optString("action"))
                            || !"acknowledged".equals(reply.optString("state"))) {
                        throw new PhoneApiClient.DeckResponseException("unconfirmed");
                    }
                    count++;
                }
                feedback = steps.length == 1 ? activity.getString(R.string.deck_action_ack, LABELS[steps[0]])
                        : activity.getString(R.string.deck_macro_ack, steps.length);
            } catch (Exception error) {
                String reasonCode = error instanceof PhoneApiClient.DeckResponseException response
                        ? response.reason : "unconfirmed";
                String detail = reason(reasonCode);
                feedback = steps.length > 1
                        ? activity.getString(R.string.deck_macro_partial, count, steps.length, detail) : detail;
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
