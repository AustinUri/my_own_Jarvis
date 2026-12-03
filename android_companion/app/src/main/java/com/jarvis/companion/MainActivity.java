package com.jarvis.companion;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.os.Build;
import android.os.Bundle;
import android.speech.tts.TextToSpeech;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.Switch;
import android.widget.TextView;

import org.json.JSONObject;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

public final class MainActivity extends Activity {

    private static final int REQ_CORE_PERMISSIONS = 3001;

    private PhoneApiClient api;

    private EditText askText;
    private TextView jarvisReply;
    private TextToSpeech tts;
    private boolean ttsReady;
    private boolean visible;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        setContentView(R.layout.activity_main);

        // JARVIS_REMOVE_LEGACY_PAIRING_UI_V2
        // Legacy numeric pairing UI removed. Normal operation uses the
        // existing Oracle device credential / Device Bus connection.

        api = new PhoneApiClient(this);
        askText = findViewById(R.id.askText);
        jarvisReply = findViewById(R.id.jarvisReply);
        PhoneUi.fitSystemBars(findViewById(R.id.homeScreen));
        findViewById(R.id.phoneSettings).setOnClickListener(v -> showSettings());
        findViewById(R.id.askButton).setOnClickListener(v -> askJarvis(askText.getText().toString()));
        findViewById(R.id.voiceSessionButton).setOnClickListener(v ->
                startActivity(new Intent(this, JarvisVoiceActivity.class)));
        findViewById(R.id.phoneDialer).setOnClickListener(v ->
                startActivity(new Intent(this, JarvisDialerActivity.class)));
        findViewById(R.id.phoneManagement).setOnClickListener(v ->
                startActivity(new Intent(this, JarvisManagementActivity.class)));
        findViewById(R.id.phoneBusiness).setOnClickListener(v ->
                startActivity(new Intent(this, JarvisManagementActivity.class).putExtra("crm", true)));

        tts = new TextToSpeech(this, statusCode -> {
            if (statusCode == TextToSpeech.SUCCESS) {
                ttsReady = true;
                tts.setLanguage(Locale.getDefault());
            }
        });

        ensurePermissions();

        // V30 is cloud-first. Once paired, the Samsung should not depend on the PC
        // or on a manual Start Link button.
        if (api.isPaired()) {
            startCloudLink();
        }
    }

    private void showSettings() {
        String details = PhoneApiClient.CLOUD + "\n" + PhoneApiClient.DEVICE_ID + "\n"
                + getString(api.isPaired() ? R.string.phone_paired : R.string.jarvis_voice_unpaired);
        LinearLayout settings = new LinearLayout(this);
        settings.setOrientation(LinearLayout.VERTICAL);
        int inset = (int) (24 * getResources().getDisplayMetrics().density);
        settings.setPadding(inset, 0, inset, 0);
        TextView connection = new TextView(this);
        connection.setText(details);
        connection.setTextIsSelectable(true);
        settings.addView(connection);
        Switch replies = new Switch(this);
        replies.setText(R.string.phone_voice_replies);
        replies.setMinHeight(2 * inset);
        replies.setChecked(api.prefs().getBoolean("voice_replies_enabled", true));
        replies.setOnCheckedChangeListener((view, checked) -> api.prefs().edit()
                .putBoolean("voice_replies_enabled", checked).apply());
        settings.addView(replies);
        AlertDialog dialog = new AlertDialog.Builder(this)
                .setTitle(R.string.phone_settings)
                .setView(settings)
                .setNeutralButton(R.string.phone_test_connection, null)
                .setPositiveButton(android.R.string.ok, null)
                .create();
        dialog.setOnShowListener(ignored -> dialog.getButton(AlertDialog.BUTTON_NEUTRAL)
                .setOnClickListener(v -> {
                    dialog.getButton(AlertDialog.BUTTON_NEUTRAL).setEnabled(false);
                    new Thread(() -> {
                        String result;
                        try {
                            api.health();
                            result = getString(R.string.phone_oracle_online);
                        } catch (Exception ex) {
                            result = getString(R.string.jarvis_voice_oracle_failed);
                        }
                        String message = result;
                        runOnUiThread(() -> {
                            if (dialog.isShowing()) {
                                connection.setText(details + "\n\n" + message);
                                dialog.getButton(AlertDialog.BUTTON_NEUTRAL).setEnabled(true);
                            }
                        });
                    }, "jarvis-connection-check").start();
                }));
        dialog.show();
    }

    private void askJarvis(String text) {
        String clean = text == null ? "" : text.trim();
        if (clean.isEmpty()) {
            jarvisReply.setText("Enter a message for JARVIS.");
            return;
        }

        if (!api.isPaired()) {
            jarvisReply.setText("Pair the Samsung with JARVIS Cloud first.");
            return;
        }

        jarvisReply.setText("JARVIS is thinking…");
        askText.setText("");

        new Thread(() -> {
            try {
                JSONObject result = api.askJarvis(clean);
                String reply = result.optString("text", "").trim();
                if (reply.isEmpty()) {
                    reply = "JARVIS returned no text response.";
                }

                final String answer = reply;
                runOnUiThread(() -> {
                    if (isDestroyed()) return;
                    jarvisReply.setText(answer);
                    if (visible && api.prefs().getBoolean("voice_replies_enabled", true) && ttsReady
                            && JarvisSpeechLocale.applyToTts(tts, answer)) {
                        tts.speak(
                                answer,
                                TextToSpeech.QUEUE_FLUSH,
                                null,
                                "jarvis-v30-reply"
                        );
                    }
                });

            } catch (Exception ex) {
                runOnUiThread(() ->
                        jarvisReply.setText(
                                "JARVIS request failed:\n" + ex.getMessage()
                        ));
            }
        }, "jarvis-mobile-chat").start();
    }

    @Override
    protected void onResume() {
        super.onResume();
        visible = true;
    }

    @Override
    protected void onPause() {
        visible = false;
        if (tts != null) tts.stop();
        super.onPause();
    }

    private void startCloudLink() {
        if (!api.isPaired()) {
            return;
        }

        ensurePermissions();

        api.prefs()
                .edit()
                .putBoolean("companion_enabled", true)
                .apply();

        Intent service = new Intent(
                this,
                JarvisForegroundService.class
        );

        if (Build.VERSION.SDK_INT >= 26) {
            startForegroundService(service);
        } else {
            startService(service);
        }
    }

    private void ensurePermissions() {
        List<String> wanted = new ArrayList<>();

        addIfMissing(wanted, Manifest.permission.READ_CALENDAR);
        addIfMissing(wanted, Manifest.permission.READ_CONTACTS);
        addIfMissing(wanted, Manifest.permission.CALL_PHONE);
        addIfMissing(wanted, Manifest.permission.READ_CALL_LOG);
        addIfMissing(wanted, Manifest.permission.READ_PHONE_STATE);

        if (Build.VERSION.SDK_INT >= 33) {
            addIfMissing(wanted, Manifest.permission.POST_NOTIFICATIONS);
        }

        if (!wanted.isEmpty()) {
            requestPermissions(
                    wanted.toArray(new String[0]),
                    REQ_CORE_PERMISSIONS
            );
        }
    }

    private void addIfMissing(
            List<String> list,
            String permission
    ) {
        if (checkSelfPermission(permission)
                != PackageManager.PERMISSION_GRANTED) {
            list.add(permission);
        }
    }

    @Override
    protected void onDestroy() {
        if (tts != null) {
            tts.stop();
            tts.shutdown();
            tts = null;
        }
        super.onDestroy();
    }
}
