package com.jarvis.companion;

/** Endpoint for 20 ms mono PCM frames. */
final class VoiceEndpoint {
    private int frames;
    private int voiced;
    private int quiet;
    private double floor = 45;

    boolean accept(double rms) {
        frames++;
        boolean speech = rms >= Math.max(150, floor * 3);
        if (speech) {
            voiced++;
            quiet = 0;
        } else {
            quiet++;
            if (!hasSpeech()) floor = .95 * floor + .05 * Math.min(rms, 150);
        }
        return hasSpeech() ? quiet >= 32 : frames >= 225;
    }

    boolean hasSpeech() { return voiced >= 8; }

    static String acceptedHebrew(String transcript) {
        String text = transcript.trim();
        if (!text.matches("(?s).*[\u05D0-\u05EA].*")) return "";
        String words = text.replaceAll("[^\\p{L}\\p{N}]+", " ");
        // A short turn decoding as a repeated phrase is usually a no-speech hallucination.
        return words.matches("(?s).*\\b([^ ]+(?: [^ ]+){0,4})(?: \\1){3,}(?: |$).*") ? "" : text;
    }
}
