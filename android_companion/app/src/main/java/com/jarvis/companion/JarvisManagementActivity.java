package com.jarvis.companion;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.graphics.BitmapFactory;
import android.graphics.Typeface;
import android.net.Uri;
import android.os.Bundle;
import android.util.Base64;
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
    private TextView status;
    private Button refresh;
    private PhoneApiClient api;
    private String selected = "";
    private boolean crm;
    private String logoPath, logoName, reportToSave;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        api = new PhoneApiClient(this);
        crm = getIntent().getBooleanExtra("crm", false);
        ScrollView scroll = new ScrollView(this);
        LinearLayout content = new LinearLayout(this);
        content.setOrientation(LinearLayout.VERTICAL);
        int inset = Math.round(20 * getResources().getDisplayMetrics().density);
        content.setPadding(inset, inset, inset, inset);
        scroll.addView(content);
        TextView title = line(content, crm ? "Business Center" : "Factory Center");
        title.setTextSize(27);
        title.setTypeface(Typeface.DEFAULT_BOLD);
        status = line(content, "");
        status.setAccessibilityLiveRegion(TextView.ACCESSIBILITY_LIVE_REGION_POLITE);
        refresh = button(content, "Refresh", () -> request("", null));
        board = new LinearLayout(this);
        board.setOrientation(LinearLayout.VERTICAL);
        content.addView(board);
        setContentView(scroll);
        PhoneUi.fitSystemBars(scroll);
        request("", null);
    }

    private void request(String path, JSONObject payload) {
        exchange(path, payload, true, this::render);
    }

    private void exchange(String path, JSONObject payload, boolean overview, Consumer<JSONObject> show) {
        if (!refresh.isEnabled()) return;
        refresh.setEnabled(false);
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
                status.setText(feedback);
                if (result != null) show.accept(result);
            });
        }, "jarvis-management").start();
    }

    private void render(JSONObject data) {
        status.setText(data.optBoolean("worker_online") ? "Windows worker online" : "Windows worker offline. Approved jobs wait in Oracle.");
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
        button(board, "Business: " + business.optString("name"), () ->
                new AlertDialog.Builder(this).setTitle("Choose a business").setItems(names, (dialog, which) -> {
                    selected = businesses.optJSONObject(which).optString("id");
                    board.removeAllViews();
                    render(data);
                }).show());
        showLogo(board, business.optString("logo"));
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
        if (writable) button(board, "Create or edit business profile", () -> {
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
        for (String kind : new String[]{"leads","clients","meetings","services","quotes","website-requests"}) {
            button(board, collectionLabel(kind), () -> records(prefix, kind, writable));
        }
    }

    private String collectionLabel(String kind) {
        return "website-requests".equals(kind) ? "Website requests" : kind.substring(0, 1).toUpperCase() + kind.substring(1);
    }

    private void records(String prefix, String kind, boolean writable) {
        String path = prefix + "/crm/" + kind;
        boolean briefs = "website-requests".equals(kind);
        exchange(path, null, false, data -> {
            line(board, collectionLabel(kind));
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
        parent.addView(view);
        return view;
    }

    private Button button(LinearLayout parent, String label, Runnable action) {
        Button button = new Button(this);
        button.setText(label);
        button.setOnClickListener(view -> action.run());
        parent.addView(button);
        return button;
    }
}
