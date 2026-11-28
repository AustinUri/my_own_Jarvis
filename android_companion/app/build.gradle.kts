import java.security.MessageDigest

plugins {
    id("com.android.application")
}

val speechArtifacts = rootProject.file("../var/phone-speech-deps")
val whisperAar = speechArtifacts.resolve("whisper.aar")
val whisperModel = speechArtifacts.resolve("ggml-small-q5_1.bin")
val whisperAssets = layout.buildDirectory.dir("generated/whisperSmallAssets")
val prepareWhisper by tasks.registering {
    inputs.files(whisperAar, whisperModel).optional()
    outputs.dir(whisperAssets)
    doLast {
        val pinned = mapOf(
            whisperAar to "745c5be8877fb9483ebe4306ad39a8a526549ea8a684d2bc515e80fc917e4fa7",
            whisperModel to "ae85e4a935d7a567bd102fe55afc16bb595bdb618e11b2fc7591bc08120411bb"
        )
        for ((file, expected) in pinned) {
            check(file.isFile) { "Missing ${file.name}. Run scripts/prepare_android_speech.ps1 from the JARVIS repo." }
            val digest = MessageDigest.getInstance("SHA-256")
            file.inputStream().use { stream ->
                val block = ByteArray(65536)
                while (true) {
                    val length = stream.read(block)
                    if (length < 0) break
                    digest.update(block, 0, length)
                }
            }
            check(digest.digest().joinToString("") { "%02x".format(it) } == expected) {
                "Checksum mismatch for ${file.name}"
            }
        }
        project.copy { from(whisperModel); into(whisperAssets) }
    }
}

android {
    namespace = "com.jarvis.companion"
    compileSdk = 35
    sourceSets["main"].assets.srcDir(whisperAssets)
    androidResources.noCompress += "bin"

    defaultConfig {
        applicationId = "com.jarvis.companion"
        minSdk = 28
        targetSdk = 35
        versionCode = 301
        versionName = "1.0-v30-phase1"
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}

tasks.named("preBuild") { dependsOn(prepareWhisper) }

dependencies {
    implementation("com.squareup.okhttp3:okhttp:4.12.0")
    implementation(files(whisperAar))
}
