package com.geoquest.maps

import android.Manifest
import android.annotation.SuppressLint
import android.app.DownloadManager
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.PackageManager
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Environment
import android.os.PowerManager
import android.provider.Settings
import android.view.View
import android.webkit.CookieManager
import android.webkit.GeolocationPermissions
import android.webkit.JavascriptInterface
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Button
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.Toast
import androidx.activity.OnBackPressedCallback
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat
import java.lang.ref.WeakReference

class MainActivity : AppCompatActivity() {

    companion object {
        private var activeInstance: WeakReference<MainActivity>? = null

        fun deliverBackgroundLocation(lat: Double, lng: Double, accuracy: Double, speed: Double?) {
            val activity = activeInstance?.get() ?: return
            if (!activity.isAppInBackground) return
            activity.runOnUiThread {
                val speedJs = speed?.toString() ?: "null"
                activity.webView.evaluateJavascript(
                    "window.onAndroidBackgroundLocation && window.onAndroidBackgroundLocation($lat, $lng, $accuracy, $speedJs);",
                    null
                )
            }
        }

        fun notifyNavigationStoppedFromNotification() {
            val activity = activeInstance?.get() ?: return
            activity.runOnUiThread {
                activity.webView.evaluateJavascript(
                    "window.cancelRoute && window.cancelRoute();",
                    null
                )
            }
        }

        fun deliverDailySteps(steps: Int) {
            val activity = activeInstance?.get() ?: return
            activity.runOnUiThread {
                activity.webView.evaluateJavascript(
                    "window.onAndroidStepsUpdated && window.onAndroidStepsUpdated($steps);",
                    null
                )
            }
        }
    }

    private lateinit var webView: WebView
    private lateinit var progressBar: ProgressBar
    private lateinit var errorLayout: LinearLayout

    private var filePathCallback: ValueCallback<Array<Uri>>? = null
    private var pendingGeoOrigin: String? = null
    private var pendingGeoCallback: GeolocationPermissions.Callback? = null
    private var triedOfflineFallback: Boolean = false
    private var activeApkDownloadId: Long = -1L
    private var pendingFocusLat: Double? = null
    private var pendingFocusLng: Double? = null
    private var pendingFocusSpotId: Int = -1
    @Volatile
    private var isAppInBackground: Boolean = false

    private val downloadCompleteReceiver = object : BroadcastReceiver() {
        override fun onReceive(context: Context, intent: Intent) {
            val id = intent.getLongExtra(DownloadManager.EXTRA_DOWNLOAD_ID, -1L)
            if (id != -1L && id == activeApkDownloadId) {
                activeApkDownloadId = -1L
                try {
                    val dm = getSystemService(Context.DOWNLOAD_SERVICE) as DownloadManager
                    val apkUri = dm.getUriForDownloadedFile(id)
                    if (apkUri != null) {
                        val installIntent = Intent(Intent.ACTION_VIEW).apply {
                            setDataAndType(apkUri, "application/vnd.android.package-archive")
                            addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_GRANT_READ_URI_PERMISSION)
                        }
                        startActivity(installIntent)
                    } else {
                        Toast.makeText(context, "GeoQuest.apk Yükləmələr qovluğuna endirildi!", Toast.LENGTH_LONG).show()
                    }
                } catch (_: Exception) {
                    Toast.makeText(context, "Yükləndi! Bildirişdən və ya Yükləmələr qovluğundan açaraq quraşdırın.", Toast.LENGTH_LONG).show()
                }
            }
        }
    }

    private fun startNativeApkDownload(url: String) {
        runOnUiThread {
            val fullUrl = if (url.startsWith("http")) {
                url
            } else {
                BuildConfig.SERVER_URL.trimEnd('/') + url
            }
            try {
                val dm = getSystemService(Context.DOWNLOAD_SERVICE) as DownloadManager
                val fileName = "GeoQuest_update_${System.currentTimeMillis() % 10000}.apk"
                val req = DownloadManager.Request(Uri.parse(fullUrl)).apply {
                    setTitle("GeoQuest Yeniləməsi")
                    setDescription("Yeni versiya yüklənir...")
                    setMimeType("application/vnd.android.package-archive")
                    setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED)
                    setDestinationInExternalPublicDir(Environment.DIRECTORY_DOWNLOADS, fileName)
                    setAllowedOverMetered(true)
                    setAllowedOverRoaming(true)
                }
                activeApkDownloadId = dm.enqueue(req)
                Toast.makeText(this@MainActivity, "📲 GeoQuest.apk yüklənir... Yuxarı bildirimdən izləyin!", Toast.LENGTH_LONG).show()
            } catch (_: Exception) {
                try {
                    val intent = Intent(Intent.ACTION_VIEW, Uri.parse(fullUrl)).apply {
                        addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                    }
                    startActivity(Intent.createChooser(intent, "APK yüklə"))
                } catch (_: Exception) {}
            }
        }
    }

    private fun isNetworkAvailable(): Boolean {
        val cm = getSystemService(Context.CONNECTIVITY_SERVICE) as? ConnectivityManager ?: return false
        val network = cm.activeNetwork ?: return false
        val caps = cm.getNetworkCapabilities(network) ?: return false
        return caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET)
    }

    inner class GeoQuestAndroidBridge {
        @JavascriptInterface
        fun updateNavigation(title: String, body: String) {
            updateNavigationWithIcon(title, body, "straight")
        }

        @JavascriptInterface
        fun updateNavigationWithIcon(title: String, body: String, maneuver: String) {
            val intent = Intent(this@MainActivity, NavigationForegroundService::class.java).apply {
                action = NavigationForegroundService.ACTION_START_OR_UPDATE
                putExtra(NavigationForegroundService.EXTRA_TITLE, title)
                putExtra(NavigationForegroundService.EXTRA_BODY, body)
                putExtra(NavigationForegroundService.EXTRA_MANEUVER, maneuver)
            }
            try {
                ContextCompat.startForegroundService(this@MainActivity, intent)
            } catch (_: Exception) {}
        }

        @JavascriptInterface
        fun stopNavigation() {
            val intent = Intent(this@MainActivity, NavigationForegroundService::class.java).apply {
                action = NavigationForegroundService.ACTION_STOP
            }
            try {
                startService(intent)
            } catch (_: Exception) {}
        }

        @JavascriptInterface
        fun syncSpotsToAndroid(spotsJson: String) {
            val prefs = getSharedPreferences(BackgroundExplorerService.PREFS_NAME, Context.MODE_PRIVATE)
            prefs.edit().putString(BackgroundExplorerService.KEY_SPOTS_JSON, spotsJson).apply()
            val enabled = prefs.getBoolean(BackgroundExplorerService.KEY_ENABLED, true)
            if (enabled) {
                runOnUiThread { startBackgroundExplorerIfPermitted() }
            }
        }

        @JavascriptInterface
        fun syncAutoRulesToAndroid(rulesJson: String) {
            val prefs = getSharedPreferences(BackgroundExplorerService.PREFS_NAME, Context.MODE_PRIVATE)
            prefs.edit().putString(BackgroundExplorerService.KEY_AUTO_RULES_JSON, rulesJson).apply()
        }

        @JavascriptInterface
        fun setAppLanguage(lang: String) {
            val clean = if (lang in listOf("az", "tr", "en")) lang else "az"
            val prefs = getSharedPreferences(BackgroundExplorerService.PREFS_NAME, Context.MODE_PRIVATE)
            prefs.edit().putString(BackgroundExplorerService.KEY_APP_LANG, clean).apply()
            if (BackgroundExplorerService.isRunning) {
                runOnUiThread { startBackgroundExplorerIfPermitted() }
            }
        }

        @JavascriptInterface
        fun setBackgroundExplorerEnabled(enabled: Boolean): Boolean {
            val prefs = getSharedPreferences(BackgroundExplorerService.PREFS_NAME, Context.MODE_PRIVATE)
            prefs.edit().putBoolean(BackgroundExplorerService.KEY_ENABLED, enabled).apply()
            if (enabled) {
                runOnUiThread { requestBackgroundLocationIfNeeded() }
                startBackgroundExplorerIfPermitted()
            } else {
                val intent = Intent(this@MainActivity, BackgroundExplorerService::class.java).apply {
                    action = BackgroundExplorerService.ACTION_STOP
                }
                try {
                    startService(intent)
                } catch (_: Exception) {}
            }
            return enabled
        }

        @JavascriptInterface
        fun isBackgroundExplorerEnabled(): Boolean {
            val prefs = getSharedPreferences(BackgroundExplorerService.PREFS_NAME, Context.MODE_PRIVATE)
            return prefs.getBoolean(BackgroundExplorerService.KEY_ENABLED, true)
        }

        @JavascriptInterface
        fun consumePendingAndroidVisits(): String {
            val prefs = getSharedPreferences(BackgroundExplorerService.PREFS_NAME, Context.MODE_PRIVATE)
            val raw = prefs.getString(BackgroundExplorerService.KEY_PENDING_VISITS, "[]") ?: "[]"
            if (raw != "[]") {
                prefs.edit().putString(BackgroundExplorerService.KEY_PENDING_VISITS, "[]").apply()
            }
            return raw
        }

        @JavascriptInterface
        fun getAppVersionCode(): Int = BuildConfig.VERSION_CODE

        @JavascriptInterface
        fun getAppVersionName(): String = BuildConfig.VERSION_NAME

        @JavascriptInterface
        fun getDailySteps(): Int {
            return BackgroundExplorerService.getTodaySteps(this@MainActivity)
        }

        @JavascriptInterface
        fun openExternalDownload(url: String) {
            startNativeApkDownload(url)
        }
    }

    private fun startBackgroundExplorerIfPermitted() {
        val prefs = getSharedPreferences(BackgroundExplorerService.PREFS_NAME, Context.MODE_PRIVATE)
        if (!prefs.getBoolean(BackgroundExplorerService.KEY_ENABLED, true)) return
        val hasFine = ContextCompat.checkSelfPermission(
            this, Manifest.permission.ACCESS_FINE_LOCATION
        ) == PackageManager.PERMISSION_GRANTED
        val hasCoarse = ContextCompat.checkSelfPermission(
            this, Manifest.permission.ACCESS_COARSE_LOCATION
        ) == PackageManager.PERMISSION_GRANTED
        if (!hasFine && !hasCoarse) return
        val intent = Intent(this, BackgroundExplorerService::class.java).apply {
            action = BackgroundExplorerService.ACTION_START
        }
        try {
            ContextCompat.startForegroundService(this, intent)
        } catch (e: Exception) {
            Toast.makeText(this, "Servis başlamadı: ${e.javaClass.simpleName}", Toast.LENGTH_LONG).show()
        }
    }

    private fun requestBackgroundLocationIfNeeded() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            val hasBg = ContextCompat.checkSelfPermission(
                this, Manifest.permission.ACCESS_BACKGROUND_LOCATION
            ) == PackageManager.PERMISSION_GRANTED
            if (!hasBg) {
                locationPermissionLauncher.launch(arrayOf(Manifest.permission.ACCESS_BACKGROUND_LOCATION))
            }
        }
        // Samsung/Android pil məhdudiyyətinin arxa plan servisini öldürməməsi üçün istisna soruş
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
            try {
                val pm = getSystemService(Context.POWER_SERVICE) as? PowerManager
                if (pm != null && !pm.isIgnoringBatteryOptimizations(packageName)) {
                    val intent = Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS).apply {
                        data = Uri.parse("package:$packageName")
                    }
                    startActivity(intent)
                }
            } catch (_: Exception) {}
        }
    }

    private val locationPermissionLauncher = registerForActivityResult(
        ActivityResultContracts.RequestMultiplePermissions()
    ) { permissions ->
        val granted = permissions[Manifest.permission.ACCESS_FINE_LOCATION] == true ||
            permissions[Manifest.permission.ACCESS_COARSE_LOCATION] == true
        val activityGranted = permissions[Manifest.permission.ACTIVITY_RECOGNITION] == true
        pendingGeoCallback?.invoke(pendingGeoOrigin, granted, false)
        pendingGeoOrigin = null
        pendingGeoCallback = null
        if (granted || activityGranted) {
            startBackgroundExplorerIfPermitted()
        }
    }

    private val fileChooserLauncher = registerForActivityResult(
        ActivityResultContracts.StartActivityForResult()
    ) { result ->
        val uris = WebChromeClient.FileChooserParams.parseResult(result.resultCode, result.data)
        filePathCallback?.onReceiveValue(uris)
        filePathCallback = null
    }

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        activeInstance = WeakReference(this)
        setContentView(R.layout.activity_main)

        webView = findViewById(R.id.webView)
        progressBar = findViewById(R.id.progressBar)
        errorLayout = findViewById(R.id.errorLayout)

        findViewById<Button>(R.id.retryButton).setOnClickListener {
            triedOfflineFallback = false
            errorLayout.visibility = View.GONE
            webView.visibility = View.VISIBLE
            webView.settings.cacheMode = if (isNetworkAvailable()) {
                WebSettings.LOAD_DEFAULT
            } else {
                WebSettings.LOAD_CACHE_ELSE_NETWORK
            }
            webView.loadUrl(BuildConfig.SERVER_URL.trimEnd('/') + "/locations/map/")
        }

        CookieManager.getInstance().setAcceptCookie(true)
        CookieManager.getInstance().setAcceptThirdPartyCookies(webView, true)

        webView.settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = true
            databaseEnabled = true
            setGeolocationEnabled(true)
            allowFileAccess = true
            allowContentAccess = true
            mediaPlaybackRequiresUserGesture = false
            mixedContentMode = WebSettings.MIXED_CONTENT_COMPATIBILITY_MODE
            useWideViewPort = true
            loadWithOverviewMode = true
            cacheMode = if (isNetworkAvailable()) {
                WebSettings.LOAD_DEFAULT
            } else {
                WebSettings.LOAD_CACHE_ELSE_NETWORK
            }
        }

        webView.addJavascriptInterface(GeoQuestAndroidBridge(), "GeoQuestAndroid")
        webView.setDownloadListener { url, _, _, _, _ ->
            if (!url.isNullOrBlank()) {
                startNativeApkDownload(url)
            }
        }

        try {
            val filter = IntentFilter(DownloadManager.ACTION_DOWNLOAD_COMPLETE)
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
                registerReceiver(downloadCompleteReceiver, filter, Context.RECEIVER_EXPORTED)
            } else {
                @Suppress("UnspecifiedRegisterReceiverFlag")
                registerReceiver(downloadCompleteReceiver, filter)
            }
        } catch (_: Exception) {}

        webView.webViewClient = object : WebViewClient() {
            override fun onPageFinished(view: WebView?, url: String?) {
                progressBar.visibility = View.GONE
                deliverPendingNotificationFocus()
            }

            override fun onReceivedError(
                view: WebView?,
                request: WebResourceRequest?,
                error: WebResourceError?
            ) {
                if (request?.isForMainFrame == true) {
                    if (!isNetworkAvailable() && !triedOfflineFallback) {
                        triedOfflineFallback = true
                        webView.settings.cacheMode = WebSettings.LOAD_CACHE_ONLY
                        webView.loadUrl(BuildConfig.SERVER_URL.trimEnd('/') + "/locations/map/")
                        return
                    }
                    progressBar.visibility = View.GONE
                    webView.visibility = View.GONE
                    errorLayout.visibility = View.VISIBLE
                }
            }
        }

        webView.webChromeClient = object : WebChromeClient() {
            override fun onGeolocationPermissionsShowPrompt(
                origin: String?,
                callback: GeolocationPermissions.Callback?
            ) {
                val fine = ContextCompat.checkSelfPermission(
                    this@MainActivity, Manifest.permission.ACCESS_FINE_LOCATION
                ) == PackageManager.PERMISSION_GRANTED
                val coarse = ContextCompat.checkSelfPermission(
                    this@MainActivity, Manifest.permission.ACCESS_COARSE_LOCATION
                ) == PackageManager.PERMISSION_GRANTED

                if (fine || coarse) {
                    callback?.invoke(origin, true, false)
                } else {
                    pendingGeoOrigin = origin
                    pendingGeoCallback = callback
                    locationPermissionLauncher.launch(
                        arrayOf(
                            Manifest.permission.ACCESS_FINE_LOCATION,
                            Manifest.permission.ACCESS_COARSE_LOCATION
                        )
                    )
                }
            }

            override fun onShowFileChooser(
                webView: WebView?,
                filePathCallback: ValueCallback<Array<Uri>>?,
                fileChooserParams: FileChooserParams?
            ): Boolean {
                this@MainActivity.filePathCallback?.onReceiveValue(null)
                this@MainActivity.filePathCallback = filePathCallback
                return try {
                    val intent = fileChooserParams?.createIntent() ?: Intent(Intent.ACTION_GET_CONTENT).apply {
                        type = "image/*"
                    }
                    fileChooserLauncher.launch(intent)
                    true
                } catch (e: Exception) {
                    this@MainActivity.filePathCallback = null
                    false
                }
            }
        }

        requestLocationPermissionIfNeeded()
        NotificationPollWorker.schedulePeriodic(this)

        onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() {
                if (webView.canGoBack()) {
                    webView.goBack()
                } else {
                    finish()
                }
            }
        })

        extractNotificationFocus(intent)

        val startUrl = if (isNetworkAvailable()) {
            BuildConfig.SERVER_URL
        } else {
            BuildConfig.SERVER_URL.trimEnd('/') + "/locations/map/"
        }
        webView.loadUrl(startUrl)
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        extractNotificationFocus(intent)
        deliverPendingNotificationFocus()
    }

    private fun extractNotificationFocus(intent: Intent?) {
        if (intent == null) return
        if (intent.hasExtra(BackgroundExplorerService.EXTRA_FOCUS_LAT) &&
            intent.hasExtra(BackgroundExplorerService.EXTRA_FOCUS_LNG)
        ) {
            pendingFocusLat = intent.getDoubleExtra(BackgroundExplorerService.EXTRA_FOCUS_LAT, Double.NaN)
            pendingFocusLng = intent.getDoubleExtra(BackgroundExplorerService.EXTRA_FOCUS_LNG, Double.NaN)
        }
        if (intent.hasExtra(BackgroundExplorerService.EXTRA_FOCUS_SPOT_ID)) {
            pendingFocusSpotId = intent.getIntExtra(BackgroundExplorerService.EXTRA_FOCUS_SPOT_ID, -1)
        }
    }

    private fun deliverPendingNotificationFocus() {
        val lat = pendingFocusLat
        val lng = pendingFocusLng
        val spotId = pendingFocusSpotId
        if ((lat == null || lat.isNaN() || lng == null || lng.isNaN()) && spotId <= 0) return

        val latArg = if (lat != null && !lat.isNaN()) lat.toString() else "null"
        val lngArg = if (lng != null && !lng.isNaN()) lng.toString() else "null"
        val spotArg = if (spotId > 0) spotId.toString() else "null"
        pendingFocusLat = null
        pendingFocusLng = null
        pendingFocusSpotId = -1

        webView.postDelayed({
            webView.evaluateJavascript(
                "window.focusMapFromNotification && window.focusMapFromNotification($latArg, $lngArg, $spotArg);",
                null
            )
        }, 1200)
    }

    override fun onResume() {
        super.onResume()
        isAppInBackground = false
        startBackgroundExplorerIfPermitted()
    }

    override fun onPause() {
        super.onPause()
        isAppInBackground = true
    }

    override fun onDestroy() {
        try {
            unregisterReceiver(downloadCompleteReceiver)
        } catch (_: Exception) {}
        if (!NavigationForegroundService.isRunning) {
            activeInstance = null
        }
        super.onDestroy()
    }

    private fun requestLocationPermissionIfNeeded() {
        val toRequest = mutableListOf<String>()
        if (ContextCompat.checkSelfPermission(this, Manifest.permission.ACCESS_FINE_LOCATION) != PackageManager.PERMISSION_GRANTED) {
            toRequest.add(Manifest.permission.ACCESS_FINE_LOCATION)
            toRequest.add(Manifest.permission.ACCESS_COARSE_LOCATION)
        }
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            if (ContextCompat.checkSelfPermission(this, Manifest.permission.ACTIVITY_RECOGNITION) != PackageManager.PERMISSION_GRANTED) {
                toRequest.add(Manifest.permission.ACTIVITY_RECOGNITION)
            }
        }
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            if (ContextCompat.checkSelfPermission(this, Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
                toRequest.add(Manifest.permission.POST_NOTIFICATIONS)
            }
        }
        if (toRequest.isNotEmpty()) {
            locationPermissionLauncher.launch(toRequest.toTypedArray())
        }
    }
}
