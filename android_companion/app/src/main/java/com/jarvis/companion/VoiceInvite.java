package com.jarvis.companion;

import android.Manifest;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.os.Build;

import org.json.JSONObject;

import java.util.UUID;

final class VoiceInvite {
    static final String CHANNEL = "jarvis_voice_incoming";
    static final int NOTIFICATION = 3441;
    private static final String PREFS = "jarvis_voice_invites";

    private VoiceInvite() {}

    static synchronized JSONObject notifyPhone(Context context) throws Exception {
        NotificationManager notifications = context.getSystemService(NotificationManager.class);
        if (!notifications.areNotificationsEnabled() || (Build.VERSION.SDK_INT >= 33
                && context.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED)) {
            throw new IllegalStateException("JARVIS voice notifications are disabled");
        }
        NotificationChannel channel = new NotificationChannel(CHANNEL,
                context.getString(R.string.phone_incoming_channel), NotificationManager.IMPORTANCE_HIGH);
        notifications.createNotificationChannel(channel);
        if (notifications.getNotificationChannel(CHANNEL).getImportance() == NotificationManager.IMPORTANCE_NONE) {
            throw new IllegalStateException("JARVIS incoming voice channel is disabled");
        }
        SharedPreferences state = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        long now = System.currentTimeMillis();
        long last = state.getLong("last", 0);
        if (now >= last && now - last < 60_000) {
            throw new IllegalStateException("A JARVIS invitation was already sent in the last minute");
        }
        String id = UUID.randomUUID().toString();
        state.edit().putLong("last", now).putString("id", id).putLong("expires", now + 60_000).apply();
        Intent answer = new Intent(context, JarvisVoiceActivity.class)
                .putExtra(JarvisVoiceActivity.INVITE_ID, id)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        PendingIntent incoming = PendingIntent.getActivity(context, NOTIFICATION, answer,
                PendingIntent.FLAG_CANCEL_CURRENT | PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_ONE_SHOT);
        Notification notification = new Notification.Builder(context, CHANNEL)
                .setSmallIcon(android.R.drawable.sym_call_incoming)
                .setContentTitle(context.getString(R.string.phone_incoming_title))
                .setContentText(context.getString(R.string.phone_incoming_ready))
                .setContentIntent(incoming)
                .setCategory(Notification.CATEGORY_CALL)
                .setVisibility(Notification.VISIBILITY_PRIVATE)
                .setTimeoutAfter(60_000)
                .setAutoCancel(true)
                .addAction(new Notification.Action.Builder(null, context.getString(R.string.phone_answer), incoming).build())
                .build();
        notifications.notify(NOTIFICATION, notification);
        return new JSONObject().put("ok", true).put("state", "notification_posted").put("expires_in_seconds", 60);
    }

    static synchronized boolean consume(Context context, String id) {
        SharedPreferences state = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        long now = System.currentTimeMillis();
        if (!id.equals(state.getString("id", "")) || now < state.getLong("last", 0)
                || now >= state.getLong("expires", 0)) return false;
        state.edit().remove("id").remove("expires").apply();
        context.getSystemService(NotificationManager.class).cancel(NOTIFICATION);
        return true;
    }
}
