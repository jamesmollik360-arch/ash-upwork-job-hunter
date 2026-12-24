package com.jamilmollick.ashupworkjobhunter

import android.content.Context
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.NetworkType
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.TimeUnit

/**
 * Strictly read-only background check (0 Cloudflare D1 writes).
 * Reads `GET /api/mobile/dashboard` every 15 minutes and alerts ONLY on newly
 * approved jobs (`status == "new"`). Rejected jobs are never notified.
 */
class ApprovedJobCheckWorker(
    appContext: Context,
    workerParams: WorkerParameters,
) : CoroutineWorker(appContext, workerParams) {

    override suspend fun doWork(): Result = withContext(Dispatchers.IO) {
        val prefs = AppPrefs(applicationContext)
        val token = prefs.mobileToken
        if (token.isBlank()) {
            return@withContext Result.success()
        }

        try {
            val conn = (URL("${AppPrefs.BASE_URL}/api/mobile/dashboard").openConnection() as HttpURLConnection).apply {
                requestMethod = "GET"
                connectTimeout = 15_000
                readTimeout = 15_000
                setRequestProperty("Accept", "application/json")
                setRequestProperty("Authorization", "Bearer $token")
                setRequestProperty("User-Agent", "AshUpworkJobHunter-Android/${BuildConfig.VERSION_NAME}")
            }

            val code = conn.responseCode
            if (code == 401) {
                return@withContext Result.success()
            }
            if (code !in 200..299) {
                return@withContext Result.retry()
            }

            val body = conn.inputStream.bufferedReader().use { it.readText() }
            val json = JSONObject(body)
            val jobsArr = json.optJSONArray("jobs") ?: return@withContext Result.success()

            val approved = mutableListOf<ApprovedJobItem>()
            for (i in 0 until jobsArr.length()) {
                val obj = jobsArr.optJSONObject(i) ?: continue
                // Strictly approved jobs only (`status == "new"`)
                if (obj.optString("status", "") != "new") continue
                val jid = obj.optString("job_id", "").trim()
                if (jid.isEmpty()) continue
                approved.add(
                    ApprovedJobItem(
                        jobId = jid,
                        title = obj.optString("title", "Upwork Job"),
                        budget = obj.optString("budget", ""),
                        niche = obj.optString("niche", ""),
                    )
                )
            }

            ApprovedJobNotifier.notifyNewApprovedJobs(applicationContext, approved)
            Result.success()
        } catch (_: Exception) {
            Result.retry()
        }
    }

    companion object {
        private const val UNIQUE_WORK_NAME = "approved_jobs_poll"

        fun schedule(context: Context) {
            val constraints = Constraints.Builder()
                .setRequiredNetworkType(NetworkType.CONNECTED)
                .build()
            val req = PeriodicWorkRequestBuilder<ApprovedJobCheckWorker>(15, TimeUnit.MINUTES)
                .setConstraints(constraints)
                .build()
            WorkManager.getInstance(context).enqueueUniquePeriodicWork(
                UNIQUE_WORK_NAME,
                ExistingPeriodicWorkPolicy.KEEP,
                req,
            )
        }
    }
}
