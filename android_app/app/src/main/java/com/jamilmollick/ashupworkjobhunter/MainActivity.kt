package com.jamilmollick.ashupworkjobhunter

import android.annotation.SuppressLint
import android.app.DownloadManager
import android.content.Intent
import android.graphics.Bitmap
import android.net.Uri
import android.os.Bundle
import android.os.Environment
import android.view.View
import android.webkit.CookieManager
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
import androidx.appcompat.app.AppCompatActivity
import androidx.swiperefreshlayout.widget.SwipeRefreshLayout
import com.google.android.material.bottomsheet.BottomSheetDialog
import com.google.android.material.button.MaterialButton
import com.google.android.material.textfield.TextInputEditText
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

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
    private lateinit var setupOverlay: View
    private lateinit var offlineOverlay: View
    private lateinit var txtOfflineDetail: TextView

    private var fileUploadCallback: ValueCallback<Array<Uri>>? = null
    private var currentServerHost: String = ""
    private var pageHadError: Boolean = false

    private val fileChooserLauncher =
        registerForActivityResult(ActivityResultContracts.StartActivityForResult()) { result ->
            val cb = fileUploadCallback
            fileUploadCallback = null
            if (cb == null) return@registerForActivityResult
            val uris = WebChromeClient.FileChooserParams.parseResult(result.resultCode, result.data)
            cb.onReceiveValue(uris)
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
        setupOverlay = findViewById(R.id.setupOverlay)
        offlineOverlay = findViewById(R.id.offlineOverlay)
        txtOfflineDetail = findViewById(R.id.txtOfflineDetail)

        val verLabel = "v${BuildConfig.VERSION_NAME}"
        txtSplashVersion.text = verLabel
        findViewById<TextView>(R.id.txtSetupVersion).text = "$verLabel · BY JAMIL MOLLICK"

        configureWebView()
        bindControls()
        setupBackNavigation()

        // Silently check GitHub Releases for a newer APK on startup
        updater.checkForUpdate(silentIfUpToDate = true)

        val savedUrl = prefs.serverUrl
        if (savedUrl.isBlank()) {
            showSetupScreen()
        } else {
            connectToServer(savedUrl)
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
            if (prefs.serverUrl.isNotBlank()) {
                pageHadError = false
                webView.reload()
            } else {
                swipeRefresh.isRefreshing = false
            }
        }
        // Only enable pull-to-refresh when WebView is scrolled to top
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
                    setupOverlay.visibility = View.GONE
                    btnNativeSettings.visibility = View.VISIBLE
                    autoSubmitSavedPinIfNeeded()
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
                    val desc = error?.description?.toString() ?: "Unable to reach server"
                    showOfflineScreen("PC Server Offline ($desc)\nTap to Retry.")
                }
            }

            override fun onReceivedHttpError(
                view: WebView?,
                request: WebResourceRequest?,
                errorResponse: WebResourceResponse?
            ) {
                if (request?.isForMainFrame == true) {
                    val code = errorResponse?.statusCode ?: 0
                    // Cloudflare Tunnel returns 502/503/504/520..530 when the Windows PC is asleep
                    if (code in 502..530) {
                        pageHadError = true
                        swipeRefresh.isRefreshing = false
                        showOfflineScreen("PC Server Offline (HTTP $code — Cloudflare Tunnel cannot reach your PC).\nTap to Retry.")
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
        // Stay inside WebView ONLY for our own PC server / Cloudflare Tunnel host
        if (currentServerHost.isNotEmpty() && host == currentServerHost) {
            return false
        }
        // Open Upwork Apply / Details links, Drive/YouTube/Frame.io, and attachments in default browser or Upwork app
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
            val host = uri.host?.lowercase() ?: ""
            // External attachment hosts (Upwork/Drive) open cleanest via default browser/Upwork app
            if (host != currentServerHost) {
                openExternally(uri)
                return
            }
            val fileName = URLUtil.guessFileName(url, contentDisposition, mimeType)
            val req = DownloadManager.Request(uri).apply {
                setMimeType(mimeType)
                addRequestHeader("User-Agent", userAgent)
                val cookies = CookieManager.getInstance().getCookie(url)
                if (!cookies.isNullOrBlank()) addRequestHeader("Cookie", cookies)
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

    /** If the user saved a Remote PIN in native settings, auto-unlock the PC PIN overlay seamlessly. */
    private fun autoSubmitSavedPinIfNeeded() {
        val pin = prefs.remotePin
        if (pin.isBlank()) return
        val safePin = pin.replace("\\", "\\\\").replace("'", "\\'")
        val js = """
            (function() {
              try {
                var ov = document.getElementById('pin-overlay');
                var inp = document.getElementById('pin-unlock-input');
                var form = document.getElementById('pin-unlock-form');
                if (ov && !ov.classList.contains('hidden') && inp && form && !window.__ashAutoPinTried) {
                  window.__ashAutoPinTried = true;
                  inp.value = '$safePin';
                  form.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
                }
              } catch (e) {}
            })();
        """.trimIndent()
        webView.postDelayed({ webView.evaluateJavascript(js, null) }, 450)
    }

    private fun bindControls() {
        btnNativeSettings.setOnClickListener { openSettingsSheet() }

        // First-Run Setup Screen
        val inputSetupUrl = findViewById<TextInputEditText>(R.id.inputSetupUrl)
        val inputSetupPin = findViewById<TextInputEditText>(R.id.inputSetupPin)
        val inputSetupNtfy = findViewById<TextInputEditText>(R.id.inputSetupNtfy)
        val txtSetupError = findViewById<TextView>(R.id.txtSetupError)

        findViewById<MaterialButton>(R.id.btnSetupConnect).setOnClickListener {
            val rawUrl = inputSetupUrl.text?.toString()?.trim() ?: ""
            val normalized = AppPrefs.normalizeUrl(rawUrl)
            if (normalized.isEmpty() || Uri.parse(normalized).host.isNullOrBlank()) {
                txtSetupError.text = "Please enter a valid Cloudflare Tunnel URL (e.g. https://jobs.yourdomain.com)."
                txtSetupError.visibility = View.VISIBLE
                return@setOnClickListener
            }
            txtSetupError.visibility = View.GONE
            prefs.serverUrl = normalized
            prefs.remotePin = inputSetupPin.text?.toString() ?: ""
            prefs.ntfyTopic = inputSetupNtfy.text?.toString() ?: ""
            connectToServer(normalized)
            syncNtfyInBackground()
        }

        // Offline Screen
        findViewById<MaterialButton>(R.id.btnRetryConnect).setOnClickListener {
            val url = prefs.serverUrl
            if (url.isNotBlank()) connectToServer(url) else showSetupScreen()
        }
        offlineOverlay.setOnClickListener {
            val url = prefs.serverUrl
            if (url.isNotBlank()) connectToServer(url)
        }
        findViewById<MaterialButton>(R.id.btnOfflineChangeUrl).setOnClickListener {
            openSettingsSheet()
        }
    }

    private fun openSettingsSheet() {
        val sheet = BottomSheetDialog(this)
        val view = layoutInflater.inflate(R.layout.sheet_settings, null)
        sheet.setContentView(view)

        view.findViewById<TextView>(R.id.txtSheetVersion).text =
            "Ash Upwork Job Hunter · v${BuildConfig.VERSION_NAME} · BY JAMIL MOLLICK"

        val inpUrl = view.findViewById<TextInputEditText>(R.id.inputSheetUrl)
        val inpPin = view.findViewById<TextInputEditText>(R.id.inputSheetPin)
        val inpNtfy = view.findViewById<TextInputEditText>(R.id.inputSheetNtfy)

        inpUrl.setText(prefs.serverUrl)
        inpPin.setText(prefs.remotePin)
        inpNtfy.setText(prefs.ntfyTopic)

        view.findViewById<MaterialButton>(R.id.btnSheetSave).setOnClickListener {
            val normalized = AppPrefs.normalizeUrl(inpUrl.text?.toString() ?: "")
            if (normalized.isEmpty() || Uri.parse(normalized).host.isNullOrBlank()) {
                Toast.makeText(this, "Enter a valid Server URL.", Toast.LENGTH_SHORT).show()
                return@setOnClickListener
            }
            prefs.serverUrl = normalized
            prefs.remotePin = inpPin.text?.toString() ?: ""
            prefs.ntfyTopic = inpNtfy.text?.toString() ?: ""
            sheet.dismiss()
            connectToServer(normalized)
            syncNtfyInBackground()
        }

        view.findViewById<MaterialButton>(R.id.btnSheetCheckUpdate).setOnClickListener {
            sheet.dismiss()
            Toast.makeText(this, "Checking GitHub Releases…", Toast.LENGTH_SHORT).show()
            updater.checkForUpdate(silentIfUpToDate = false)
        }

        view.findViewById<MaterialButton>(R.id.btnSheetOpenNtfy).setOnClickListener {
            val topic = inpNtfy.text?.toString()?.trim() ?: prefs.ntfyTopic
            if (topic.isNotBlank()) {
                prefs.ntfyTopic = topic
                syncNtfyInBackground()
            }
            NtfyHelper.openNtfyTopic(this, topic)
        }

        sheet.show()
    }

    private fun syncNtfyInBackground() {
        val url = prefs.serverUrl
        val topic = prefs.ntfyTopic
        if (url.isBlank()) return
        scope.launch {
            withContext(Dispatchers.IO) {
                val cookies = CookieManager.getInstance().getCookie(url)
                NtfyHelper.syncTopicToPcServer(url, topic, cookies)
            }
        }
    }

    private fun showSetupScreen() {
        splashOverlay.visibility = View.GONE
        offlineOverlay.visibility = View.GONE
        btnNativeSettings.visibility = View.GONE
        setupOverlay.visibility = View.VISIBLE
    }

    private fun showOfflineScreen(detail: String) {
        splashOverlay.visibility = View.GONE
        setupOverlay.visibility = View.GONE
        btnNativeSettings.visibility = View.VISIBLE
        txtOfflineDetail.text = detail
        offlineOverlay.visibility = View.VISIBLE
    }

    private fun connectToServer(url: String) {
        val parsed = Uri.parse(url)
        currentServerHost = parsed.host?.lowercase() ?: ""
        pageHadError = false
        setupOverlay.visibility = View.GONE
        offlineOverlay.visibility = View.GONE
        txtSplashStatus.text = "Connecting to ${currentServerHost.ifBlank { "PC Server" }}…"
        splashOverlay.visibility = View.VISIBLE
        webView.loadUrl(url)
    }

    private fun setupBackNavigation() {
        onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() {
                if (webView.canGoBack() && offlineOverlay.visibility != View.VISIBLE && setupOverlay.visibility != View.VISIBLE) {
                    webView.goBack()
                } else {
                    isEnabled = false
                    onBackPressedDispatcher.onBackPressed()
                }
            }
        })
    }
}
