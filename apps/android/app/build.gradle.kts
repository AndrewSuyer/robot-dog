plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "robodog.app"
    compileSdk = 35
    defaultConfig {
        applicationId = "local.robodog.app"
        minSdk = 26 // AdvertisingSet API
        targetSdk = 35
        versionCode = 1
        versionName = "0.1"
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
}
// No dependencies: only the Android SDK. The dog protocol (robodog.fengma) is plain Kotlin
// and is tested on the laptop by `just android-test` against apps/protocol-vectors.json.
