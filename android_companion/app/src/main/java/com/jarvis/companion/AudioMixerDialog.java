package com.jarvis.companion;

import android.app.Activity;
import android.app.AlertDialog;
import android.app.Dialog;
import android.content.res.ColorStateList;
import android.graphics.BitmapFactory;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Handler;
import android.os.Looper;
import android.util.Base64;
import android.view.Gravity;
import android.view.Window;
import android.widget.Button;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.SeekBar;
import android.widget.TextView;
import org.json.JSONArray;
import org.json.JSONObject;

final class AudioMixerDialog {
    private static final int BACKGROUND = 0xff06111b;
    private static final int SURFACE = 0xff10202e;
    private static final int BORDER = 0xff28485d;
    private static final int ACCENT = 0xff61eaff;
    private static final int TEXT = 0xffedf8ff;
    private static final int SECONDARY = 0xffa5c3d3;
    private final Activity activity;
    private final PhoneApiClient api;
    private final Handler timer = new Handler(Looper.getMainLooper());
    private final Runnable poll = () -> exchange(null);
    private LinearLayout rows;
    private TextView status;
    private Button mixerTab, playersTab;
    private boolean visible, busy, writing, dragging, stale;
    private JSONObject pending;
    private boolean playersOnly;
    private JSONObject snapshot;

    AudioMixerDialog(Activity activity, PhoneApiClient api) {
        this.activity = activity;
        this.api = api;
    }

    void show() {
        Dialog dialog = new Dialog(activity, android.R.style.Theme_Material_NoActionBar);
        Window window = dialog.getWindow();
        window.setStatusBarColor(BACKGROUND);
        window.setNavigationBarColor(BACKGROUND);
        LinearLayout screen = column();
        screen.setBackgroundColor(BACKGROUND);
        PhoneUi.fitSystemBars(screen);
        LinearLayout header = new LinearLayout(activity);
        header.setGravity(Gravity.CENTER_VERTICAL);
        header.setPadding(dp(12), dp(8), dp(14), dp(6));
        screen.addView(header);
        button(header, "Back", dialog::dismiss);
        TextView title = label(header, "Audio Mixer");
        title.setTextSize(24);
        title.setTypeface(Typeface.DEFAULT_BOLD);

        ScrollView scroll = new ScrollView(activity);
        LinearLayout content = column();
        content.setPadding(dp(16), dp(2), dp(16), dp(16));
        scroll.setFillViewport(true);
        scroll.addView(content, new android.widget.FrameLayout.LayoutParams(-1, -2, Gravity.TOP | Gravity.CENTER_HORIZONTAL));
        PhoneUi.centerContent(scroll);
        screen.addView(scroll, new LinearLayout.LayoutParams(-1, 0, 1));
        status = label(content, "Loading Windows audio…");
        status.setTextColor(SECONDARY);
        status.setAccessibilityLiveRegion(TextView.ACCESSIBILITY_LIVE_REGION_POLITE);
        LinearLayout tabs = new LinearLayout(activity);
        content.addView(tabs);
        mixerTab = button(tabs, "Mixer", () -> select(false));
        playersTab = button(tabs, "Player controls", () -> select(true));
        mixerTab.setLayoutParams(new LinearLayout.LayoutParams(0, dp(48), 1));
        playersTab.setLayoutParams(new LinearLayout.LayoutParams(0, dp(48), 1));
        updateTabs();
        rows = column();
        content.addView(rows);
        dialog.setContentView(screen);
        dialog.setOnDismissListener(d -> {
            visible = false;
            timer.removeCallbacks(poll);
        });
        dialog.show();
        window.setLayout(-1, -1);
        visible = true;
        exchange(null);
    }

    private void select(boolean players) {
        playersOnly = players;
        updateTabs();
        if (snapshot != null) render(snapshot);
    }

    private void updateTabs() {
        mixerTab.setBackground(background(playersOnly ? SURFACE : 0xff14485b, playersOnly ? BORDER : ACCENT));
        playersTab.setBackground(background(playersOnly ? 0xff14485b : SURFACE, playersOnly ? ACCENT : BORDER));
        mixerTab.setSelected(!playersOnly);
        playersTab.setSelected(playersOnly);
    }

    private void exchange(JSONObject command) {
        timer.removeCallbacks(poll);
        if (!visible) return;
        if (busy || dragging) {
            timer.postDelayed(poll, 1200);
            return;
        }
        busy = true;
        writing = command != null;
        if (writing) status.setText("Applying on Windows…");
        new Thread(() -> {
            JSONObject state = null;
            String feedback = "Synced with Windows";
            try {
                if (command != null && !api.audioMixer(command).optBoolean("ok")) throw new IllegalStateException();
                state = api.audioMixer(null);
                if (command != null) feedback = "Windows confirmed the change";
            } catch (PhoneApiClient.DeckResponseException error) {
                feedback = switch (error.reason) {
                    case "lockdown" -> "Lockdown is active";
                    case "player-not-controllable" -> "Windows did not expose a controllable player session";
                    case "player-ambiguous" -> "More than one player shares this Windows session";
                    case "media-provider-unavailable" -> "Windows media controls are unavailable. Volume can still be used";
                    case "audio-control-rejected" -> "The audio session refused the volume or mute change";
                    case "device-selection-unavailable" -> "Windows refused to switch the default audio device";
                    case "endpoint-kind-mismatch" -> "The device no longer matches this output or microphone";
                    case "endpoint-readback-failed" -> "Windows did not report the selected device as its default";
                    case "expired" -> "The Windows audio command expired before it could run";
                    case "mixer-busy" -> "The Windows worker is still handling an audio request";
                    case "audio-target-gone" -> "The audio session closed. Wait for the list to refresh";
                    case "desktop-locked", "desktop-unavailable" -> "This Windows worker needs the updated mixer support";
                    case "no-active-console" -> "Windows has no signed-in console session";
                    case "unconfirmed" -> "Oracle received no Windows confirmation. Check the worker connection";
                    case "rate-limited" -> "Too many audio requests. Wait before retrying";
                    case "not-configured" -> "The Windows mixer route is not configured on Oracle";
                    case "not-granted", "device-rejected", "not-paired" -> "This device cannot access the Windows mixer";
                    default -> "Windows did not confirm the request";
                };
            } catch (Exception error) {
                feedback = "Could not confirm Windows audio state";
            }
            JSONObject result = state;
            String message = feedback;
            activity.runOnUiThread(() -> {
                busy = false;
                writing = false;
                if (!visible || activity.isDestroyed()) return;
                boolean wasStale = stale;
                stale = result == null;
                boolean changed = result != null && (snapshot == null || !result.toString().equals(snapshot.toString()));
                if (result != null) snapshot = result;
                JSONObject queued = pending;
                pending = null;
                if (queued != null && !stale) {
                    exchange(queued);
                    return;
                }
                status.setText(message);
                status.setTextColor(stale ? 0xffffb59f : SECONDARY);
                if (!dragging && snapshot != null && (changed || wasStale != stale || command != null)) {
                    render(snapshot);
                }
                timer.postDelayed(poll, 4500);
            });
        }, "jarvis-audio-mixer").start();
    }

    private void render(JSONObject state) {
        rows.removeAllViews();
        JSONArray devices = state.optJSONArray("rows");
        if (!playersOnly) {
            String output = deviceSection(devices, "output", "Output", "select-output");
            sectionTitle("Application volumes");
            boolean found = false;
            if (devices != null) for (int i = 0; i < devices.length(); i++) {
                JSONObject item = devices.optJSONObject(i);
                if (item != null && "application".equals(item.optString("kind"))) {
                    volumeRow(item, output, repeatedApp(devices, item.optString("name")));
                    found = true;
                }
            }
            if (!found) label(rows, "Windows reported no application sessions.");
            deviceSection(devices, "microphone", "Microphone", "select-microphone");
            return;
        }
        label(rows, "Opera GX controls a Windows browser session. Tabs sharing that session may share volume.")
                .setTextColor(SECONDARY);
        JSONArray players = state.optJSONArray("players");
        if (!state.optBoolean("playback_available")) label(rows, "Windows media controls are unavailable.");
        else if (players == null || players.length() == 0) label(rows, "Start playback in Spotify or Opera GX to show its controls.");
        if (players != null) for (int i = 0; i < players.length(); i++) {
            JSONObject player = players.optJSONObject(i);
            if (player == null) continue;
            LinearLayout card = card();
            label(card, player.optString("name") + " · " + player.optString("playback")).setTypeface(Typeface.DEFAULT_BOLD);
            if (player.optBoolean("ambiguous")) {
                label(card, "Multiple sessions share this player. Close the other session before controlling it.");
                continue;
            }
            LinearLayout buttons = new LinearLayout(activity);
            card.addView(buttons);
            JSONArray controls = player.optJSONArray("controls");
            if (controls != null) for (int j = 0; j < controls.length(); j++) {
                String action = controls.optString(j);
                button(buttons, switch (action) {
                    case "play" -> "Play";
                    case "pause" -> "Pause";
                    case "previous" -> "Previous";
                    default -> "Next";
                }, () -> send(action, player.optString("id"), null)).setEnabled(!stale);
            }
        }
    }

    private String deviceSection(JSONArray devices, String kind, String title, String action) {
        sectionTitle(title);
        java.util.ArrayList<JSONObject> options = new java.util.ArrayList<>();
        JSONObject active = null;
        if (devices != null) for (int i = 0; i < devices.length(); i++) {
            JSONObject item = devices.optJSONObject(i);
            if (item == null || !kind.equals(item.optString("kind"))) continue;
            options.add(item);
            if (item.optBoolean("default")) active = item;
        }
        if (active != null) volumeRow(active, "", false);
        else label(rows, "Windows reported no default " + title.toLowerCase(java.util.Locale.ROOT) + ".");
        if (options.isEmpty()) return "";
        LinearLayout line = new LinearLayout(activity);
        rows.addView(line);
        button(line, "Change " + title.toLowerCase(java.util.Locale.ROOT), () -> {
            String[] names = options.stream().map(row -> row.optString("name")).toArray(String[]::new);
            int current = -1;
            for (int i = 0; i < options.size(); i++) if (options.get(i).optBoolean("default")) current = i;
            new AlertDialog.Builder(activity, android.R.style.Theme_Material_Dialog_Alert)
                    .setTitle("Windows " + title.toLowerCase(java.util.Locale.ROOT))
                    .setSingleChoiceItems(names, current, (dialog, which) -> {
                        dialog.dismiss();
                        if (!options.get(which).optBoolean("default")) send(action, options.get(which).optString("id"), null);
                    }).setNegativeButton(android.R.string.cancel, null).show();
        }).setEnabled(!stale);
        return active == null ? "" : active.optString("name");
    }

    private boolean repeatedApp(JSONArray rows, String name) {
        int count = 0;
        for (int i = 0; i < rows.length(); i++) {
            JSONObject row = rows.optJSONObject(i);
            if (row != null && "application".equals(row.optString("kind")) && name.equals(row.optString("name"))
                    && ++count > 1) return true;
        }
        return false;
    }

    private void volumeRow(JSONObject item, String defaultOutput, boolean repeated) {
        String kind = item.optString("kind");
        String target = item.optString("id");
        LinearLayout card = card();
        LinearLayout heading = new LinearLayout(activity);
        heading.setGravity(Gravity.CENTER_VERTICAL);
        card.addView(heading);
        String encoded = item.optString("icon");
        if (!encoded.isEmpty() && encoded.length() < 12000) {
            try {
                byte[] data = Base64.decode(encoded, Base64.DEFAULT);
                ImageView icon = new ImageView(activity);
                icon.setImageBitmap(BitmapFactory.decodeByteArray(data, 0, data.length));
                heading.addView(icon, dp(28), dp(28));
            } catch (IllegalArgumentException ignored) { }
        }
        String name = item.optString("name");
        TextView text = label(heading, name);
        text.setTypeface(Typeface.DEFAULT_BOLD);
        text.setLayoutParams(new LinearLayout.LayoutParams(0, -2, 1));
        TextView value = label(heading, item.optInt("volume") + "%");
        value.setTextColor(ACCENT);
        if ("application".equals(kind) && (repeated || !item.optBoolean("active")
                || !item.optString("endpoint").equals(defaultOutput))) {
            label(card, (item.optBoolean("active") ? "Active · " : "Idle · ") + item.optString("endpoint"))
                    .setTextColor(SECONDARY);
        } else if (!"application".equals(kind)) {
            label(card, "output".equals(kind) ? "Master volume" : "Default capture device").setTextColor(SECONDARY);
        }
        LinearLayout line = new LinearLayout(activity);
        card.addView(line);
        SeekBar slider = new SeekBar(activity);
        slider.setMax(100);
        slider.setProgress(item.optInt("volume"));
        slider.setProgressTintList(ColorStateList.valueOf(ACCENT));
        slider.setThumbTintList(ColorStateList.valueOf(ACCENT));
        slider.setProgressBackgroundTintList(ColorStateList.valueOf(BORDER));
        slider.setEnabled(!stale);
        String controlName = repeated ? name + " on " + item.optString("endpoint") : name;
        slider.setContentDescription(controlName + " volume");
        line.addView(slider, new LinearLayout.LayoutParams(0, dp(48), 1));
        slider.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
            public void onStartTrackingTouch(SeekBar bar) { dragging = true; }
            public void onProgressChanged(SeekBar bar, int progress, boolean user) {
                if (user) value.setText(progress + "%");
            }
            public void onStopTrackingTouch(SeekBar bar) {
                dragging = false;
                send("volume", target, bar.getProgress());
            }
        });
        boolean muted = item.optBoolean("muted");
        Button mute = button(line, muted ? "Unmute" : "Mute", () -> send("mute", target, !muted));
        mute.setContentDescription((muted ? "Unmute " : "Mute ") + controlName);
        mute.setEnabled(!stale);
    }

    private void send(String action, String target, Object value) {
        if (writing || pending != null) {
            status.setText("Waiting for the previous Windows request");
            return;
        }
        try {
            JSONObject command = new JSONObject().put("action", action).put("target", target).put("value", value);
            if (busy) {
                pending = command;
                status.setText("Action queued behind Windows refresh…");
            } else exchange(command);
        } catch (org.json.JSONException error) {
            status.setText("Could not prepare the mixer action");
        }
    }

    private Button button(LinearLayout row, String title, Runnable action) {
        Button button = new Button(activity, null, android.R.attr.buttonStyleSmall);
        button.setText(title);
        button.setTextSize(14);
        button.setAllCaps(false);
        button.setMinHeight(dp(48));
        button.setTextColor(TEXT);
        button.setPadding(dp(13), 0, dp(13), 0);
        button.setBackground(background(SURFACE, BORDER));
        row.addView(button);
        button.setOnClickListener(v -> action.run());
        return button;
    }

    private TextView label(LinearLayout row, String text) {
        TextView view = new TextView(activity);
        view.setText(text);
        view.setTextSize(14);
        view.setTextColor(TEXT);
        view.setPadding(dp(4), dp(7), dp(4), dp(6));
        row.addView(view);
        return view;
    }

    private void sectionTitle(String title) {
        TextView heading = label(rows, title);
        heading.setTextSize(17);
        heading.setTypeface(Typeface.DEFAULT_BOLD);
        heading.setPadding(dp(3), dp(15), dp(3), dp(7));
    }

    private LinearLayout card() {
        LinearLayout card = column();
        card.setPadding(dp(12), dp(6), dp(12), dp(8));
        card.setBackground(background(SURFACE, BORDER));
        LinearLayout.LayoutParams size = new LinearLayout.LayoutParams(-1, -2);
        size.setMargins(0, dp(4), 0, dp(4));
        rows.addView(card, size);
        return card;
    }

    private GradientDrawable background(int color, int stroke) {
        GradientDrawable drawable = new GradientDrawable();
        drawable.setColor(color);
        drawable.setCornerRadius(dp(13));
        drawable.setStroke(dp(1), stroke);
        return drawable;
    }
    private LinearLayout column() {
        LinearLayout layout = new LinearLayout(activity);
        layout.setOrientation(LinearLayout.VERTICAL);
        return layout;
    }

    private int dp(int value) {
        return Math.round(value * activity.getResources().getDisplayMetrics().density);
    }
}
