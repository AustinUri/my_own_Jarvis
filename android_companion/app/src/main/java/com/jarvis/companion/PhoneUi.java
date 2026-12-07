package com.jarvis.companion;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.graphics.Insets;
import android.net.Uri;
import android.os.Build;
import android.view.View;
import android.view.WindowInsets;
import android.widget.ScrollView;

import java.io.IOException;

final class PhoneUi {
    private PhoneUi() {}

    static void centerContent(ScrollView screen) {
        screen.addOnLayoutChangeListener((view, left, top, right, bottom, oldLeft, oldTop, oldRight, oldBottom) -> {
            View content = screen.getChildAt(0);
            int width = Math.min(right - left - screen.getPaddingLeft() - screen.getPaddingRight(),
                    Math.round(720 * screen.getResources().getDisplayMetrics().density));
            if (width > 0 && content.getLayoutParams().width != width) {
                content.getLayoutParams().width = width;
                content.requestLayout();
            }
        });
    }

    static void openAdminCenter(Activity activity, Runnable installCertificate) {
        AlertDialog dialog = new AlertDialog.Builder(activity).setTitle(R.string.phone_admin_center)
                .setMessage(R.string.phone_admin_checking)
                .setNegativeButton(android.R.string.cancel, null)
                .setNeutralButton(R.string.phone_admin_install_cert, (d, choice) -> installCertificate.run())
                .setPositiveButton(R.string.phone_open_browser, null).create();
        dialog.show();
        dialog.getButton(AlertDialog.BUTTON_POSITIVE).setEnabled(false);
        new Thread(() -> {
            try {
                String url = new PhoneApiClient(activity).adminUrl();
                if (!url.matches("https://(?:[a-z0-9][a-z0-9-]{0,62}\\.)+[a-z][a-z0-9-]{1,62}/")
                        || url.equals(PhoneApiClient.CLOUD + "/")) {
                    throw new IllegalStateException(activity.getString(R.string.phone_admin_invalid));
                }
                activity.runOnUiThread(() -> {
                    if (!dialog.isShowing() || activity.isDestroyed()) return;
                    dialog.setMessage(activity.getString(R.string.phone_admin_secure, url));
                    android.widget.Button open = dialog.getButton(AlertDialog.BUTTON_POSITIVE);
                    open.setEnabled(true);
                    open.setOnClickListener(view -> {
                        try {
                            activity.startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(url)));
                            dialog.dismiss();
                        } catch (ActivityNotFoundException exception) {
                            dialog.setMessage(activity.getString(R.string.phone_browser_unavailable));
                        }
                    });
                });
            } catch (Exception failure) {
                String message = activity.getString(R.string.phone_admin_invalid);
                if (failure instanceof IOException) {
                    message = activity.getString(R.string.phone_admin_network);
                } else if (failure instanceof IllegalStateException) {
                    message = failure.getMessage();
                }
                String error = message;
                activity.runOnUiThread(() -> {
                    if (dialog.isShowing() && !activity.isDestroyed()) dialog.setMessage(error);
                });
            }
        }, "jarvis-admin-discovery").start();
    }

    static void fitSystemBars(View view) {
        view.setOnApplyWindowInsetsListener((target, insets) -> {
            if (Build.VERSION.SDK_INT >= 30) {
                Insets safe = insets.getInsets(WindowInsets.Type.systemBars()
                        | WindowInsets.Type.displayCutout() | WindowInsets.Type.ime());
                target.setPadding(safe.left, safe.top, safe.right, safe.bottom);
            } else {
                target.setPadding(insets.getSystemWindowInsetLeft(), insets.getSystemWindowInsetTop(),
                        insets.getSystemWindowInsetRight(), insets.getSystemWindowInsetBottom());
            }
            return insets;
        });
        view.requestApplyInsets();
    }
}
