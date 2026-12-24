package com.jamilmollick.ashupworkjobhunter

import android.Manifest
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.BitmapFactory
import android.media.AudioAttributes
import android.media.RingtoneManager
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.content.ContextCompat

data class ApprovedJobItem(
    val jobId: String,
    val title: String,
    val budget: String,
    val niche: String,
)

/**
 * High-priority native Android notifications with sound for APPROVED jobs only.
 * Never notifies for rejected jobs. Uses a dedicated channel (`approved_jobs_alerts_v2`)
 * with explicit `USAGE_NOTIFICATION` audio attributes and vibration so Android never
 * silently mutes alerts from an older channel configuration.
 */
object ApprovedJobNotifier {
    const val CHANNEL_ID = "approved_jobs_alerts_v2"
    private const val CHANNEL_NAME = "Approved Upwork Jobs"
    private const val CHANNEL_DESC = "High-priority alerts with sound for newly approved Upwork jobs only."

    fun ensureChannel(context: Context) {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O) return
        val nm = context.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        val existing = nm.getNotificationChannel(CHANNEL_ID)
        if (existing != null) return

        val soundUri = RingtoneManager.getDefaultUri(RingtoneManager.TYPE_NOTIFICATION)
        val audioAttrs = AudioAttributes.Builder()
            .setUsage(AudioAttributes.USAGE_NOTIFICATION)
            .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
            .build()

        val channel = NotificationChannel(CHANNEL_ID, CHANNEL_NAME, NotificationManager.IMPORTANCE_HIGH).apply {
            description = CHANNEL_DESC
            enableVibration(true)
            enableLights(true)
            vibrationPattern = longArrayOf(0, 220, 120, 220)
            setSound(soundUri, audioAttrs)
            lockscreenVisibility = NotificationCompat.VISIBILITY_PUBLIC
        }
        nm.createNotificationChannel(channel)
    }

    fun hasNotificationPermission(context: Context): Boolean {
        return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            ContextCompat.checkSelfPermission(
                context,
                Manifest.permission.POST_NOTIFICATIONS
            ) == PackageManager.PERMISSION_GRANTED
        } else {
            true
        }
    }

    @Synchronized
    fun notifyNewApprovedJobs(context: Context, approvedJobs: List<ApprovedJobItem>): Int {
        ensureChannel(context)
        val prefs = AppPrefs(context)
        val cleanJobs = approvedJobs.filter { it.jobId.isNotBlank() }
        if (cleanJobs.isEmpty()) return 0

        val seen = prefs.getSeenApprovedJobIds()
        if (!prefs.hasSeededApprovedIds) {
            // Seed existing jobs silently on first launch so we don't spam historical posts
            cleanJobs.forEach { seen.add(it.jobId) }
            prefs.saveSeenApprovedJobIds(seen)
            prefs.hasSeededApprovedIds = true
            return 0
        }

        val fresh = cleanJobs.filter { !seen.contains(it.jobId) }
        if (fresh.isEmpty()) return 0

        // Mark all as seen immediately to prevent duplicate chimes on concurrent refreshes
        fresh.forEach { seen.add(it.jobId) }
        prefs.saveSeenApprovedJobIds(seen)

        if (!hasNotificationPermission(context)) {
            return 0
        }

        val nm = context.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        val soundUri = RingtoneManager.getDefaultUri(RingtoneManager.TYPE_NOTIFICATION)
        val largeIcon = runCatching {
            BitmapFactory.decodeResource(context.resources, R.mipmap.ic_launcher)
        }.getOrNull()

        val launchIntent = Intent(context, MainActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_CLEAR_TOP or Intent.FLAG_ACTIVITY_SINGLE_TOP
        }
        val piFlags = PendingIntent.FLAG_UPDATE_CURRENT or
            (if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) PendingIntent.FLAG_IMMUTABLE else 0)
        val contentIntent = PendingIntent.getActivity(context, 1001, launchIntent, piFlags)

        if (fresh.size > 3) {
            val preview = fresh.take(2).joinToString(" · ") { it.title.take(36) }
            val extra = fresh.size - 2
            val body = if (extra > 0) "$preview (+$extra more ready to apply)" else preview
            val notif = NotificationCompat.Builder(context, CHANNEL_ID)
                .setSmallIcon(R.mipmap.ic_launcher)
                .setLargeIcon(largeIcon)
                .setContentTitle("${fresh.size} New Approved Jobs Ready")
                .setContentText(body)
                .setStyle(NotificationCompat.BigTextStyle().bigText(body))
                .setPriority(NotificationCompat.PRIORITY_HIGH)
                .setCategory(NotificationCompat.CATEGORY_MESSAGE)
                .setSound(soundUri)
                .setDefaults(NotificationCompat.DEFAULT_SOUND or NotificationCompat.DEFAULT_VIBRATE)
                .setAutoCancel(true)
                .setContentIntent(contentIntent)
                .build()
            nm.notify(2000, notif)
            return 1
        }

        var count = 0
        fresh.forEachIndexed { idx, job ->
            val budgetPart = if (job.budget.isNotBlank()) " · ${job.budget}" else ""
            val nichePart = if (job.niche.isNotBlank()) " (${job.niche})" else ""
            val body = "${job.title}$nichePart"
            val notif = NotificationCompat.Builder(context, CHANNEL_ID)
                .setSmallIcon(R.mipmap.ic_launcher)
                .setLargeIcon(largeIcon)
                .setContentTitle("New Approved Job$budgetPart")
                .setContentText(body)
                .setStyle(NotificationCompat.BigTextStyle().bigText(body))
                .setPriority(NotificationCompat.PRIORITY_HIGH)
                .setCategory(NotificationCompat.CATEGORY_MESSAGE)
                .setSound(soundUri)
                .setDefaults(NotificationCompat.DEFAULT_SOUND or NotificationCompat.DEFAULT_VIBRATE)
                .setAutoCancel(true)
                .setContentIntent(contentIntent)
                .build()
            val notifId = 2001 + (job.jobId.hashCode() and 0x0FFF) + idx
            nm.notify(notifId, notif)
            count++
        }
        return count
    }
}
