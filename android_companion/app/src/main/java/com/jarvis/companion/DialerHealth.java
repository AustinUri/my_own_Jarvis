package com.jarvis.companion;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.telecom.TelecomManager;
import android.util.Log;

final class DialerHealth {
    private static final String CHANNEL = "jarvis_dialer_health";
    private static final int ALERT_ID = 2310;
    private static final String TAG = "JARVIS_DIALER_HEALTH";
    private static final long UPDATE_GRACE_MS = 10_000;

    private DialerHealth() {}

    static int check(Context context) {
        TelecomManager telecom = context.getSystemService(TelecomManager.class);
        if (telecom == null) return R.string.carrier_health_unknown;
        String owner = telecom.getDefaultDialerPackage();
        SharedPreferences state = preferences(context);
        NotificationManager notifications = context.getSystemService(NotificationManager.class);
        if (context.getPackageName().equals(owner)) {
            if (state.getBoolean("role_lost", false)) {
                Log.i(TAG, "Default dialer role restored");
            }
            if (!state.getBoolean("previously_default", false) || state.getBoolean("role_lost", false)) {
                state.edit().putBoolean("previously_default", true).remove("role_lost").remove("alerted").apply();
                if (notifications != null) notifications.cancel(ALERT_ID);
            }
            return R.string.carrier_health_default;
        }
        if (state.getBoolean("previously_default", false)) {
            long age = System.currentTimeMillis() - updateTime(context);
            if (age >= 0 && age < UPDATE_GRACE_MS) return R.string.carrier_health_checking_update;
            if (!state.getBoolean("role_lost", false)) {
                state.edit().putBoolean("role_lost", true).apply();
                Log.w(TAG, "Default dialer role lost");
            }
            if (!state.getBoolean("alerted", false) && notifications != null && notifications.areNotificationsEnabled()) {
                notifications.createNotificationChannel(new NotificationChannel(CHANNEL,
                        context.getString(R.string.carrier_health_channel), NotificationManager.IMPORTANCE_DEFAULT));
                NotificationChannel channel = notifications.getNotificationChannel(CHANNEL);
                if (channel != null && channel.getImportance() != NotificationManager.IMPORTANCE_NONE) {
                    PendingIntent open = PendingIntent.getActivity(context, ALERT_ID,
                            new Intent(context, CarrierCallDiagnosticsActivity.class),
                            PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
                    notifications.notify(ALERT_ID, new Notification.Builder(context, CHANNEL)
                            .setSmallIcon(android.R.drawable.sym_call_missed)
                            .setContentTitle(context.getString(R.string.carrier_health_alert_title))
                            .setContentText(context.getString(R.string.carrier_health_alert_text))
                            .setStyle(new Notification.BigTextStyle()
                                    .bigText(context.getString(R.string.carrier_health_alert_text)))
                            .setContentIntent(open)
                            .setVisibility(Notification.VISIBILITY_PRIVATE)
                            .setAutoCancel(true)
                            .build());
                    state.edit().putBoolean("alerted", true).apply();
                }
            }
        }
        return R.string.carrier_health_not_default;
    }

    static void recordBinding(Context context, boolean success) {
        if (success) {
            preferences(context).edit().putLong("last_bind", System.currentTimeMillis()).apply();
            Log.i(TAG, "Telecom obtained the InCallService binder");
        } else {
            Log.w(TAG, "Telecom did not obtain an InCallService binder");
        }
    }

    static long lastBindingForInstalledVersion(Context context) {
        long last = preferences(context).getLong("last_bind", 0);
        return last >= updateTime(context) ? last : 0;
    }

    private static long updateTime(Context context) {
        try {
            return context.getPackageManager().getPackageInfo(context.getPackageName(), 0).lastUpdateTime;
        } catch (PackageManager.NameNotFoundException unavailable) {
            return 0;
        }
    }

    private static SharedPreferences preferences(Context context) {
        return context.getSharedPreferences("dialer_health", Context.MODE_PRIVATE);
    }
}
