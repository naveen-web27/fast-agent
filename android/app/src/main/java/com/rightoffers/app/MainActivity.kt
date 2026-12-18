package com.rightoffers.app

import android.Manifest
import android.annotation.SuppressLint
import android.content.ActivityNotFoundException
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.Color
import android.net.ConnectivityManager
import android.net.Network
import android.net.Uri
import android.net.http.SslError
import android.os.Bundle
import android.os.Message
import android.view.View
import android.view.ViewGroup
import android.webkit.CookieManager
import android.webkit.RenderProcessGoneDetail
import android.webkit.SslErrorHandler
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.FrameLayout
import android.widget.ProgressBar
import android.widget.TextView
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.OnBackPressedCallback
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.browser.customtabs.CustomTabColorSchemeParams
import androidx.browser.customtabs.CustomTabsIntent
import androidx.core.content.edit
import androidx.core.view.ViewCompat
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.core.view.WindowInsetsControllerCompat
import androidx.core.view.isVisible
import androidx.core.view.updateLayoutParams
import androidx.webkit.WebSettingsCompat
import androidx.webkit.WebViewCompat
import androidx.webkit.WebViewFeature
import com.rightoffers.app.WebPolicy.Frame
import com.rightoffers.app.WebPolicy.Route
import org.json.JSONException
import org.json.JSONObject
import java.net.URISyntaxException

class MainActivity : ComponentActivity() {
    private lateinit var root: FrameLayout
    private lateinit var statusScrim: View
    private lateinit var content: FrameLayout
    private lateinit var progress: ProgressBar
    private lateinit var offline: View
    private lateinit var webView: WebView
    private lateinit var downloads: Downloads
    private lateinit var back: OnBackPressedCallback
    private lateinit var bars: WindowInsetsControllerCompat
    private val prefs by lazy { getSharedPreferences("shell", MODE_PRIVATE) }
    private val bridgeScript by lazy { assets.open("bridge.js").bufferedReader().use { it.readText() } }

    private var popup: Popup? = null
    private var fileCallback: ValueCallback<Array<Uri>>? = null
    private var mainFrameFailed = false
    private var failedUrl: String? = null
    /** The page the main WebView is loading, to tell its certificate errors apart from those of images or ads. */
    private var pendingMainUrl: String? = null
    private var checkSignInOnLoad = false
    private var toolbarColor = Color.parseColor("#0b1430")
    private var fullscreenView: View? = null
    private var fullscreenCallback: WebChromeClient.CustomViewCallback? = null
    private var networkCallback: ConnectivityManager.NetworkCallback? = null

    private class Popup(val layout: View, val webView: WebView, val title: TextView) {
        /** Set once the popup shows a payment page; until then it may just be a link to hand to another app. */
        var trusted = false
    }

    private val notificationPermission = registerForActivityResult(ActivityResultContracts.RequestPermission()) { }

    private val pickFiles = registerForActivityResult(ActivityResultContracts.StartActivityForResult()) { result ->
        val callback = fileCallback ?: return@registerForActivityResult
        fileCallback = null
        val data = result.data
        val uris = when {
            result.resultCode != RESULT_OK || data == null -> null
            data.clipData != null -> data.clipData!!.let { clip -> Array(clip.itemCount) { clip.getItemAt(it).uri } }
            data.data != null -> arrayOf(data.data!!)
            else -> null
        }
        callback.onReceiveValue(uris)
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        enableEdgeToEdge()
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)
        root = findViewById(R.id.root)
        statusScrim = findViewById(R.id.status_scrim)
        content = findViewById(R.id.content)
        progress = findViewById(R.id.progress)
        offline = findViewById(R.id.offline)
        bars = WindowCompat.getInsetsController(window, window.decorView)
        bars.isAppearanceLightStatusBars = false
        downloads = Downloads(this)
        WebView.setWebContentsDebuggingEnabled(BuildConfig.DEBUG)

        ViewCompat.setOnApplyWindowInsetsListener(root) { _, insets ->
            val system = insets.getInsets(WindowInsetsCompat.Type.systemBars() or WindowInsetsCompat.Type.displayCutout())
            val keyboard = insets.getInsets(WindowInsetsCompat.Type.ime())
            statusScrim.updateLayoutParams { height = system.top }
            content.updateLayoutParams<FrameLayout.LayoutParams> {
                setMargins(system.left, system.top, system.right, maxOf(system.bottom, keyboard.bottom))
            }
            WindowInsetsCompat.CONSUMED
        }

        back = object : OnBackPressedCallback(false) {
            override fun handleOnBackPressed() = goBack()
        }
        onBackPressedDispatcher.addCallback(this, back)
        findViewById<View>(R.id.retry).setOnClickListener { retry() }
        watchNetwork()
        Push.start(this)

        webView = createMainWebView()
        val restored = savedInstanceState?.getBundle(STATE_WEB)?.let { webView.restoreState(it) } != null
        if (!handleAuthCallback(intent) && !openFromNotification(intent) && !restored) load(BuildConfig.START_URL)
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        if (!handleAuthCallback(intent)) openFromNotification(intent)
    }

    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState)
        outState.putBundle(STATE_WEB, Bundle().also { webView.saveState(it) })
    }

    override fun onResume() {
        super.onResume()
        webView.onResume()
        popup?.webView?.onResume()
    }

    override fun onPause() {
        webView.onPause()
        popup?.webView?.onPause()
        CookieManager.getInstance().flush()
        super.onPause()
    }

    override fun onDestroy() {
        networkCallback?.let { getSystemService(ConnectivityManager::class.java).unregisterNetworkCallback(it) }
        closePopup()
        fileCallback?.onReceiveValue(null)
        content.removeView(webView)
        webView.destroy()
        downloads.shutdown()
        super.onDestroy()
    }

    // ---------- WebView setup ----------

    private fun createMainWebView(): WebView {
        val view = createWebView(isPopup = false)
        view.setBackgroundColor(getColor(R.color.page_background))
        content.addView(view, 0, FrameLayout.LayoutParams(MATCH, MATCH))
        if (WebViewFeature.isFeatureSupported(WebViewFeature.WEB_MESSAGE_LISTENER)) {
            WebViewCompat.addWebMessageListener(view, "RightOffersAndroid", WebPolicy.APP_ORIGINS) { _, message, _, isMainFrame, _ ->
                if (isMainFrame) onBridgeMessage(message.data)
            }
            if (WebViewFeature.isFeatureSupported(WebViewFeature.DOCUMENT_START_SCRIPT)) {
                WebViewCompat.addDocumentStartJavaScript(view, bridgeScript, WebPolicy.APP_ORIGINS)
            }
        }
        return view
    }

    @SuppressLint("SetJavaScriptEnabled")
    private fun createWebView(isPopup: Boolean): WebView = WebView(this).apply {
        settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = true
            // Same layout rules as Chrome: honour the page's viewport tag and allow pinch zoom where the page does.
            useWideViewPort = true
            loadWithOverviewMode = true
            builtInZoomControls = true
            displayZoomControls = false
            setSupportMultipleWindows(true)
            javaScriptCanOpenWindowsAutomatically = true
            allowFileAccess = false
            mixedContentMode = WebSettings.MIXED_CONTENT_NEVER_ALLOW
            userAgentString = "$userAgentString RightOffersAndroid/${BuildConfig.VERSION_NAME}"
        }
        if (WebViewFeature.isFeatureSupported(WebViewFeature.ALGORITHMIC_DARKENING)) {
            WebSettingsCompat.setAlgorithmicDarkeningAllowed(settings, false)
        }
        CookieManager.getInstance().setAcceptCookie(true)
        CookieManager.getInstance().setAcceptThirdPartyCookies(this, true)
        webViewClient = ShellClient(isPopup)
        webChromeClient = ShellChromeClient()
        setDownloadListener { url, _, disposition, mime, _ -> downloads.fromListener(this, url, disposition, mime) }
    }

    private inner class ShellClient(private val isPopup: Boolean) : WebViewClient() {
        override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
            val frame = when {
                !request.isForMainFrame -> Frame.SUBFRAME
                !isPopup -> Frame.MAIN
                popup?.trusted == true -> Frame.POPUP_TRUSTED
                else -> Frame.POPUP_NEW
            }
            // Frames (embeds, analytics) may not launch other apps on their own; UPI links from checkout are allowed.
            val scheme = request.url.scheme
            if (frame == Frame.SUBFRAME && scheme?.startsWith("http") != true && !WebPolicy.frameMayOpenApp(scheme, request.hasGesture())) return true
            val handled = navigate(request.url, frame)
            if (!handled && frame == Frame.MAIN) pendingMainUrl = request.url.toString()
            return handled
        }

        override fun onPageStarted(view: WebView, url: String, favicon: Bitmap?) {
            if (isPopup) {
                val current = popup?.takeIf { it.webView == view } ?: return
                val uri = Uri.parse(url)
                if (current.trusted || uri.scheme?.startsWith("http") != true) return
                // Some popups start loading without shouldOverrideUrlLoading; route them here instead.
                if (WebPolicy.route(uri.scheme, uri.host, uri.path, Frame.POPUP_NEW) == Route.STAY) {
                    current.trusted = true
                    current.layout.isVisible = true
                } else {
                    view.stopLoading()
                    navigate(uri, Frame.POPUP_NEW)
                }
                return
            }
            mainFrameFailed = false
            pendingMainUrl = url
            progress.isVisible = true
            if (!WebViewFeature.isFeatureSupported(WebViewFeature.DOCUMENT_START_SCRIPT) && WebPolicy.isAppHost(Uri.parse(url).host)) {
                view.evaluateJavascript(bridgeScript, null)
            }
        }

        override fun onPageFinished(view: WebView, url: String) {
            if (isPopup) {
                popup?.takeIf { it.webView == view }?.title?.text = Uri.parse(url).host.orEmpty()
                return
            }
            progress.isVisible = false
            if (!mainFrameFailed) offline.isVisible = false
            if (!mainFrameFailed && Push.shouldAskPermission(this@MainActivity)) {
                // Asked once, after the first page has loaded, so people see the app before the prompt.
                content.postDelayed({
                    if (!isFinishing) notificationPermission.launch(Manifest.permission.POST_NOTIFICATIONS)
                }, NOTIFICATION_PROMPT_DELAY_MS)
            }
            if (checkSignInOnLoad && !mainFrameFailed) {
                checkSignInOnLoad = false
                verifySignIn()
            }
            if (!WebViewFeature.isFeatureSupported(WebViewFeature.DOCUMENT_START_SCRIPT) && WebPolicy.isAppHost(Uri.parse(url).host)) {
                view.evaluateJavascript(bridgeScript, null)
            }
            CookieManager.getInstance().flush()
        }

        override fun onReceivedError(view: WebView, request: WebResourceRequest, error: WebResourceError) {
            if (isPopup || !request.isForMainFrame) return
            showLoadError(request.url.toString(), insecure = error.errorCode == ERROR_FAILED_SSL_HANDSHAKE)
        }

        // Never proceed past a bad certificate (e.g. public Wi-Fi sign-in pages); explain it instead of a blank page.
        override fun onReceivedSslError(view: WebView, handler: SslErrorHandler, error: SslError) {
            handler.cancel()
            if (!isPopup && (error.url == pendingMainUrl || view.url == null)) showLoadError(error.url, insecure = true)
        }

        override fun doUpdateVisitedHistory(view: WebView, url: String, isReload: Boolean) = updateBack()

        override fun onRenderProcessGone(view: WebView, detail: RenderProcessGoneDetail): Boolean {
            if (isPopup) {
                content.post { closePopup() }
                return true
            }
            // The page's renderer was killed (often low memory): swap in a fresh WebView instead of crashing.
            val lastUrl = view.url
            content.removeView(view)
            view.destroy()
            webView = createMainWebView()
            load(lastUrl ?: BuildConfig.START_URL)
            updateBack()
            return true
        }
    }

    private inner class ShellChromeClient : WebChromeClient() {
        override fun onProgressChanged(view: WebView, newProgress: Int) {
            if (view == webView) progress.progress = newProgress
        }

        override fun onShowFileChooser(view: WebView, callback: ValueCallback<Array<Uri>>, params: FileChooserParams): Boolean {
            fileCallback?.onReceiveValue(null)
            fileCallback = callback
            val mimes = WebPolicy.mimeTypes(params.acceptTypes)
            val intent = Intent(Intent.ACTION_GET_CONTENT).addCategory(Intent.CATEGORY_OPENABLE).apply {
                type = mimes.singleOrNull() ?: "*/*"
                if (mimes.size > 1) putExtra(Intent.EXTRA_MIME_TYPES, mimes.toTypedArray())
                putExtra(Intent.EXTRA_ALLOW_MULTIPLE, params.mode == FileChooserParams.MODE_OPEN_MULTIPLE)
            }
            return try {
                pickFiles.launch(intent)
                true
            } catch (_: ActivityNotFoundException) {
                fileCallback = null
                toast(R.string.no_file_picker)
                false
            }
        }

        override fun onCreateWindow(view: WebView, isDialog: Boolean, isUserGesture: Boolean, resultMsg: Message): Boolean {
            closePopup()
            val child = createWebView(isPopup = true)
            val layout = layoutInflater.inflate(R.layout.popup, content, false)
            layout.findViewById<FrameLayout>(R.id.popup_web).addView(child, FrameLayout.LayoutParams(MATCH, MATCH))
            layout.findViewById<View>(R.id.popup_close).setOnClickListener { closePopup() }
            // Hidden until it shows a page we keep in-app, so WhatsApp/share popups never flash a blank sheet.
            layout.visibility = View.INVISIBLE
            content.addView(layout, FrameLayout.LayoutParams(MATCH, MATCH))
            popup = Popup(layout, child, layout.findViewById(R.id.popup_title))
            (resultMsg.obj as WebView.WebViewTransport).webView = child
            resultMsg.sendToTarget()
            updateBack()
            return true
        }

        override fun onCloseWindow(window: WebView) {
            if (popup?.webView == window) content.post { closePopup() }
        }

        override fun onShowCustomView(view: View, callback: CustomViewCallback) {
            if (fullscreenView != null) {
                callback.onCustomViewHidden()
                return
            }
            fullscreenView = view
            fullscreenCallback = callback
            view.setBackgroundColor(Color.BLACK)
            root.addView(view, FrameLayout.LayoutParams(MATCH, MATCH))
            bars.systemBarsBehavior = WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
            bars.hide(WindowInsetsCompat.Type.systemBars())
            updateBack()
        }

        override fun onHideCustomView() = exitFullscreen(notifyPage = false)
    }

    // ---------- navigation ----------

    /** Returns true when the URL was handled here and the WebView must not load it. */
    private fun navigate(uri: Uri, frame: Frame): Boolean {
        val inPopup = frame == Frame.POPUP_NEW || frame == Frame.POPUP_TRUSTED
        return when (WebPolicy.route(uri.scheme, uri.host, uri.path, frame)) {
            Route.STAY -> {
                if (inPopup) popup?.let { it.trusted = true; it.layout.isVisible = true }
                false
            }
            Route.APP -> {
                content.post { closePopup() }
                load(uri.toString())
                true
            }
            Route.SIGN_IN -> {
                if (inPopup) content.post { closePopup() }
                startSignIn(uri)
                true
            }
            Route.EXTERNAL -> {
                openExternal(uri)
                if (frame == Frame.POPUP_NEW) content.post { closePopup() }
                true
            }
            Route.INTENT -> {
                openIntentUri(uri.toString())
                if (frame == Frame.POPUP_NEW) content.post { closePopup() }
                true
            }
            Route.BLOCK -> true
        }
    }

    private fun openExternal(uri: Uri) {
        val intent = Intent(Intent.ACTION_VIEW, uri).addCategory(Intent.CATEGORY_BROWSABLE)
        try {
            startActivity(intent)
        } catch (_: ActivityNotFoundException) {
            // tel:, mailto:, geo: and upi: handlers do not always declare BROWSABLE.
            if (uri.scheme?.startsWith("http") == true) return toast(R.string.no_app)
            try {
                startActivity(Intent(Intent.ACTION_VIEW, uri))
            } catch (_: ActivityNotFoundException) {
                toast(if (uri.scheme == "upi") R.string.no_upi_app else R.string.no_app)
            }
        }
    }

    private fun openIntentUri(url: String) {
        val intent = try {
            Intent.parseUri(url, Intent.URI_INTENT_SCHEME)
        } catch (_: URISyntaxException) {
            return
        }
        // Only let web pages open apps the way a browser would: no explicit components, selectors or flags.
        intent.addCategory(Intent.CATEGORY_BROWSABLE)
        intent.component = null
        intent.selector = null
        intent.flags = 0
        if (intent.`package` == packageName) return
        try {
            startActivity(intent)
        } catch (_: ActivityNotFoundException) {
            val fallback = intent.getStringExtra("browser_fallback_url")?.let(Uri::parse)
            when {
                fallback != null && fallback.scheme == "https" ->
                    if (WebPolicy.isAppHost(fallback.host)) load(fallback.toString()) else openExternal(fallback)
                intent.`package` != null -> openExternal(Uri.parse("https://play.google.com/store/apps/details?id=${Uri.encode(intent.`package`)}"))
                else -> toast(R.string.no_app)
            }
        }
    }

    private fun goBack() {
        popup?.let { current ->
            if (current.layout.isVisible && current.webView.canGoBack()) {
                current.webView.goBack()
                return
            }
            val wasVisible = current.layout.isVisible
            closePopup()
            if (wasVisible) return
        }
        if (fullscreenView != null) return exitFullscreen(notifyPage = true)
        if (webView.canGoBack()) return webView.goBack()
        back.isEnabled = false
        onBackPressedDispatcher.onBackPressed()
    }

    private fun updateBack() {
        back.isEnabled = popup != null || fullscreenView != null || webView.canGoBack()
    }

    private fun closePopup() {
        val current = popup ?: return
        popup = null
        content.removeView(current.layout)
        current.webView.stopLoading()
        current.webView.destroy()
        updateBack()
    }

    private fun exitFullscreen(notifyPage: Boolean) {
        val view = fullscreenView ?: return
        root.removeView(view)
        fullscreenView = null
        bars.show(WindowInsetsCompat.Type.systemBars())
        if (notifyPage) fullscreenCallback?.onCustomViewHidden()
        fullscreenCallback = null
        updateBack()
    }

    private fun load(url: String) {
        pendingMainUrl = url
        webView.loadUrl(url)
    }

    private fun showLoadError(url: String, insecure: Boolean) {
        mainFrameFailed = true
        failedUrl = url
        progress.isVisible = false
        findViewById<TextView>(R.id.offline_title).setText(if (insecure) R.string.insecure_title else R.string.offline_title)
        findViewById<TextView>(R.id.offline_message).setText(if (insecure) R.string.insecure_message else R.string.offline_message)
        offline.isVisible = true
    }

    private fun retry() {
        offline.isVisible = false
        val url = failedUrl ?: BuildConfig.START_URL
        pendingMainUrl = url
        if (webView.url == url) webView.reload() else load(url)
    }

    private fun watchNetwork() {
        val callback = object : ConnectivityManager.NetworkCallback() {
            override fun onAvailable(network: Network) {
                runOnUiThread { if (!isDestroyed && offline.isVisible) retry() }
            }
        }
        try {
            getSystemService(ConnectivityManager::class.java).registerDefaultNetworkCallback(callback)
            networkCallback = callback
        } catch (_: RuntimeException) {
            // Auto-retry is a convenience; the Try again button still works.
        }
    }

    // ---------- Google sign-in ----------

    /**
     * Google refuses sign-in inside WebViews, so Supabase's authorize URL opens in a Custom Tab. Its redirect is
     * pointed at this app's callback scheme; the callback is then loaded in the WebView, where supabase-js finishes
     * the sign-in with the state it saved before leaving.
     */
    private fun startSignIn(uri: Uri) {
        var launch = uri
        if (WebPolicy.isSupabaseAuthorize(uri.scheme, uri.path)) {
            val url = uri.toString()
            val returnUrl = WebPolicy.appReturnUrl(WebPolicy.queryParam(url, "redirect_to"))
                ?: WebPolicy.appReturnUrl(webView.url)
                ?: BuildConfig.START_URL
            prefs.edit {
                putString(KEY_AUTH_RETURN, returnUrl)
                putLong(KEY_AUTH_STARTED, System.currentTimeMillis())
            }
            launch = Uri.parse(WebPolicy.withRedirect(url, "${BuildConfig.AUTH_SCHEME}://${WebPolicy.AUTH_CALLBACK_HOST}"))
        }
        val tabs = CustomTabsIntent.Builder()
            .setShowTitle(true)
            .setDefaultColorSchemeParams(CustomTabColorSchemeParams.Builder().setToolbarColor(toolbarColor).build())
            .build()
        try {
            tabs.launchUrl(this, launch)
        } catch (_: ActivityNotFoundException) {
            toast(R.string.no_browser)
        }
    }

    private fun handleAuthCallback(intent: Intent?): Boolean {
        val data = intent?.data ?: return false
        if (data.scheme != BuildConfig.AUTH_SCHEME || data.host != WebPolicy.AUTH_CALLBACK_HOST) return false
        intent.data = null
        val returnUrl = prefs.getString(KEY_AUTH_RETURN, null)
        val started = prefs.getLong(KEY_AUTH_STARTED, 0L)
        prefs.edit {
            remove(KEY_AUTH_RETURN)
            remove(KEY_AUTH_STARTED)
        }
        // Only accept a callback for a sign-in this app started recently; anything else is ignored.
        if (returnUrl == null || System.currentTimeMillis() - started !in 0..AUTH_TIMEOUT_MS) {
            toast(R.string.sign_in_expired)
            if (webView.url == null) load(BuildConfig.START_URL)
            return true
        }
        val params = WebPolicy.callbackParams(data.encodedQuery, data.encodedFragment)
        val problem = params["error_description"] ?: params["error"]
        if (problem != null || (params["access_token"].isNullOrEmpty() && params["code"].isNullOrEmpty())) {
            Toast.makeText(
                this,
                if (problem != null) getString(R.string.sign_in_failed, problem.take(200)) else getString(R.string.sign_in_no_session),
                Toast.LENGTH_LONG,
            ).show()
            if (webView.url == null) load(returnUrl)
            return true
        }
        offline.isVisible = false
        checkSignInOnLoad = true
        load(WebPolicy.callbackTarget(returnUrl, webView.url, System.currentTimeMillis().toString(), data.encodedQuery, data.encodedFragment))
        return true
    }

    /** A tapped notification opens its RightOffers page (any other URL is ignored). */
    private fun openFromNotification(intent: Intent?): Boolean {
        val url = intent?.getStringExtra(Push.EXTRA_OPEN_URL) ?: return false
        intent.removeExtra(Push.EXTRA_OPEN_URL)
        val target = WebPolicy.appReturnUrl(url) ?: return false
        closePopup()
        offline.isVisible = false
        load(target)
        return true
    }

    /** After the sign-in page load, warn if the website did not save a Supabase session (instead of failing silently). */
    private fun verifySignIn() {
        content.postDelayed({
            if (isDestroyed || !WebPolicy.isAppHost(webView.url?.let(Uri::parse)?.host)) return@postDelayed
            webView.evaluateJavascript(SESSION_CHECK_JS) { saved ->
                if (saved == "false") toast(R.string.sign_in_not_saved)
            }
        }, SIGN_IN_CHECK_DELAY_MS)
    }

    // ---------- page bridge ----------

    private fun onBridgeMessage(raw: String?) {
        val message = try {
            JSONObject(raw ?: return)
        } catch (_: JSONException) {
            return
        }
        when (message.optString("type")) {
            "download" -> downloads.saveBase64(message.optString("name"), message.optString("mime"), message.optString("data"))
            "downloadFailed" -> toast(R.string.download_failed)
            "share" -> share(message.optString("title").take(500), message.optString("text").take(20_000), message.optString("url").take(2_000))
            "area" -> Push.setArea(this, message.optString("pincode"))
            "theme" -> applyTheme(WebPolicy.parseCssColor(message.optString("top")), WebPolicy.parseCssColor(message.optString("bottom")))
        }
    }

    private fun share(title: String, text: String, url: String) {
        val body = listOf(text, url).filter { it.isNotBlank() }.joinToString("\n")
        if (body.isBlank()) return
        val send = Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, body)
        if (title.isNotBlank()) send.putExtra(Intent.EXTRA_SUBJECT, title)
        try {
            startActivity(Intent.createChooser(send, title.ifBlank { null }))
        } catch (_: ActivityNotFoundException) {
            toast(R.string.no_app)
        }
    }

    /** Matches the status/navigation bar areas to the page's theme-color and background, as Chrome does. */
    private fun applyTheme(top: Int?, bottom: Int?) {
        top?.let {
            toolbarColor = it
            statusScrim.setBackgroundColor(it)
            bars.isAppearanceLightStatusBars = WebPolicy.isLight(it)
        }
        bottom?.let {
            root.setBackgroundColor(it)
            bars.isAppearanceLightNavigationBars = WebPolicy.isLight(it)
        }
    }

    private fun toast(message: Int) = Toast.makeText(this, message, Toast.LENGTH_LONG).show()

    private companion object {
        const val MATCH = ViewGroup.LayoutParams.MATCH_PARENT
        const val STATE_WEB = "web"
        const val KEY_AUTH_RETURN = "auth_return"
        const val KEY_AUTH_STARTED = "auth_started"
        const val AUTH_TIMEOUT_MS = 15 * 60 * 1000L
        const val SIGN_IN_CHECK_DELAY_MS = 8_000L
        const val NOTIFICATION_PROMPT_DELAY_MS = 3_000L
        // supabase-js keeps the session in localStorage under "sb-<project>-auth-token".
        const val SESSION_CHECK_JS =
            "(function(){try{return Object.keys(localStorage).some(function(k){return /^sb-.+-auth-token$/.test(k)})}catch(e){return null}})()"
    }
}
