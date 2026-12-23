package com.jamilmollick.ashupworkjobhunter

import android.content.Context
import android.content.Intent
import android.net.Uri
import android.widget.Toast
import java.net.HttpURLConnection
import java.net.URL

object NtfyHelper {
    /**
     * Push the configured ntfy.sh topic to the Windows PC backend (when reachable & unlocked)
     * so both phone and Windows PC stay effortlessly in sync.
     */
    fun syncTopicToPcServer(serverUrl: String, ntfyTopic: String, cookieHeader: String?): Boolean {
        val base = AppPrefs.normalizeUrl(serverUrl)
        if (base.isEmpty()) return false
        return try {
            val conn = (URL("$base/api/settings/preferences").openConnection() as HttpURLConnection).apply {
                requestMethod = "POST"
                connectTimeout = 5_000
                readTimeout = 5_000
                doOutput = true
                setRequestProperty("Content-Type", "application/json")
                if (!cookieHeader.isNullOrBlank()) {
                    setRequestProperty("Cookie", cookieHeader)
                }
            }
            val safeTopic = ntfyTopic.replace("\"", "")
            val payload = """{"ntfy_topic":"$safeTopic"}"""
            conn.outputStream.use { it.write(payload.toByteArray(Charsets.UTF_8)) }
            conn.responseCode in 200..299
        } catch (_: Exception) {
            false
        }
    }

    /** Open the ntfy.sh topic in the installed ntfy Android app or browser for instant subscription. */
    fun openNtfyTopic(context: Context, topic: String) {
        val clean = AppPrefs.sanitizeTopic(topic)
        if (clean.isEmpty()) {
            Toast.makeText(context, "Enter an ntfy.sh topic name first.", Toast.LENGTH_SHORT).show()
            return
        }
        val intent = Intent(Intent.ACTION_VIEW, Uri.parse("https://ntfy.sh/$clean")).apply {
            addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        }
        try {
            context.startActivity(intent)
        } catch (_: Exception) {
            Toast.makeText(context, "Could not open https://ntfy.sh/$clean", Toast.LENGTH_SHORT).show()
        }
    }
}
