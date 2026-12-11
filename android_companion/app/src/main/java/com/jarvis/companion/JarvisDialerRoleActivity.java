package com.jarvis.companion;

import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;

public final class JarvisDialerRoleActivity extends Activity {
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        startActivity(new Intent(this, CarrierCallDiagnosticsActivity.class));
        finish();
    }
}
