package com.jarvis.companion;

import java.util.Arrays;
import java.util.List;

public final class DeckMacroCheck {
    public static void main(String[] args) {
        String[] actions = {"calculator", "notepad", "play-pause"};
        if (!Arrays.equals(DeckMacro.decode(5, actions), new int[]{1, 2})) {
            throw new AssertionError("Legacy two-action macro must remain readable");
        }
        String updated = DeckMacro.encode(List.of(2, 0, 1, 2), actions);
        if (!"play-pause,calculator,notepad,play-pause".equals(updated)
                || !Arrays.equals(DeckMacro.decode(updated, actions), new int[]{2, 0, 1, 2})) {
            throw new AssertionError("Macro must preserve action order and deliberate repetition");
        }
        if (!Arrays.equals(DeckMacro.decode(updated, new String[]{"play-pause", "notepad", "calculator"}),
                new int[]{0, 2, 1, 0})) {
            throw new AssertionError("Stored IDs must survive a catalog reorder");
        }
        for (Object invalid : List.of(-1, 10, true, "", "calculator,unknown", "notepad,",
                "calculator,calculator,calculator,calculator,calculator,calculator,calculator")) {
            if (DeckMacro.decode(invalid, actions).length != 0) {
                throw new AssertionError("Invalid configuration must not execute partially: " + invalid);
            }
        }
        System.out.println("Deck macro checks passed.");
    }
}
