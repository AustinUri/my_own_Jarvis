package com.jarvis.companion;

import android.app.Activity;
import android.app.AlertDialog;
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

import java.util.HashSet;
import java.util.Set;

final class CommandDeckView {
    private static final String[] ACTIONS = {"calculator", "notepad", "youtube", "steam", "mute", "previous", "play-pause", "next"};
    private static final String[] LABELS = {"Calculator", "Notepad", "YouTube", "Steam", "Mute", "Previous", "Play / pause", "Next"};
    private static final int[] ICONS = {android.R.drawable.ic_menu_sort_by_size, android.R.drawable.ic_menu_edit,
            android.R.drawable.ic_media_play, android.R.drawable.ic_menu_compass, android.R.drawable.ic_lock_silent_mode,
            android.R.drawable.ic_media_previous, android.R.drawable.ic_media_play, android.R.drawable.ic_media_next};

    private final Activity activity;
    private final LinearLayout root;
    private final PhoneApiClient api;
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

    CommandDeckView(Activity activity, LinearLayout root, PhoneApiClient api) {
        this.activity = activity;
        this.root = root;
        this.api = api;
        settings = activity.getSharedPreferences("jarvis_deck", Context.MODE_PRIVATE);
        status = line(root, host, 14);
        status.setAccessibilityLiveRegion(TextView.ACCESSIBILITY_LIVE_REGION_POLITE);
        outcome = line(root, "", 13);
        outcome.setVisibility(View.GONE);
        outcome.setAccessibilityLiveRegion(TextView.ACCESSIBILITY_LIVE_REGION_POLITE);
        LinearLayout bar = new LinearLayout(activity);
        root.addView(bar);
        control(bar, "Profile", this::chooseProfile);
        editButtons = control(bar, "Edit buttons", () -> chooseSlot());
        control(bar, "Refresh", this::refresh);
        LinearLayout macros = new LinearLayout(activity);
        root.addView(macros);
        runMacroButton = control(macros, "Run macro", this::reviewMacro);
        editMacroButton = control(macros, "Edit macro", () -> chooseMacroStep(-1));
        modeButton = control(macros, "Mode", this::chooseMode);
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
                if (active) root.postDelayed(poll, 30_000);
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
        if (active) refresh();
        else root.removeCallbacks(poll);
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
        boolean monitor = settings.getBoolean("monitorMode", false);
        new AlertDialog.Builder(activity).setTitle("Deck mode")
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
        if (!available.contains(ACTIONS[first]) || !available.contains(ACTIONS[second])) {
            status.setText("A macro action is unavailable. Edit the macro or reconnect to Windows.");
            return;
        }
        new AlertDialog.Builder(activity).setTitle("Run two Windows actions?")
                .setMessage(LABELS[first] + "\n" + LABELS[second])
                .setPositiveButton("Run", (dialog, which) -> execute(first, second))
                .setNegativeButton(android.R.string.cancel, null).show();
    }

    private void render() {
        boolean monitor = settings.getBoolean("monitorMode", false);
        runMacroButton.setVisibility(monitor ? View.GONE : View.VISIBLE);
        editMacroButton.setVisibility(monitor ? View.GONE : View.VISIBLE);
        editButtons.setVisibility(monitor ? View.GONE : View.VISIBLE);
        runMacroButton.setEnabled(!busy);
        modeButton.setEnabled(!busy);
        grid.setVisibility(monitor ? View.GONE : View.VISIBLE);
        mediaTitle.setVisibility(monitor ? View.GONE : View.VISIBLE);
        media.setVisibility(monitor ? View.GONE : View.VISIBLE);
        if (monitor) return;
        grid.removeAllViews();
        line(grid, profile() == 0 ? "Work" : "Personal", 17).setTypeface(Typeface.DEFAULT_BOLD);
        int columns = activity.getResources().getConfiguration().screenWidthDp >= 560 ? 4 : 2;
        for (int i = 0; i < 4; i += columns) {
            LinearLayout row = new LinearLayout(activity);
            row.setBaselineAligned(false);
            grid.addView(row);
            for (int j = i; j < i + columns; j++) addAction(row, slot(j), true);
        }
        media.removeAllViews();
        for (int i = 4; i < ACTIONS.length; i++) addAction(media, i, false);
    }

    private void addAction(LinearLayout row, int index, boolean tile) {
        boolean enabled = available.contains(ACTIONS[index]);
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

    private void execute(int... steps) {
        if (busy) return;
        for (int index : steps) if (!available.contains(ACTIONS[index])) return;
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
