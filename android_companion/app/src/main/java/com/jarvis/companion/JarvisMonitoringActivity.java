package com.jarvis.companion;

import android.app.Activity;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.graphics.Typeface;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.widget.Button;
import android.widget.CheckBox;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.SeekBar;
import android.widget.TextView;

import org.json.JSONArray;
import org.json.JSONObject;

import java.text.DateFormat;
import java.time.Instant;
import java.util.Date;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class JarvisMonitoringActivity extends Activity {
    private final Handler main = new Handler(Looper.getMainLooper());
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private final Runnable poll = this::refresh;
    private PhoneApiClient api;
    private SharedPreferences settings;
    private TextView status;
    private TextView threshold;
    private LinearLayout readings;
    private Button refreshButton;
    private JSONObject report;
    private boolean visible;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        api = new PhoneApiClient(this);
        settings = getSharedPreferences("agent_monitoring", MODE_PRIVATE);
        ScrollView scroll = new ScrollView(this);
        LinearLayout content = new LinearLayout(this);
        content.setOrientation(LinearLayout.VERTICAL);
        content.setBackgroundColor(Color.rgb(4, 9, 16));
        int inset = Math.round(20 * getResources().getDisplayMetrics().density);
        content.setPadding(inset, inset, inset, inset);
        scroll.setFillViewport(true);
        scroll.addView(content);
        line(content, "Agent monitoring", 27, true);
        status = line(content, "Connecting to Oracle…", 16, false);
        status.setAccessibilityLiveRegion(TextView.ACCESSIBILITY_LIVE_REGION_POLITE);
        refreshButton = new Button(this);
        refreshButton.setText("Refresh");
        refreshButton.setOnClickListener(v -> refresh());
        content.addView(refreshButton);

        CheckBox alerts = new CheckBox(this);
        alerts.setTextColor(Color.WHITE);
        alerts.setText("Show low-quota alerts here");
        alerts.setChecked(settings.getBoolean("alerts", true));
        content.addView(alerts);
        threshold = line(content, "", 14, false);
        SeekBar slider = new SeekBar(this);
        slider.setMax(100);
        slider.setProgress(settings.getInt("threshold", 15));
        threshold.setText("Alert at " + slider.getProgress() + "% remaining");
        slider.setContentDescription("Remaining quota alert threshold");
        content.addView(slider);
        readings = new LinearLayout(this);
        readings.setOrientation(LinearLayout.VERTICAL);
        content.addView(readings);
        alerts.setOnCheckedChangeListener((view, enabled) -> {
            settings.edit().putBoolean("alerts", enabled).apply();
            render();
        });
        slider.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
            @Override public void onProgressChanged(SeekBar bar, int progress, boolean user) {
                threshold.setText("Alert at " + progress + "% remaining");
                if (user) {
                    settings.edit().putInt("threshold", progress).apply();
                    render();
                }
            }
            @Override public void onStartTrackingTouch(SeekBar bar) {}
            @Override public void onStopTrackingTouch(SeekBar bar) {}
        });
        line(content, "Remote instructions and approvals are disabled pending Owner/Admin authorization.", 14, false);
        setContentView(scroll);
        PhoneUi.fitSystemBars(scroll);
    }

    @Override protected void onResume() {
        super.onResume();
        visible = true;
        refresh();
    }

    @Override protected void onPause() {
        visible = false;
        main.removeCallbacks(poll);
        super.onPause();
    }

    @Override protected void onDestroy() {
        worker.shutdownNow();
        super.onDestroy();
    }

    private void refresh() {
        if (!visible || !refreshButton.isEnabled()) return;
        main.removeCallbacks(poll);
        refreshButton.setEnabled(false);
        worker.execute(() -> {
            JSONObject result = null;
            String error = "Oracle could not be reached. Refresh to retry.";
            try {
                result = api.monitoring();
            } catch (IllegalStateException exception) {
                error = exception.getMessage();
            } catch (Exception ignored) {}
            JSONObject next = result;
            String message = error;
            main.post(() -> {
                if (isDestroyed()) return;
                refreshButton.setEnabled(true);
                report = next;
                render();
                if (next == null) status.setText(message);
                if (visible) main.postDelayed(poll, 45_000);
            });
        });
    }

    private void render() {
        readings.removeAllViews();
        JSONObject sample = report == null ? null : report.optJSONObject("sample");
        if (sample == null) {
            if (report != null) status.setText("No Windows monitoring sample is available.");
            return;
        }
        boolean fresh = "fresh".equals(report.optString("status"));
        status.setText((fresh ? "Last updated " : "Stale · last updated ") + localTime(sample, "sampled_at"));
        line(readings, "Windows resources", 20, true);
        line(readings, "CPU " + number(sample, "cpu", "%") + "  ·  RAM " + number(sample, "ram", "%"), 16, false);
        line(readings, "GPU " + number(sample, "gpu", "%") + "  ·  VRAM "
                + number(sample, "vram_used_mb", " MiB") + " / " + number(sample, "vram_total_mb", " MiB"), 16, false);
        quota("Codex", sample.optJSONObject("codex"), fresh);
        JSONObject tasks = sample.optJSONObject("codex_tasks");
        line(readings, tasks == null ? "Recent local tasks unavailable" : "Recent local tasks (15 min): "
                + tasks.optInt("running") + " running · " + tasks.optInt("completed")
                + " completed · " + tasks.optInt("interrupted") + " interrupted", 16, false);
        quota("Claude", sample.optJSONObject("claude"), fresh);
        line(readings, "Local Claude processes: " + number(sample, "claude_processes", "")
                + " · task status unavailable", 16, false);
    }

    private void quota(String provider, JSONObject quota, boolean fresh) {
        line(readings, provider, 20, true);
        JSONArray windows = quota == null ? null : quota.optJSONArray("windows");
        if (windows == null || windows.length() == 0) {
            line(readings, "Quota unavailable", 16, false);
            return;
        }
        String source = "Codex".equals(provider) ? "Local Codex log" : "Operator-recorded Claude usage";
        line(readings, source + " · " + localTime(quota, "observed_at"), 14, false);
        for (int i = 0; i < windows.length(); i++) {
            JSONObject window = windows.optJSONObject(i);
            if (window == null) continue;
            double used = window.optDouble("used_percent");
            if (!Double.isFinite(used)) continue;
            double remaining = 100 - used;
            boolean live = fresh && "fresh".equals(window.optString("status"));
            String duration = window.isNull("window_minutes") ? window.optString("window")
                    : window.optInt("window_minutes") + " min";
            String alert = live && settings.getBoolean("alerts", true)
                    && remaining <= settings.getInt("threshold", 15) ? "Low quota · " : "";
            line(readings, alert + duration + " · " + format(remaining) + "% remaining"
                    + (live ? "" : " (stale)") + " · Reset " + localTime(window, "resets_at"), 16, false);
        }
    }

    private static String number(JSONObject data, String key, String suffix) {
        double value = data.optDouble(key);
        return Double.isFinite(value) ? format(value) + suffix : "unavailable";
    }

    private static String format(double value) {
        return String.format(Locale.getDefault(), value == Math.rint(value) ? "%.0f" : "%.1f", value);
    }

    private static String localTime(JSONObject row, String key) {
        try {
            return DateFormat.getDateTimeInstance(DateFormat.SHORT, DateFormat.SHORT)
                    .format(Date.from(Instant.parse(row.getString(key))));
        } catch (Exception ignored) {
            return "unavailable";
        }
    }

    private TextView line(LinearLayout parent, String text, float size, boolean heading) {
        TextView view = new TextView(this);
        view.setText(text);
        view.setTextColor(Color.rgb(234, 242, 250));
        view.setTextSize(size);
        view.setPadding(0, Math.round(8 * getResources().getDisplayMetrics().density), 0, 0);
        if (heading) view.setTypeface(Typeface.DEFAULT_BOLD);
        parent.addView(view);
        return view;
    }
}
