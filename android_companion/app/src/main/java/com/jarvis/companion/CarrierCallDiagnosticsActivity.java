package com.jarvis.companion;

import android.app.Activity;
import android.app.ActivityManager;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.provider.Settings;
import android.view.Gravity;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.Switch;
import android.widget.TextView;
import android.widget.Toast;
import java.text.DateFormat;
import java.util.Date;

public final class CarrierCallDiagnosticsActivity extends Activity {
    private LinearLayout rows;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        ScrollView screen = new ScrollView(this);
        rows = new LinearLayout(this);
        rows.setOrientation(LinearLayout.VERTICAL);
        int spacing = Math.round(24 * getResources().getDisplayMetrics().density);
        rows.setPadding(spacing, spacing, spacing, spacing);
        screen.addView(rows, new ScrollView.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT, Gravity.CENTER_HORIZONTAL));
        PhoneUi.fitSystemBars(screen);
        PhoneUi.centerContent(screen);
        setContentView(screen);
    }

    @Override
    protected void onResume() {
        super.onResume();
        rows.removeAllViews();
        text(R.string.carrier_call_diagnostics, 24);
        text(R.string.carrier_call_settings_hint, 16);

        int health = DialerHealth.check(this);
        text(health, 18);
        int activeMode = JarvisCallRecordingCapability.currentMode(this);
        TextView mode = new TextView(this);
        mode.setText(getString(R.string.carrier_mode_current, getString(activeMode)));
        rows.addView(mode);
        long lastBinding = DialerHealth.lastBindingForInstalledVersion(this);
        TextView binding = new TextView(this);
        if (lastBinding > 0) {
            binding.setText(getString(R.string.carrier_health_last_bind,
                    DateFormat.getDateTimeInstance().format(new Date(lastBinding))));
        } else {
            binding.setText(R.string.carrier_health_no_bind);
        }
        rows.addView(binding);
        text(R.string.carrier_recording_jarvis_only, 16);
        if (health == R.string.carrier_health_not_default) {
            Button restore = new Button(this);
            restore.setAllCaps(false);
            restore.setText(R.string.carrier_health_restore);
            restore.setOnClickListener(view -> JarvisCallRecordingCapability.restoreDefault(this));
            rows.addView(restore);
        }

        NotificationManager notifications = getSystemService(NotificationManager.class);
        JarvisInCallService.ensureNotificationChannel(notifications);
        setting(R.string.carrier_call_notifications,
                notifications.areNotificationsEnabled() ? R.string.carrier_call_on : R.string.carrier_call_off,
                new Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS)
                        .putExtra(Settings.EXTRA_APP_PACKAGE, getPackageName()));

        NotificationChannel channel = notifications.getNotificationChannel(JarvisInCallService.CHANNEL_ID);
        int importance = channel == null ? NotificationManager.IMPORTANCE_NONE : channel.getImportance();
        int importanceStatus = importance >= NotificationManager.IMPORTANCE_HIGH ? R.string.carrier_call_high
                : importance == NotificationManager.IMPORTANCE_NONE ? R.string.carrier_call_off : R.string.carrier_call_low;
        setting(R.string.carrier_call_channel, importanceStatus, new Intent(Settings.ACTION_CHANNEL_NOTIFICATION_SETTINGS)
                .putExtra(Settings.EXTRA_APP_PACKAGE, getPackageName())
                .putExtra(Settings.EXTRA_CHANNEL_ID, JarvisInCallService.CHANNEL_ID));

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.UPSIDE_DOWN_CAKE) {
            setting(R.string.carrier_call_full_screen, JarvisInCallService.allowsFullScreenAlerts(notifications)
                    ? R.string.carrier_call_on : R.string.carrier_call_off,
                    new Intent(Settings.ACTION_MANAGE_APP_USE_FULL_SCREEN_INTENT, packageUri()));
        }

        Switch fullScreenUnlocked = new Switch(this);
        fullScreenUnlocked.setText(R.string.carrier_call_full_screen_unlocked);
        fullScreenUnlocked.setChecked(JarvisInCallService.presentationSettings(this)
                .getBoolean(JarvisInCallService.FULL_SCREEN_WHILE_UNLOCKED, true));
        fullScreenUnlocked.setOnCheckedChangeListener((view, enabled) ->
                JarvisInCallService.presentationSettings(this).edit()
                        .putBoolean(JarvisInCallService.FULL_SCREEN_WHILE_UNLOCKED, enabled).apply());
        rows.addView(fullScreenUnlocked);

        ActivityManager activity = getSystemService(ActivityManager.class);
        if (activity != null && activity.isBackgroundRestricted()) {
            setting(R.string.carrier_call_background, R.string.carrier_call_restricted, appSettings());
        }
        int filter = notifications.getCurrentInterruptionFilter();
        if (filter != NotificationManager.INTERRUPTION_FILTER_ALL
                && filter != NotificationManager.INTERRUPTION_FILTER_UNKNOWN) {
            setting(R.string.carrier_call_dnd, R.string.carrier_call_on,
                    new Intent(Settings.ACTION_SOUND_SETTINGS));
        }

        Button close = new Button(this);
        close.setText(android.R.string.ok);
        close.setOnClickListener(view -> finish());
        rows.addView(close);
    }

    private void text(int label, int size) {
        TextView view = new TextView(this);
        view.setText(label);
        view.setTextSize(size);
        rows.addView(view);
    }

    private void setting(int label, int status, Intent intent) {
        Button button = new Button(this);
        button.setAllCaps(false);
        button.setText(getString(R.string.carrier_call_status, getString(label), getString(status)));
        button.setOnClickListener(view -> openSettings(intent));
        rows.addView(button);
    }

    private void openSettings(Intent intent) {
        try {
            startActivity(intent);
        } catch (ActivityNotFoundException | SecurityException failure) {
            try {
                startActivity(appSettings());
            } catch (ActivityNotFoundException | SecurityException unavailable) {
                Toast.makeText(this, R.string.carrier_call_settings_unavailable, Toast.LENGTH_LONG).show();
            }
        }
    }

    private Intent appSettings() {
        return new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, packageUri());
    }

    private Uri packageUri() {
        return Uri.fromParts("package", getPackageName(), null);
    }
}
