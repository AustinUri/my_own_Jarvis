package com.jarvis.companion;

import android.content.Context;
import android.media.AudioFormat;
import android.media.MediaCodec;
import android.media.MediaExtractor;
import android.media.MediaFormat;
import android.os.SystemClock;

import dev.ffmpegkit.whisper.WhisperJNI;

import org.json.JSONException;
import org.json.JSONObject;

import java.io.File;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.file.Files;

final class RecordingTranscription {
    private static final int WHISPER_RATE = 16_000;
    private static final int CHUNK_SECONDS = 24;
    private final short[] samples = new short[WHISPER_RATE * CHUNK_SECONDS];
    private final StringBuilder transcript = new StringBuilder();
    private final File clip;
    private final long model;
    private final String language;
    private int size;
    private int phase;

    private RecordingTranscription(File clip, long model, String language) {
        this.clip = clip;
        this.model = model;
        this.language = language;
    }

    static String transcribe(Context context, File audio, String language) throws IOException {
        File modelFile = WhisperTurn.installModel(context);
        File clip = File.createTempFile("recording-chunk-", ".wav", context.getNoBackupFilesDir());
        long model = 0;
        try {
            model = WhisperJNI.INSTANCE.nativeLoadModel(modelFile.getAbsolutePath());
            if (model == 0) throw new IOException("Whisper model could not be loaded.");
            RecordingTranscription task = new RecordingTranscription(clip, model, language);
            task.decode(audio);
            task.flush();
            return task.transcript.toString();
        } finally {
            if (model != 0) WhisperJNI.INSTANCE.nativeReleaseModel(model);
            Files.deleteIfExists(clip.toPath());
        }
    }

    private void decode(File audio) throws IOException {
        MediaExtractor source = new MediaExtractor();
        try {
            source.setDataSource(audio.getAbsolutePath());
            for (int track = 0; track < source.getTrackCount(); track++) {
                MediaFormat format = source.getTrackFormat(track);
                String mime = format.getString(MediaFormat.KEY_MIME);
                if (mime != null && mime.startsWith("audio/")) {
                    source.selectTrack(track);
                    MediaCodec decoder = MediaCodec.createDecoderByType(mime);
                    try {
                        decoder.configure(format, null, null, 0);
                        decoder.start();
                        drain(source, decoder);
                    } finally {
                        decoder.release();
                    }
                    return;
                }
            }
            throw new IOException("No audio track.");
        } finally {
            source.release();
        }
    }

    private void drain(MediaExtractor source, MediaCodec decoder) throws IOException {
        MediaCodec.BufferInfo info = new MediaCodec.BufferInfo();
        boolean inputFinished = false;
        long lastOutput = SystemClock.elapsedRealtime();
        while (true) {
            if (!inputFinished) {
                int inputIndex = decoder.dequeueInputBuffer(10_000);
                if (inputIndex >= 0) {
                    ByteBuffer input = decoder.getInputBuffer(inputIndex);
                    int bytes = source.readSampleData(input, 0);
                    inputFinished = bytes < 0;
                    decoder.queueInputBuffer(inputIndex, 0, Math.max(0, bytes),
                            inputFinished ? 0 : source.getSampleTime(),
                            inputFinished ? MediaCodec.BUFFER_FLAG_END_OF_STREAM : 0);
                    if (!inputFinished) source.advance();
                }
            }
            int outputIndex = decoder.dequeueOutputBuffer(info, 10_000);
            if (outputIndex >= 0) {
                try {
                    if (info.size > 0) {
                        ByteBuffer pcm = decoder.getOutputBuffer(outputIndex);
                        pcm.position(info.offset);
                        pcm.limit(info.offset + info.size);
                        append(pcm.order(ByteOrder.nativeOrder()), decoder.getOutputFormat(outputIndex));
                    }
                } finally {
                    decoder.releaseOutputBuffer(outputIndex, false);
                }
                if ((info.flags & MediaCodec.BUFFER_FLAG_END_OF_STREAM) != 0) return;
                lastOutput = SystemClock.elapsedRealtime();
            } else if (SystemClock.elapsedRealtime() - lastOutput > 10_000) {
                throw new IOException("Audio decoder stalled.");
            }
        }
    }

    private void append(ByteBuffer pcm, MediaFormat format) throws IOException {
        int channels = format.getInteger(MediaFormat.KEY_CHANNEL_COUNT);
        int rate = format.getInteger(MediaFormat.KEY_SAMPLE_RATE);
        if (rate <= 0 || channels <= 0 || format.containsKey(MediaFormat.KEY_PCM_ENCODING)
                && format.getInteger(MediaFormat.KEY_PCM_ENCODING) != AudioFormat.ENCODING_PCM_16BIT) {
            throw new IOException("Unsupported decoded audio format.");
        }
        while (pcm.remaining() >= channels * 2) {
            int sum = 0;
            for (int channel = 0; channel < channels; channel++) sum += pcm.getShort();
            phase += WHISPER_RATE;
            while (phase >= rate) {
                samples[size++] = (short) (sum / channels);
                phase -= rate;
                if (size == samples.length) flush();
            }
        }
    }

    private void flush() throws IOException {
        if (size == 0) return;
        WhisperTurn.writeWav(clip, samples, size);
        int threads = Math.min(4, Runtime.getRuntime().availableProcessors());
        try {
            JSONObject result = new JSONObject(WhisperJNI.INSTANCE.nativeTranscribe(
                    model, clip.getAbsolutePath(), language, false, threads));
            if (result.has("error")) throw new IOException("Whisper could not decode the recording.");
            String text = result.optString("text").trim();
            if (!text.isEmpty()) {
                if (transcript.length() > 0) transcript.append('\n');
                transcript.append(text);
            }
            size = 0;
        } catch (JSONException malformed) {
            throw new IOException("Whisper returned invalid output.", malformed);
        }
    }
}
