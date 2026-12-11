package com.jarvis.companion;

import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;

public final class CallRecordingShareActivity extends Activity {
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        Intent incoming = getIntent();
        String type = incoming.getType();
        if (Intent.ACTION_SEND.equals(incoming.getAction()) && type != null && type.startsWith("audio/")) {
            Uri shared = incoming.getParcelableExtra(Intent.EXTRA_STREAM);
            if (shared != null && "content".equals(shared.getScheme())) {
                startActivity(new Intent(this, CallRecordingsActivity.class)
                        .setAction(Intent.ACTION_SEND)
                        .setData(shared)
                        .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION));
            }
        }
        finish();
    }
}
