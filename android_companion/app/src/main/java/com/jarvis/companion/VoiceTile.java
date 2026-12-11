package com.jarvis.companion;

import android.content.Intent;
import android.os.Build;
import android.service.quicksettings.TileService;

public final class VoiceTile extends TileService {
    @Override public void onClick() {
        unlockAndRun(() -> {
            if (Build.VERSION.SDK_INT >= 34) {
                startActivityAndCollapse(JarvisVoiceActivity.launchPendingIntent(this));
            } else {
                startActivityAndCollapse(new Intent(this, JarvisVoiceActivity.class)
                        .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP));
            }
        });
    }
}
