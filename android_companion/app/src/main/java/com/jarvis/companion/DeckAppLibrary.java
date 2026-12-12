package com.jarvis.companion;

import android.app.Activity;
import android.app.AlertDialog;
import android.app.Dialog;
import android.content.SharedPreferences;
import android.graphics.BitmapFactory;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.text.Editable;
import android.text.TextWatcher;
import android.util.Base64;
import android.view.Gravity;
import android.view.Window;
import android.widget.Button;
import android.widget.EditText;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.util.List;
import java.util.Locale;
import java.util.function.BooleanSupplier;
import java.util.function.Consumer;

final class DeckAppLibrary {
    private static final int DARK = 0xff06111b;
    private static final int SURFACE = 0xff10202e;
    private static final int BORDER = 0xff28485d;
    private static final int CYAN = 0xff61eaff;
    private static final int TEXT = 0xffedf8ff;
    private final Activity activity;
    private final PhoneApiClient api;
    private final DeckModes modes;
    private final SharedPreferences settings;
    private final BooleanSupplier canLaunch;
    private final Runnable pinsChanged;
    private final Consumer<String> notifyDeck;
    private final Consumer<DeckAction> activateDefault;
    private JSONArray items = new JSONArray();
    private Dialog dialog;
    private LinearLayout rows;
    private EditText query;
    private TextView status;
    private Button refreshButton;
    private int category;
    private final Button[] filters = new Button[3];
    private boolean busy;

    DeckAppLibrary(Activity activity, PhoneApiClient api, DeckModes modes, SharedPreferences settings,
                   BooleanSupplier canLaunch, Runnable pinsChanged, Consumer<String> notifyDeck,
                   Consumer<DeckAction> activateDefault) {
        this.activity = activity;
        this.api = api;
        this.modes = modes;
        this.settings = settings;
        this.canLaunch = canLaunch;
        this.pinsChanged = pinsChanged;
        this.notifyDeck = notifyDeck;
        this.activateDefault = activateDefault;
    }

    void showGames() {
        category = 2;
        show();
    }

    void showDefaults() {
        DeckAction[] actions = DeckAction.values();
        String[] names = java.util.Arrays.stream(actions)
                .map(action -> action.label + (action.pending == null ? "" : " · Unavailable"))
                .toArray(String[]::new);
        new AlertDialog.Builder(activity, android.R.style.Theme_Material_Dialog_Alert)
                .setTitle("Deck actions").setItems(names, (dialog, index) -> {
                    DeckAction action = actions[index];
                    if (action.pending != null || action == DeckAction.ADD_BUTTON) {
                        activateDefault.accept(action);
                        return;
                    }
                    new AlertDialog.Builder(activity, android.R.style.Theme_Material_Dialog_Alert)
                            .setTitle(action.label).setItems(new String[]{"Run", "Pin to mode"}, (menu, choice) -> {
                                if (choice == 0) activateDefault.accept(action);
                                else {
                                    try {
                                        choosePinMode(new JSONObject().put("id", action.name())
                                                .put("kind", "deck-action").put("name", action.label));
                                    } catch (JSONException error) { report("Could not save the Deck action."); }
                                }
                            }).setNegativeButton(android.R.string.cancel, null).show();
                }).setNegativeButton(android.R.string.cancel, null).show();
    }

    void launchNamed(String... acceptable) {
        exchange(null, reply -> {
            if (!canLaunch.getAsBoolean()) {
                report("This mode limits Windows application launches.");
                return;
            }
            JSONArray catalog = reply.optJSONArray("apps");
            JSONObject selected = null;
            if (catalog != null) for (int i = 0; i < catalog.length(); i++) {
                JSONObject item = catalog.optJSONObject(i);
                if (item == null || "game".equals(item.optString("kind"))) continue;
                for (String name : acceptable) {
                    if (!name.equalsIgnoreCase(item.optString("name"))) continue;
                    if (selected != null) {
                        report("Multiple Windows apps match. Choose the intended app from App Library.");
                        return;
                    }
                    selected = item;
                }
            }
            if (selected == null) report("Windows did not discover " + acceptable[0] + ". Check App Library.");
            else command(selected, "app-launch");
        });
    }

    void show() {
        if (dialog != null && dialog.isShowing()) return;
        dialog = new Dialog(activity, android.R.style.Theme_Material_NoActionBar);
        Window window = dialog.getWindow();
        window.setStatusBarColor(DARK);
        window.setNavigationBarColor(DARK);
        LinearLayout screen = column();
        screen.setBackgroundColor(DARK);
        PhoneUi.fitSystemBars(screen);
        LinearLayout header = new LinearLayout(activity);
        header.setGravity(Gravity.CENTER_VERTICAL);
        header.setPadding(dp(12), dp(8), dp(12), dp(5));
        screen.addView(header);
        button(header, "Back", dialog::dismiss);
        TextView title = text(header, "App Library", 24);
        title.setTypeface(Typeface.DEFAULT_BOLD);
        title.setLayoutParams(new LinearLayout.LayoutParams(0, -2, 1));
        refreshButton = button(header, "Refresh", this::refresh);
        refreshButton.setEnabled(!busy);

        LinearLayout body = column();
        body.setPadding(dp(16), 0, dp(16), 0);
        screen.addView(body, new LinearLayout.LayoutParams(-1, 0, 1));
        query = new EditText(activity);
        query.setSingleLine(true);
        query.setTextColor(TEXT);
        query.setHintTextColor(0xffa5c3d3);
        query.setHint("Search Windows apps");
        query.setTextSize(16);
        query.setPadding(dp(12), 0, dp(12), 0);
        query.setBackground(background(SURFACE, BORDER));
        body.addView(query, new LinearLayout.LayoutParams(-1, dp(52)));
        LinearLayout tabs = new LinearLayout(activity);
        body.addView(tabs);
        String[] labels = {"All", "Windows", "Steam"};
        for (int i = 0; i < labels.length; i++) {
            int choice = i;
            filters[i] = button(tabs, labels[i], () -> { category = choice; render(); });
            filters[i].setLayoutParams(new LinearLayout.LayoutParams(0, dp(48), 1));
        }
        status = text(body, "Checking Windows…", 14);
        status.setAccessibilityLiveRegion(android.view.View.ACCESSIBILITY_LIVE_REGION_POLITE);
        ScrollView scroll = new ScrollView(activity);
        rows = column();
        scroll.addView(rows, new android.widget.FrameLayout.LayoutParams(-1, -2, Gravity.TOP | Gravity.CENTER_HORIZONTAL));
        PhoneUi.centerContent(scroll);
        body.addView(scroll, new LinearLayout.LayoutParams(-1, 0, 1));
        query.addTextChangedListener(new TextWatcher() {
            public void beforeTextChanged(CharSequence value, int start, int count, int after) { }
            public void onTextChanged(CharSequence value, int start, int before, int count) { render(); }
            public void afterTextChanged(Editable value) { }
        });
        screen.setFocusableInTouchMode(true);
        screen.requestFocus();
        dialog.setContentView(screen);
        dialog.show();
        window.setLayout(-1, -1);
        render();
        refresh();
    }

    private void refresh() {
        exchange(null, reply -> {
            JSONArray found = reply.optJSONArray("apps");
            if (found == null) {
                reportInventory("Windows returned no application catalog. Use Refresh to retry.");
                return;
            }
            items = found;
            if (dialog != null && dialog.isShowing()) {
                status.setText(items.length() == 0 ? "Windows reported no installed targets."
                        : items.length() + " installed targets");
                render();
            }
        });
    }

    private void render() {
        if (rows == null) return;
        for (int i = 0; i < filters.length; i++) {
            filters[i].setBackground(background(i == category ? 0xff14485b : SURFACE, i == category ? CYAN : BORDER));
            filters[i].setSelected(i == category);
        }
        rows.removeAllViews();
        String search = query.getText().toString().trim().toLowerCase(Locale.ROOT);
        for (int i = 0; i < items.length(); i++) {
            JSONObject item = items.optJSONObject(i);
            if (item == null) continue;
            boolean game = "game".equals(item.optString("kind"));
            if ((category == 1 && game) || (category == 2 && !game)
                    || !item.optString("name").toLowerCase(Locale.ROOT).contains(search)) continue;
            addRow(rows, item, () -> actions(item, null));
        }
        if (rows.getChildCount() == 0 && items.length() > 0) text(rows, "No matching applications.", 14);
    }

    void renderPins(LinearLayout container, String mode) {
        container.removeAllViews();
        JSONArray pins = pins(mode);
        if (pins.length() == 0) return;
        text(container, "Pinned apps", 17).setTypeface(Typeface.DEFAULT_BOLD);
        LinearLayout pair = null;
        for (int i = 0; i < pins.length(); i++) {
            JSONObject item = pins.optJSONObject(i);
            if (item == null) continue;
            if (item.optBoolean("wide")) {
                pair = null;
                addRow(container, item, () -> actions(item, mode));
            } else {
                if (pair == null || pair.getChildCount() == 2) {
                    pair = new LinearLayout(activity);
                    pair.setWeightSum(2);
                    container.addView(pair, new LinearLayout.LayoutParams(-1, -2));
                }
                addRow(pair, item, () -> actions(item, mode), true);
            }
        }
    }

    private void addRow(LinearLayout container, JSONObject item, Runnable action) {
        addRow(container, item, action, false);
    }

    private void addRow(LinearLayout container, JSONObject item, Runnable action, boolean half) {
        LinearLayout row = new LinearLayout(activity);
        row.setGravity(Gravity.CENTER_VERTICAL);
        row.setPadding(dp(12), 0, dp(8), 0);
        row.setBackground(background(SURFACE, BORDER));
        LinearLayout.LayoutParams size = half ? new LinearLayout.LayoutParams(0, -2, 1)
                : new LinearLayout.LayoutParams(-1, -2);
        size.setMargins(half ? dp(3) : 0, dp(4), half ? dp(3) : 0, dp(4));
        container.addView(row, size);
        String encoded = item.optString("icon");
        if (!encoded.isEmpty() && encoded.length() <= 8192) {
            try {
                byte[] icon = Base64.decode(encoded, Base64.DEFAULT);
                ImageView image = new ImageView(activity);
                image.setImageBitmap(BitmapFactory.decodeByteArray(icon, 0, icon.length));
                row.addView(image, dp(30), dp(30));
            } catch (IllegalArgumentException ignored) { }
        }
        Button target = button(row, item.optString("name"), action);
        target.setBackgroundColor(android.graphics.Color.TRANSPARENT);
        target.setGravity(Gravity.CENTER_VERTICAL | Gravity.START);
        target.setLayoutParams(new LinearLayout.LayoutParams(0, -2, 1));
    }

    private void actions(JSONObject item, String pinnedMode) {
        if ("deck-action".equals(item.optString("kind"))) {
            try {
                DeckAction action = DeckAction.valueOf(item.optString("id"));
                new AlertDialog.Builder(activity, android.R.style.Theme_Material_Dialog_Alert)
                        .setTitle(item.optString("name")).setItems(new String[]{"Run", "Edit button"}, (d, which) -> {
                            if (which == 0) activateDefault.accept(action);
                            else editPinned(item, pinnedMode);
                        }).setNegativeButton(android.R.string.cancel, null).show();
            } catch (IllegalArgumentException invalid) { report("This button’s action is unavailable."); }
            return;
        }
        String[] labels = pinnedMode == null ? new String[]{"Launch", "Focus window", "Pin to mode"}
                : new String[]{"Launch", "Focus window", "Edit button"};
        new AlertDialog.Builder(activity, android.R.style.Theme_Material_Dialog_Alert)
                .setTitle(item.optString("name")).setItems(labels, (view, choice) -> {
                    if (choice <= 1) {
                        if (!canLaunch.getAsBoolean()) {
                            report("Current mode does not allow opening Windows apps.");
                            return;
                        }
                        command(item, choice == 0 ? "app-launch" : "app-focus");
                    } else if (pinnedMode == null) choosePinMode(item);
                    else editPinned(item, pinnedMode);
                }).setNegativeButton(android.R.string.cancel, null).show();
    }

    private void editPinned(JSONObject item, String mode) {
        String resize = item.optBoolean("wide") ? "Use half width" : "Use full width";
        new AlertDialog.Builder(activity, android.R.style.Theme_Material_Dialog_Alert)
                .setTitle(item.optString("name")).setItems(
                        new String[]{"Rename button", resize, "Move earlier", "Move later", "Remove pin"}, (d, which) -> {
                            switch (which) {
                                case 0 -> renamePin(item, mode);
                                case 1 -> {
                                    try {
                                        savePin(new JSONObject(item.toString()).put("wide", !item.optBoolean("wide")), mode, false);
                                    } catch (JSONException error) { report("Could not resize the button."); }
                                }
                                case 2 -> movePin(item, mode, -1);
                                case 3 -> movePin(item, mode, 1);
                                case 4 -> savePin(item, mode, true);
                                default -> { }
                            }
                        }).setNegativeButton(android.R.string.cancel, null).show();
    }

    private void movePin(JSONObject item, String mode, int offset) {
        JSONArray previous = pins(mode);
        for (int i = 0; i < previous.length(); i++) {
            JSONObject pin = previous.optJSONObject(i);
            if (pin == null || !pin.optString("id").equals(item.optString("id"))) continue;
            int target = i + offset;
            if (target < 0 || target >= previous.length()) return;
            try {
                previous.put(i, previous.get(target));
                previous.put(target, pin);
                storePins(mode, previous);
            } catch (JSONException error) { report("Could not move the button."); }
            return;
        }
    }

    private void choosePinMode(JSONObject item) {
        List<DeckModes.Mode> choices = modes.list();
        String[] names = choices.stream().map(DeckModes.Mode::label).toArray(String[]::new);
        new AlertDialog.Builder(activity, android.R.style.Theme_Material_Dialog_Alert)
                .setTitle("Pin to mode").setItems(names, (view, choice) -> savePin(item, choices.get(choice).id(), false))
                .setNegativeButton(android.R.string.cancel, null).show();
    }

    private void renamePin(JSONObject item, String mode) {
        EditText name = new EditText(activity);
        name.setSingleLine();
        name.setText(item.optString("name"));
        AlertDialog edit = new AlertDialog.Builder(activity).setTitle("Button name").setView(name)
                .setPositiveButton("Save", null).setNegativeButton(android.R.string.cancel, null).show();
        edit.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(view -> {
            String title = name.getText().toString().trim();
            if (title.isEmpty() || title.length() > 100) { name.setError("Enter a name with 1–100 characters."); return; }
            try {
                JSONObject copy = new JSONObject(item.toString()).put("name", title);
                savePin(copy, mode, false);
                edit.dismiss();
            } catch (JSONException e) { report("Could not save the button name."); }
        });
    }

    private JSONArray pins(String mode) {
        try { return new JSONArray(settings.getString(DeckModes.key(mode, "appPins"), "[]")); }
        catch (JSONException invalid) { return new JSONArray(); }
    }

    private void savePin(JSONObject item, String mode, boolean remove) {
        JSONArray previous = pins(mode);
        JSONArray next = new JSONArray();
        boolean replaced = false;
        for (int i = 0; i < previous.length(); i++) {
            JSONObject pin = previous.optJSONObject(i);
            if (pin == null) continue;
            if (pin.optString("id").equals(item.optString("id"))) {
                if (!remove && !replaced) next.put(item);
                replaced = true;
            } else next.put(pin);
        }
        if (!remove && !replaced) next.put(item);
        storePins(mode, next);
        report(remove ? "Removed from " + modes.get(mode).label() : "Pinned to " + modes.get(mode).label());
    }

    private void storePins(String mode, JSONArray items) {
        settings.edit().putString(DeckModes.key(mode, "appPins"), items.toString()).apply();
        pinsChanged.run();
    }

    private void command(JSONObject item, String action) {
        try {
            String id = item.optString("id");
            exchange(new JSONObject().put("action", action).put("target", id), reply -> {
                if (!reply.optBoolean("ok") || !id.equals(reply.optString("target"))
                        || !action.equals(reply.optString("action"))) report("Windows did not confirm the application request.");
                else report("app-focus".equals(action) ? "Window focused on Windows."
                        : "Windows accepted the launch request.");
            });
        } catch (JSONException error) { report("Invalid application target."); }
    }

    private void exchange(JSONObject request, Consumer<JSONObject> finished) {
        if (busy) { report("Waiting for Windows."); return; }
        busy = true;
        if (refreshButton != null) refreshButton.setEnabled(false);
        if (request == null) reportInventory("Checking Windows…");
        else report("Waiting for Windows…");
        new Thread(() -> {
            JSONObject reply = null;
            String failure = null;
            boolean denied = false;
            try { reply = api.deckApps(request); }
            catch (PhoneApiClient.DeckResponseException error) {
                denied = switch (error.reason) {
                    case "not-paired", "not-granted", "device-rejected", "lockdown" -> true;
                    default -> false;
                };
                failure = switch (error.reason) {
                    case "not-paired", "not-granted", "device-rejected" -> "This device has no App Library access.";
                    case "desktop-locked", "desktop-unavailable" -> "Unlock the Windows desktop.";
                    case "worker-disconnected", "no-active-console" -> "The Windows desktop worker is offline.";
                    case "app-not-discovered" -> "This app is no longer installed or registered. Use Refresh in App Library.";
                    case "app-window-not-found" -> "This app has no open window. Choose Launch.";
                    case "app-focus-denied" -> "Windows kept another window in front.";
                    case "app-focus-attention" -> "Windows kept another window in front. Check the flashing taskbar icon.";
                    case "lockdown" -> "Emergency Stop is active.";
                    case "expired" -> "The application request expired.";
                    case "app-scan-timeout" -> "Windows did not finish checking installed applications. Try again.";
                    case "app-worker-busy" -> "Windows is still checking the App Library. Try again.";
                    case "unconfirmed" -> request == null ? "Windows did not reply in time. Use Refresh to retry."
                            : "Windows did not confirm the action. Check the PC before trying again.";
                    case "launch-failed" -> "Windows could not open this application.";
                    default -> "Windows did not confirm the application request.";
                };
            } catch (Exception error) { failure = "Could not reach the App Library."; }
            JSONObject result = reply;
            String message = failure;
            boolean clearInventory = denied;
            activity.runOnUiThread(() -> {
                busy = false;
                if (activity.isDestroyed() || activity.isFinishing()) return;
                if (refreshButton != null) refreshButton.setEnabled(true);
                if (clearInventory) {
                    items = new JSONArray();
                    if (dialog != null && dialog.isShowing()) render();
                }
                if (result != null) finished.accept(result);
                else if (request == null) reportInventory(message);
                else report(message);
            });
        }, "jarvis-app-library").start();
    }

    private void reportInventory(String message) {
        if (dialog != null && dialog.isShowing() && items.length() > 0) {
            status.setText(message + " Showing " + items.length() + " previously scanned targets.");
        } else report(message);
    }

    private void report(String message) {
        if (dialog != null && dialog.isShowing()) status.setText(message);
        else notifyDeck.accept(message);
    }

    private Button button(LinearLayout parent, String label, Runnable action) {
        Button button = new Button(activity, null, android.R.attr.buttonStyleSmall);
        button.setText(label);
        button.setAllCaps(false);
        button.setTextSize(14);
        button.setTextColor(TEXT);
        button.setMinHeight(dp(48));
        button.setPadding(dp(10), 0, dp(10), 0);
        button.setBackground(background(SURFACE, BORDER));
        parent.addView(button);
        button.setOnClickListener(view -> action.run());
        return button;
    }

    private TextView text(LinearLayout parent, String label, int size) {
        TextView text = new TextView(activity);
        text.setText(label);
        text.setTextSize(size);
        text.setTextColor(TEXT);
        text.setPadding(dp(6), dp(8), dp(6), dp(8));
        parent.addView(text);
        return text;
    }

    private LinearLayout column() {
        LinearLayout column = new LinearLayout(activity);
        column.setOrientation(LinearLayout.VERTICAL);
        return column;
    }

    private GradientDrawable background(int color, int stroke) {
        GradientDrawable drawable = new GradientDrawable();
        drawable.setColor(color);
        drawable.setCornerRadius(dp(13));
        drawable.setStroke(dp(1), stroke);
        return drawable;
    }

    private int dp(int value) {
        return Math.round(value * activity.getResources().getDisplayMetrics().density);
    }
}
