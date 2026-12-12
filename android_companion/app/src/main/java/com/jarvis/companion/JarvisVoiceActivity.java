package com.jarvis.companion;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.media.AudioAttributes;
import android.media.AudioDeviceInfo;
import android.media.AudioManager;
import android.media.ToneGenerator;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.SystemClock;
import android.provider.Settings;
import android.speech.ModelDownloadListener;
import android.speech.RecognitionListener;
import android.speech.RecognitionSupport;
import android.speech.RecognitionSupportCallback;
import android.speech.RecognizerIntent;
import android.speech.SpeechRecognizer;
import android.speech.tts.TextToSpeech;
import android.speech.tts.UtteranceProgressListener;
import android.speech.tts.Voice;
import android.view.View;
import android.view.MotionEvent;
import android.widget.Button;
import android.widget.EditText;
import android.widget.TextView;

import java.util.List;
import java.util.Locale;

public final class JarvisVoiceActivity extends Activity {
    static final String INVITE_ID = "voice_invite_id";
    private static final int MICROPHONE = 3401;

    static PendingIntent launchPendingIntent(Context context) {
        Intent intent = new Intent(context, JarvisVoiceActivity.class)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP);
        return PendingIntent.getActivity(context, 0, intent, PendingIntent.FLAG_IMMUTABLE);
    }

    private PhoneApiClient api;
    private TextView status, answer, metrics;
    private EditText input;
    private Button muteButton, speakerButton, languageButton, listenButton;
    private VoiceWaveform waveform;
    private AudioManager audio;
    private TextToSpeech tts, hebrewTts;
    private WhisperTurn whisper;
    private boolean hebrewTtsReady;
    private long sttMs, oracleMs, listeningStarted;
    private SpeechRecognizer recognizer;
    private String language, activeLanguage;
    private boolean visible, ttsReady, muted, speaking, listening, busy, probing;
    private boolean recordingRequested;
    private boolean toggleTalk;
    private String pendingRecognition;
    private boolean nativeSpeechStarted, pendingSpeechVerified;
    private ToneGenerator startTone;
    private long audioReadyAt;
    private boolean ownsAudio, speaker;
    private int turn;
    private int capture;
    private long playbackRequested;

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        api = new PhoneApiClient(this);
        String invite = getIntent().getStringExtra(INVITE_ID);
        if (invite != null && saved == null && !VoiceInvite.consume(this, invite)) {
            finish();
            return;
        }
        setContentView(R.layout.activity_jarvis_voice);
        PhoneUi.fitSystemBars(findViewById(R.id.voiceScreen));
        status = findViewById(R.id.callState);
        answer = findViewById(R.id.callAnswer);
        metrics = findViewById(R.id.callMetrics);
        input = findViewById(R.id.callText);
        waveform = findViewById(R.id.voiceWaveform);
        muteButton = findViewById(R.id.callMute);
        speakerButton = findViewById(R.id.callSpeaker);
        languageButton = findViewById(R.id.callLanguage);
        listenButton = findViewById(R.id.callListen);
        audio = getSystemService(AudioManager.class);
        language = api.prefs().getString("voice_input_language",
                api.prefs().getBoolean("voice_hebrew", "he".equals(Locale.getDefault().getLanguage()))
                        ? "he-IL" : "en-US");
        toggleTalk = api.prefs().getBoolean("voice_toggle_talk", false);
        if (invite != null) ((TextView) findViewById(R.id.callTitle)).setText(R.string.phone_incoming_title);
        languageButton.setOnClickListener(v -> chooseLanguage());
        listenButton.setOnClickListener(v -> {
            if (recordingRequested) releaseListening();
            else requestListening();
        });
        listenButton.setOnTouchListener((view, event) -> {
            if (toggleTalk) return false;
            switch (event.getActionMasked()) {
                case MotionEvent.ACTION_DOWN -> requestListening();
                case MotionEvent.ACTION_UP -> releaseListening();
                case MotionEvent.ACTION_CANCEL -> {
                    if (!recordingRequested) return true;
                    discardRecognizer();
                    showState(R.string.phone_ready, VoiceWaveform.IDLE);
                }
            }
            return true;
        });
        findViewById(R.id.callSettings).setOnClickListener(v -> openSettings());
        findViewById(R.id.callSend).setOnClickListener(v -> {
            String text = input.getText().toString().trim();
            if (text.isEmpty() || busy || speaking) return;
            discardRecognizer();
            input.setText("");
            sttMs = 0;
            submit(text);
        });
        findViewById(R.id.callHangup).setOnClickListener(v -> finish());
        muteButton.setOnClickListener(v -> toggleMute());
        speakerButton.setOnClickListener(v -> toggleSpeaker());
        tts = new TextToSpeech(this, state -> runOnUiThread(() -> ttsReady = state == TextToSpeech.SUCCESS));
        configurePlayback(tts);
        if (tts.getEngines().stream().anyMatch(engine -> "com.reecedunn.espeak".equals(engine.name))) {
            hebrewTts = new TextToSpeech(this, state ->
                    runOnUiThread(() -> hebrewTtsReady = state == TextToSpeech.SUCCESS), "com.reecedunn.espeak");
            configurePlayback(hebrewTts);
        }
        updateLanguage();
        showState(invite == null ? R.string.phone_ready : R.string.phone_incoming_ready, VoiceWaveform.IDLE);
    }

    private void configurePlayback(TextToSpeech engine) {
        engine.setAudioAttributes(new AudioAttributes.Builder()
                .setUsage(AudioAttributes.USAGE_VOICE_COMMUNICATION)
                .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH).build());
        engine.setOnUtteranceProgressListener(new UtteranceProgressListener() {
            @Override public void onStart(String id) {
                runOnUiThread(() -> {
                    if (visible && speaking && id.startsWith(turn + ":")) {
                        metrics.setText(getString(R.string.phone_latency_playback, metrics.getText(),
                                SystemClock.elapsedRealtime() - playbackRequested));
                    }
                });
            }
            @Override public void onDone(String id) { runOnUiThread(() -> spoken(id, true)); }
            @Override public void onError(String id) { runOnUiThread(() -> spoken(id, false)); }
        });
    }

    private void chooseLanguage() {
        if (busy || speaking) return;
        discardRecognizer();
        new AlertDialog.Builder(this).setTitle(R.string.jarvis_voice_language)
                .setItems(R.array.jarvis_voice_languages, (dialog, choice) -> {
                    language = new String[]{"en-US", "he-IL", "auto", "android-en"}[choice];
                    api.prefs().edit().putString("voice_input_language", language).apply();
                    updateLanguage();
                    showState(R.string.phone_ready, VoiceWaveform.IDLE);
                }).show();
    }

    private void updateLanguage() {
        String label = switch (language) {
            case "he-IL" -> "עברית";
            case "auto" -> getString(R.string.phone_voice_mixed);
            case "android-en" -> getString(R.string.phone_voice_android_english);
            default -> "English";
        };
        languageButton.setText(getString(R.string.phone_language_format, label));
    }

    private void requestListening() {
        if (busy || probing || listening || recordingRequested) return;
        if (!api.isPaired()) {
            showState(R.string.jarvis_voice_unpaired, VoiceWaveform.IDLE);
            return;
        }
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO}, MICROPHONE);
            return;
        }
        if (speaking) {
            speaking = false;
            ++turn;
            if (tts != null) tts.stop();
            if (hebrewTts != null) hebrewTts.stop();
            audioReadyAt = SystemClock.elapsedRealtime() + 350;
        }
        recordingRequested = true;
        int attempt = ++capture;
        if (startTone == null) {
            try { startTone = new ToneGenerator(AudioManager.STREAM_MUSIC, 45); }
            catch (RuntimeException ignored) { }
        }
        showState(R.string.phone_voice_starting, VoiceWaveform.IDLE);
        status.postDelayed(() -> {
            if (!visible || !recordingRequested || capture != attempt) return;
            if (startTone != null) startTone.startTone(ToneGenerator.TONE_PROP_BEEP, 120);
            status.postDelayed(() -> {
                if (!visible || !recordingRequested || capture != attempt) return;
                beginRecognition();
            }, 350);
        }, Math.max(0, audioReadyAt - SystemClock.elapsedRealtime()));
    }

    private void releaseListening() {
        if (!recordingRequested) return;
        recordingRequested = false;
        if (pendingRecognition != null) {
            String transcript = pendingRecognition;
            pendingRecognition = null;
            finishNativeTranscript(transcript, pendingSpeechVerified);
        } else if (!listening) {
            discardRecognizer();
            showState(R.string.phone_ready, VoiceWaveform.IDLE);
        } else if ("android-en".equals(language)) {
            try { recognizer.stopListening(); }
            catch (RuntimeException failure) {
                discardRecognizer();
                showState(R.string.phone_recognition_failed, VoiceWaveform.IDLE);
            }
        } else {
            whisper.release();
        }
    }

    @Override public void onRequestPermissionsResult(int code, String[] permissions, int[] results) {
        super.onRequestPermissionsResult(code, permissions, results);
        if (code != MICROPHONE || results.length == 0) return;
        if (results[0] == PackageManager.PERMISSION_GRANTED) showState(R.string.phone_ready, VoiceWaveform.IDLE);
        else showState(R.string.phone_microphone_denied, VoiceWaveform.IDLE);
    }

    private void beginRecognition() {
        muted = false;
        updateMute();
        if ("android-en".equals(language)) prepareLocal(false);
        else listenWithWhisper();
    }

    private void listenWithWhisper() {
        if (!visible || muted) return;
        if (!claimAudio()) {
            recordingRequested = false;
            showState(R.string.phone_audio_busy, VoiceWaveform.IDLE);
            return;
        }
        if (whisper == null) whisper = new WhisperTurn(this);
        int attempt = ++capture;
        listening = true;
        showState(R.string.jarvis_voice_listening, VoiceWaveform.LISTENING);
        String modelLanguage = language.startsWith("he") ? "he" : "auto".equals(language) ? "auto" : "en";
        whisper.start(modelLanguage, new WhisperTurn.Listener() {
            @Override public void level(float rms) {
                runOnUiThread(() -> {
                    if (visible && listening && attempt == capture) waveform.updateLevel(rms);
                });
            }
            @Override public void decoding() {
                runOnUiThread(() -> {
                    if (visible && listening && attempt == capture)
                        showState(R.string.phone_transcribing, VoiceWaveform.IDLE);
                });
            }
            @Override public void finished(String transcript, long inferenceMs, boolean failed) {
                runOnUiThread(() -> {
                    if (!visible || !listening || attempt != capture) return;
                    listening = recordingRequested = false;
                    if (failed || transcript.isEmpty()) {
                        showState(failed ? R.string.phone_whisper_failed : R.string.jarvis_voice_no_speech,
                                VoiceWaveform.IDLE);
                    } else {
                        sttMs = inferenceMs;
                        reviewTranscript(transcript);
                    }
                });
            }
        });
    }

    private void prepareLocal(boolean download) {
        if (busy || speaking || probing) return;
        boolean requested = recordingRequested;
        discardRecognizer();
        recordingRequested = requested;
        activeLanguage = "en-US";
        boolean hasLocalEngine = Build.VERSION.SDK_INT >= 31 && SpeechRecognizer.isOnDeviceRecognitionAvailable(this);
        boolean canManageProviderPacks = download && Build.VERSION.SDK_INT >= 33
                && SpeechRecognizer.isRecognitionAvailable(this);
        if (!hasLocalEngine && !canManageProviderPacks) {
            recordingRequested = false;
            showState(R.string.phone_no_local_engine, VoiceWaveform.IDLE);
            return;
        }
        try {
            // The default service may expose pack management even when Android has no dedicated local engine.
            // Use it here for metadata/downloads only. Microphone access requires the separate consent flow.
            SpeechRecognizer selected = hasLocalEngine ? SpeechRecognizer.createOnDeviceSpeechRecognizer(this)
                    : SpeechRecognizer.createSpeechRecognizer(this);
            int packReady = hasLocalEngine ? R.string.phone_pack_ready : R.string.phone_provider_pack_ready;
            recognizer = selected;
            bindRecognition(selected);
            if (Build.VERSION.SDK_INT < 33) {
                if (download) showState(R.string.phone_manage_speech_pack, VoiceWaveform.IDLE);
                else listen();
                return;
            }
            probing = true;
            showState(R.string.phone_checking_pack, VoiceWaveform.IDLE);
            selected.checkRecognitionSupport(recognitionIntent("en-US"), getMainExecutor(),
                    new RecognitionSupportCallback() {
                        @Override public void onSupportResult(RecognitionSupport support) {
                            if (recognizer != selected) return;
                            probing = false;
                            String installed = SpeechLanguage.match("en-US", support.getInstalledOnDeviceLanguages());
                            if (installed != null) {
                                activeLanguage = installed;
                                if (download) showState(packReady, VoiceWaveform.IDLE);
                                else listen();
                            } else if (SpeechLanguage.match("en-US", support.getPendingOnDeviceLanguages()) != null) {
                                recordingRequested = false;
                                showState(R.string.phone_pack_pending, VoiceWaveform.IDLE);
                            } else {
                                String offered = SpeechLanguage.match("en-US", support.getSupportedOnDeviceLanguages());
                                if (offered == null) {
                                    recordingRequested = false;
                                    showState(R.string.phone_unsupported_pack, VoiceWaveform.IDLE);
                                }
                                else if (download) downloadPack(selected, offered, packReady);
                                else {
                                    recordingRequested = false;
                                    showState(R.string.phone_pack_missing, VoiceWaveform.IDLE);
                                }
                            }
                        }

                        @Override public void onError(int error) {
                            if (recognizer != selected) return;
                            probing = false;
                            if (error == SpeechRecognizer.ERROR_CANNOT_CHECK_SUPPORT) {
                                if (download) downloadPack(selected, "en-US", packReady);
                                else listen();
                            } else {
                                recordingRequested = false;
                                showState(recognitionError(error), VoiceWaveform.IDLE);
                            }
                        }
                    });
        } catch (RuntimeException failure) {
            discardRecognizer();
            showState(R.string.phone_manage_speech_pack, VoiceWaveform.IDLE);
        }
    }

    private Intent recognitionIntent(String tag) {
        Intent intent = new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
                .putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
                .putExtra(RecognizerIntent.EXTRA_LANGUAGE, tag)
                .putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 1);
        intent.putExtra(RecognizerIntent.EXTRA_PREFER_OFFLINE, true);
        return intent;
    }

    private void downloadPack(SpeechRecognizer selected, String tag, int packReady) {
        showState(R.string.phone_pack_pending, VoiceWaveform.IDLE);
        try {
            if (Build.VERSION.SDK_INT >= 34) {
                selected.triggerModelDownload(recognitionIntent(tag), getMainExecutor(), new ModelDownloadListener() {
                    @Override public void onProgress(int percent) {
                        if (recognizer == selected) status.setText(getString(R.string.phone_pack_progress, percent));
                    }
                    @Override public void onSuccess() {
                        if (recognizer == selected) showState(packReady, VoiceWaveform.IDLE);
                    }
                    @Override public void onScheduled() {}
                    @Override public void onError(int error) {
                        if (recognizer == selected) showState(R.string.phone_manage_speech_pack, VoiceWaveform.IDLE);
                    }
                });
            } else if (Build.VERSION.SDK_INT >= 33) selected.triggerModelDownload(recognitionIntent(tag));
        } catch (RuntimeException failure) {
            showState(R.string.phone_manage_speech_pack, VoiceWaveform.IDLE);
        }
    }

    private void bindRecognition(SpeechRecognizer selected) {
        selected.setRecognitionListener(new RecognitionListener() {
            @Override public void onReadyForSpeech(Bundle params) {}
            @Override public void onBeginningOfSpeech() {
                if (recognizer == selected && listening) nativeSpeechStarted = true;
            }
            @Override public void onRmsChanged(float value) {
                if (recognizer == selected && listening) waveform.updateLevel(value);
            }
            @Override public void onBufferReceived(byte[] data) {}
            @Override public void onEndOfSpeech() {
                listeningStarted = SystemClock.elapsedRealtime();
                if (recognizer == selected && listening) showState(R.string.phone_transcribing, VoiceWaveform.IDLE);
            }
            @Override public void onPartialResults(Bundle results) {}
            @Override public void onEvent(int type, Bundle params) {}
            @Override public void onError(int error) {
                if (recognizer != selected || !listening) return;
                listening = false;
                recordingRequested = false;
                showState(recognitionError(error), VoiceWaveform.IDLE);
            }
            @Override public void onResults(Bundle result) {
                if (recognizer != selected || !listening) return;
                listening = false;
                List<String> matches = result.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION);
                if (matches == null || matches.isEmpty() || matches.get(0).trim().isEmpty()) {
                    recordingRequested = false;
                    showState(R.string.jarvis_voice_no_speech, VoiceWaveform.IDLE);
                } else {
                    sttMs = listeningStarted == 0 ? 0 : SystemClock.elapsedRealtime() - listeningStarted;
                    String transcript = VoiceEndpoint.acceptedTranscript(matches.get(0), "en");
                    if (transcript.isEmpty()) {
                        recordingRequested = false;
                        showState(R.string.jarvis_voice_no_speech, VoiceWaveform.IDLE);
                    } else {
                        float[] scores = result.getFloatArray(SpeechRecognizer.CONFIDENCE_SCORES);
                        boolean verified = nativeSpeechStarted && scores != null && scores.length > 0
                                && scores[0] >= 0.85f && scores[0] <= 1.0f;
                        if (recordingRequested) {
                            pendingRecognition = transcript;
                            pendingSpeechVerified = verified;
                        } else finishNativeTranscript(transcript, verified);
                    }
                }
            }
        });
    }

    private int recognitionError(int error) {
        if (error == SpeechRecognizer.ERROR_LANGUAGE_NOT_SUPPORTED) return R.string.phone_unsupported_pack;
        if (error == SpeechRecognizer.ERROR_LANGUAGE_UNAVAILABLE) return R.string.phone_pack_missing;
        if (error == SpeechRecognizer.ERROR_INSUFFICIENT_PERMISSIONS) return R.string.phone_microphone_denied;
        if (error == SpeechRecognizer.ERROR_NO_MATCH || error == SpeechRecognizer.ERROR_SPEECH_TIMEOUT) {
            return R.string.jarvis_voice_no_speech;
        }
        return R.string.phone_recognition_failed;
    }

    private void listen() {
        if (!visible || muted || !recordingRequested || recognizer == null) return;
        if (!claimAudio()) {
            recordingRequested = false;
            showState(R.string.phone_audio_busy, VoiceWaveform.IDLE);
            return;
        }
        listening = true;
        nativeSpeechStarted = false;
        listeningStarted = 0;
        showState(R.string.jarvis_voice_listening, VoiceWaveform.LISTENING);
        try {
            recognizer.startListening(recognitionIntent(activeLanguage));
            int attempt = capture;
            status.postDelayed(() -> {
                if (!visible || capture != attempt || (!recordingRequested && !listening)) return;
                discardRecognizer();
                showState(R.string.jarvis_voice_no_speech, VoiceWaveform.IDLE);
            }, 15_000);
        } catch (RuntimeException failure) {
            discardRecognizer();
            showState(R.string.phone_recognition_failed, VoiceWaveform.IDLE);
        }
    }

    private void reviewTranscript(String transcript) {
        recordingRequested = false;
        if (!input.getText().toString().trim().isEmpty()) {
            showState(R.string.phone_voice_draft_retained, VoiceWaveform.IDLE);
            return;
        }
        input.setText(transcript);
        showState(R.string.phone_voice_review, VoiceWaveform.IDLE);
    }

    private void finishNativeTranscript(String transcript, boolean verified) {
        if (verified && input.getText().toString().trim().isEmpty()) submit(transcript);
        else reviewTranscript(transcript);
    }

    private void submit(String transcript) {
        if (!api.isPaired()) {
            showState(R.string.jarvis_voice_unpaired, VoiceWaveform.IDLE);
            return;
        }
        busy = true;
        int request = ++turn;
        showState(R.string.phone_waiting, VoiceWaveform.IDLE);
        metrics.setText("");
        answer.setText(transcript);
        new Thread(() -> {
            long started = SystemClock.elapsedRealtime();
            String reply;
            int error = 0;
            try {
                reply = api.askJarvis(transcript, true).optString("text", "").trim();
                if (reply.isEmpty()) error = R.string.phone_reply_empty;
            } catch (java.net.SocketTimeoutException failure) {
                reply = "";
                error = R.string.phone_reply_timeout;
            } catch (Exception failure) {
                reply = "";
                error = R.string.jarvis_voice_oracle_failed;
            }
            String result = reply;
            int replyError = error;
            long elapsed = SystemClock.elapsedRealtime() - started;
            runOnUiThread(() -> {
                if (!visible || request != turn) return;
                busy = false;
                oracleMs = elapsed;
                metrics.setText(getString(R.string.phone_latency, sttMs, oracleMs));
                if (replyError != 0) {
                    input.setText(transcript);
                    showState(replyError, VoiceWaveform.IDLE);
                    return;
                }
                answer.setText(transcript + "\n\n" + result);
                String tag = JarvisSpeechLocale.containsHebrew(result) ? "he-IL" : "en-US";
                TextToSpeech output = tag.startsWith("he") && hebrewTtsReady ? hebrewTts : tts;
                Voice voice = offlineVoice(output, tag);
                if (voice == null && output != tts) {
                    output = tts;
                    voice = offlineVoice(output, tag);
                }
                if (voice == null || !claimAudio() || output.setVoice(voice) != TextToSpeech.SUCCESS) {
                    showState(R.string.jarvis_voice_tts_missing, VoiceWaveform.IDLE);
                    return;
                }
                speaking = true;
                showState(R.string.phone_speaking, VoiceWaveform.SPEAKING);
                String id = request + ":reply";
                playbackRequested = SystemClock.elapsedRealtime();
                if (output.speak(result, TextToSpeech.QUEUE_FLUSH, null, id) == TextToSpeech.ERROR) spoken(id, false);
            });
        }, "jarvis-oracle-voice").start();
    }

    private Voice offlineVoice(TextToSpeech engine, String tag) {
        if (engine == null || (engine == tts && !ttsReady)) return null;
        var voices = engine.getVoices();
        if (voices == null) return null;
        Locale desired = Locale.forLanguageTag(tag);
        Voice alternative = null;
        for (Voice voice : voices) {
            if (voice.isNetworkConnectionRequired() || !desired.getLanguage().equals(voice.getLocale().getLanguage())
                    || (voice.getFeatures() != null && voice.getFeatures().contains(TextToSpeech.Engine.KEY_FEATURE_NOT_INSTALLED))) continue;
            if (voice.getLocale().equals(desired)) return voice;
            alternative = voice;
        }
        return alternative;
    }

    private void spoken(String id, boolean success) {
        if (!visible || !speaking || !id.startsWith(turn + ":")) return;
        speaking = false;
        audioReadyAt = SystemClock.elapsedRealtime() + 350;
        showState(success ? (muted ? R.string.phone_muted : R.string.phone_ready)
                : R.string.jarvis_voice_tts_missing, VoiceWaveform.IDLE);
    }

    private void toggleMute() {
        muted = !muted;
        if (muted && (recordingRequested || listening)) discardRecognizer();
        updateMute();
        if (!speaking && !busy) showState(muted ? R.string.phone_muted : R.string.phone_ready, VoiceWaveform.IDLE);
    }

    private void updateMute() {
        muteButton.setText(muted ? R.string.phone_unmute : R.string.phone_mute);
        muteButton.setSelected(muted);
    }

    private boolean claimAudio() {
        int mode = audio.getMode();
        if (ownsAudio && mode == AudioManager.MODE_IN_COMMUNICATION) return true;
        // Android can drop the communication mode while JARVIS waits for Oracle.
        if (mode != AudioManager.MODE_NORMAL) return false;
        audio.setMode(AudioManager.MODE_IN_COMMUNICATION);
        ownsAudio = true;
        return true;
    }

    private void toggleSpeaker() {
        if (!claimAudio()) {
            showState(R.string.phone_audio_busy, VoiceWaveform.IDLE);
            return;
        }
        if (Build.VERSION.SDK_INT >= 31) {
            if (speaker) {
                audio.clearCommunicationDevice();
            } else {
                boolean routed = false;
                for (AudioDeviceInfo device : audio.getAvailableCommunicationDevices()) {
                    if (device.getType() == AudioDeviceInfo.TYPE_BUILTIN_SPEAKER) {
                        routed = audio.setCommunicationDevice(device);
                        break;
                    }
                }
                if (!routed) {
                    showState(R.string.phone_speaker_unavailable, VoiceWaveform.IDLE);
                    return;
                }
            }
        } else audio.setSpeakerphoneOn(!speaker);
        speaker = !speaker;
        speakerButton.setText(speaker ? R.string.phone_speaker_on : R.string.phone_speaker);
        speakerButton.setSelected(speaker);
    }

    private void showState(int message, int wave) {
        status.setText(message);
        waveform.showState(wave);
        listenButton.setText(recordingRequested ? R.string.phone_voice_release
                : toggleTalk ? R.string.phone_voice_toggle : R.string.phone_voice_hold);
    }

    private void openSettings() {
        new AlertDialog.Builder(this).setTitle(R.string.phone_speech_settings)
                .setMessage(R.string.phone_offline_speech_help)
                .setNeutralButton(toggleTalk ? R.string.phone_voice_hold : R.string.phone_voice_toggle, (d, w) -> {
                    discardRecognizer();
                    toggleTalk = !toggleTalk;
                    api.prefs().edit().putBoolean("voice_toggle_talk", toggleTalk).apply();
                    showState(R.string.phone_ready, VoiceWaveform.IDLE);
                })
                .setPositiveButton(R.string.phone_permissions, (d, w) -> startActivity(
                        new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
                                Uri.parse("package:" + getPackageName()))))
                .setNegativeButton(R.string.phone_download_speech, (d, w) -> prepareLocal(true)).show();
    }

    private void discardRecognizer() {
        ++capture;
        SpeechRecognizer previous = recognizer;
        recognizer = null;
        listening = probing = false;
        recordingRequested = false;
        pendingRecognition = null;
        pendingSpeechVerified = nativeSpeechStarted = false;
        if (previous != null) previous.destroy();
        if (whisper != null) whisper.cancel();
    }

    @Override protected void onResume() {
        super.onResume();
        visible = true;
        if (status != null) updateLanguage();
    }

    @Override protected void onStop() {
        super.onStop();
        if (status == null) return;
        visible = false;
        ++turn;
        discardRecognizer();
        busy = speaking = false;
        if (tts != null) tts.stop();
        if (hebrewTts != null) hebrewTts.stop();
        if (ownsAudio) {
            if (speaker) {
                if (Build.VERSION.SDK_INT >= 31) audio.clearCommunicationDevice();
                else audio.setSpeakerphoneOn(false);
            }
            if (audio.getMode() == AudioManager.MODE_IN_COMMUNICATION) audio.setMode(AudioManager.MODE_NORMAL);
        }
        ownsAudio = speaker = false;
        speakerButton.setText(R.string.phone_speaker);
        speakerButton.setSelected(false);
        showState(R.string.phone_ready, VoiceWaveform.IDLE);
    }

    @Override protected void onDestroy() {
        if (whisper != null) whisper.close();
        if (startTone != null) startTone.release();
        if (hebrewTts != null) hebrewTts.shutdown();
        if (tts != null) tts.shutdown();
        tts = null;
        super.onDestroy();
    }
}
