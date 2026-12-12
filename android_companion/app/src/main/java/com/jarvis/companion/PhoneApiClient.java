package com.jarvis.companion;

import android.content.Context;
import android.content.SharedPreferences;
import android.os.Build;

import org.json.JSONObject;

import java.util.UUID;
import java.util.concurrent.TimeUnit;

import okhttp3.MediaType;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.RequestBody;
import okhttp3.Response;

public final class PhoneApiClient {

    public static final String PREFS = "jarvis_companion";

    public static final String CLOUD =
            "https://uri-jarvis.duckdns.org";

    private static final String LEGACY_PHONE_ID = "uri-s25";

    private static final MediaType JSON =
            MediaType.parse("application/json; charset=utf-8");

    private final Context context;

    private final OkHttpClient client =
            new OkHttpClient.Builder()
                    .connectTimeout(15, TimeUnit.SECONDS)
                    .readTimeout(180, TimeUnit.SECONDS)
                    .writeTimeout(30, TimeUnit.SECONDS)
                    .retryOnConnectionFailure(true)
                    .build();

    public PhoneApiClient(Context context) {
        this.context = context.getApplicationContext();
    }

    public JSONObject health() throws Exception {

        Request request = new Request.Builder()
                .url(CLOUD + "/api/v1/health")
                .get()
                .build();

        try (Response response = client.newCall(request).execute()) {

            String text = response.body() == null
                    ? ""
                    : response.body().string();

            if (!response.isSuccessful()) {
                throw new IllegalStateException(
                        "JARVIS Cloud returned HTTP " +
                        response.code()
                );
            }

            return new JSONObject(text);
        }
    }

    public JSONObject pair(String code) throws Exception {
        if (isPaired()) throw new IllegalStateException("This device is already paired.");

        if (!code.matches("\\d{6}")) {
            throw new IllegalArgumentException(
                    "Enter the 6-digit pairing code."
            );
        }

        CryptoIdentity.ensureKey();

        JSONObject body = new JSONObject();

        body.put("code", code);
        String deviceId = deviceId();
        if (deviceId.isEmpty()) {
            deviceId = "android-" + UUID.randomUUID();
            if (!prefs().edit().putString("device_id", deviceId).commit()) {
                throw new IllegalStateException("Could not save the device identity.");
            }
        }
        body.put("device_id", deviceId);
        body.put(
                "device_name",
                Build.MANUFACTURER + " " + Build.MODEL
        );
        body.put("platform", "android");
        body.put(
                "public_key",
                CryptoIdentity.publicKeyBase64()
        );

        JSONObject response = post(
                "/api/v1/pairing/claim",
                body,
                null
        );

        String token =
                response.optString("device_token", "");

        if (token.isEmpty()) {
            throw new IllegalStateException(
                    "Cloud did not return a device credential."
            );
        }

        SecureTokenStore.save(context, token);

        prefs().edit()
                .putString("device_id", deviceId)
                .putBoolean("paired_v30", true)
                .apply();

        return response;
    }

    public String deviceToken() throws Exception {
        return SecureTokenStore.load(context);
    }

    public boolean isPaired() {
        return prefs().getBoolean("paired_v30", false);
    }

    public String deviceId() {
        return prefs().getString("device_id", isPaired() ? LEGACY_PHONE_ID : "");
    }

    public SharedPreferences prefs() {
        return context.getSharedPreferences(
                PREFS,
                Context.MODE_PRIVATE
        );
    }

    public JSONObject askJarvis(String text) throws Exception {
        return askJarvis(text, false);
    }

    public JSONObject askJarvis(String text, boolean voiceSession) throws Exception {
        String clean = text == null ? "" : text.trim();

        if (clean.isEmpty()) {
            throw new IllegalArgumentException("Enter a message for JARVIS.");
        }

        if (!isPaired()) {
            throw new IllegalStateException("Pair this device with JARVIS Cloud in Settings first.");
        }

        JSONObject body = new JSONObject();
        body.put("text", clean);
        body.put("source_device", deviceId());
        body.put("memory_scope", "primary");
        body.put("use_memory", true);
        body.put("route", voiceSession ? "oracle" : "auto");
        body.put("deep", false);
        body.put("temperature", 0.2);
        body.put("max_tokens", voiceSession ? 420 : 500);

        return post(
                "/api/v1/device/" + deviceId() + "/assistant/chat",
                body,
                deviceToken()
        );
    }

    JSONObject management(String route, JSONObject body) throws Exception {
        return pairedRequest("/api/v1/management/" + deviceId() + "/businesses" + route, body, "Management");
    }

    JSONObject monitoring() throws Exception {
        return pairedRequest("/api/v1/monitoring/" + deviceId(), null, "Monitoring");
    }

    JSONObject commandDeck(JSONObject body) throws Exception {
        return pairedRequest("/api/v1/command-deck/" + deviceId(), body, "Windows control");
    }

    JSONObject deckApps(JSONObject body) throws Exception {
        return pairedRequest("/api/v1/command-deck/" + deviceId() + "/apps", body, "App Library");
    }

    JSONObject audioMixer(JSONObject body) throws Exception {
        return pairedRequest("/api/v1/command-deck/" + deviceId() + "/mixer", body, "Audio Mixer");
    }

    static final class DeckResponseException extends IllegalStateException {
        final String reason;
        DeckResponseException(String reason) {
            this.reason = reason;
        }
    }

    static final class DevicePermissionException extends IllegalStateException {
        DevicePermissionException(String message) {
            super(message);
        }
    }

    String adminUrl() throws Exception {
        return pairedRequest("/api/v1/device/" + deviceId() + "/admin-access", null, "Private Admin HTTPS")
                .getString("url");
    }

    private JSONObject pairedRequest(String path, JSONObject body, String feature) throws Exception {
        boolean deck = path.startsWith("/api/v1/command-deck/");
        if (!isPaired()) {
            if (deck) throw new DeckResponseException("not-paired");
            throw new IllegalStateException("Connect this phone to JARVIS first.");
        }
        Request.Builder request = new Request.Builder()
                .url(CLOUD + path)
                .header("Authorization", "Bearer " + deviceToken())
                .header("Accept", "application/json");
        if (body == null) request.get();
        else request.post(RequestBody.create(body.toString(), JSON));
        int timeout = path.endsWith("/mixer") ? 27 : path.endsWith("/apps") && body == null ? 22 : 15;
        try (Response response = client.newBuilder().callTimeout(timeout, TimeUnit.SECONDS)
                .retryOnConnectionFailure(!deck)
                .followRedirects(false).followSslRedirects(false).build().newCall(request.build()).execute()) {
            if (deck && !response.isSuccessful()) {
                String reason = switch (response.code()) {
                    case 401 -> "device-rejected";
                    case 403 -> "not-granted";
                    case 404, 503 -> "not-configured";
                    case 423 -> "lockdown";
                    case 429 -> "rate-limited";
                    case 504 -> "unconfirmed";
                    case 409 -> "worker-disconnected";
                    default -> "request-failed";
                };
                if (response.code() == 409) {
                    try {
                        JSONObject envelope = new JSONObject(response.peekBody(4096).string());
                        JSONObject detail = envelope.optJSONObject("detail");
                        if (detail != null) reason = detail.optString("reason", reason);
                    } catch (org.json.JSONException ignored) { }
                }
                throw new DeckResponseException(reason);
            }
            if (response.code() == 404 || response.code() == 503) {
                throw new IllegalStateException(feature + " is unavailable on Oracle.");
            }
            if (response.code() == 401) {
                throw new DevicePermissionException("Oracle rejected this device credential. Contact the Owner.");
            }
            if (response.code() == 403) {
                throw new DevicePermissionException(feature + " is not granted to this device. Contact the Owner.");
            }
            if (!response.isSuccessful() || response.body() == null) {
                throw new IllegalStateException("Oracle could not complete the request. Refresh and retry.");
            }
            return new JSONObject(response.body().string());
        }
    }

    private JSONObject post(
            String path,
            JSONObject body,
            String bearer
    ) throws Exception {

        RequestBody requestBody = RequestBody.create(
                body.toString(),
                JSON
        );

        Request.Builder builder =
                new Request.Builder()
                        .url(CLOUD + path)
                        .header("Accept", "application/json")
                        .post(requestBody);

        if (bearer != null && !bearer.isEmpty()) {
            builder.header(
                    "Authorization",
                    "Bearer " + bearer
            );
        }

        try (Response response =
                     client.newCall(builder.build()).execute()) {

            String text = response.body() == null
                    ? ""
                    : response.body().string();

            if (!response.isSuccessful()) {
                throw new IllegalStateException(
                        "JARVIS Cloud returned HTTP " +
                        response.code() +
                        ": " + text
                );
            }

            return text.isEmpty()
                    ? new JSONObject()
                    : new JSONObject(text);
        }
    }
}
