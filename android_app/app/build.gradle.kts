import java.io.File

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

// Allow CI / release tags to override versionName/versionCode via -PappVersion=1.2.0
val appVersionName: String = (project.findProperty("appVersion") as String?)
    ?.trim()
    ?.removePrefix("v")
    ?.takeIf { it.isNotEmpty() }
    ?: "1.2.0"

val appVersionCode: Int = (project.findProperty("appVersionCode") as String?)
    ?.toIntOrNull()
    ?: run {
        val parts = appVersionName.split(".").map { it.toIntOrNull() ?: 0 }
        val major = parts.getOrElse(0) { 1 }
        val minor = parts.getOrElse(1) { 2 }
        val patch = parts.getOrElse(2) { 0 }
        major * 10000 + minor * 100 + patch
    }

val githubRepo: String = (project.findProperty("githubRepo") as String?)
    ?.trim()
    ?.takeIf { it.isNotEmpty() }
    ?: "jamesmollik360-arch/ash-upwork-job-hunter"

android {
    namespace = "com.jamilmollick.ashupworkjobhunter"
    compileSdk = 34

    defaultConfig {
        applicationId = "com.jamilmollick.ashupworkjobhunter"
        minSdk = 24
        targetSdk = 34
        versionCode = appVersionCode
        versionName = appVersionName

        buildConfigField("String", "GITHUB_REPO", "\"$githubRepo\"")
        buildConfigField("String", "APK_ASSET_PREFIX", "\"AshUpworkJobHunter_\"")
    }

    signingConfigs {
        // Optional release keystore via environment variables (used in GitHub Actions or local signing)
        val ksPath = System.getenv("ANDROID_KEYSTORE_PATH") ?: ""
        val ksPass = System.getenv("ANDROID_KEYSTORE_PASSWORD") ?: ""
        val keyAliasEnv = System.getenv("ANDROID_KEY_ALIAS") ?: ""
        val keyPass = System.getenv("ANDROID_KEY_PASSWORD") ?: ""
        if (ksPath.isNotBlank() && File(ksPath).exists() && ksPass.isNotBlank() && keyAliasEnv.isNotBlank()) {
            create("release") {
                storeFile = File(ksPath)
                storePassword = ksPass
                keyAlias = keyAliasEnv
                keyPassword = keyPass.ifBlank { ksPass }
            }
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt"),
                "proguard-rules.pro"
            )
            val relSign = signingConfigs.findByName("release")
            signingConfig = relSign ?: signingConfigs.getByName("debug")
        }
        debug {
            isMinifyEnabled = false
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions {
        jvmTarget = "17"
    }
    buildFeatures {
        buildConfig = true
    }
}

dependencies {
    implementation("androidx.core:core-ktx:1.13.1")
    implementation("androidx.appcompat:appcompat:1.7.0")
    implementation("androidx.swiperefreshlayout:swiperefreshlayout:1.1.0")
    implementation("com.google.android.material:material:1.12.0")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.8.1")
}
