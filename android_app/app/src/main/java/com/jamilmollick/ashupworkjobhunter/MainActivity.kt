package com.jamilmollick.ashupworkjobhunter

import android.Manifest
import android.annotation.SuppressLint
import android.app.DownloadManager
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Environment
import android.view.View
import android.webkit.CookieManager
import android.webkit.JavascriptInterface
import android.webkit.URLUtil
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.ImageButton
import android.widget.TextView
import android.widget.Toast
import androidx.activity.OnBackPressedCallback
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity
import androidx.swiperefreshlayout.widget.SwipeRefreshLayout
import com.google.android.material.bottomsheet.BottomSheetBehavior
import com.google.android.material.bottomsheet.BottomSheetDialog
import com.google.android.material.button.MaterialButton
import com.google.android.material.textfield.TextInputEditText
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder

class MainActivity : AppCompatActivity() {

    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main)
    private lateinit var prefs: AppPrefs
    private lateinit var updater: ApkSelfUpdater

    private lateinit var swipeRefresh: SwipeRefreshLayout
    private lateinit var webView: WebView
    private lateinit var btnNativeSettings: ImageButton
    private lateinit var splashOverlay: View
    private lateinit var txtSplashStatus: TextView
    private lateinit var txtSplashVersion: TextView
    private lateinit var pairingOverlay: View
    private lateinit var offlineOverlay: View
    private lateinit var txtOfflineDetail: TextView

    private var fileUploadCallback: ValueCallback<Array<Uri>>? = null
    private var pageHadError: Boolean = false

    private val fileChooserLauncher =
        registerForActivityResult(ActivityResultContracts.StartActivityForResult()) { result ->
            val cb = fileUploadCallback
            fileUploadCallback = null
            if (cb == null) return@registerForActivityResult
            val uris = WebChromeClient.FileChooserParams.parseResult(result.resultCode, result.data)
            cb.onReceiveValue(uris)
        }

    private val notificationPermissionLauncher =
        registerForActivityResult(ActivityResultContracts.RequestPermission()) { _ -> }

    private fun requestNotificationPermissionIfNeeded() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU &&
            !ApprovedJobNotifier.hasNotificationPermission(this)
        ) {
            notificationPermissionLauncher.launch(Manifest.permission.POST_NOTIFICATIONS)
        }
    }

    inner class AndroidBridge {
        @JavascriptInterface
        fun copyToClipboard(text: String) {
            runOnUiThread {
                try {
                    val cm = getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
                    cm.setPrimaryClip(ClipData.newPlainText("Ash Upwork Link", text))
                } catch (_: Exception) {
                }
            }
        }

        @JavascriptInterface
        fun onApprovedJobsLoaded(jsonArrayStr: String) {
            scope.launch(Dispatchers.IO) {
                try {
                    val arr = JSONArray(jsonArrayStr)
                    val list = mutableListOf<ApprovedJobItem>()
                    for (i in 0 until arr.length()) {
                        val obj = arr.optJSONObject(i) ?: continue
                        val jid = obj.optString("job_id", "").trim()
                        if (jid.isEmpty()) continue
                        list.add(
                            ApprovedJobItem(
                                jobId = jid,
                                title = obj.optString("title", "Upwork Job"),
                                budget = obj.optString("budget", ""),
                                niche = obj.optString("niche", ""),
                            )
                        )
                    }
                    ApprovedJobNotifier.notifyNewApprovedJobs(this@MainActivity, list)
                } catch (_: Exception) {
                }
            }
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        prefs = AppPrefs(this)
        updater = ApkSelfUpdater(this, scope)

        swipeRefresh = findViewById(R.id.swipeRefresh)
        webView = findViewById(R.id.webView)
        btnNativeSettings = findViewById(R.id.btnNativeSettings)
        splashOverlay = findViewById(R.id.splashOverlay)
        txtSplashStatus = findViewById(R.id.txtSplashStatus)
        txtSplashVersion = findViewById(R.id.txtSplashVersion)
        pairingOverlay = findViewById(R.id.pairingOverlay)
        offlineOverlay = findViewById(R.id.offlineOverlay)
        txtOfflineDetail = findViewById(R.id.txtOfflineDetail)

        val verLabel = "v${BuildConfig.VERSION_NAME}"
        txtSplashVersion.text = verLabel
        findViewById<TextView>(R.id.txtSetupVersion).text = "$verLabel · BY JAMIL MOLLICK"

        ApprovedJobNotifier.ensureChannel(this)
        requestNotificationPermissionIfNeeded()

        configureWebView()
        bindControls()
        setupBackNavigation()

        // Silently check GitHub Releases for a newer APK on startup
        updater.checkForUpdate(silentIfUpToDate = true)

        if (!prefs.isPaired()) {
            showPairingScreen()
        } else {
            ApprovedJobCheckWorker.schedule(this)
            loadCloudDashboard()
        }
    }

    override fun onResume() {
        super.onResume()
        updater.resumePendingInstallIfPermitted()
    }

    override fun onDestroy() {
        scope.cancel()
        webView.destroy()
        super.onDestroy()
    }

    @SuppressLint("SetJavaScriptEnabled")
    private fun configureWebView() {
        swipeRefresh.setColorSchemeColors(getColor(R.color.upwork_green))
        swipeRefresh.setOnRefreshListener {
            if (prefs.isPaired()) {
                pageHadError = false
                webView.reload()
            } else {
                swipeRefresh.isRefreshing = false
            }
        }
        swipeRefresh.setOnChildScrollUpCallback { _, _ -> webView.scrollY > 0 }

        val cm = CookieManager.getInstance()
        cm.setAcceptCookie(true)
        cm.setAcceptThirdPartyCookies(webView, true)

        webView.settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = true
            databaseEnabled = true
            allowFileAccess = true
            allowContentAccess = true
            useWideViewPort = true
            loadWithOverviewMode = true
            builtInZoomControls = false
            displayZoomControls = false
            mixedContentMode = WebSettings.MIXED_CONTENT_COMPATIBILITY_MODE
            cacheMode = WebSettings.LOAD_DEFAULT
            userAgentString = "$userAgentString AshUpworkJobHunterAndroid/${BuildConfig.VERSION_NAME}"
        }

        webView.addJavascriptInterface(AndroidBridge(), "AndroidBridge")

        webView.webChromeClient = object : WebChromeClient() {
            override fun onShowFileChooser(
                webView: WebView?,
                filePathCallback: ValueCallback<Array<Uri>>?,
                fileChooserParams: FileChooserParams?
            ): Boolean {
                fileUploadCallback?.onReceiveValue(null)
                fileUploadCallback = filePathCallback
                return try {
                    val intent = fileChooserParams?.createIntent() ?: Intent(Intent.ACTION_GET_CONTENT).apply {
                        type = "*/*"
                        addCategory(Intent.CATEGORY_OPENABLE)
                    }
                    fileChooserLauncher.launch(intent)
                    true
                } catch (_: Exception) {
                    fileUploadCallback = null
                    false
                }
            }
        }

        webView.setDownloadListener { url, userAgent, contentDisposition, mimeType, _ ->
            handleFileDownload(url, userAgent, contentDisposition, mimeType)
        }

        webView.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(view: WebView?, request: WebResourceRequest?): Boolean {
                val uri = request?.url ?: return false
                return handleNavigationUri(uri)
            }

            override fun onPageStarted(view: WebView?, url: String?, favicon: Bitmap?) {
                pageHadError = false
            }

            override fun onPageFinished(view: WebView?, url: String?) {
                swipeRefresh.isRefreshing = false
                CookieManager.getInstance().flush()
                if (!pageHadError) {
                    splashOverlay.visibility = View.GONE
                    offlineOverlay.visibility = View.GONE
                    pairingOverlay.visibility = View.GONE
                    btnNativeSettings.visibility = View.VISIBLE
                }
            }

            override fun onReceivedError(
                view: WebView?,
                request: WebResourceRequest?,
                error: WebResourceError?
            ) {
                if (request?.isForMainFrame == true) {
                    pageHadError = true
                    swipeRefresh.isRefreshing = false
                    val desc = error?.description?.toString() ?: "Unable to reach cloud hub"
                    showOfflineScreen("Cloud Hub Unreachable ($desc)\nTap to Retry.")
                }
            }

            override fun onReceivedHttpError(
                view: WebView?,
                request: WebResourceRequest?,
                errorResponse: WebResourceResponse?
            ) {
                if (request?.isForMainFrame == true) {
                    val code = errorResponse?.statusCode ?: 0
                    if (code >= 500) {
                        pageHadError = true
                        swipeRefresh.isRefreshing = false
                        showOfflineScreen("Cloud Hub temporarily unavailable (HTTP $code).\nTap to Retry.")
                    }
                }
            }
        }
    }

    private fun handleNavigationUri(uri: Uri): Boolean {
        val scheme = uri.scheme?.lowercase() ?: ""
        if (scheme != "http" && scheme != "https") {
            openExternally(uri)
            return true
        }
        val host = uri.host?.lowercase() ?: ""
        if (host == AppPrefs.BASE_HOST) {
            return false
        }
        // Open Upwork Apply/Details links, Drive/YouTube/Frame.io, and attachments in default browser / Upwork app
        openExternally(uri)
        return true
    }

    private fun openExternally(uri: Uri) {
        try {
            val intent = Intent(Intent.ACTION_VIEW, uri).apply {
                addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            }
            startActivity(intent)
        } catch (_: Exception) {
            Toast.makeText(this, "No app available to open link.", Toast.LENGTH_SHORT).show()
        }
    }

    private fun handleFileDownload(url: String, userAgent: String, contentDisposition: String, mimeType: String) {
        try {
            val uri = Uri.parse(url)
            if (uri.host?.lowercase() != AppPrefs.BASE_HOST) {
                openExternally(uri)
                return
            }
            val fileName = URLUtil.guessFileName(url, contentDisposition, mimeType)
            val req = DownloadManager.Request(uri).apply {
                setMimeType(mimeType)
                addRequestHeader("User-Agent", userAgent)
                setTitle(fileName)
                setDescription("Downloading from Ash Upwork Job Hunter")
                setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED)
                setDestinationInExternalPublicDir(Environment.DIRECTORY_DOWNLOADS, fileName)
            }
            val dm = getSystemService(DOWNLOAD_SERVICE) as DownloadManager
            dm.enqueue(req)
            Toast.makeText(this, "Downloading $fileName…", Toast.LENGTH_SHORT).show()
        } catch (_: Exception) {
            openExternally(Uri.parse(url))
        }
    }

    private fun bindControls() {
        btnNativeSettings.setOnClickListener { openSettingsSheet() }

        val inputCode = findViewById<TextInputEditText>(R.id.inputPairingCode)
        val txtErr = findViewById<TextView>(R.id.txtPairingError)
        val btnLink = findViewById<MaterialButton>(R.id.btnLinkPc)

        btnLink.setOnClickListener {
            val code = inputCode.text?.toString()?.trim()?.uppercase() ?: ""
            if (code.length < 6) {
                txtErr.text = "Enter the Pairing Code from your Windows PC (e.g. ASH-4829-KX)."
                txtErr.visibility = View.VISIBLE
                return@setOnClickListener
            }
            txtErr.visibility = View.GONE
            btnLink.isEnabled = false
            btnLink.text = "Linking…"

            scope.launch {
                val res = withContext(Dispatchers.IO) { claimPairingCode(code) }
                btnLink.isEnabled = true
                btnLink.text = "Link to PC"

                if (res.first != null) {
                    val (token, userId, displayName) = res.first!!
                    prefs.mobileToken = token
                    prefs.userId = userId
                    prefs.linkedPcName = displayName
                    Toast.makeText(this@MainActivity, "Linked to $displayName!", Toast.LENGTH_SHORT).show()
                    ApprovedJobCheckWorker.schedule(this@MainActivity)
                    loadCloudDashboard()
                } else {
                    txtErr.text = res.second ?: "Invalid or expired Pairing Code."
                    txtErr.visibility = View.VISIBLE
                }
            }
        }

        findViewById<MaterialButton>(R.id.btnRetryConnect).setOnClickListener {
            if (prefs.isPaired()) loadCloudDashboard() else showPairingScreen()
        }
        offlineOverlay.setOnClickListener {
            if (prefs.isPaired()) loadCloudDashboard()
        }
        findViewById<MaterialButton>(R.id.btnOfflineSwitchPc).setOnClickListener {
            unlinkAndShowPairing()
        }
    }

    private fun claimPairingCode(code: String): Pair<Triple<String, String, String>?, String?> {
        return try {
            val conn = (URL("${AppPrefs.BASE_URL}/api/pair/claim").openConnection() as HttpURLConnection).apply {
                requestMethod = "POST"
                connectTimeout = 12_000
                readTimeout = 12_000
                doOutput = true
                setRequestProperty("Content-Type", "application/json")
                setRequestProperty("Accept", "application/json")
                setRequestProperty("User-Agent", "AshUpworkJobHunter-Android/${BuildConfig.VERSION_NAME}")
            }
            val payload = JSONObject().put("pairing_code", code).toString()
            conn.outputStream.use { it.write(payload.toByteArray(Charsets.UTF_8)) }

            val status = conn.responseCode
            val stream = if (status in 200..299) conn.inputStream else conn.errorStream
            val body = stream?.bufferedReader()?.use { it.readText() } ?: "{}"
            val json = JSONObject(body)

            if (status in 200..299) {
                val token = json.optString("mobile_token", "")
                val userId = json.optString("user_id", "")
                val pcName = json.optString("display_name", "Windows PC")
                if (token.isNotBlank()) {
                    Pair(Triple(token, userId, pcName), null)
                } else {
                    Pair(null, "Server did not return a mobile token.")
                }
            } else {
                Pair(null, json.optString("error", "Pairing failed (HTTP $status)."))
            }
        } catch (e: Exception) {
            Pair(null, "Could not connect to Cloud Hub: ${e.message}")
        }
    }

    private fun openSettingsSheet() {
        val sheet = BottomSheetDialog(this)
        val view = layoutInflater.inflate(R.layout.sheet_settings, null)
        sheet.setContentView(view)
        sheet.behavior.state = BottomSheetBehavior.STATE_EXPANDED
        sheet.behavior.skipCollapsed = true

        view.findViewById<TextView>(R.id.txtSheetVersion).text =
            "Ash Upwork Job Hunter · v${BuildConfig.VERSION_NAME} · BY JAMIL MOLLICK"

        val pcName = prefs.linkedPcName.ifBlank { "Windows PC" }
        val shortUid = if (prefs.userId.length >= 8) prefs.userId.take(8) else prefs.userId
        view.findViewById<TextView>(R.id.txtLinkedPcStatus).text = "Linked to $pcName"
        view.findViewById<TextView>(R.id.txtLinkedUserId).text =
            "Account ID: ${shortUid.ifBlank { "Paired" }} · ${AppPrefs.BASE_HOST}"

        val inpNtfy = view.findViewById<TextInputEditText>(R.id.inputSheetNtfy)
        inpNtfy.setText(prefs.ntfyTopic)

        view.findViewById<MaterialButton>(R.id.btnSheetUnlink).setOnClickListener {
            sheet.dismiss()
            unlinkAndShowPairing()
        }

        view.findViewById<MaterialButton>(R.id.btnSheetSaveNtfy).setOnClickListener {
            prefs.ntfyTopic = inpNtfy.text?.toString() ?: ""
            Toast.makeText(this, "ntfy.sh topic saved.", Toast.LENGTH_SHORT).show()
            sheet.dismiss()
        }

        view.findViewById<MaterialButton>(R.id.btnSheetOpenNtfy).setOnClickListener {
            val topic = inpNtfy.text?.toString()?.trim() ?: prefs.ntfyTopic
            if (topic.isNotBlank()) prefs.ntfyTopic = topic
            NtfyHelper.openNtfyTopic(this, topic)
        }

        view.findViewById<MaterialButton>(R.id.btnSheetCheckUpdate).setOnClickListener {
            sheet.dismiss()
            Toast.makeText(this, "Checking GitHub Releases…", Toast.LENGTH_SHORT).show()
            updater.checkForUpdate(silentIfUpToDate = false)
        }

        sheet.show()
    }

    private fun unlinkAndShowPairing() {
        prefs.clearPairing()
        CookieManager.getInstance().removeAllCookies(null)
        CookieManager.getInstance().flush()
        webView.evaluateJavascript("try{localStorage.removeItem('ash_mobile_token');}catch(e){}", null)
        webView.clearCache(true)
        findViewById<TextInputEditText>(R.id.inputPairingCode).setText("")
        showPairingScreen()
        Toast.makeText(this, "Unlinked. Enter a Pairing Code to connect another PC.", Toast.LENGTH_SHORT).show()
    }

    private fun showPairingScreen() {
        splashOverlay.visibility = View.GONE
        offlineOverlay.visibility = View.GONE
        btnNativeSettings.visibility = View.GONE
        pairingOverlay.visibility = View.VISIBLE
    }

    private fun showOfflineScreen(detail: String) {
        splashOverlay.visibility = View.GONE
        pairingOverlay.visibility = View.GONE
        btnNativeSettings.visibility = View.VISIBLE
        txtOfflineDetail.text = detail
        offlineOverlay.visibility = View.VISIBLE
    }

    private fun loadCloudDashboard() {
        val token = prefs.mobileToken
        if (token.isBlank()) {
            showPairingScreen()
            return
        }
        pageHadError = false
        pairingOverlay.visibility = View.GONE
        offlineOverlay.visibility = View.GONE
        txtSplashStatus.text = "Syncing with ${AppPrefs.BASE_HOST}…"
        splashOverlay.visibility = View.VISIBLE

        // Inject mobile_token via both Secure Cookie and query handoff into localStorage
        val encoded = URLEncoder.encode(token, "UTF-8")
        CookieManager.getInstance().setCookie(
            AppPrefs.BASE_URL,
            "ash_mobile_token=$encoded; Path=/; Secure; SameSite=Lax; Max-Age=31536000"
        )
        CookieManager.getInstance().flush()
        webView.loadUrl("${AppPrefs.BASE_URL}/?token=$encoded")
    }

    private fun showExitConfirmDialog() {
        AlertDialog.Builder(this)
            .setTitle("Exit App?")
            .setMessage("Do you want to exit Ash Upwork Job Hunter?")
            .setPositiveButton("Yes") { _, _ -> finish() }
            .setNegativeButton("No") { dialog, _ -> dialog.dismiss() }
            .setCancelable(true)
            .show()
    }

    private fun setupBackNavigation() {
        onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() {
                if (offlineOverlay.visibility == View.VISIBLE || pairingOverlay.visibility == View.VISIBLE) {
                    showExitConfirmDialog()
                    return
                }
                webView.evaluateJavascript(
                    "(function(){ try { return (window.__ashHandleBack ? window.__ashHandleBack() : 'at_home'); } catch(e) { return 'at_home'; } })()"
                ) { result ->
                    val cleaned = (result ?: "").trim().trim('"')
                    if (cleaned == "handled") {
                        // Already navigated back to Home (Job Feed) or closed detail drawer
                        return@evaluateJavascript
                    }
                    showExitConfirmDialog()
                }
            }
        })
    }
}
