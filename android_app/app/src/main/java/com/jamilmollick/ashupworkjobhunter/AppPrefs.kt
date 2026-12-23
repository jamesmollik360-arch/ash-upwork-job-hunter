package com.jamilmollick.ashupworkjobhunter

import android.content.Context

class AppPrefs(context: Context) {
    private val prefs = context.getSharedPreferences("ash_upwork_companion_prefs", Context.MODE_PRIVATE)

    var mobileToken: String
        get() = prefs.getString(KEY_MOBILE_TOKEN, "")?.trim() ?: ""
        set(value) {
            prefs.edit().putString(KEY_MOBILE_TOKEN, value.trim()).apply()
        }

    var userId: String
        get() = prefs.getString(KEY_USER_ID, "")?.trim() ?: ""
        set(value) {
            prefs.edit().putString(KEY_USER_ID, value.trim()).apply()
        }

    var linkedPcName: String
        get() = prefs.getString(KEY_PC_NAME, "")?.trim() ?: ""
        set(value) {
            prefs.edit().putString(KEY_PC_NAME, value.trim()).apply()
        }

    var ntfyTopic: String
        get() = prefs.getString(KEY_NTFY_TOPIC, "")?.trim() ?: ""
        set(value) {
            prefs.edit().putString(KEY_NTFY_TOPIC, sanitizeTopic(value)).apply()
        }

    fun isPaired(): Boolean = mobileToken.isNotBlank()

    fun clearPairing() {
        prefs.edit()
            .remove(KEY_MOBILE_TOKEN)
            .remove(KEY_USER_ID)
            .remove(KEY_PC_NAME)
            .apply()
    }

    companion object {
        const val BASE_URL = "https://jobs.diginovatech.com"
        const val BASE_HOST = "jobs.diginovatech.com"

        private const val KEY_MOBILE_TOKEN = "mobile_token"
        private const val KEY_USER_ID = "user_id"
        private const val KEY_PC_NAME = "linked_pc_name"
        private const val KEY_NTFY_TOPIC = "ntfy_topic"

        fun sanitizeTopic(raw: String): String {
            return raw.trim()
                .removePrefix("https://ntfy.sh/")
                .removePrefix("http://ntfy.sh/")
                .removePrefix("ntfy.sh/")
                .trim('/')
        }
    }
}
