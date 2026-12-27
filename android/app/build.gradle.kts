import java.util.Properties

plugins {
    id("com.android.application")
}

// Notifications need android/app/google-services.json from Firebase (see android/README.md). Without it the app still
// builds and runs, just without notifications.
if (file("google-services.json").exists()) {
    apply(plugin = "com.google.gms.google-services")
}

// Release signing reads android/keystore.properties (never committed). Without it, release builds are unsigned.
val keystoreProps = Properties().apply {
    val file = rootProject.file("keystore.properties")
    if (file.exists()) file.inputStream().use { load(it) }
}

android {
    namespace = "com.rightoffers.app"
    compileSdk = 36

    defaultConfig {
        // Permanent on Google Play once the first release is uploaded.
        applicationId = "in.rightoffers.app"
        minSdk = 24
        targetSdk = 36
        versionCode = 5
        versionName = "1.1.2"
        manifestPlaceholders["authScheme"] = "in.rightoffers.app"
        buildConfigField("String", "START_URL", "\"https://rightoffers.in/\"")
        buildConfigField("String", "AUTH_SCHEME", "\"in.rightoffers.app\"")
    }

    signingConfigs {
        if (keystoreProps.getProperty("storeFile") != null) {
            create("release") {
                storeFile = rootProject.file(keystoreProps.getProperty("storeFile"))
                storePassword = keystoreProps.getProperty("storePassword")
                keyAlias = keystoreProps.getProperty("keyAlias")
                keyPassword = keystoreProps.getProperty("keyPassword")
            }
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
            signingConfig = signingConfigs.findByName("release")
            // Bundles native symbols from dependencies so Play can symbolicate crashes/ANRs.
            ndk {
                debugSymbolLevel = "SYMBOL_TABLE"
            }
        }
    }

    buildFeatures {
        buildConfig = true
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}

dependencies {
    implementation("androidx.core:core-ktx:1.17.0")
    implementation("androidx.activity:activity-ktx:1.13.0")
    implementation("androidx.webkit:webkit:1.18.0")
    implementation("androidx.browser:browser:1.10.0")
    implementation(platform("com.google.firebase:firebase-bom:35.3.0"))
    implementation("com.google.firebase:firebase-messaging")
    // Firebase pulls in an old androidx.fragment; registerForActivityResult needs 1.3.0+ (release lint enforces it).
    implementation("androidx.fragment:fragment:1.9.2")
    testImplementation("junit:junit:4.13.2")
}
