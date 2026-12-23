package com.geoquest.maps

import android.Manifest
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.content.pm.ServiceInfo
import android.graphics.Typeface
import android.location.Location
import android.location.LocationListener
import android.location.LocationManager
import android.os.Build
import android.os.Bundle
import android.os.IBinder
import android.os.PowerManager
import android.text.SpannableString
import android.text.Spanned
import android.text.style.StyleSpan
import android.webkit.CookieManager
import androidx.core.app.NotificationCompat
import androidx.core.content.ContextCompat
import org.json.JSONArray
import org.json.JSONObject
import java.io.OutputStreamWriter
import java.net.HttpURLConnection
import java.net.URL
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.concurrent.Executors

class BackgroundExplorerService : Service(), LocationListener {

    companion object {
        const val PREFS_NAME = "geoquest_bg_explorer"
        const val KEY_SPOTS_JSON = "spots_json"
        const val KEY_VISITED_TODAY = "visited_today_keys"
        const val KEY_PENDING_VISITS = "pending_visits_json"
        const val KEY_ENABLED = "bg_explorer_enabled_v3"

        const val CHANNEL_BG = "geoquest_bg_explorer_v4"
        const val CHANNEL_REWARD = "geoquest_coin_rewards"
        const val NOTIF_ID_BG = 7101

        const val ACTION_START = "com.geoquest.maps.BG_EXPLORER_START"
        const val ACTION_STOP = "com.geoquest.maps.BG_EXPLORER_STOP"

        @Volatile
        var isRunning: Boolean = false
    }

    private var locationManager: LocationManager? = null
    private var wakeLock: PowerManager.WakeLock? = null
    private var gpsListening = false
    private val ioExecutor = Executors.newSingleThreadExecutor()

    override fun onCreate() {
        super.onCreate()
        createChannels()
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        val action = intent?.action ?: ACTION_START
        if (action == ACTION_STOP) {
            // Bildirimdəki "Devrə xarici burax" yalnız hazırkı sessiyanı dayandırır;
            // tətbiqi yenidən açanda arxa plan kəşfi avtomatik yenidən işə düşəcək!
            stopExplorer()
            return START_NOT_STICKY
        }

        val hasLocation = ContextCompat.checkSelfPermission(
            this, Manifest.permission.ACCESS_FINE_LOCATION
        ) == PackageManager.PERMISSION_GRANTED || ContextCompat.checkSelfPermission(
            this, Manifest.permission.ACCESS_COARSE_LOCATION
        ) == PackageManager.PERMISSION_GRANTED

        if (!hasLocation) {
            stopSelf()
            return START_NOT_STICKY
        }

        try {
            val wasRunning = isRunning
            val notif = buildSilentOngoingNotification()
            // Android 12+ qaydası: hər startForegroundService çağırışında startForeground mütləq çağırılmalıdır!
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                startForeground(NOTIF_ID_BG, notif, ServiceInfo.FOREGROUND_SERVICE_TYPE_LOCATION)
            } else {
                startForeground(NOTIF_ID_BG, notif)
            }
            isRunning = true
            acquireWakeLock()
            startLowPowerLocationUpdates()
            if (!wasRunning) {
                android.os.Handler(android.os.Looper.getMainLooper()).post {
                    android.widget.Toast.makeText(
                        applicationContext,
                        "🛰️ GeoQuest arxa plan kəşfi aktivdir!",
                        android.widget.Toast.LENGTH_SHORT
                    ).show()
                }
            }
            // Əgər əvvəlcədən yığılıb qalmış offline ziyarət varsa, internet varsa dərhal göndər
            ioExecutor.execute { flushPendingVisitsDirect() }
        } catch (e: Exception) {
            android.os.Handler(android.os.Looper.getMainLooper()).post {
                android.widget.Toast.makeText(
                    applicationContext,
                    "GeoQuest arxa plan xətası: ${e.javaClass.simpleName}: ${e.message}",
                    android.widget.Toast.LENGTH_LONG
                ).show()
            }
            stopSelf()
            return START_NOT_STICKY
        }

        return START_STICKY
    }

    private fun createChannels() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val nm = getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager

            val bgChannel = NotificationChannel(
                CHANNEL_BG,
                "Arxa Plan Avtomatik Kəşf",
                NotificationManager.IMPORTANCE_DEFAULT
            ).apply {
                description = "Tətbiq tamamilə bağlansa belə yaxınlıqdakı məkanları səssiz izləyir"
                setShowBadge(false)
                setSound(null, null)
                enableVibration(false)
                lockscreenVisibility = Notification.VISIBILITY_PUBLIC
            }
            nm.createNotificationChannel(bgChannel)

            val rewardChannel = NotificationChannel(
                CHANNEL_REWARD,
                "Coin və Məkan Mükafatları",
                NotificationManager.IMPORTANCE_HIGH
            ).apply {
                description = "Park və ya tarixi məkanı ziyarət etdikdə anlıq coin bildirişi"
                enableVibration(true)
            }
            nm.createNotificationChannel(rewardChannel)
        }
    }

    private fun buildSilentOngoingNotification(): Notification {
        val openIntent = Intent(this, MainActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_CLEAR_TOP
        }
        val openPending = PendingIntent.getActivity(
            this, 10, openIntent, PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )

        val stopIntent = Intent(this, BackgroundExplorerService::class.java).apply {
            action = ACTION_STOP
        }
        val stopPending = PendingIntent.getService(
            this, 11, stopIntent, PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )

        val rawText = "👁️ Böyük Qardaş səni izləyir — məkana çatanda coinini özü verəcək"
        val statusText = SpannableString(rawText).apply {
            val start = rawText.indexOf("Böyük Qardaş")
            if (start >= 0) {
                setSpan(StyleSpan(Typeface.BOLD), start, start + "Böyük Qardaş".length, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
            }
        }

        return NotificationCompat.Builder(this, CHANNEL_BG)
            .setSmallIcon(R.drawable.ic_nav_straight)
            .setContentTitle("GeoQuest arxa planda işləyir")
            .setContentText(statusText)
            .setStyle(NotificationCompat.BigTextStyle().bigText(statusText))
            .setContentIntent(openPending)
            .setOngoing(true)
            .setOnlyAlertOnce(true)
            .setSilent(true)
            .setShowWhen(false)
            .setPriority(NotificationCompat.PRIORITY_DEFAULT)
            .setForegroundServiceBehavior(NotificationCompat.FOREGROUND_SERVICE_IMMEDIATE)
            .addAction(0, "Devrə xarici burax", stopPending)
            .build()
    }

    private fun acquireWakeLock() {
        try {
            if (wakeLock == null) {
                val pm = getSystemService(Context.POWER_SERVICE) as PowerManager
                wakeLock = pm.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "GeoQuest::BgExplorerWakeLock")
                wakeLock?.setReferenceCounted(false)
            }
            if (wakeLock?.isHeld == false) {
                wakeLock?.acquire(6 * 60 * 60 * 1000L)
            }
        } catch (_: Exception) {}
    }

    private fun startLowPowerLocationUpdates() {
        if (gpsListening) return
        try {
            val lm = getSystemService(Context.LOCATION_SERVICE) as LocationManager
            locationManager = lm
            if (ContextCompat.checkSelfPermission(
                    this, Manifest.permission.ACCESS_FINE_LOCATION
                ) == PackageManager.PERMISSION_GRANTED
            ) {
                if (lm.isProviderEnabled(LocationManager.GPS_PROVIDER)) {
                    // Həssas və pil dostu: 8 saniyə və ya 5 metr hərəkət
                    lm.requestLocationUpdates(LocationManager.GPS_PROVIDER, 8000L, 5f, this)
                    gpsListening = true
                    lm.getLastKnownLocation(LocationManager.GPS_PROVIDER)?.let { last ->
                        if (!isMockLocation(last)) {
                            ioExecutor.execute { checkNearbySpotsAndReward(last.latitude, last.longitude) }
                        }
                    }
                }
                if (lm.isProviderEnabled(LocationManager.NETWORK_PROVIDER)) {
                    lm.requestLocationUpdates(LocationManager.NETWORK_PROVIDER, 15000L, 10f, this)
                    gpsListening = true
                }
            }
        } catch (_: Exception) {}
    }

    private fun isMockLocation(location: Location): Boolean {
        return try {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
                location.isMock
            } else {
                @Suppress("DEPRECATION")
                location.isFromMockProvider
            }
        } catch (_: Exception) {
            false
        }
    }

    override fun onTaskRemoved(rootIntent: Intent?) {
        // Android 14+ qaydası: onTaskRemoved içində startForegroundService çağırmaq qadağandır;
        // stopWithTask="false" və START_STICKY servisi zatən aktiv saxlayır.
        super.onTaskRemoved(rootIntent)
    }

    override fun onLocationChanged(location: Location) {
        // Saxta GPS (Fake GPS / Mock Provider) blokla!
        if (isMockLocation(location)) return
        // Çox zəif / xətalı siqnalları (80m+) görməzdən gəl
        if (location.hasAccuracy() && location.accuracy > 80f) return
        ioExecutor.execute {
            checkNearbySpotsAndReward(location.latitude, location.longitude)
            flushPendingVisitsDirect()
        }
    }

    private fun todayKeyPrefix(): String {
        return SimpleDateFormat("yyyy-MM-dd", Locale.US).format(Date())
    }

    private fun checkNearbySpotsAndReward(userLat: Double, userLng: Double) {
        val prefs = getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
        val rawSpots = prefs.getString(KEY_SPOTS_JSON, null) ?: return
        val visitedSet = prefs.getStringSet(KEY_VISITED_TODAY, emptySet())?.toMutableSet() ?: mutableSetOf()
        val todayPrefix = todayKeyPrefix()

        try {
            val arr = JSONArray(rawSpots)
            val distResult = FloatArray(1)
            var visitedChanged = false

            for (i in 0 until arr.length()) {
                val obj = arr.getJSONObject(i)
                val spotId = obj.optInt("id", -1)
                if (spotId <= 0) continue

                val visitKey = "$todayPrefix:$spotId"
                if (visitedSet.contains(visitKey)) continue
                if (obj.optBoolean("visited_today", false)) {
                    visitedSet.add(visitKey)
                    visitedChanged = true
                    continue
                }

                val lat = obj.optDouble("lat", Double.NaN)
                val lng = obj.optDouble("lng", Double.NaN)
                if (lat.isNaN() || lng.isNaN()) continue

                val radius = maxOf(obj.optDouble("radius_meters", 50.0), 45.0)
                Location.distanceBetween(userLat, userLng, lat, lng, distResult)

                if (distResult[0] <= radius) {
                    val spotName = obj.optString("name", "Turistik Məkan")
                    val amount = obj.optInt("amount", 15)

                    visitedSet.add(visitKey)
                    visitedChanged = true

                    val syncedNow = postCollectCoinToServer(spotId, userLat, userLng)
                    if (!syncedNow) {
                        enqueuePendingVisit(spotId, spotName, amount, userLat, userLng)
                    }

                    showRewardNotification(spotId, spotName, amount, syncedNow)
                }
            }

            if (visitedChanged) {
                // Köhnə günlərin açarlarını təmizlə
                val cleaned = visitedSet.filter { it.startsWith("$todayPrefix:") }.toSet()
                prefs.edit().putStringSet(KEY_VISITED_TODAY, cleaned).apply()
            }
        } catch (_: Exception) {}
    }

    private fun postCollectCoinToServer(spotId: Int, lat: Double, lng: Double): Boolean {
        return try {
            val baseUrl = BuildConfig.SERVER_URL.trimEnd('/')
            val cookies = CookieManager.getInstance().getCookie(baseUrl) ?: return false
            if (!cookies.contains("sessionid=")) return false

            var csrfToken = ""
            cookies.split(";").forEach { part ->
                val kv = part.trim().split("=", limit = 2)
                if (kv.size == 2 && kv[0] == "csrftoken") {
                    csrfToken = kv[1]
                }
            }

            val url = URL("$baseUrl/locations/collect-coin/$spotId/")
            val conn = (url.openConnection() as HttpURLConnection).apply {
                requestMethod = "POST"
                connectTimeout = 8000
                readTimeout = 8000
                doOutput = true
                setRequestProperty("Content-Type", "application/json")
                setRequestProperty("Cookie", cookies)
                if (csrfToken.isNotEmpty()) {
                    setRequestProperty("X-CSRFToken", csrfToken)
                }
                setRequestProperty("Referer", "$baseUrl/locations/map/")
            }

            val payload = JSONObject().apply {
                put("lat", lat)
                put("lng", lng)
            }.toString()

            OutputStreamWriter(conn.outputStream, Charsets.UTF_8).use { it.write(payload) }
            val code = conn.responseCode
            conn.disconnect()
            code in 200..299
        } catch (_: Exception) {
            false
        }
    }

    private fun enqueuePendingVisit(spotId: Int, name: String, amount: Int, lat: Double, lng: Double) {
        val prefs = getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
        val raw = prefs.getString(KEY_PENDING_VISITS, "[]") ?: "[]"
        try {
            val arr = JSONArray(raw)
            for (i in 0 until arr.length()) {
                if (arr.getJSONObject(i).optInt("spot_id") == spotId) return
            }
            val item = JSONObject().apply {
                put("spot_id", spotId)
                put("spot_name", name)
                put("amount", amount)
                put("lat", lat)
                put("lng", lng)
                put("timestamp", System.currentTimeMillis())
            }
            arr.put(item)
            prefs.edit().putString(KEY_PENDING_VISITS, arr.toString()).apply()
        } catch (_: Exception) {}
    }

    private fun flushPendingVisitsDirect() {
        val prefs = getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
        val raw = prefs.getString(KEY_PENDING_VISITS, "[]") ?: "[]"
        try {
            val arr = JSONArray(raw)
            if (arr.length() == 0) return
            val remaining = JSONArray()
            for (i in 0 until arr.length()) {
                val item = arr.getJSONObject(i)
                val ok = postCollectCoinToServer(
                    item.optInt("spot_id"),
                    item.optDouble("lat"),
                    item.optDouble("lng")
                )
                if (!ok) {
                    remaining.put(item)
                }
            }
            prefs.edit().putString(KEY_PENDING_VISITS, remaining.toString()).apply()
        } catch (_: Exception) {}
    }

    private fun showRewardNotification(spotId: Int, spotName: String, amount: Int, syncedOnline: Boolean) {
        val openIntent = Intent(this, MainActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_CLEAR_TOP
        }
        val openPending = PendingIntent.getActivity(
            this, 200 + spotId, openIntent, PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )

        val title = "🪙 +$amount Coin! $spotName ziyarət edildi!"
        val body = if (syncedOnline) {
            "Təbrik edirik! Coin balansınıza və tapşırıqlarınıza avtomatik əlavə olundu."
        } else {
            "Offline ziyarət qeydə alındı! İnternet gələndə +$amount Coin avtomatik köçürüləcək."
        }

        val notif = NotificationCompat.Builder(this, CHANNEL_REWARD)
            .setSmallIcon(R.mipmap.ic_launcher)
            .setContentTitle(title)
            .setContentText(body)
            .setStyle(NotificationCompat.BigTextStyle().bigText(body))
            .setContentIntent(openPending)
            .setAutoCancel(true)
            .setPriority(NotificationCompat.PRIORITY_HIGH)
            .setCategory(NotificationCompat.CATEGORY_STATUS)
            .build()

        val nm = getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        nm.notify(8000 + spotId, notif)
    }

    @Deprecated("Deprecated in Android API")
    override fun onStatusChanged(provider: String?, status: Int, extras: Bundle?) {}
    override fun onProviderEnabled(provider: String) {}
    override fun onProviderDisabled(provider: String) {}

    private fun stopExplorer() {
        isRunning = false
        try {
            if (gpsListening) {
                locationManager?.removeUpdates(this)
                gpsListening = false
            }
        } catch (_: Exception) {}
        try {
            if (wakeLock?.isHeld == true) {
                wakeLock?.release()
            }
        } catch (_: Exception) {}
        try {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.N) {
                stopForeground(STOP_FOREGROUND_REMOVE)
            } else {
                @Suppress("DEPRECATION")
                stopForeground(true)
            }
        } catch (_: Exception) {}
        stopSelf()
    }

    override fun onDestroy() {
        stopExplorer()
        super.onDestroy()
    }

    override fun onBind(intent: Intent?): IBinder? = null
}
