package com.jarvis.companion;

import android.content.ContentValues;
import android.content.Context;
import android.database.Cursor;
import android.database.sqlite.SQLiteDatabase;
import android.database.sqlite.SQLiteOpenHelper;
import android.media.MediaExtractor;
import android.media.MediaFormat;
import android.net.Uri;
import android.provider.OpenableColumns;

import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.List;

final class CallRecordingArchive extends SQLiteOpenHelper {
    private static final long MAX_BYTES = 100L * 1024 * 1024;
    private final Context context;
    private final File folder;

    record Recording(String hash, String name, long callId, long callDate, String transcript) {}

    CallRecordingArchive(Context context) {
        super(context, "private_call_recordings.db", null, 1);
        this.context = context.getApplicationContext();
        folder = new File(context.getNoBackupFilesDir(), "call_recordings");
    }

    @Override
    public void onCreate(SQLiteDatabase db) {
        db.execSQL("CREATE TABLE recordings (hash TEXT PRIMARY KEY, name TEXT NOT NULL, "
                + "imported_at INTEGER NOT NULL, call_id INTEGER, call_date INTEGER, transcript TEXT, "
                + "removed INTEGER NOT NULL DEFAULT 0)");
    }

    @Override
    public void onUpgrade(SQLiteDatabase db, int oldVersion, int newVersion) {
        throw new IllegalStateException("Unknown recording archive schema");
    }

    File file(String hash) {
        return new File(folder, hash + ".audio");
    }

    List<Recording> list() {
        List<Recording> recordings = new ArrayList<>();
        try (Cursor cursor = getReadableDatabase().query("recordings",
                new String[]{"hash", "name", "call_id", "call_date", "transcript"},
                "removed=0", null, null, null, "imported_at DESC")) {
            while (cursor.moveToNext()) {
                recordings.add(new Recording(cursor.getString(0), cursor.getString(1), cursor.getLong(2),
                        cursor.getLong(3), cursor.isNull(4) ? "" : cursor.getString(4)));
            }
        }
        return recordings;
    }

    boolean importFile(Uri uri, boolean explicit) throws IOException {
        if (!"content".equals(uri.getScheme())) throw new IOException("Select an Android content document.");
        if (!folder.isDirectory() && !folder.mkdirs()) throw new IOException("Private storage unavailable.");
        String filename = displayName(uri);
        File temporary = File.createTempFile("import-", ".part", folder);
        try {
            String hash = copyAndHash(uri, temporary);
            SQLiteDatabase db = getWritableDatabase();
            db.beginTransaction();
            try (Cursor existing = db.query("recordings", new String[]{"removed"}, "hash=?",
                    new String[]{hash}, null, null, null)) {
                boolean found = existing.moveToFirst();
                if (found && (existing.getInt(0) == 0 && file(hash).isFile()
                        || existing.getInt(0) != 0 && !explicit)) {
                    return false;
                }
                verifyAudio(temporary);
                Files.move(temporary.toPath(), file(hash).toPath(), StandardCopyOption.REPLACE_EXISTING);
                ContentValues values = new ContentValues();
                values.put("name", filename);
                values.put("imported_at", System.currentTimeMillis());
                values.put("removed", 0);
                if (found) {
                    db.update("recordings", values, "hash=?", new String[]{hash});
                } else {
                    values.put("hash", hash);
                    db.insertOrThrow("recordings", null, values);
                }
                db.setTransactionSuccessful();
                return true;
            } finally {
                db.endTransaction();
            }
        } finally {
            Files.deleteIfExists(temporary.toPath());
        }
    }

    void link(Recording recording, long callId, long callDate) {
        ContentValues values = new ContentValues();
        values.put("call_id", callId);
        values.put("call_date", callDate);
        getWritableDatabase().update("recordings", values, "hash=? AND removed=0", new String[]{recording.hash()});
    }

    void saveTranscript(Recording recording, String transcript) {
        ContentValues values = new ContentValues();
        values.put("transcript", transcript);
        getWritableDatabase().update("recordings", values, "hash=? AND removed=0", new String[]{recording.hash()});
    }

    void remove(Recording recording) throws IOException {
        Files.deleteIfExists(file(recording.hash()).toPath());
        ContentValues values = new ContentValues();
        values.put("removed", 1);
        values.put("name", "");
        values.putNull("call_id");
        values.putNull("call_date");
        values.putNull("transcript");
        getWritableDatabase().update("recordings", values, "hash=?", new String[]{recording.hash()});
    }

    private String displayName(Uri uri) {
        try (Cursor cursor = context.getContentResolver().query(uri,
                new String[]{OpenableColumns.DISPLAY_NAME}, null, null, null)) {
            if (cursor != null && cursor.moveToFirst() && !cursor.isNull(0)) {
                String name = cursor.getString(0);
                return name.substring(0, Math.min(200, name.length()));
            }
        }
        return "Imported recording";
    }

    private String copyAndHash(Uri uri, File target) throws IOException {
        MessageDigest digest;
        try {
            digest = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException impossible) {
            throw new IllegalStateException(impossible);
        }
        try (InputStream input = context.getContentResolver().openInputStream(uri);
             OutputStream output = Files.newOutputStream(target.toPath())) {
            if (input == null) throw new IOException("Recording could not be opened.");
            byte[] buffer = new byte[32 * 1024];
            long total = 0;
            for (int read; (read = input.read(buffer)) != -1; ) {
                total += read;
                if (total > MAX_BYTES) throw new IOException("Recording exceeds the 100 MB import limit.");
                digest.update(buffer, 0, read);
                output.write(buffer, 0, read);
            }
        }
        StringBuilder hash = new StringBuilder(64);
        for (byte value : digest.digest()) {
            hash.append(Character.forDigit((value >>> 4) & 0xf, 16));
            hash.append(Character.forDigit(value & 0xf, 16));
        }
        return hash.toString();
    }

    private static void verifyAudio(File file) throws IOException {
        MediaExtractor extractor = new MediaExtractor();
        try {
            extractor.setDataSource(file.getAbsolutePath());
            for (int track = 0; track < extractor.getTrackCount(); track++) {
                String mime = extractor.getTrackFormat(track).getString(MediaFormat.KEY_MIME);
                if (mime != null && mime.startsWith("audio/")) return;
            }
            throw new IOException("No supported audio track in the selected file.");
        } finally {
            extractor.release();
        }
    }
}
