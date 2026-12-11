package com.jarvis.companion;

/** Speech energy gate for 20 ms mono PCM frames. */
final class VoiceEndpoint {
    private int voiced;
    private double floor = 90;

    void observe(double rms) {
        if (rms >= Math.max(350, floor * 3)) voiced++;
        else if (!hasSpeech()) floor = .95 * floor + .05 * Math.min(rms, 340);
    }

    boolean hasSpeech() { return voiced >= 12; }

    static String acceptedTranscript(String transcript, String language) {
        String text = transcript.trim();
        if (text.length() > 512 || !text.matches("(?s).*\\p{L}.*")) return "";
        if ("he".equals(language) && !text.matches("(?s).*[\u05D0-\u05EA].*")) return "";
        if ("en".equals(language) && !text.matches("(?s).*[a-zA-Z].*")) return "";
        String words = text.replaceAll("[^\\p{L}\\p{N}]+", " ");
        // A short turn decoding as a repeated phrase is usually a no-speech hallucination.
        return words.matches("(?s).*\\b([^ ]+(?: [^ ]+){0,4})(?: \\1){3,}(?: |$).*") ? "" : text;
    }
}
