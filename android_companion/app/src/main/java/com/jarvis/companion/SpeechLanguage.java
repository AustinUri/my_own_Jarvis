package com.jarvis.companion;

import java.util.List;
import java.util.Locale;

final class SpeechLanguage {
    private SpeechLanguage() {}

    static String normalize(String tag) {
        String fixed = tag.replace('_', '-');
        if (fixed.equalsIgnoreCase("iw") || fixed.toLowerCase(Locale.ROOT).startsWith("iw-")) {
            fixed = "he" + fixed.substring(2);
        }
        return Locale.forLanguageTag(fixed).toLanguageTag();
    }

    static String match(String requested, List<String> options) {
        String preferred = normalize(requested);
        String language = Locale.forLanguageTag(preferred).getLanguage();
        String fallback = null;
        for (String option : options) {
            String tag = normalize(option);
            if (preferred.equalsIgnoreCase(tag)) return tag;
            if (fallback == null && language.equals(Locale.forLanguageTag(tag).getLanguage())) fallback = tag;
        }
        return fallback;
    }
}
