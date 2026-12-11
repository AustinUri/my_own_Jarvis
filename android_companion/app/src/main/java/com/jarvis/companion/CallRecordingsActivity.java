package com.jarvis.companion;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.content.SharedPreferences;
import android.database.Cursor;
import android.media.MediaPlayer;
import android.net.Uri;
import android.os.Bundle;
import android.provider.DocumentsContract;
import android.text.Editable;
import android.text.TextWatcher;
import android.view.Gravity;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import java.io.IOException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class CallRecordingsActivity extends Activity {
    private static final int PICK_AUDIO = 1;
    private static final int PICK_FOLDER = 2;
    static final String CALL_ID = "recording_call_id";
    static final String CALL_DATE = "recording_call_date";
    private static final String FOLDER_URI = "source_folder";
    private static final String FOLDER_SINCE = "source_since";
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private CallRecordingArchive archive;
    private SharedPreferences prefs;
    private LinearLayout records;
    private TextView status;
    private EditText search;
    private List<CallRecordingArchive.Recording> entries = Collections.emptyList();
    private MediaPlayer player;
    private long callId;
    private long callDate;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        archive = new CallRecordingArchive(this);
        prefs = getSharedPreferences("call_recording_sources", MODE_PRIVATE);
        callId = getIntent().getLongExtra(CALL_ID, 0);
        callDate = getIntent().getLongExtra(CALL_DATE, 0);
        ScrollView screen = new ScrollView(this);
        LinearLayout content = new LinearLayout(this);
        content.setOrientation(LinearLayout.VERTICAL);
        int inset = Math.round(20 * getResources().getDisplayMetrics().density);
        content.setPadding(inset, inset, inset, inset);
        screen.addView(content, new ScrollView.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT, Gravity.CENTER_HORIZONTAL));
        TextView heading = new TextView(this);
        heading.setTextSize(24);
        heading.setText("Private call recordings");
        content.addView(heading);
        status = new TextView(this);
        content.addView(status);
        button(content, getString(R.string.carrier_mode_controls), () -> startActivity(
                new Intent(this, CarrierCallDiagnosticsActivity.class)));
        button(content, "Import audio file", () -> startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT)
                .addCategory(Intent.CATEGORY_OPENABLE).setType("audio/*"), PICK_AUDIO));
        button(content, "Choose automatic import folder", () -> new AlertDialog.Builder(this)
                .setTitle("Import future recordings?")
                .setMessage("Choose only the call recordings folder. JARVIS will copy new audio when you open this "
                        + "screen. Import older files individually. Only import recordings you are authorized to keep.")
                .setNegativeButton(android.R.string.cancel, null)
                .setPositiveButton("Choose folder", (dialog, which) -> startActivityForResult(
                        new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION
                                | Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION), PICK_FOLDER))
                .show());
        button(content, "Disconnect import folder", this::disconnectFolder);
        button(content, "Stop playback", this::stopPlayback);
        search = new EditText(this);
        search.setSingleLine(true);
        search.setHint("Search recordings and transcripts");
        search.addTextChangedListener(new TextWatcher() {
            @Override public void beforeTextChanged(CharSequence text, int start, int count, int after) {}
            @Override public void onTextChanged(CharSequence text, int start, int before, int count) { render(); }
            @Override public void afterTextChanged(Editable text) {}
        });
        content.addView(search);
        records = new LinearLayout(this);
        records.setOrientation(LinearLayout.VERTICAL);
        content.addView(records);
        PhoneUi.fitSystemBars(screen);
        PhoneUi.centerContent(screen);
        setContentView(screen);
        if (savedInstanceState == null && Intent.ACTION_SEND.equals(getIntent().getAction())) {
            Uri shared = getIntent().getData();
            if (shared != null) confirmImport(shared);
        }
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (prefs.contains(FOLDER_URI)) run(this::scanFolder);
        else run(() -> "Folder import is off. Files stay on this device.");
    }

    @Override
    protected void onStop() {
        stopPlayback();
        super.onStop();
    }

    @Override
    protected void onDestroy() {
        worker.execute(archive::close);
        worker.shutdown();
        super.onDestroy();
    }

    @Override
    protected void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request, result, data);
        if (result != RESULT_OK || data == null || data.getData() == null) return;
        Uri uri = data.getData();
        if (request == PICK_AUDIO) confirmImport(uri);
        if (request != PICK_FOLDER || !DocumentsContract.isTreeUri(uri)) return;
        try {
            getContentResolver().takePersistableUriPermission(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION);
            String previous = prefs.getString(FOLDER_URI, "");
            if (!previous.equals(uri.toString())) {
                prefs.edit().putString(FOLDER_URI, uri.toString())
                        .putLong(FOLDER_SINCE, System.currentTimeMillis()).apply();
                releaseFolder(previous);
            }
        } catch (SecurityException rejected) {
            status.setText("Android did not grant access to that folder.");
        }
    }

    private void confirmImport(Uri uri) {
        new AlertDialog.Builder(this).setTitle("Import recording?")
                .setMessage("Keep a private copy on this device. Only import audio you are authorized to keep.")
                .setNegativeButton(android.R.string.cancel, null)
                .setPositiveButton("Import", (dialog, which) -> run(() ->
                        archive.importFile(uri, true) ? "Recording imported." : "Recording already imported."))
                .show();
    }

    private void disconnectFolder() {
        String previous = prefs.getString(FOLDER_URI, "");
        prefs.edit().remove(FOLDER_URI).remove(FOLDER_SINCE).apply();
        releaseFolder(previous);
        run(() -> "Folder disconnected. Imported copies remain on this device.");
    }

    private void releaseFolder(String source) {
        if (source.isEmpty()) return;
        try {
            getContentResolver().releasePersistableUriPermission(Uri.parse(source),
                    Intent.FLAG_GRANT_READ_URI_PERMISSION);
        } catch (SecurityException alreadyRevoked) {
            // The owner can revoke folder access in Android before disconnecting it here.
        }
    }

    private String scanFolder() throws IOException {
        String source = prefs.getString(FOLDER_URI, "");
        if (source.isEmpty()) return "Folder import is off.";
        Uri tree = Uri.parse(source);
        long since = prefs.getLong(FOLDER_SINCE, Long.MAX_VALUE);
        long settledBefore = System.currentTimeMillis() - 10_000;
        Uri children = DocumentsContract.buildChildDocumentsUriUsingTree(tree, DocumentsContract.getTreeDocumentId(tree));
        String[] columns = {DocumentsContract.Document.COLUMN_DOCUMENT_ID, DocumentsContract.Document.COLUMN_MIME_TYPE,
                DocumentsContract.Document.COLUMN_LAST_MODIFIED};
        int imported = 0;
        int failed = 0;
        try (Cursor cursor = getContentResolver().query(children, columns, null, null, null)) {
            if (cursor == null) throw new IOException("Folder could not be read. Reconnect it to retry.");
            while (cursor.moveToNext() && source.equals(prefs.getString(FOLDER_URI, ""))) {
                String mime = cursor.getString(1);
                long modified = cursor.getLong(2);
                if (modified < since || modified > settledBefore || mime == null || !mime.startsWith("audio/")) {
                    continue;
                }
                Uri file = DocumentsContract.buildDocumentUriUsingTree(tree, cursor.getString(0));
                try {
                    if (archive.importFile(file, false)) imported++;
                } catch (IOException | IllegalArgumentException malformed) {
                    failed++;
                }
            }
        }
        return "Import folder connected. " + imported + " new." + (failed == 0 ? "" : " " + failed + " could not be read.");
    }

    private void render() {
        records.removeAllViews();
        String filter = search.getText().toString().trim().toLowerCase(Locale.ROOT);
        for (CallRecordingArchive.Recording recording : entries) {
            if (!recording.name().toLowerCase(Locale.ROOT).contains(filter)
                    && !recording.transcript().toLowerCase(Locale.ROOT).contains(filter)) continue;
            boolean linkedToThisCall = callId != 0 && recording.callId() == callId && recording.callDate() == callDate;
            button(records, recording.name() + (linkedToThisCall ? " · This call"
                    : recording.callId() != 0 ? " · Linked to call history" : ""), () -> actions(recording));
        }
    }

    private void actions(CallRecordingArchive.Recording recording) {
        List<String> options = new ArrayList<>();
        List<Runnable> actions = new ArrayList<>();
        options.add("Play");
        actions.add(() -> play(recording));
        options.add("Transcribe on this device");
        actions.add(() -> chooseTranscriptionLanguage(recording));
        if (!recording.transcript().isEmpty()) {
            options.add("Read transcript");
            actions.add(() -> new AlertDialog.Builder(this).setTitle("Transcript")
                    .setMessage(recording.transcript()).setPositiveButton(android.R.string.ok, null).show());
        }
        if (callId != 0) {
            options.add("Link to this call");
            actions.add(() -> run(() -> {
                archive.link(recording, callId, callDate);
                return "Recording linked to the selected call.";
            }));
        }
        options.add("Remove private copy");
        actions.add(() -> new AlertDialog.Builder(this).setMessage("Remove the private JARVIS copy?")
                .setNegativeButton(android.R.string.cancel, null)
                .setPositiveButton("Remove", (confirmation, choice) -> {
                    stopPlayback();
                    run(() -> {
                        archive.remove(recording);
                        return "Private copy removed. The source was kept.";
                    });
                }).show());
        new AlertDialog.Builder(this).setTitle(recording.name()).setItems(options.toArray(new String[0]),
                (dialog, which) -> actions.get(which).run()).show();
    }

    private void chooseTranscriptionLanguage(CallRecordingArchive.Recording recording) {
        new AlertDialog.Builder(this).setTitle("Transcription language")
                .setItems(new String[]{"English", "עברית"}, (dialog, which) -> {
                    status.setText("Transcribing privately on this device…");
                    run(() -> {
                        String transcript = RecordingTranscription.transcribe(getApplicationContext(),
                                archive.file(recording.hash()), which == 0 ? "en" : "he");
                        if (transcript.isEmpty()) return "Whisper did not detect speech.";
                        archive.saveTranscript(recording, transcript);
                        return "Transcript ready.";
                    });
                }).show();
    }

    private void play(CallRecordingArchive.Recording recording) {
        stopPlayback();
        player = new MediaPlayer();
        try {
            player.setDataSource(archive.file(recording.hash()).getAbsolutePath());
            player.setOnPreparedListener(ready -> {
                if (ready == player) {
                    status.setText("Playing " + recording.name());
                    ready.start();
                }
            });
            player.setOnCompletionListener(done -> stopPlayback());
            player.setOnErrorListener((failed, what, extra) -> {
                stopPlayback();
                status.setText("Android could not play this recording.");
                return true;
            });
            player.prepareAsync();
        } catch (IOException | IllegalArgumentException failure) {
            stopPlayback();
            status.setText("Android could not play this recording.");
        }
    }

    private void stopPlayback() {
        if (player != null) {
            player.release();
            player = null;
        }
    }

    private interface Work {
        String run() throws IOException;
    }

    private void run(Work task) {
        worker.execute(() -> {
            String message;
            try {
                message = task.run();
            } catch (SecurityException missing) {
                message = "Android access was denied. Select the file or reconnect the folder.";
            } catch (IOException | IllegalArgumentException failure) {
                message = "Recording could not be read. Check the file and available storage.";
            } catch (IllegalStateException | LinkageError failure) {
                message = "The local audio or transcription engine could not process this recording.";
            }
            String result = message;
            List<CallRecordingArchive.Recording> entries = archive.list();
            runOnUiThread(() -> {
                if (isDestroyed()) return;
                status.setText(result);
                this.entries = entries;
                render();
            });
        });
    }

    private void button(LinearLayout layout, String label, Runnable action) {
        Button button = new Button(this);
        button.setAllCaps(false);
        button.setText(label);
        button.setOnClickListener(view -> action.run());
        layout.addView(button);
    }
}
