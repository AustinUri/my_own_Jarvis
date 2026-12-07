package com.jarvis.companion;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.graphics.BitmapFactory;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.Bundle;
import android.util.Base64;
import android.view.Gravity;
import android.widget.EditText;
import android.widget.ImageView;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import org.json.JSONArray;
import org.json.JSONObject;

import java.util.UUID;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.util.function.Consumer;

public final class JarvisManagementActivity extends Activity {
    private LinearLayout board;
    private LinearLayout navigation;
    private TextView status;
    private Button refresh;
    private PhoneApiClient api;
    private String selected = "";
    private String section = "";
    private boolean crm;
    private String logoPath, logoName, reportToSave;
    private static final int BACKGROUND = 0xff0b131f;
    private static final int SURFACE = 0xff162437;
    private static final int CYAN = 0xff48ddf3;
    private static final int TEXT = 0xfff1f7fc;
    private static final int MUTED = 0xffa9bed0;

    @Override
    protected void onCreate(Bundle state) {
        setTheme(android.R.style.Theme_Material_NoActionBar);
        super.onCreate(state);
        api = new PhoneApiClient(this);
        crm = getIntent().getBooleanExtra("crm", false);
        if (state != null) {
            selected = state.getString("business", "");
            section = state.getString("section", "");
        }
        ScrollView scroll = new ScrollView(this);
        scroll.setBackgroundColor(BACKGROUND);
        LinearLayout content = new LinearLayout(this);
        content.setOrientation(LinearLayout.VERTICAL);
        int inset = Math.round(20 * getResources().getDisplayMetrics().density);
        content.setPadding(inset, inset, inset, inset);
        scroll.addView(content, new ScrollView.LayoutParams(-1, -2, Gravity.CENTER_HORIZONTAL));
        TextView title = line(content, crm ? "Business Center" : "Factory Center");
        title.setTextSize(30);
        title.setTypeface(Typeface.DEFAULT_BOLD);
        title.setAccessibilityHeading(true);
        status = line(content, "");
        status.setAccessibilityLiveRegion(TextView.ACCESSIBILITY_LIVE_REGION_POLITE);
        refresh = button(content, getString(R.string.phone_refresh), () -> request("", null));
        boolean wide = crm && getResources().getConfiguration().screenWidthDp >= 720;
        LinearLayout workspace = new LinearLayout(this);
        workspace.setOrientation(wide ? LinearLayout.HORIZONTAL : LinearLayout.VERTICAL);
        navigation = new LinearLayout(this);
        navigation.setOrientation(LinearLayout.VERTICAL);
        workspace.addView(navigation, new LinearLayout.LayoutParams(wide ? inset * 10 : -1, -2));
        board = new LinearLayout(this);
        board.setOrientation(LinearLayout.VERTICAL);
        if (wide) {
            LinearLayout.LayoutParams details = new LinearLayout.LayoutParams(0, -2, 1);
            details.setMarginStart(inset);
            workspace.addView(board, details);
        } else {
            workspace.addView(board, new LinearLayout.LayoutParams(-1, -2));
        }
        content.addView(workspace);
        setContentView(scroll);
        PhoneUi.fitSystemBars(scroll);
        PhoneUi.centerContent(scroll);
        request("", null);
    }

    @Override
    protected void onSaveInstanceState(Bundle state) {
        super.onSaveInstanceState(state);
        state.putString("business", selected);
        state.putString("section", section);
    }

    private void request(String path, JSONObject payload) {
        exchange(path, payload, true, this::render);
    }

    private void exchange(String path, JSONObject payload, boolean overview, Consumer<JSONObject> show) {
        if (!refresh.isEnabled()) return;
        refresh.setEnabled(false);
        for (int i = 0; i < navigation.getChildCount(); i++) navigation.getChildAt(i).setEnabled(false);
        board.removeAllViews();
        status.setText("Connecting to Oracle…");
        new Thread(() -> {
            JSONObject data = null;
            String message = "";
            try {
                data = api.management(path, payload);
                if (overview && payload != null) data = api.management("", null);
            } catch (IllegalStateException error) {
                message = error.getMessage();
            } catch (Exception error) {
                message = "Unable to connect to Oracle.";
            }
            JSONObject result = data;
            String feedback = message;
            runOnUiThread(() -> {
                if (isFinishing() || isDestroyed()) return;
                refresh.setEnabled(true);
                for (int i = 0; i < navigation.getChildCount(); i++) navigation.getChildAt(i).setEnabled(true);
                status.setText(feedback);
                if (result != null) show.accept(result);
            });
        }, "jarvis-management").start();
    }

    private void render(JSONObject data) {
        status.setText(crm ? "" : data.optBoolean("worker_online")
                ? "Windows worker online" : "Windows worker offline. Approved jobs wait in Oracle.");
        navigation.removeAllViews();
        JSONArray businesses = data.optJSONArray("businesses");
        if (businesses == null || businesses.length() == 0) {
            line(board, "No business workspace is assigned to this phone.");
            return;
        }
        JSONObject business = businesses.optJSONObject(0);
        String[] names = new String[businesses.length()];
        for (int i = 0; i < names.length; i++) {
            JSONObject item = businesses.optJSONObject(i);
            names[i] = item.optString("name");
            if (selected.equals(item.optString("id"))) business = item;
        }
        selected = business.optString("id");
        button(navigation, "Business: " + business.optString("name"), () ->
                new AlertDialog.Builder(this).setTitle("Choose a business").setItems(names, (dialog, which) -> {
                    selected = businesses.optJSONObject(which).optString("id");
                    board.removeAllViews();
                    render(data);
                }).show());
        showLogo(navigation, business.optString("logo"));
        if (crm) {
            renderCRM(business);
            return;
        }
        line(board, "Website generation and media production are unavailable here.");
        renderFactory(business);
    }

    private void renderFactory(JSONObject business) {
            String prefix = "/" + Uri.encode(business.optString("id")) + "/jobs";
            String role = business.optString("role");
            TextView name = line(board, business.optString("name"));
            name.setTextSize(20);
            name.setTypeface(Typeface.DEFAULT_BOLD);
            JSONArray jobs = business.optJSONArray("jobs");
            if (jobs == null || jobs.length() == 0) line(board, "No website checks requested.");
            else for (int j = 0; j < jobs.length(); j++) {
                JSONObject job = jobs.optJSONObject(j);
                if (job == null) continue;
                String state = job.optString("status");
                line(board, "Website check · " + state.replace('-', ' '));
                if (job.has("receipt") && !job.isNull("receipt")) line(board, "Receipt " + job.optString("receipt"));
                if (job.optInt("has_artifact") == 1) {
                    button(board, "Open preview and report", () -> exchange(
                            prefix + "/" + Uri.encode(job.optString("id")) + "/artifact", null, false, result -> {
                                showLogo(board, result.optString("preview"));
                                JSONObject report = result.optJSONObject("report");
                                if (report != null) button(board, "Save report", () -> {
                                    reportToSave = report.toString();
                                    startActivityForResult(new Intent(Intent.ACTION_CREATE_DOCUMENT)
                                            .setType("application/json").putExtra(Intent.EXTRA_TITLE, "website-check.json"), 91);
                                });
                            }));
                }
                if ("approver".equals(role) && "awaiting-approval".equals(state)) {
                    String path = prefix + "/" + Uri.encode(job.optString("id")) + "/decision";
                    button(board, "Review request", () -> new AlertDialog.Builder(this)
                            .setTitle("Run a local website check?")
                            .setMessage("Website run " + job.optString("website_run"))
                            .setPositiveButton("Approve", (dialog, which) -> decide(path, true))
                            .setNeutralButton("Decline", (dialog, which) -> decide(path, false))
                            .setNegativeButton(android.R.string.cancel, null).show());
                }
            }
            JSONArray runs = business.optJSONArray("website_runs");
            if (!"viewer".equals(role) && runs != null && runs.length() > 0) {
                String[] choices = new String[runs.length()];
                for (int j = 0; j < choices.length; j++) choices[j] = runs.optString(j);
                button(board, "Request website check", () -> new AlertDialog.Builder(this)
                        .setTitle("Choose an approved website")
                        .setItems(choices, (dialog, choice) -> {
                            JSONObject payload = new JSONObject();
                            try {
                                payload.put("website_run", choices[choice]);
                                payload.put("request_id", UUID.randomUUID().toString().replace("-", ""));
                                request(prefix, payload);
                            } catch (org.json.JSONException error) {
                                status.setText("Unable to prepare the request.");
                            }
                        }).setNegativeButton(android.R.string.cancel, null).show());
            }
    }

    private void renderCRM(JSONObject business) {
        if (!business.optBoolean("crm_configured")) {
            line(board, "Shared CRM is unavailable on Oracle.");
            return;
        }
        String prefix = "/" + Uri.encode(business.optString("id"));
        boolean writable = !"viewer".equals(business.optString("role"));
        if (writable) button(navigation, "Edit business profile", () -> {
            EditText name = new EditText(this);
            name.setText(business.optString("name"));
            new AlertDialog.Builder(this).setTitle("Business name").setView(name)
                    .setPositiveButton("Save", (dialog, which) -> saveBrand(prefix, name.getText().toString(), null))
                    .setNeutralButton("Choose PNG logo", (dialog, which) -> {
                        logoPath = prefix;
                        logoName = name.getText().toString();
                        startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT).setType("image/png")
                                .addCategory(Intent.CATEGORY_OPENABLE), 92);
                    }).setNegativeButton(android.R.string.cancel, null).show();
        });
        button(navigation, "Business overview", () -> overview(prefix, writable));
        if (section.isEmpty()) overview(prefix, writable);
        else records(prefix, section, writable);
    }

    private void overview(String prefix, boolean writable) {
        section = "";
        board.removeAllViews();
        TextView readiness = line(board, "PRE-LAUNCH  ·  Oracle CRM");
        readiness.setTextColor(CYAN);
        LinearLayout figures = new LinearLayout(this);
        board.addView(figures);
        tile(figures, "Customers", "Checking…", android.R.drawable.ic_menu_myplaces,
                () -> records(prefix, "clients", writable));
        tile(figures, "Website approvals", "Checking…", android.R.drawable.ic_menu_agenda,
                () -> records(prefix, "website-requests", writable));
        loadOverviewFigures(prefix, figures);
        if (writable) {
            TextView quick = line(board, "Quick actions");
            quick.setPadding(0, dp(20), 0, dp(6));
            quick.setTypeface(Typeface.DEFAULT_BOLD);
            LinearLayout actions = new LinearLayout(this);
            board.addView(actions);
            tile(actions, "New lead", null, android.R.drawable.ic_input_add,
                    () -> editRecord(prefix, "leads", new JSONObject()));
            tile(actions, "New website brief", null, android.R.drawable.ic_menu_edit,
                    () -> editRecord(prefix, "website-requests", new JSONObject()));
        }
        String[] names = {"Customers", "Sales", "Website Factory", "Marketplaces", "Products", "Finance", "Legal", "Agents"};
        String[] details = {"Contacts and meetings", "Leads, quotes and services", "Website requests",
                "Unavailable on mobile", "Unavailable on mobile", "Unavailable on mobile",
                "Unavailable on mobile", "Live Windows monitoring"};
        int[] icons = {android.R.drawable.ic_menu_myplaces, android.R.drawable.ic_menu_sort_by_size,
                android.R.drawable.ic_menu_view, android.R.drawable.ic_menu_compass,
                android.R.drawable.ic_menu_agenda, android.R.drawable.ic_menu_recent_history,
                android.R.drawable.ic_lock_lock, android.R.drawable.ic_menu_info_details};
        Runnable[] open = {
                () -> chooseCollection(prefix, writable, new String[]{"clients", "meetings"}),
                () -> chooseCollection(prefix, writable, new String[]{"leads", "quotes", "services"}),
                () -> records(prefix, "website-requests", writable), null, null, null, null,
                () -> startActivity(new Intent(this, JarvisMonitoringActivity.class))
        };
        int columns = getResources().getConfiguration().screenWidthDp >= 1000 ? 4 : 2;
        for (int i = 0; i < names.length; i += columns) {
            LinearLayout row = new LinearLayout(this);
            board.addView(row);
            for (int j = i; j < i + columns; j++) tile(row, names[j], details[j], icons[j], open[j]);
        }
    }

    private void loadOverviewFigures(String prefix, LinearLayout figures) {
        new Thread(() -> {
            String customers = "Unavailable", approvals = "Unavailable";
            try {
                JSONArray rows = api.management(prefix + "/crm/clients", null).optJSONArray("records");
                if (rows != null) customers = (rows.length() == 50 ? "50+" : Integer.toString(rows.length())) + " listed";
            } catch (Exception ignored) { }
            try {
                JSONArray rows = api.management(prefix + "/crm/website-requests", null).optJSONArray("records");
                if (rows != null) {
                    int pending = 0;
                    for (int i = 0; i < rows.length(); i++) {
                        JSONObject row = rows.optJSONObject(i);
                        if (row != null && "awaiting-approval".equals(row.optString("approval"))) pending++;
                    }
                    approvals = pending + " pending in list";
                }
            } catch (Exception ignored) { }
            String[] content = {customers, approvals};
            runOnUiThread(() -> {
                if (!figures.isAttachedToWindow() || isFinishing() || isDestroyed()) return;
                for (int i = 0; i < content.length; i++) {
                    LinearLayout card = (LinearLayout) figures.getChildAt(i);
                    TextView title = (TextView) card.getChildAt(1);
                    TextView value = (TextView) card.getChildAt(2);
                    value.setText(content[i]);
                    card.setContentDescription(title.getText() + ", " + content[i]);
                }
            });
        }, "jarvis-business-summary").start();
    }

    private void chooseCollection(String prefix, boolean writable, String[] choices) {
        String[] labels = new String[choices.length];
        for (int i = 0; i < choices.length; i++) labels[i] = collectionLabel(choices[i]);
        new AlertDialog.Builder(this).setItems(labels, (dialog, index) ->
                records(prefix, choices[index], writable)).show();
    }

    private void tile(LinearLayout row, String title, String detail, int icon, Runnable action) {
        LinearLayout tile = new LinearLayout(this);
        tile.setOrientation(LinearLayout.VERTICAL);
        tile.setPadding(dp(12), dp(12), dp(12), dp(12));
        tile.setMinimumHeight(dp(detail == null ? 74 : 105));
        tile.setBackground(surface());
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(0, -1, 1);
        params.setMargins(dp(4), dp(6), dp(4), dp(6));
        row.addView(tile, params);
        ImageView image = new ImageView(this);
        image.setImageResource(icon);
        image.setColorFilter(action == null ? MUTED : CYAN);
        tile.addView(image, new LinearLayout.LayoutParams(dp(22), dp(22)));
        TextView name = line(tile, title);
        name.setTextSize(15);
        name.setTypeface(Typeface.DEFAULT_BOLD);
        if (detail != null) {
            TextView caption = line(tile, detail);
            caption.setTextSize(12);
            caption.setTextColor(MUTED);
        }
        if (action != null) {
            tile.setContentDescription(detail == null ? title : title + ", " + detail);
            tile.setFocusable(true);
            tile.setOnClickListener(view -> {
                if (refresh.isEnabled()) action.run();
            });
            android.util.TypedValue ripple = new android.util.TypedValue();
            getTheme().resolveAttribute(android.R.attr.selectableItemBackground, ripple, true);
            tile.setForeground(getDrawable(ripple.resourceId));
        }
    }

    private String collectionLabel(String kind) {
        if ("website-requests".equals(kind)) return "Website requests";
        if ("clients".equals(kind)) return "Customers";
        return kind.substring(0, 1).toUpperCase() + kind.substring(1);
    }

    private void records(String prefix, String kind, boolean writable) {
        String path = prefix + "/crm/" + kind;
        section = kind;
        boolean briefs = "website-requests".equals(kind);
        exchange(path, null, false, data -> {
            TextView title = line(board, collectionLabel(kind));
            title.setTextSize(22);
            title.setTypeface(Typeface.DEFAULT_BOLD);
            title.setAccessibilityHeading(true);
            if (writable) button(board, briefs ? "Create website request" : "Add record",
                    () -> editRecord(prefix, kind, new JSONObject()));
            if (briefs) line(board, "The Owner reviews submitted briefs in the private Admin Center.");
            JSONArray items = data.optJSONArray("records");
            if (items == null || items.length() == 0) line(board, "No records yet.");
            else for (int j = 0; j < items.length(); j++) {
                JSONObject item = items.optJSONObject(j);
                String name = item.optString("name");
                if (writable && item.optBoolean("editable", true)) button(board, name, () -> editRecord(prefix, kind, item));
                else line(board, name);
                String state = briefs ? item.optString("approval", "draft").replace('-', ' ') : item.optString("status", "");
                line(board, item.optString("notes", "") + (state.isEmpty() ? "" : " · " + state)
                        + (item.isNull("amount") ? "" : " · " + item.optString("amount")));
                if (briefs) {
                    line(board, "Reference " + item.optString("id"));
                    if (writable && item.optBoolean("editable", false)) button(board, "Request approval",
                            () -> exchange(path + "/" + Uri.encode(item.optString("id")) + "/submit",
                                    new JSONObject(), false, ignored -> records(prefix, kind, true)));
                }
                if (!item.isNull("email")) line(board, item.optString("email"));
                if (!item.isNull("phone")) line(board, item.optString("phone"));
            }
        });
    }

    private void editRecord(String prefix, String kind, JSONObject row) {
        LinearLayout fields = new LinearLayout(this);
        fields.setOrientation(LinearLayout.VERTICAL);
        EditText name = field(fields, "Name", row.optString("name"));
        boolean briefs = "website-requests".equals(kind);
        EditText notes = field(fields, briefs ? "Website brief" : "Notes", row.optString("notes"));
        boolean contact = briefs || "leads".equals(kind) || "clients".equals(kind);
        EditText email = contact ? field(fields, "Email", row.optString("email", "")) : null;
        EditText phone = contact ? field(fields, "Phone", row.optString("phone", "")) : null;
        EditText extra = null, end = null;
        if ("leads".equals(kind)) extra = field(fields, "Lead stage", row.optString("status", "New"));
        if ("meetings".equals(kind)) {
            extra = field(fields, "Start UTC: YYYY-MM-DD HH:MM:SS", row.optString("date_start", ""));
            end = field(fields, "End UTC: YYYY-MM-DD HH:MM:SS", row.optString("date_end", ""));
        }
        if ("services".equals(kind) || "quotes".equals(kind)) extra = field(fields, "Amount", row.optString("amount", ""));
        EditText value = extra, finish = end;
        ScrollView editor = new ScrollView(this);
        editor.addView(fields);
        String title = briefs ? (row.has("id") ? "Edit website request" : "Create website request")
                : (row.has("id") ? "Edit " + kind : "Add to " + kind);
        new AlertDialog.Builder(this).setTitle(title).setView(editor)
                .setPositiveButton("Save", (dialog, which) -> {
                    try {
                        JSONObject body = new JSONObject().put("name", name.getText().toString()).put("notes", notes.getText().toString());
                        if (row.has("id")) body.put("id", row.optString("id"));
                        if (contact) body.put("email", email.getText().toString()).put("phone", phone.getText().toString());
                        if ("leads".equals(kind)) body.put("status", value.getText().toString());
                        if (finish != null) body.put("date_start", value.getText().toString()).put("date_end", finish.getText().toString());
                        if ("services".equals(kind) || "quotes".equals(kind)) {
                            String amount = value.getText().toString().trim();
                            if (!amount.isEmpty()) body.put("amount", Integer.parseInt(amount));
                        }
                        exchange(prefix + "/crm/" + kind, body, false, ignored -> records(prefix, kind, true));
                    } catch (Exception error) { status.setText("Check the record fields and try again."); }
                }).setNegativeButton(android.R.string.cancel, null).show();
    }

    private EditText field(LinearLayout parent, String label, String value) {
        EditText view = new EditText(this);
        view.setHint(label);
        view.setText(value);
        parent.addView(view);
        return view;
    }

    private void saveBrand(String prefix, String name, String logo) {
        try {
            JSONObject body = new JSONObject().put("name", name);
            if (logo != null) body.put("logo", logo);
            request(prefix + "/brand", body);
        } catch (Exception error) { status.setText("Check the business name and logo."); }
    }

    private void showLogo(LinearLayout parent, String encoded) {
        if (encoded.isEmpty() || encoded.length() > 64000) return;
        try {
            byte[] png = Base64.decode(encoded, Base64.DEFAULT);
            ImageView view = new ImageView(this);
            view.setImageBitmap(BitmapFactory.decodeByteArray(png, 0, png.length));
            view.setAdjustViewBounds(true);
            parent.addView(view);
        } catch (IllegalArgumentException unavailable) { status.setText("Logo or preview unavailable."); }
    }

    @Override
    protected void onActivityResult(int code, int result, Intent data) {
        super.onActivityResult(code, result, data);
        if (result != RESULT_OK || data == null || data.getData() == null) return;
        try {
            if (code == 91 && reportToSave != null) {
                try (OutputStream stream = getContentResolver().openOutputStream(data.getData())) {
                    stream.write(reportToSave.getBytes(StandardCharsets.UTF_8));
                    status.setText("Report saved.");
                }
            } else if (code == 92 && logoPath != null) {
                try (InputStream stream = getContentResolver().openInputStream(data.getData())) {
                    ByteArrayOutputStream bytes = new ByteArrayOutputStream();
                    byte[] buffer = new byte[4096];
                    int size;
                    while ((size = stream.read(buffer)) != -1) {
                        if (bytes.size() + size > 48000) throw new IllegalArgumentException();
                        bytes.write(buffer, 0, size);
                    }
                    saveBrand(logoPath, logoName, Base64.encodeToString(bytes.toByteArray(), Base64.NO_WRAP));
                }
            }
        } catch (Exception error) { status.setText("Could not read the logo or save the report."); }
    }

    private void decide(String path, boolean approve) {
        try { request(path, new JSONObject().put("approved", approve)); }
        catch (org.json.JSONException error) { status.setText("Unable to prepare the decision."); }
    }

    private TextView line(LinearLayout parent, String text) {
        TextView view = new TextView(this);
        view.setText(text);
        view.setTextSize(16);
        view.setTextColor(TEXT);
        parent.addView(view);
        return view;
    }

    private Button button(LinearLayout parent, String label, Runnable action) {
        Button button = new Button(this);
        button.setText(label);
        button.setAllCaps(false);
        button.setTextColor(TEXT);
        button.setBackgroundTintList(android.content.res.ColorStateList.valueOf(SURFACE));
        button.setOnClickListener(view -> {
            if (refresh == null || refresh.isEnabled()) action.run();
        });
        parent.addView(button);
        return button;
    }

    private int dp(int value) {
        return Math.round(value * getResources().getDisplayMetrics().density);
    }

    private GradientDrawable surface() {
        GradientDrawable shape = new GradientDrawable();
        shape.setColor(SURFACE);
        shape.setCornerRadius(dp(12));
        shape.setStroke(dp(1), 0xff29445b);
        return shape;
    }
}
