package com.jarvis.companion;

import android.content.Context;
import android.media.AudioFormat;
import android.media.AudioRecord;
import android.media.MediaRecorder;
import android.os.SystemClock;

import dev.ffmpegkit.whisper.WhisperJNI;

import org.json.JSONObject;

import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicBoolean;

final class WhisperTurn {
    private static final String ASSET = "ggml-small-q5_1.bin";
    private static final long MODEL_BYTES = 190_085_487L;
    private static final int RATE = 16_000;
    private static final int FRAME = 320;
    private static final int MAX_FRAMES = 600;

    interface Listener {
        void level(float rms);
        void decoding();
        void finished(String transcript, long inferenceMs, boolean failed);
    }

    private final Context context;
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private final AtomicInteger generation = new AtomicInteger();
    private final AtomicBoolean released = new AtomicBoolean();
    private long model;

    WhisperTurn(Context context) { this.context = context.getApplicationContext(); }

    void start(String language, Listener listener) {
        int job = generation.incrementAndGet();
        released.set(false);
        worker.execute(() -> {
            File clip = null;
            try {
                short[] pcm = new short[FRAME * MAX_FRAMES];
                int length = capture(job, pcm, listener);
                if (generation.get() != job) return;
                if (length == 0) {
                    listener.finished("", 0, false);
                    return;
                }
                listener.decoding();
                long start = SystemClock.elapsedRealtime();
                if (model == 0) {
                    File asset = installModel(context);
                    if (generation.get() != job) return;
                    model = WhisperJNI.INSTANCE.nativeLoadModel(asset.getAbsolutePath());
                    if (model == 0) throw new IOException("Whisper model did not load");
                }
                clip = File.createTempFile("voice-turn-", ".wav", context.getCacheDir());
                writeWav(clip, pcm, length);
                int threads = Math.min(4, Runtime.getRuntime().availableProcessors());
                String raw = WhisperJNI.INSTANCE.nativeTranscribe(model, clip.getAbsolutePath(), language, false, threads);
                long elapsed = SystemClock.elapsedRealtime() - start;
                JSONObject result = new JSONObject(raw);
                if (result.has("error")) throw new IOException("Whisper could not decode the turn");
                String text = VoiceEndpoint.acceptedTranscript(result.optString("text"), language);
                if (generation.get() == job) listener.finished(elapsed <= 30_000 ? text : "", elapsed, false);
            } catch (Exception | LinkageError failure) {
                if (generation.get() == job) listener.finished("", 0, true);
            } finally {
                if (clip != null) clip.delete();
            }
        });
    }

    void cancel() { generation.incrementAndGet(); }

    void release() { released.set(true); }

    void close() {
        cancel();
        worker.execute(() -> {
            if (model != 0) WhisperJNI.INSTANCE.nativeReleaseModel(model);
        });
        worker.shutdown();
    }

    private int capture(int job, short[] pcm, Listener listener) throws IOException {
        int minimum = AudioRecord.getMinBufferSize(RATE, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT);
        if (minimum <= 0) throw new IOException("Microphone format unavailable");
        AudioRecord record = new AudioRecord(MediaRecorder.AudioSource.VOICE_RECOGNITION, RATE,
                AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT, Math.max(minimum, FRAME * 8));
        try {
            if (record.getState() != AudioRecord.STATE_INITIALIZED) throw new IOException("Microphone unavailable");
            if (generation.get() != job || released.get()) return 0;
            record.startRecording();
            VoiceEndpoint endpoint = new VoiceEndpoint();
            int destination = 0;
            while (destination + FRAME <= pcm.length && generation.get() == job && !released.get()) {
                int read = record.read(pcm, destination, FRAME, AudioRecord.READ_BLOCKING);
                if (read <= 0) throw new IOException("Microphone read failed");
                double power = 0;
                for (int i = 0; i < read; i++) {
                    double v = pcm[destination + i];
                    power += v * v;
                }
                double rms = Math.sqrt(power / read);
                destination += read;
                int frameCount = destination / FRAME;
                if (frameCount % 4 == 0) listener.level((float) (4 * Math.log10(Math.max(1, rms)) - 5));
                endpoint.observe(rms);
            }
            return released.get() && endpoint.hasSpeech() ? destination : 0;
        } finally {
            if (record.getRecordingState() == AudioRecord.RECORDSTATE_RECORDING) record.stop();
            record.release();
        }
    }

    static File installModel(Context context) throws IOException {
        File modelFile = new File(context.getNoBackupFilesDir(), ASSET);
        if (modelFile.length() == MODEL_BYTES) return modelFile;
        File pending = File.createTempFile("whisper-model-", ".part", context.getNoBackupFilesDir());
        try (InputStream in = context.getAssets().open(ASSET)) {
            Files.copy(in, pending.toPath(), StandardCopyOption.REPLACE_EXISTING);
            if (pending.length() != MODEL_BYTES) throw new IOException("Incomplete bundled Whisper model");
            Files.move(pending.toPath(), modelFile.toPath(), StandardCopyOption.REPLACE_EXISTING);
            return modelFile;
        } finally {
            pending.delete();
        }
    }

    static void writeWav(File file, short[] pcm, int count) throws IOException {
        ByteBuffer bytes = ByteBuffer.allocate(44 + count * 2).order(ByteOrder.LITTLE_ENDIAN);
        bytes.putInt(0x46464952).putInt(36 + count * 2).putInt(0x45564157)
                .putInt(0x20746d66).putInt(16).putShort((short) 1).putShort((short) 1)
                .putInt(RATE).putInt(RATE * 2).putShort((short) 2).putShort((short) 16)
                .putInt(0x61746164).putInt(count * 2);
        for (int i = 0; i < count; i++) bytes.putShort(pcm[i]);
        Files.write(file.toPath(), bytes.array());
    }
}
