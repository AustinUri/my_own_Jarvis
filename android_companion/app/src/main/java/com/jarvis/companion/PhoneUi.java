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
import android.widget.Toast;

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

    static void openAdminCenter(Activity activity) {
        new AlertDialog.Builder(activity).setTitle(R.string.phone_admin_center)
                .setMessage(R.string.phone_admin_tunnel)
                .setNegativeButton(android.R.string.cancel, null)
                .setPositiveButton(R.string.phone_open_browser, (dialog, choice) -> {
                    try {
                        activity.startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse("http://localhost:18733/")));
                    } catch (ActivityNotFoundException exception) {
                        Toast.makeText(activity, R.string.phone_browser_unavailable, Toast.LENGTH_LONG).show();
                    }
                }).show();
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
