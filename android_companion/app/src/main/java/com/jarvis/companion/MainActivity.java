package com.jarvis.companion;

import android.Manifest;
import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.app.AlertDialog;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.provider.Settings;
import android.security.KeyChain;
import android.speech.tts.TextToSpeech;
import android.text.InputType;
import android.view.KeyEvent;
import android.view.View;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.Switch;
import android.widget.TextView;
import android.widget.ScrollView;
import android.widget.Toast;

import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

public class MainActivity extends Activity {

    private static final int REQ_CORE_PERMISSIONS = 3001;
    private static final int REQ_ADMIN_CERTIFICATE = 3002;
    private static final int REQ_ADMIN_INSTALL = 3003;
    private static final int MAX_CERTIFICATE_BYTES = 64 * 1024;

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

        api = new PhoneApiClient(this);
        askText = findViewById(R.id.askText);
        jarvisReply = findViewById(R.id.jarvisReply);
        ScrollView screen = findViewById(R.id.homeScreen);
        PhoneUi.fitSystemBars(screen);
        PhoneUi.centerContent(screen);
        findViewById(R.id.phoneSettings).setOnClickListener(v -> showSettings());
        findViewById(R.id.askButton).setOnClickListener(v -> askJarvis(askText.getText().toString()));
        askText.setOnKeyListener((view, key, event) -> {
            if ((key != KeyEvent.KEYCODE_ENTER && key != KeyEvent.KEYCODE_NUMPAD_ENTER)
                    || event.isShiftPressed()) return false;
            if (event.getAction() == KeyEvent.ACTION_DOWN && event.getRepeatCount() == 0) {
                askJarvis(askText.getText().toString());
            }
            return true;
        });
        findViewById(R.id.voiceSessionButton).setOnClickListener(v ->
                startActivity(new Intent(this, JarvisVoiceActivity.class)));
        findViewById(R.id.phoneDialer).setOnClickListener(v ->
                startActivity(new Intent(this, JarvisDialerActivity.class)));
        if (!getPackageManager().hasSystemFeature(PackageManager.FEATURE_TELEPHONY)) {
            findViewById(R.id.phoneDialer).setVisibility(View.GONE);
        }
        findViewById(R.id.phoneManagement).setOnClickListener(v ->
                startActivity(new Intent(this, JarvisManagementActivity.class)));
        findViewById(R.id.phoneBusiness).setOnClickListener(v ->
                startActivity(new Intent(this, JarvisManagementActivity.class).putExtra("crm", true)));
        findViewById(R.id.phoneMonitoring).setOnClickListener(v ->
                startActivity(new Intent(this, JarvisMonitoringActivity.class)));
        findViewById(R.id.phoneAdmin).setOnClickListener(v -> PhoneUi.openAdminCenter(this, this::pickAdminCertificate));

        tts = new TextToSpeech(this, statusCode -> {
            if (statusCode == TextToSpeech.SUCCESS) {
                ttsReady = true;
                tts.setLanguage(Locale.getDefault());
            }
        });

        // V30 is cloud-first. Once paired, the Samsung should not depend on the PC
        // or on a manual Start Link button.
        if (api.isPaired()) {
            startCloudLink();
        }
    }

    private void pickAdminCertificate() {
        Intent picker = new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE);
        picker.setType("*/*");
        startAdminCertificateActivity(picker, REQ_ADMIN_CERTIFICATE);
    }

    private void startAdminCertificateActivity(Intent intent, int requestCode) {
        try {
            startActivityForResult(intent, requestCode);
        } catch (ActivityNotFoundException | SecurityException failure) {
            Toast.makeText(this, R.string.phone_admin_cert_unavailable, Toast.LENGTH_LONG).show();
        }
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == REQ_ADMIN_INSTALL && resultCode == RESULT_OK) {
            Toast.makeText(this, R.string.phone_admin_cert_imported, Toast.LENGTH_LONG).show();
        }
        if (requestCode != REQ_ADMIN_CERTIFICATE || resultCode != RESULT_OK
                || data == null || data.getData() == null) return;
        Uri file = data.getData();
        if (!"content".equals(file.getScheme())) {
            Toast.makeText(this, R.string.phone_admin_cert_unreadable, Toast.LENGTH_LONG).show();
            return;
        }
        new Thread(() -> {
            try (InputStream source = getContentResolver().openInputStream(file);
                 ByteArrayOutputStream content = new ByteArrayOutputStream()) {
                if (source == null) throw new IOException();
                byte[] buffer = new byte[4096];
                int count;
                while ((count = source.read(buffer)) != -1) {
                    if (content.size() + count > MAX_CERTIFICATE_BYTES) throw new IOException();
                    content.write(buffer, 0, count);
                }
                if (content.size() == 0) throw new IOException();
                Intent installer = KeyChain.createInstallIntent();
                installer.putExtra(KeyChain.EXTRA_PKCS12, content.toByteArray());
                installer.putExtra(KeyChain.EXTRA_NAME, "JARVIS Samsung Admin");
                runOnUiThread(() -> {
                    if (!isDestroyed()) startAdminCertificateActivity(installer, REQ_ADMIN_INSTALL);
                });
            } catch (IOException | SecurityException failure) {
                runOnUiThread(() -> Toast.makeText(this, R.string.phone_admin_cert_unreadable, Toast.LENGTH_LONG).show());
            }
        }, "jarvis-admin-cert-import").start();
    }

    private void showSettings() {
        String details = PhoneApiClient.CLOUD + "\n" + api.deviceId() + "\n"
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
        Button androidSettings = new Button(this);
        androidSettings.setText(R.string.phone_android_settings);
        androidSettings.setOnClickListener(v -> new AlertDialog.Builder(this)
                .setTitle(R.string.phone_android_settings)
                .setMessage(R.string.phone_clear_data_warning)
                .setNegativeButton(android.R.string.cancel, null)
                .setPositiveButton(R.string.phone_android_settings, (confirmation, button) ->
                        startActivity(new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
                                Uri.fromParts("package", getPackageName(), null)))).show());
        settings.addView(androidSettings);
        if (!api.isPaired()) {
            Button pair = new Button(this);
            pair.setText(R.string.phone_register_device);
            settings.addView(pair);
            pair.setOnClickListener(v -> showPairingDialog(pair, connection));
        }
        ScrollView settingsScroll = new ScrollView(this);
        settingsScroll.addView(settings);
        AlertDialog dialog = new AlertDialog.Builder(this)
                .setTitle(R.string.phone_settings)
                .setView(settingsScroll)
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

    private void showPairingDialog(Button pair, TextView connection) {
        EditText code = new EditText(this);
        code.setInputType(InputType.TYPE_CLASS_NUMBER | InputType.TYPE_NUMBER_VARIATION_PASSWORD);
        code.setHint(R.string.phone_pairing_code);
        AlertDialog dialog = new AlertDialog.Builder(this)
                .setTitle(R.string.phone_register_device)
                .setMessage(R.string.phone_pairing_prompt)
                .setView(code)
                .setNegativeButton(android.R.string.cancel, null)
                .setPositiveButton(R.string.phone_register_device, null).create();
        dialog.setOnShowListener(ignored -> dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v -> {
            String entered = code.getText().toString().trim();
            if (!entered.matches("[0-9]{6}")) {
                code.setError(getString(R.string.phone_pairing_code));
                return;
            }
            v.setEnabled(false);
            new Thread(() -> {
                try {
                    api.pair(entered);
                    runOnUiThread(() -> {
                        if (isDestroyed()) return;
                        dialog.dismiss();
                        pair.setVisibility(View.GONE);
                        connection.setText(PhoneApiClient.CLOUD + "\n" + api.deviceId() + "\n"
                                + getString(R.string.phone_paired));
                        startCloudLink();
                    });
                } catch (Exception exception) {
                    runOnUiThread(() -> {
                        if (isDestroyed() || !dialog.isShowing()) return;
                        code.setError(getString(R.string.phone_pairing_failed));
                        v.setEnabled(true);
                    });
                }
            }, "jarvis-device-enrollment").start();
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
            jarvisReply.setText(R.string.jarvis_voice_unpaired);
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
        if (getPackageManager().hasSystemFeature(PackageManager.FEATURE_TELEPHONY)) {
            addIfMissing(wanted, Manifest.permission.CALL_PHONE);
            addIfMissing(wanted, Manifest.permission.READ_CALL_LOG);
            addIfMissing(wanted, Manifest.permission.READ_PHONE_STATE);
        }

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
