import org.gradle.api.GradleException
import java.io.File
import java.util.Properties

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

// Allow CI / release tags to override versionName/versionCode via -PappVersion=1.5.0
val appVersionName: String = (project.findProperty("appVersion") as String?)
    ?.trim()
    ?.removePrefix("v")
    ?.takeIf { it.isNotEmpty() }
    ?: "1.10.0"

// Monotonic semver-derived versionCode (e.g. 1.5.0 -> 10500, 1.5.1 -> 10501, 2.0.0 -> 20000)
// Guarantees every new release has a strictly higher versionCode than all previous APKs.
val appVersionCode: Int = (project.findProperty("appVersionCode") as String?)
    ?.toIntOrNull()
    ?: run {
        val parts = appVersionName.split(".").map { it.filter(Char::isDigit).toIntOrNull() ?: 0 }
        val major = parts.getOrElse(0) { 1 }
        val minor = parts.getOrElse(1) { 5 }
        val patch = parts.getOrElse(2) { 0 }
        major * 10000 + minor * 100 + patch
    }

val githubRepo: String = (project.findProperty("githubRepo") as String?)
    ?.trim()
    ?.takeIf { it.isNotEmpty() }
    ?: "jamesmollik360-arch/ash-upwork-job-hunter"

// Load release signing config from env vars (GitHub Actions) or optional gitignored keystore.properties
val ksProps = Properties().apply {
    val propsFile = rootProject.file("keystore.properties")
    if (propsFile.isFile) {
        propsFile.inputStream().use { load(it) }
    }
}

val releaseKeystorePath: String = (System.getenv("ANDROID_KEYSTORE_PATH")
    ?: ksProps.getProperty("storeFile")
    ?: "").trim()
val releaseKeystorePassword: String = (System.getenv("ANDROID_KEYSTORE_PASSWORD")
    ?: ksProps.getProperty("storePassword")
    ?: "").trim()
val releaseKeyAlias: String = (System.getenv("ANDROID_KEY_ALIAS")
    ?: ksProps.getProperty("keyAlias")
    ?: "").trim()
val releaseKeyPassword: String = (System.getenv("ANDROID_KEY_PASSWORD")
    ?: ksProps.getProperty("keyPassword")
    ?: releaseKeystorePassword).trim()

val hasValidReleaseSigning: Boolean =
    releaseKeystorePath.isNotEmpty() &&
        File(releaseKeystorePath).isFile &&
        releaseKeystorePassword.isNotEmpty() &&
        releaseKeyAlias.isNotEmpty() &&
        releaseKeyPassword.isNotEmpty()

// Fail closed: NEVER allow a release build to fall back to an ephemeral debug keystore
gradle.taskGraph.whenReady {
    val buildingRelease = allTasks.any { task ->
        val n = task.name.lowercase()
        n.contains("release") && (n.contains("assemble") || n.contains("bundle") || n.contains("package") || n.contains("sign"))
    }
    if (buildingRelease && !hasValidReleaseSigning) {
        throw GradleException(
            "Release signing configuration is missing or invalid! " +
                "Set ANDROID_KEYSTORE_PATH (existing .jks/.keystore file), ANDROID_KEYSTORE_PASSWORD, " +
                "ANDROID_KEY_ALIAS, and ANDROID_KEY_PASSWORD (or android_app/keystore.properties). " +
                "Refusing to fall back to debug signing."
        )
    }
}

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
        create("release") {
            if (hasValidReleaseSigning) {
                storeFile = File(releaseKeystorePath)
                storePassword = releaseKeystorePassword
                keyAlias = releaseKeyAlias
                keyPassword = releaseKeyPassword
            }
            enableV1Signing = true
            enableV2Signing = true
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
            signingConfig = signingConfigs.getByName("release")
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
    implementation("androidx.work:work-runtime-ktx:2.9.1")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.8.1")
}
