package com.jarvis.companion;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.provider.Settings;
import android.telecom.TelecomManager;

final class JarvisCallRecordingCapability {
    private static final String SAMSUNG_PHONE = "com.samsung.android.dialer";

    private JarvisCallRecordingCapability() {}

    static boolean hasSamsungPhone(Context context) {
        try {
            return context.getPackageManager()
                    .getApplicationInfo(SAMSUNG_PHONE, PackageManager.MATCH_SYSTEM_ONLY).enabled;
        } catch (PackageManager.NameNotFoundException unavailable) {
            return false;
        }
    }

    static int currentMode(Context context) {
        TelecomManager telecom = context.getSystemService(TelecomManager.class);
        String phone = telecom == null ? null : telecom.getDefaultDialerPackage();
        if (context.getPackageName().equals(phone)) return R.string.carrier_mode_jarvis;
        if (SAMSUNG_PHONE.equals(phone)) return R.string.carrier_mode_samsung;
        return R.string.carrier_mode_other;
    }

    static void explain(Activity activity) {
        new AlertDialog.Builder(activity).setTitle(R.string.carrier_recording_unavailable)
                .setMessage(hasSamsungPhone(activity) ? R.string.carrier_recording_jarvis_samsung
                        : R.string.carrier_recording_jarvis_only)
                .setPositiveButton(android.R.string.ok, null).show();
    }

    static void chooseMode(Activity activity, boolean samsung) {
        if (!idle(activity)) {
            showUnavailable(activity);
            return;
        }
        new AlertDialog.Builder(activity)
                .setTitle(samsung ? R.string.carrier_mode_samsung : R.string.carrier_mode_jarvis)
                .setMessage(samsung ? R.string.carrier_mode_choose_samsung : R.string.carrier_mode_choose_jarvis)
                .setNegativeButton(android.R.string.cancel, null)
                .setPositiveButton(R.string.carrier_mode_open_settings, (dialog, which) -> {
                    if (!idle(activity)) {
                        showUnavailable(activity);
                        return;
                    }
                    try {
                        activity.startActivity(new Intent(Settings.ACTION_MANAGE_DEFAULT_APPS_SETTINGS));
                    } catch (ActivityNotFoundException | SecurityException unavailable) {
                        new AlertDialog.Builder(activity).setMessage(R.string.carrier_call_settings_unavailable)
                                .setPositiveButton(android.R.string.ok, null).show();
                    }
                }).show();
    }

    private static boolean idle(Context context) {
        TelecomManager telecom = context.getSystemService(TelecomManager.class);
        try {
            return telecom != null && !JarvisInCallService.hasCurrentCall() && !telecom.isInCall();
        } catch (SecurityException unknown) {
            return false;
        }
    }

    private static void showUnavailable(Activity activity) {
        new AlertDialog.Builder(activity).setMessage(R.string.carrier_mode_wait_for_idle)
                .setPositiveButton(android.R.string.ok, null).show();
    }
}
