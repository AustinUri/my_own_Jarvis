package com.jarvis.companion;

import android.content.SharedPreferences;

import org.json.JSONArray;
import org.json.JSONException;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.UUID;

final class DeckModes {
    record Mode(String id, String label, DeckMode behavior) {}
    private static final Map<String, DeckMode> LEGACY = Map.of(
            "0", DeckMode.WORK, "1", DeckMode.PERSONAL, "business", DeckMode.BUSINESS,
            "developer", DeckMode.DEVELOPER, "gaming", DeckMode.GAMING, "study", DeckMode.LEARNING,
            "creator", DeckMode.CONTENT_CREATOR, "trading", DeckMode.TRADING);
    private final SharedPreferences settings;

    DeckModes(SharedPreferences settings) {
        this.settings = settings;
        migrate();
    }

    List<Mode> list() {
        List<Mode> items = new ArrayList<>();
        for (DeckMode behavior : DeckMode.values()) {
            items.add(builtIn(behavior));
        }
        for (String id : ids("customModes")) {
            String label = settings.getString(key(id, "label"), null);
            if (label != null) items.add(new Mode(id, label,
                    DeckMode.definition(settings.getString(key(id, "behavior"), null), DeckMode.CUSTOM)));
        }
        List<String> order = ids("modeOrder");
        items.sort(Comparator.comparingInt(mode -> {
            int index = order.indexOf(mode.id());
            return index < 0 ? Integer.MAX_VALUE : index;
        }));
        return items;
    }

    Mode get(String id) {
        DeckMode template = DeckMode.definition(id, null);
        if (template != null) return builtIn(template);
        if (ids("customModes").contains(id)) {
            String label = settings.getString(key(id, "label"), null);
            if (label != null) return new Mode(id, label,
                    DeckMode.definition(settings.getString(key(id, "behavior"), null), DeckMode.CUSTOM));
        }
        return builtIn(DeckMode.GENERAL);
    }

    private Mode builtIn(DeckMode template) {
        String id = template.name();
        return new Mode(id, settings.getString(key(id, "label"), template.label),
                DeckMode.definition(settings.getString(key(id, "behavior"), null), template));
    }

    boolean save(String input, Mode existing, boolean duplicate) {
        String name = input.trim();
        if (name.isEmpty() || name.length() > 40) return false;
        boolean create = existing == null || duplicate;
        for (Mode mode : list()) {
            if ((create || !mode.id().equals(existing.id())) && mode.label().equalsIgnoreCase(name)) return false;
        }
        String id = create ? "custom-" + UUID.randomUUID() : existing.id();
        SharedPreferences.Editor edit = settings.edit().putString(key(id, "label"), name);
        if (create) {
            List<String> custom = ids("customModes");
            custom.add(id);
            edit.putString("customModes", new JSONArray(custom).toString());
        }
        if (duplicate) {
            for (var field : settings.getAll().entrySet()) {
                String prefix = key(existing.id(), "");
                if (field.getKey().startsWith(prefix) && !field.getKey().equals(prefix + "label"))
                    copy(edit, key(id, field.getKey().substring(prefix.length())), field.getValue());
            }
            edit.putString(key(id, "behavior"), existing.behavior().name());
            for (int i = 0; i < 4; i++) edit.putInt(key(id, "slot-" + i), slot(existing, i));
        }
        edit.apply();
        return true;
    }

    void delete(Mode mode) {
        List<String> custom = ids("customModes");
        if (!custom.remove(mode.id())) return;
        SharedPreferences.Editor edit = settings.edit().putString("customModes", new JSONArray(custom).toString());
        if (mode.id().equals(settings.getString("operationMode", "GENERAL"))) edit.putString("operationMode", "GENERAL");
        if (mode.id().equals(settings.getString("scheduleMode", ""))) {
            edit.remove("scheduleMode").remove("scheduleStart").remove("scheduleEnd").remove("overrideWindow");
        }
        for (String field : settings.getAll().keySet()) {
            if (field.startsWith(key(mode.id(), ""))) edit.remove(field);
        }
        edit.apply();
    }

    int slot(Mode mode, int index) {
        int fallback = defaultSlot(mode.behavior(), index);
        int value = settings.getInt(key(mode.id(), "slot-" + index), fallback);
        return value >= 0 && value < 4 ? value : fallback;
    }

    static String key(String id, String field) {
        return "mode-" + id + "-" + field;
    }

    private static int defaultSlot(DeckMode mode, int index) {
        if (mode == DeckMode.PERSONAL) return 3 - index;
        if (mode == DeckMode.GAMING) return new int[]{3, 2, 0, 1}[index];
        if (mode == DeckMode.DEVELOPER || mode == DeckMode.LEARNING) return new int[]{1, 0, 2, 3}[index];
        return index;
    }

    private void migrate() {
        if (settings.getBoolean("unifiedDeckModes", false)) return;
        SharedPreferences.Editor edit = settings.edit();
        List<String> custom = ids("customModes");
        Map<String, ?> old = settings.getAll();
        for (var entry : LEGACY.entrySet()) {
            copyProfile(edit, old, entry.getKey(), entry.getValue().name(), entry.getValue());
        }
        for (String id : ids("customProfiles")) {
            if (!id.matches("custom-[a-f0-9-]{36}") || custom.contains(id)) continue;
            copyProfile(edit, old, id, id, DeckMode.CUSTOM);
            custom.add(id);
        }
        String operational = settings.getString("operationMode", "GENERAL");
        String selected = settings.getString("activeProfile", Integer.toString(settings.getInt("profile", 0)));
        DeckMode legacy = LEGACY.get(selected);
        String migrated = legacy == null ? selected : legacy.name();
        if ("GENERAL".equals(operational) && ((legacy != null && legacy.supported) || custom.contains(migrated))) {
            edit.putString("operationMode", migrated);
        } else if (legacy != null || custom.contains(migrated)) {
            // Preserve the previously active combination, as well as the original profile layout.
            if (!migrated.equals(operational))
                copyLayout(edit, old, selected, operational, legacy == null ? DeckMode.CUSTOM : legacy);
        }
        List<String> order = new ArrayList<>();
        for (String id : ids("profileOrder")) {
            DeckMode mapped = LEGACY.get(id);
            if (mapped != null) order.add(mapped.name());
            else if (custom.contains(id)) order.add(id);
        }
        if (!order.isEmpty()) edit.putString("modeOrder", new JSONArray(order).toString());
        if (old.get("focusUntil") instanceof Long expiry) edit.putLong(key("FOCUS", "focusUntil"), expiry);
        edit.putString("customModes", new JSONArray(custom).toString()).putBoolean("unifiedDeckModes", true).apply();
    }

    private void copyProfile(SharedPreferences.Editor edit, Map<String, ?> old, String profile, String id, DeckMode fallback) {
        copyLayout(edit, old, profile, id, fallback);
        Object label = old.get("profile-" + profile + "-name");
        if (label instanceof String name && !name.isBlank()) edit.putString(key(id, "label"), name);
        Object behavior = old.get("profile-" + profile + "-defaultMode");
        if (behavior instanceof String name) edit.putString(key(id, "behavior"), name);
    }

    private void copyLayout(SharedPreferences.Editor edit, Map<String, ?> old, String profile, String id, DeckMode fallback) {
        for (int i = 0; i < 4; i++) {
            Object slot = old.get("profile-" + profile + "-slot-" + i);
            edit.putInt(key(id, "slot-" + i), slot instanceof Integer value ? value : defaultSlot(fallback, i));
        }
        Object macro = old.get("profile-" + profile + "-macro");
        if (macro instanceof Integer value) edit.putInt(key(id, "macro"), value);
    }

    private static void copy(SharedPreferences.Editor edit, String key, Object value) {
        if (value instanceof Integer number) edit.putInt(key, number);
        else if (value instanceof Boolean flag) edit.putBoolean(key, flag);
        else if (value instanceof String text) edit.putString(key, text);
    }

    private List<String> ids(String key) {
        List<String> result = new ArrayList<>();
        try {
            JSONArray saved = new JSONArray(settings.getString(key, "[]"));
            for (int i = 0; i < saved.length(); i++) result.add(saved.getString(i));
        } catch (JSONException invalid) {
            return new ArrayList<>();
        }
        return result;
    }
}
