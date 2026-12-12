package com.jarvis.companion;

import java.util.Arrays;
import java.util.List;

final class DeckMacro {
    static final int MAX_STEPS = 6;

    private DeckMacro() { }

    static int[] decode(Object saved, String[] actions) {
        if (saved instanceof Integer legacy) {
            int first = legacy / actions.length;
            if (legacy < 0 || first >= actions.length) return new int[0];
            return new int[]{first, legacy % actions.length};
        }
        if (!(saved instanceof String identifiers) || identifiers.isEmpty()) return new int[0];
        String[] parts = identifiers.split(",", -1);
        if (parts.length > MAX_STEPS) return new int[0];
        List<String> allowed = Arrays.asList(actions);
        int[] steps = new int[parts.length];
        for (int i = 0; i < parts.length; i++) {
            steps[i] = allowed.indexOf(parts[i]);
            if (steps[i] < 0) return new int[0];
        }
        return steps;
    }

    static String encode(List<Integer> steps, String[] actions) {
        if (steps.size() > MAX_STEPS) throw new IllegalArgumentException("Macro has too many steps");
        String[] identifiers = new String[steps.size()];
        for (int i = 0; i < steps.size(); i++) {
            int index = steps.get(i);
            if (index < 0 || index >= actions.length) throw new IllegalArgumentException("Invalid macro action");
            identifiers[i] = actions[index];
        }
        return String.join(",", identifiers);
    }
}
