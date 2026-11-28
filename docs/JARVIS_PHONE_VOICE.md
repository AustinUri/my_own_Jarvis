# Samsung verification for JARVIS voice

Update the existing paired app with the signed debug APK. Install the official eSpeak NG 1.52.0 Android APK for the offline Hebrew voice, then open eSpeak once to initialize its voice data. JARVIS selects that voice for Hebrew when available. It uses Android's installed offline voice for English.

Open **Call JARVIS**, select Hebrew and tap **Start listening**. The bundled multilingual Whisper Small Q5 model decodes short turns on ARM64. For English, JARVIS keeps Android's dedicated on-device recognizer. Its language pack check is under **Speech and permissions**. **Type a turn** remains available. The app sends only text to Oracle through the existing assistant endpoint and memory policy. Each Hebrew turn is capped at 12 seconds and the microphone reopens after spoken replies while the call is active and unmuted.

Test two spoken turns in each language with the PC off and the phone online. Compare the first and second turn using the STT, Oracle and playback timing labels. Test hanging up during listening, processing and playback. On a Windows CPU with four threads, cold Small Q5 runs took 5.5 and 6.3 seconds on two short Hebrew name recordings and transcribed both exactly. Base Q5 took about 1.6 seconds per clip and made name errors in both. This is a two-clip comparison. Phone microphone, native runtime, routing and pronunciation still require S25+ verification.

For a fresh build, point `ANDROID_HOME` at your Android SDK or let Android Studio create an ignored `android_companion/local.properties`. Run `powershell -File scripts/prepare_android_speech.ps1`, then run `.\gradlew.bat --no-daemon :app:assembleDebug` from `android_companion`. Add `--offline` after the Gradle dependencies are cached. The prep script verifies the public artifacts by SHA-256. The JARVIS APK contains the 190 MB Whisper model and copies it to app-private storage at first Hebrew use. eSpeak remains a separate Android text-to-speech engine. The official eSpeak 1.52.0 APK uses 4 KB native ELF alignment.

For an incoming test, use an already authenticated Oracle operator client to post a Device Bus job to `/api/v1/devices/uri-s25/jobs`. Send this body.

```json
{"job_type": "phone.jarvis_voice_invite", "payload": {}, "timeout_seconds": 8}
```

Keep the paired phone online with JARVIS notifications enabled. The job acknowledgement means that Android posted a notification. Tap **Answer** within 60 seconds, then start listening. Verify that dismissal, expiration and leaving the call screen do not open the microphone. This path uses notifications and turn-by-turn Oracle replies. Carrier dialer controls, Recents and pairing can be checked separately in the same APK.
