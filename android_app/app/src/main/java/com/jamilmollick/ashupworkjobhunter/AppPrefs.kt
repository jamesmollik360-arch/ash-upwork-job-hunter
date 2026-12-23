package com.jamilmollick.ashupworkjobhunter

import android.content.Context

class AppPrefs(context: Context) {
    private val prefs = context.getSharedPreferences("ash_upwork_companion_prefs", Context.MODE_PRIVATE)

    var serverUrl: String
        get() = prefs.getString(KEY_SERVER_URL, "")?.trim() ?: ""
        set(value) {
            prefs.edit().putString(KEY_SERVER_URL, normalizeUrl(value)).apply()
        }

    var remotePin: String
        get() = prefs.getString(KEY_REMOTE_PIN, "")?.trim() ?: ""
        set(value) {
            prefs.edit().putString(KEY_REMOTE_PIN, value.trim()).apply()
        }

    var ntfyTopic: String
        get() = prefs.getString(KEY_NTFY_TOPIC, "")?.trim() ?: ""
        set(value) {
            prefs.edit().putString(KEY_NTFY_TOPIC, sanitizeTopic(value)).apply()
        }

    companion object {
        private const val KEY_SERVER_URL = "server_url"
        private const val KEY_REMOTE_PIN = "remote_pin"
        private const val KEY_NTFY_TOPIC = "ntfy_topic"

        fun normalizeUrl(raw: String): String {
            var u = raw.trim()
            if (u.isEmpty()) return ""
            if (!u.startsWith("http://", ignoreCase = true) && !u.startsWith("https://", ignoreCase = true)) {
                u = "https://$u"
            }
            return u.trimEnd('/')
        }

        fun sanitizeTopic(raw: String): String {
            return raw.trim()
                .removePrefix("https://ntfy.sh/")
                .removePrefix("http://ntfy.sh/")
                .removePrefix("ntfy.sh/")
                .trim('/')
        }
    }
}
