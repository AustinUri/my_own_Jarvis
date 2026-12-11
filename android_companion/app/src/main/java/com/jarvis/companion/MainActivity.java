package com.jarvis.companion;

import android.Manifest;
import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.app.AlertDialog;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.content.pm.ActivityInfo;
import android.content.res.Configuration;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.provider.Settings;
import android.security.KeyChain;
import android.speech.tts.TextToSpeech;
import android.text.InputType;
import android.view.KeyEvent;
import android.view.View;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.view.ViewGroup.LayoutParams;
import android.view.inputmethod.InputMethodManager;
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
    private boolean deckOpen;
    private boolean deckFullscreen;
    private int normalOrientation;
    private CommandDeckView deck;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        setContentView(R.layout.activity_main);

        api = new PhoneApiClient(this);
        askText = findViewById(R.id.askText);
        jarvisReply = findViewById(R.id.jarvisReply);
        ScrollView screen = findViewById(R.id.homeScreen);
        LinearLayout home = findViewById(R.id.homeRoot);
        PhoneUi.fitSystemBars(home);
        PhoneUi.centerContent(screen);
        if (getResources().getConfiguration().screenWidthDp >= 720) {
            LinearLayout navigation = findViewById(R.id.homeNavigation);
            home.setOrientation(LinearLayout.HORIZONTAL);
            home.removeView(navigation);
            home.addView(navigation, 0, new LinearLayout.LayoutParams(dp(180), LayoutParams.MATCH_PARENT));
            screen.setLayoutParams(new LinearLayout.LayoutParams(0, LayoutParams.MATCH_PARENT, 1));
            navigation.setOrientation(LinearLayout.VERTICAL);
            for (int i = 0; i < navigation.getChildCount(); i++) {
                navigation.getChildAt(i).setLayoutParams(
                        new LinearLayout.LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.WRAP_CONTENT));
            }
        }
        findViewById(R.id.navChat).setOnClickListener(v -> showDestination(false));
        findViewById(R.id.navDeck).setOnClickListener(v -> {
            if (!deckOpen) normalOrientation = getResources().getConfiguration().orientation;
            showDestination(true);
        });
        deck = new CommandDeckView(this, findViewById(R.id.deckCommands), api, this::openDeckSurface,
                () -> new AudioMixerDialog(this, api).show());
        deckFullscreen = savedInstanceState != null && savedInstanceState.getBoolean("deckFullscreen");
        normalOrientation = savedInstanceState == null ? systemOrientation()
                : savedInstanceState.getInt("normalOrientation", Configuration.ORIENTATION_PORTRAIT);
        findViewById(R.id.deckDisplay).setOnClickListener(v -> showDeckDisplay());
        showDestination(savedInstanceState != null && savedInstanceState.getBoolean("deckOpen"));
        findViewById(R.id.phoneSettings).setOnClickListener(v -> showSettings());
        findViewById(R.id.dialerHealth).setOnClickListener(v ->
                startActivity(new Intent(this, CarrierCallDiagnosticsActivity.class)));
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
        findViewById(R.id.deckVoice).setOnClickListener(v ->
                startActivity(new Intent(this, JarvisVoiceActivity.class)));
        findViewById(R.id.deckNotifications).setOnClickListener(v -> startActivity(
                new Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(Settings.EXTRA_APP_PACKAGE, getPackageName())));
        findViewById(R.id.phoneDialer).setOnClickListener(v ->
                startActivity(new Intent(this, JarvisDialerActivity.class)));
        if (!getPackageManager().hasSystemFeature(PackageManager.FEATURE_TELEPHONY)) {
            findViewById(R.id.phoneDialer).setVisibility(View.GONE);
        }
        findViewById(R.id.phoneManagement).setOnClickListener(v ->
                startActivity(new Intent(this, JarvisManagementActivity.class)));
        findViewById(R.id.phoneBusiness).setOnClickListener(v -> {
            showDestination(false);
            startActivity(new Intent(this, JarvisManagementActivity.class).putExtra("crm", true));
        });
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

    private int dp(int value) {
        return Math.round(value * getResources().getDisplayMetrics().density);
    }

    private void showDestination(boolean deck) {
        deckOpen = deck;
        if (deck && askText.hasFocus()) {
            getSystemService(InputMethodManager.class).hideSoftInputFromWindow(askText.getWindowToken(), 0);
            askText.clearFocus();
        }
        findViewById(R.id.homeChat).setVisibility(deck ? View.GONE : View.VISIBLE);
        findViewById(R.id.homeDeck).setVisibility(deck ? View.VISIBLE : View.GONE);
        findViewById(R.id.navChat).setSelected(!deck);
        findViewById(R.id.navDeck).setSelected(deck);
        TextView pairing = findViewById(R.id.deckPairing);
        pairing.setText(api.isPaired() ? R.string.phone_device_registered : R.string.jarvis_voice_unpaired);
        ((TextView) findViewById(R.id.dialerHealth)).setText(DialerHealth.check(this));
        ScrollView screen = findViewById(R.id.homeScreen);
        screen.post(() -> screen.scrollTo(0, 0));
        if (!deck) deckFullscreen = false;
        applyDeckDisplay();
        this.deck.setActive(deck && visible);
    }

    private void showDeckDisplay() {
        String[] labels = {getString(R.string.phone_deck_auto), getString(R.string.phone_deck_portrait),
                getString(R.string.phone_deck_landscape)};
        new AlertDialog.Builder(this).setTitle(R.string.phone_deck_display)
                .setSingleChoiceItems(labels, getSharedPreferences("jarvis_deck", MODE_PRIVATE).getInt("deckOrientation", 0), (dialog, mode) -> {
                    getSharedPreferences("jarvis_deck", MODE_PRIVATE).edit().putInt("deckOrientation", mode).apply();
                    dialog.dismiss();
                    applyDeckDisplay();
                })
                .setNeutralButton(deckFullscreen ? R.string.phone_deck_windowed : R.string.phone_deck_fullscreen,
                        (dialog, which) -> {
                            deckFullscreen = !deckFullscreen;
                            applyDeckDisplay();
                        })
                .setNegativeButton(android.R.string.cancel, null).show();
    }

    private void applyDeckDisplay() {
        boolean handheld = !isInMultiWindowMode() && getResources().getConfiguration().smallestScreenWidthDp < 600;
        int choice = deckOpen && handheld
                ? getSharedPreferences("jarvis_deck", MODE_PRIVATE).getInt("deckOrientation", 0) : 0;
        boolean systemLocked = Settings.System.getInt(getContentResolver(), Settings.System.ACCELEROMETER_ROTATION, 1) == 0;
        int orientation = ActivityInfo.SCREEN_ORIENTATION_UNSPECIFIED;
        if (choice == 1) orientation = ActivityInfo.SCREEN_ORIENTATION_SENSOR_PORTRAIT;
        else if (choice == 2) orientation = ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE;
        else if (handheld && systemLocked) {
            orientation = normalOrientation == Configuration.ORIENTATION_LANDSCAPE
                    ? ActivityInfo.SCREEN_ORIENTATION_USER_LANDSCAPE : ActivityInfo.SCREEN_ORIENTATION_USER_PORTRAIT;
        }
        if (getRequestedOrientation() != orientation) setRequestedOrientation(orientation);
        boolean full = deckOpen && deckFullscreen && !isInMultiWindowMode();
        if (Build.VERSION.SDK_INT >= 30) {
            WindowInsetsController controller = getWindow().getInsetsController();
            if (controller != null) {
                controller.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
                if (full) controller.hide(WindowInsets.Type.systemBars());
                else controller.show(WindowInsets.Type.systemBars());
            }
        } else {
            int flags = View.SYSTEM_UI_FLAG_FULLSCREEN | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                    | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY;
            getWindow().getDecorView().setSystemUiVisibility(full ? flags : View.SYSTEM_UI_FLAG_VISIBLE);
        }
    }

    private int systemOrientation() {
        if (Settings.System.getInt(getContentResolver(), Settings.System.ACCELEROMETER_ROTATION, 1) != 0) {
            return getResources().getConfiguration().orientation;
        }
        int rotation = Settings.System.getInt(getContentResolver(), Settings.System.USER_ROTATION, 0);
        return rotation % 2 == 0 ? Configuration.ORIENTATION_PORTRAIT : Configuration.ORIENTATION_LANDSCAPE;
    }

    @Override
    public void onBackPressed() {
        if (deckOpen) showDestination(false);
        else super.onBackPressed();
    }

    @Override
    public void onMultiWindowModeChanged(boolean active, Configuration configuration) {
        super.onMultiWindowModeChanged(active, configuration);
        applyDeckDisplay();
    }

    @Override
    protected void onSaveInstanceState(Bundle state) {
        super.onSaveInstanceState(state);
        state.putBoolean("deckOpen", deckOpen);
        state.putBoolean("deckFullscreen", deckFullscreen);
        state.putInt("normalOrientation", normalOrientation);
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
        Button callDiagnostics = new Button(this);
        callDiagnostics.setText(R.string.carrier_call_diagnostics);
        callDiagnostics.setOnClickListener(v -> startActivity(
                new Intent(this, CarrierCallDiagnosticsActivity.class)));
        settings.addView(callDiagnostics);
        Button recordings = new Button(this);
        recordings.setText("Private call recordings");
        recordings.setOnClickListener(v -> startActivity(new Intent(this, CallRecordingsActivity.class)));
        settings.addView(recordings);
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

    private void openDeckSurface(DeckMode.Surface surface) {
        switch (surface) {
            case BUSINESS -> startActivity(new Intent(this, JarvisManagementActivity.class).putExtra("crm", true));
            case MONITORING -> startActivity(new Intent(this, JarvisMonitoringActivity.class));
            case ADMIN -> PhoneUi.openAdminCenter(this, this::pickAdminCertificate);
        }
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
        TextView pairing = findViewById(R.id.deckPairing);
        pairing.setText(api.isPaired() ? R.string.phone_device_registered : R.string.jarvis_voice_unpaired);
        visible = true;
        deck.setActive(deckOpen);
    }

    @Override
    protected void onPause() {
        visible = false;
        deck.setActive(false);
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
