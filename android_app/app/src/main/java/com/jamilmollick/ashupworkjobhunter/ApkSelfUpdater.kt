package com.jamilmollick.ashupworkjobhunter

import android.app.Activity
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.provider.Settings
import android.view.LayoutInflater
import android.widget.ProgressBar
import android.widget.TextView
import android.widget.Toast
import androidx.appcompat.app.AlertDialog
import androidx.core.content.FileProvider
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.io.File
import java.io.FileOutputStream
import java.net.HttpURLConnection
import java.net.URL

data class ReleaseInfo(
    val versionName: String,
    val tagName: String,
    val releaseNotes: String,
    val apkName: String,
    val apkDownloadUrl: String
)

class ApkSelfUpdater(
    private val activity: Activity,
    private val scope: CoroutineScope
) {
    private var pendingInstallApk: File? = null

    /**
     * Query GitHub Releases latest endpoint for the configured repository and compare
     * against BuildConfig.VERSION_NAME. Looks for AshUpworkJobHunter_*.apk assets.
     */
    fun checkForUpdate(silentIfUpToDate: Boolean) {
        scope.launch {
            val result = withContext(Dispatchers.IO) { fetchLatestRelease() }
            if (activity.isFinishing || activity.isDestroyed) return@launch

            if (result == null) {
                if (!silentIfUpToDate) {
                    Toast.makeText(
                        activity,
                        "Could not reach GitHub Releases right now.",
                        Toast.LENGTH_SHORT
                    ).show()
                }
                return@launch
            }

            if (isNewerVersion(result.versionName, BuildConfig.VERSION_NAME)) {
                showUpdateAvailableDialog(result)
            } else if (!silentIfUpToDate) {
                Toast.makeText(
                    activity,
                    "You are up to date (v${BuildConfig.VERSION_NAME}).",
                    Toast.LENGTH_SHORT
                ).show()
            }
        }
    }

    /** Call from Activity.onResume() to continue install right after user grants Unknown Sources permission. */
    fun resumePendingInstallIfPermitted() {
        val apk = pendingInstallApk ?: return
        if (!apk.exists()) {
            pendingInstallApk = null
            return
        }
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O || activity.packageManager.canRequestPackageInstalls()) {
            pendingInstallApk = null
            launchApkInstaller(apk)
        }
    }

    private fun fetchLatestRelease(): ReleaseInfo? {
        return try {
            val apiUrl = "https://api.github.com/repos/${BuildConfig.GITHUB_REPO}/releases/latest"
            val conn = (URL(apiUrl).openConnection() as HttpURLConnection).apply {
                requestMethod = "GET"
                connectTimeout = 10_000
                readTimeout = 10_000
                setRequestProperty("Accept", "application/vnd.github+json")
                setRequestProperty("User-Agent", "AshUpworkJobHunter-Android/${BuildConfig.VERSION_NAME}")
            }
            if (conn.responseCode !in 200..299) return null

            val body = conn.inputStream.bufferedReader().use { it.readText() }
            val json = JSONObject(body)
            val tagName = json.optString("tag_name", "").trim()
            val versionName = tagName.removePrefix("v").removePrefix("V").trim()
            val notes = json.optString("body", "").trim()
            val assets = json.optJSONArray("assets") ?: return null

            var matchedName = ""
            var matchedUrl = ""
            var fallbackName = ""
            var fallbackUrl = ""

            for (i in 0 until assets.length()) {
                val asset = assets.optJSONObject(i) ?: continue
                val name = asset.optString("name", "")
                val dl = asset.optString("browser_download_url", "")
                if (name.endsWith(".apk", ignoreCase = true) && dl.startsWith("http")) {
                    if (name.startsWith(BuildConfig.APK_ASSET_PREFIX, ignoreCase = true)) {
                        matchedName = name
                        matchedUrl = dl
                        break
                    } else if (fallbackUrl.isEmpty()) {
                        fallbackName = name
                        fallbackUrl = dl
                    }
                }
            }

            val finalName = matchedName.ifEmpty { fallbackName }
            val finalUrl = matchedUrl.ifEmpty { fallbackUrl }
            if (versionName.isEmpty() || finalUrl.isEmpty()) return null

            ReleaseInfo(
                versionName = versionName,
                tagName = tagName,
                releaseNotes = notes,
                apkName = finalName,
                apkDownloadUrl = finalUrl
            )
        } catch (_: Exception) {
            null
        }
    }

    private fun showUpdateAvailableDialog(release: ReleaseInfo) {
        val summary = buildString {
            append("Current: v${BuildConfig.VERSION_NAME}  ->  Latest: v${release.versionName}\n\n")
            if (release.releaseNotes.isNotBlank()) {
                append(release.releaseNotes.take(650))
            } else {
                append("A newer version of Ash Upwork Job Hunter is ready to install.")
            }
            append("\n\nNote: If upgrading from an older beta build and Android reports a package conflict, uninstall once and install the new APK fresh. Future updates will install automatically.")
        }

        val dialog = AlertDialog.Builder(activity)
            .setTitle("Update Available (v${release.versionName})")
            .setMessage(summary)
            .setPositiveButton("Update Now") { _, _ ->
                downloadAndInstallApk(release)
            }
            .setNegativeButton("Later", null)
            .create()

        dialog.setOnShowListener {
            dialog.getButton(AlertDialog.BUTTON_POSITIVE)
                ?.setTextColor(activity.getColor(R.color.upwork_green))
        }
        dialog.show()
    }

    private fun downloadAndInstallApk(release: ReleaseInfo) {
        val view = LayoutInflater.from(activity).inflate(R.layout.dialog_update_progress, null)
        val txtTitle = view.findViewById<TextView>(R.id.txtUpdateProgressTitle)
        val txtDetail = view.findViewById<TextView>(R.id.txtUpdateProgressDetail)
        val bar = view.findViewById<ProgressBar>(R.id.progressUpdateBar)
        txtTitle.text = "Downloading v${release.versionName}…"

        val progressDialog = AlertDialog.Builder(activity)
            .setView(view)
            .setCancelable(false)
            .create()
        progressDialog.show()

        scope.launch {
            val targetDir = activity.externalCacheDir ?: activity.cacheDir
            val outFile = File(targetDir, release.apkName.ifBlank { "AshUpworkJobHunter_update.apk" })

            val ok = withContext(Dispatchers.IO) {
                try {
                    if (outFile.exists()) outFile.delete()
                    val conn = (URL(release.apkDownloadUrl).openConnection() as HttpURLConnection).apply {
                        instanceFollowRedirects = true
                        connectTimeout = 15_000
                        readTimeout = 30_000
                        setRequestProperty("User-Agent", "AshUpworkJobHunter-Android/${BuildConfig.VERSION_NAME}")
                    }
                    if (conn.responseCode !in 200..299) return@withContext false

                    val totalBytes = conn.contentLengthLong
                    conn.inputStream.use { input ->
                        FileOutputStream(outFile).use { output ->
                            val buf = ByteArray(16 * 1024)
                            var downloaded = 0L
                            var lastPct = -1
                            while (true) {
                                val read = input.read(buf)
                                if (read <= 0) break
                                output.write(buf, 0, read)
                                downloaded += read
                                val pct = if (totalBytes > 0) ((downloaded * 100) / totalBytes).toInt().coerceIn(0, 100) else 0
                                if (pct != lastPct) {
                                    lastPct = pct
                                    val mbDone = String.format("%.1f", downloaded / (1024.0 * 1024.0))
                                    val mbTotal = if (totalBytes > 0) String.format(" / %.1f MB", totalBytes / (1024.0 * 1024.0)) else " MB"
                                    withContext(Dispatchers.Main) {
                                        bar.isIndeterminate = totalBytes <= 0
                                        bar.progress = pct
                                        txtDetail.text = if (totalBytes > 0) "$pct%  ($mbDone$mbTotal)" else "$mbDone MB downloaded…"
                                    }
                                }
                            }
                        }
                    }
                    outFile.exists() && outFile.length() > 10_000
                } catch (_: Exception) {
                    false
                }
            }

            if (!activity.isFinishing && !activity.isDestroyed) {
                progressDialog.dismiss()
                if (!ok) {
                    Toast.makeText(activity, "Download failed. Please try again.", Toast.LENGTH_LONG).show()
                    return@launch
                }
                requestPermissionOrInstall(outFile)
            }
        }
    }

    private fun requestPermissionOrInstall(apkFile: File) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O && !activity.packageManager.canRequestPackageInstalls()) {
            pendingInstallApk = apkFile
            AlertDialog.Builder(activity)
                .setTitle("Allow App Updates")
                .setMessage("Android requires permission to install APK updates from Ash Upwork Job Hunter. Enable 'Allow from this source' and return to finish installing.")
                .setPositiveButton("Open Settings") { _, _ ->
                    val intent = Intent(
                        Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                        Uri.parse("package:${activity.packageName}")
                    )
                    activity.startActivity(intent)
                }
                .setNegativeButton("Cancel") { _, _ -> pendingInstallApk = null }
                .show()
            return
        }
        launchApkInstaller(apkFile)
    }

    private fun launchApkInstaller(apkFile: File) {
        try {
            val contentUri = FileProvider.getUriForFile(
                activity,
                "${activity.packageName}.fileprovider",
                apkFile
            )
            val intent = Intent(Intent.ACTION_VIEW).apply {
                setDataAndType(contentUri, "application/vnd.android.package-archive")
                addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            }
            activity.startActivity(intent)
        } catch (e: Exception) {
            AlertDialog.Builder(activity)
                .setTitle("Could Not Install Update")
                .setMessage(
                    "Installer error: ${e.message}\n\n" +
                        "If upgrading from an older beta build, uninstall once and install the new APK fresh — future updates will install automatically."
                )
                .setPositiveButton("OK", null)
                .show()
        }
    }

    companion object {
        fun isNewerVersion(remote: String, current: String): Boolean {
            val rParts = remote.split(".").map { it.filter(Char::isDigit).toIntOrNull() ?: 0 }
            val cParts = current.split(".").map { it.filter(Char::isDigit).toIntOrNull() ?: 0 }
            val maxLen = maxOf(rParts.size, cParts.size)
            for (i in 0 until maxLen) {
                val r = rParts.getOrElse(i) { 0 }
                val c = cParts.getOrElse(i) { 0 }
                if (r != c) return r > c
            }
            return false
        }
    }
}
