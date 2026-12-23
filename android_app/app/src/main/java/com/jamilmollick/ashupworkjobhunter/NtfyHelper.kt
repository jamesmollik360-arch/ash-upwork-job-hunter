package com.jamilmollick.ashupworkjobhunter

import android.content.Context
import android.content.Intent
import android.net.Uri
import android.widget.Toast

object NtfyHelper {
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
