package com.jarvis.companion;

import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.Context;
import android.widget.RemoteViews;

public final class VoiceWidget extends AppWidgetProvider {
    @Override public void onUpdate(Context context, AppWidgetManager manager, int[] ids) {
        RemoteViews view = new RemoteViews(context.getPackageName(), R.layout.widget_jarvis_voice);
        view.setOnClickPendingIntent(R.id.voiceWidgetButton, JarvisVoiceActivity.launchPendingIntent(context));
        manager.updateAppWidget(ids, view);
    }
}
