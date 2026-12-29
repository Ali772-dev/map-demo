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
import android.hardware.Sensor
import android.hardware.SensorEvent
import android.hardware.SensorEventListener
import android.hardware.SensorManager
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
import java.io.BufferedReader
import java.io.InputStreamReader
import java.io.OutputStreamWriter
import java.net.HttpURLConnection
import java.net.URL
import java.text.NumberFormat
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.concurrent.Executors
import java.util.concurrent.ScheduledExecutorService
import java.util.concurrent.TimeUnit

class BackgroundExplorerService : Service(), LocationListener, SensorEventListener {

    companion object {
        const val PREFS_NAME = "geoquest_bg_explorer"
        const val KEY_SPOTS_JSON = "spots_json"
        const val KEY_AUTO_RULES_JSON = "auto_rules_json"
        const val KEY_AUTO_RULE_COOLDOWNS = "auto_rule_cooldowns_json"
        const val KEY_LAST_PUSH_ID = "last_push_id"
        const val KEY_SEEN_PUSH_IDS = "seen_push_ids"
        const val KEY_LAST_LAT = "last_known_lat"
        const val KEY_LAST_LNG = "last_known_lng"
        const val KEY_VISITED_TODAY = "visited_today_keys"
        const val KEY_PENDING_VISITS = "pending_visits_json"
        const val KEY_STAY_STARTS = "spot_stay_starts_json"
        const val KEY_ENABLED = "bg_explorer_enabled_v3"
        const val KEY_APP_LANG = "app_lang"
        const val KEY_STEP_DATE = "step_date"
        const val KEY_STEP_BASELINE = "step_baseline"
        const val KEY_DAILY_STEPS = "daily_steps"

        const val CHANNEL_BG = "geoquest_bg_explorer_v4"
        const val CHANNEL_REWARD = "geoquest_coin_rewards"
        const val CHANNEL_ADMIN_PUSH = "geoquest_admin_push_v1"
        const val NOTIF_ID_BG = 7101

        const val EXTRA_FOCUS_LAT = "extra_focus_lat"
        const val EXTRA_FOCUS_LNG = "extra_focus_lng"
        const val EXTRA_FOCUS_SPOT_ID = "extra_focus_spot_id"

        const val ACTION_START = "com.geoquest.maps.BG_EXPLORER_START"
        const val ACTION_STOP = "com.geoquest.maps.BG_EXPLORER_STOP"

        @Volatile
        var isRunning: Boolean = false

        fun getTodaySteps(context: Context): Int {
            val prefs = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            val today = SimpleDateFormat("yyyy-MM-dd", Locale.US).format(Date())
            val savedDate = prefs.getString(KEY_STEP_DATE, "") ?: ""
            return if (savedDate == today) prefs.getInt(KEY_DAILY_STEPS, 0) else 0
        }
    }

    private var locationManager: LocationManager? = null
    private var sensorManager: SensorManager? = null
    private var stepListening = false
    private var lastNotifUpdateMs: Long = 0L
    private var lastStepSyncMs: Long = 0L
    private var lastSyncedSteps: Int = -1
    private var wakeLock: PowerManager.WakeLock? = null
    private var gpsListening = false
    private val ioExecutor = Executors.newSingleThreadExecutor()
    private var pushScheduler: ScheduledExecutorService? = null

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
            startStepSensorUpdates()
            startPushPollingLoop()
            // Əgər əvvəlcədən yığılıb qalmış offline ziyarət varsa, internet varsa dərhal göndər
            ioExecutor.execute {
                flushPendingVisitsDirect()
                syncStepsToServerDirect(getTodaySteps(this))
            }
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

            val adminPushChannel = NotificationChannel(
                CHANNEL_ADMIN_PUSH,
                "Bölgəsəl Təkliflər və Bildirişlər",
                NotificationManager.IMPORTANCE_HIGH
            ).apply {
                description = "Bölgənizə və yaxınlıqdakı məkanlara uyğun bildirişlər"
                enableVibration(true)
            }
            nm.createNotificationChannel(adminPushChannel)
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

        val prefs = getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
        val lang = prefs.getString(KEY_APP_LANG, "az") ?: "az"
        val steps = getTodaySteps(this)
        val formattedSteps = NumberFormat.getIntegerInstance(
            if (lang == "en") Locale.US else Locale.GERMANY
        ).format(steps)
        val km = String.format(Locale.US, "%.1f", steps * 0.00072)
        val kcal = (steps * 0.04).toInt()

        val (notifTitle, stopLabel) = when (lang) {
            "tr" -> Pair("$formattedSteps adım", "Durdur")
            "en" -> Pair("$formattedSteps steps", "Stop")
            else -> Pair("$formattedSteps addım", "Dayandır")
        }
        val subLine = "$km km · $kcal kcal"

        return NotificationCompat.Builder(this, CHANNEL_BG)
            .setSmallIcon(R.drawable.ic_nav_straight)
            .setContentTitle(notifTitle)
            .setContentText(subLine)
            .setContentIntent(openPending)
            .setOngoing(true)
            .setOnlyAlertOnce(true)
            .setSilent(true)
            .setShowWhen(false)
            .setPriority(NotificationCompat.PRIORITY_DEFAULT)
            .setForegroundServiceBehavior(NotificationCompat.FOREGROUND_SERVICE_IMMEDIATE)
            .addAction(0, stopLabel, stopPending)
            .build()
    }

    private fun startStepSensorUpdates() {
        if (stepListening) return
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            val granted = ContextCompat.checkSelfPermission(
                this, Manifest.permission.ACTIVITY_RECOGNITION
            ) == PackageManager.PERMISSION_GRANTED
            if (!granted) return
        }
        try {
            val sm = getSystemService(Context.SENSOR_SERVICE) as? SensorManager ?: return
            sensorManager = sm
            val counter = sm.getDefaultSensor(Sensor.TYPE_STEP_COUNTER)
            val detector = if (counter == null) sm.getDefaultSensor(Sensor.TYPE_STEP_DETECTOR) else null
            val target = counter ?: detector ?: return
            stepListening = sm.registerListener(this, target, SensorManager.SENSOR_DELAY_NORMAL)
        } catch (_: Exception) {}
    }

    override fun onSensorChanged(event: SensorEvent?) {
        if (event == null || event.values.isEmpty()) return
        val prefs = getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
        val today = SimpleDateFormat("yyyy-MM-dd", Locale.US).format(Date())
        val savedDate = prefs.getString(KEY_STEP_DATE, "") ?: ""
        var dailySteps = if (savedDate == today) prefs.getInt(KEY_DAILY_STEPS, 0) else 0
        var baseline = if (savedDate == today) prefs.getFloat(KEY_STEP_BASELINE, -1f) else -1f

        when (event.sensor.type) {
            Sensor.TYPE_STEP_COUNTER -> {
                val rawTotal = event.values[0]
                if (baseline < 0f || savedDate != today) {
                    // Yeni gün və ya ilk qeyd: baza dəyərini hazırkı sensora bağla
                    baseline = rawTotal - dailySteps.toFloat()
                    if (baseline < 0f) baseline = rawTotal
                } else if (rawTotal < baseline) {
                    // Telefon yenidən başladılıbsa (sensor 0-dan başlayıbsa) bugünkü addımları qoru
                    baseline = rawTotal - dailySteps.toFloat()
                }
                val computed = (rawTotal - baseline).toInt().coerceAtLeast(dailySteps)
                dailySteps = computed
                prefs.edit()
                    .putString(KEY_STEP_DATE, today)
                    .putFloat(KEY_STEP_BASELINE, baseline)
                    .putInt(KEY_DAILY_STEPS, dailySteps)
                    .apply()
            }
            Sensor.TYPE_STEP_DETECTOR -> {
                dailySteps += event.values.size
                prefs.edit()
                    .putString(KEY_STEP_DATE, today)
                    .putInt(KEY_DAILY_STEPS, dailySteps)
                    .apply()
            }
            else -> return
        }

        val now = System.currentTimeMillis()
        if (now - lastNotifUpdateMs >= 2500L) {
            lastNotifUpdateMs = now
            try {
                val nm = getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
                nm.notify(NOTIF_ID_BG, buildSilentOngoingNotification())
            } catch (_: Exception) {}
            MainActivity.deliverDailySteps(dailySteps)
        }

        if ((now - lastStepSyncMs >= 120_000L || dailySteps - lastSyncedSteps >= 100) && dailySteps > 0) {
            lastStepSyncMs = now
            lastSyncedSteps = dailySteps
            ioExecutor.execute { syncStepsToServerDirect(dailySteps) }
        }
    }

    override fun onAccuracyChanged(sensor: Sensor?, accuracy: Int) {}

    private fun syncStepsToServerDirect(steps: Int) {
        if (steps <= 0) return
        try {
            val baseUrl = BuildConfig.SERVER_URL.trimEnd('/')
            val cookieStr = CookieManager.getInstance().getCookie(baseUrl) ?: return
            if (!cookieStr.contains("sessionid=")) return
            val csrf = Regex("csrftoken=([^;]+)").find(cookieStr)?.groupValues?.get(1) ?: ""
            val url = URL("$baseUrl/locations/steps/sync/")
            val conn = (url.openConnection() as HttpURLConnection).apply {
                requestMethod = "POST"
                connectTimeout = 8000
                readTimeout = 8000
                doOutput = true
                setRequestProperty("Cookie", cookieStr)
                setRequestProperty("X-CSRFToken", csrf)
                setRequestProperty("Referer", "$baseUrl/locations/profile/")
                setRequestProperty("Content-Type", "application/json; charset=utf-8")
            }
            OutputStreamWriter(conn.outputStream, Charsets.UTF_8).use { writer ->
                writer.write(JSONObject().put("steps", steps).toString())
            }
            conn.responseCode
            conn.disconnect()
        } catch (_: Exception) {}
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
                            saveLastCoords(last.latitude, last.longitude)
                            ioExecutor.execute {
                                checkNearbySpotsAndReward(last.latitude, last.longitude)
                                checkAutoGeoRules(last.latitude, last.longitude)
                            }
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
        saveLastCoords(location.latitude, location.longitude)
        ioExecutor.execute {
            checkNearbySpotsAndReward(location.latitude, location.longitude)
            checkAutoGeoRules(location.latitude, location.longitude)
            flushPendingVisitsDirect()
        }
    }

    private fun saveLastCoords(lat: Double, lng: Double) {
        val prefs = getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
        prefs.edit()
            .putString(KEY_LAST_LAT, lat.toString())
            .putString(KEY_LAST_LNG, lng.toString())
            .apply()
    }

    private fun startPushPollingLoop() {
        if (pushScheduler != null && !pushScheduler!!.isShutdown) return
        val scheduler = Executors.newSingleThreadScheduledExecutor()
        pushScheduler = scheduler
        scheduler.scheduleWithFixedDelay({
            try {
                pollServerNotifications()
            } catch (_: Exception) {}
        }, 5, 45, TimeUnit.SECONDS)
    }

    private fun formatDistanceAz(meters: Float): String {
        return if (meters < 1000f) {
            "${meters.toInt()} m"
        } else {
            String.format(Locale.US, "%.1f km", meters / 1000f)
        }
    }

    private fun pollServerNotifications() {
        val prefs = getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
        val lastLat = prefs.getString(KEY_LAST_LAT, null)?.toDoubleOrNull()
        val lastLng = prefs.getString(KEY_LAST_LNG, null)?.toDoubleOrNull()
        val afterId = prefs.getInt(KEY_LAST_PUSH_ID, 0)

        val baseUrl = BuildConfig.SERVER_URL.trimEnd('/')
        val sb = StringBuilder("$baseUrl/locations/notifications/poll/?after_id=$afterId")
        if (lastLat != null && lastLng != null) {
            sb.append("&lat=").append(String.format(Locale.US, "%.6f", lastLat))
            sb.append("&lng=").append(String.format(Locale.US, "%.6f", lastLng))
        }

        val url = URL(sb.toString())
        val conn = (url.openConnection() as HttpURLConnection).apply {
            requestMethod = "GET"
            connectTimeout = 8000
            readTimeout = 8000
            val cookies = CookieManager.getInstance().getCookie(baseUrl)
            if (!cookies.isNullOrBlank()) {
                setRequestProperty("Cookie", cookies)
            }
        }

        try {
            if (conn.responseCode !in 200..299) return
            val body = BufferedReader(InputStreamReader(conn.inputStream, Charsets.UTF_8)).use { it.readText() }
            val json = JSONObject(body)

            // Avtomatik qaydaları yaddaşa yaz (offline da işləsin!)
            val rulesArr = json.optJSONArray("auto_rules")
            if (rulesArr != null) {
                prefs.edit().putString(KEY_AUTO_RULES_JSON, rulesArr.toString()).apply()
            }

            val latestId = json.optInt("latest_id", afterId)
            val seenSet = prefs.getStringSet(KEY_SEEN_PUSH_IDS, emptySet())?.toMutableSet() ?: mutableSetOf()
            val notifs = json.optJSONArray("notifications")
            if (notifs != null) {
                for (i in 0 until notifs.length()) {
                    val item = notifs.getJSONObject(i)
                    val nid = item.optInt("id", -1)
                    if (nid <= 0 || seenSet.contains(nid.toString())) continue
                    seenSet.add(nid.toString())

                    val title = item.optString("title", "GeoQuest Bildiriş")
                    val text = item.optString("body", "")
                    val focusLat = if (item.isNull("focus_lat")) Double.NaN else item.optDouble("focus_lat", Double.NaN)
                    val focusLng = if (item.isNull("focus_lng")) Double.NaN else item.optDouble("focus_lng", Double.NaN)
                    val spotId = item.optInt("spot_id", -1)

                    showAdminOrGeoNotification(9000 + nid, title, text, focusLat, focusLng, spotId)
                }
            }

            // Son 80 ID-ni saxla
            val trimmedSeen = if (seenSet.size > 80) seenSet.toList().takeLast(80).toSet() else seenSet
            prefs.edit()
                .putInt(KEY_LAST_PUSH_ID, maxOf(afterId, latestId))
                .putStringSet(KEY_SEEN_PUSH_IDS, trimmedSeen)
                .apply()

            if (lastLat != null && lastLng != null) {
                checkAutoGeoRules(lastLat, lastLng)
            }
        } finally {
            conn.disconnect()
        }
    }

    private fun checkAutoGeoRules(userLat: Double, userLng: Double) {
        val prefs = getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
        val rawRules = prefs.getString(KEY_AUTO_RULES_JSON, null) ?: return
        val cooldownJson = try {
            JSONObject(prefs.getString(KEY_AUTO_RULE_COOLDOWNS, "{}") ?: "{}")
        } catch (_: Exception) {
            JSONObject()
        }

        try {
            val arr = JSONArray(rawRules)
            val distResult = FloatArray(1)
            val nowMs = System.currentTimeMillis()
            var cooldownChanged = false

            for (i in 0 until arr.length()) {
                val r = arr.getJSONObject(i)
                val ruleId = r.optInt("id", -1)
                if (ruleId <= 0) continue

                val rLat = r.optDouble("lat", Double.NaN)
                val rLng = r.optDouble("lng", Double.NaN)
                if (rLat.isNaN() || rLng.isNaN()) continue

                val radiusM = r.optDouble("radius_meters", 300.0)
                val cooldownH = maxOf(1, r.optInt("cooldown_hours", 24))
                val lastTriggered = cooldownJson.optLong(ruleId.toString(), 0L)
                if (nowMs - lastTriggered < cooldownH * 3600_000L) continue

                Location.distanceBetween(userLat, userLng, rLat, rLng, distResult)
                if (distResult[0] <= radiusM) {
                    val distStr = formatDistanceAz(distResult[0])
                    val spotName = r.optString("spot_name", r.optString("name", ""))
                    val title = r.optString("title", "GeoQuest")
                        .replace("{mesafe}", distStr)
                        .replace("{distance}", distStr)
                        .replace("{mekan}", spotName)
                        .replace("{spot}", spotName)
                    val body = r.optString("body", "")
                        .replace("{mesafe}", distStr)
                        .replace("{distance}", distStr)
                        .replace("{mekan}", spotName)
                        .replace("{spot}", spotName)
                    val spotId = r.optInt("spot_id", -1)

                    cooldownJson.put(ruleId.toString(), nowMs)
                    cooldownChanged = true
                    showAdminOrGeoNotification(9500 + ruleId, title, body, rLat, rLng, spotId)
                }
            }

            if (cooldownChanged) {
                prefs.edit().putString(KEY_AUTO_RULE_COOLDOWNS, cooldownJson.toString()).apply()
            }
        } catch (_: Exception) {}
    }

    private fun showAdminOrGeoNotification(
        notifId: Int,
        title: String,
        body: String,
        focusLat: Double,
        focusLng: Double,
        spotId: Int
    ) {
        val openIntent = Intent(this, MainActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_CLEAR_TOP
            if (!focusLat.isNaN() && !focusLng.isNaN()) {
                putExtra(EXTRA_FOCUS_LAT, focusLat)
                putExtra(EXTRA_FOCUS_LNG, focusLng)
            }
            if (spotId > 0) {
                putExtra(EXTRA_FOCUS_SPOT_ID, spotId)
            }
        }
        val openPending = PendingIntent.getActivity(
            this, notifId, openIntent, PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )

        val notif = NotificationCompat.Builder(this, CHANNEL_ADMIN_PUSH)
            .setSmallIcon(R.mipmap.ic_launcher)
            .setContentTitle(title)
            .setContentText(body)
            .setStyle(NotificationCompat.BigTextStyle().bigText(body))
            .setContentIntent(openPending)
            .setAutoCancel(true)
            .setPriority(NotificationCompat.PRIORITY_HIGH)
            .setCategory(NotificationCompat.CATEGORY_RECOMMENDATION)
            .build()

        val nm = getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        nm.notify(notifId, notif)
    }

    private fun todayKeyPrefix(): String {
        return SimpleDateFormat("yyyy-MM-dd", Locale.US).format(Date())
    }

    private fun checkNearbySpotsAndReward(userLat: Double, userLng: Double) {
        val prefs = getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
        val rawSpots = prefs.getString(KEY_SPOTS_JSON, null) ?: return
        val visitedSet = prefs.getStringSet(KEY_VISITED_TODAY, emptySet())?.toMutableSet() ?: mutableSetOf()
        val stayStarts = try {
            JSONObject(prefs.getString(KEY_STAY_STARTS, "{}") ?: "{}")
        } catch (_: Exception) {
            JSONObject()
        }
        val todayPrefix = todayKeyPrefix()
        val nowMs = System.currentTimeMillis()
        var stayChanged = false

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
                val minStayMin = obj.optInt("min_stay_minutes", 0)
                Location.distanceBetween(userLat, userLng, lat, lng, distResult)

                if (distResult[0] <= radius) {
                    if (minStayMin > 0) {
                        val key = spotId.toString()
                        val startedAt = stayStarts.optLong(key, 0L)
                        val requiredMs = minStayMin * 60_000L
                        if (startedAt == 0L || (nowMs - startedAt) > 20 * 60_000L) {
                            // İlk dəfə daxil oldu: qalma taymerini başlat (həm cihazda, həm serverdə)
                            stayStarts.put(key, nowMs)
                            stayChanged = true
                            postCollectCoinToServer(spotId, userLat, userLng)
                            continue
                        }
                        if ((nowMs - startedAt) < requiredMs) {
                            // Hələ minimum qalma müddəti dolmayıb
                            continue
                        }
                        // Müddət doldu!
                        stayStarts.remove(key)
                        stayChanged = true
                    }

                    val spotName = obj.optString("name", "Turistik Məkan")
                    val amount = obj.optInt("amount", 15)

                    visitedSet.add(visitKey)
                    visitedChanged = true

                    val syncedNow = postCollectCoinToServer(spotId, userLat, userLng)
                    if (!syncedNow) {
                        enqueuePendingVisit(spotId, spotName, amount, userLat, userLng)
                    }

                    showRewardNotification(spotId, spotName, amount, syncedNow)
                } else if (minStayMin > 0 && distResult[0] > radius + 25.0) {
                    // Məkandan çıxdısa (sadəcə önündən keçdisə) qalma taymerini sıfırla
                    val key = spotId.toString()
                    if (stayStarts.has(key)) {
                        stayStarts.remove(key)
                        stayChanged = true
                    }
                }
            }

            if (stayChanged) {
                prefs.edit().putString(KEY_STAY_STARTS, stayStarts.toString()).apply()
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

        val lang = getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE).getString(KEY_APP_LANG, "az") ?: "az"
        val title = when (lang) {
            "tr" -> "+$amount Coin! $spotName ziyaret edildi!"
            "en" -> "+$amount Coins! Visited $spotName!"
            else -> "+$amount Coin! $spotName ziyarət edildi!"
        }
        val body = when (lang) {
            "tr" -> if (syncedOnline) {
                "Tebrikler! Coin bakiyenize ve görevlerinize otomatik olarak eklendi."
            } else {
                "Çevrimdışı ziyaret kaydedildi! İnternet geldiğinde +$amount Coin otomatik aktarılacak."
            }
            "en" -> if (syncedOnline) {
                "Congratulations! Coins were automatically added to your balance and quests."
            } else {
                "Offline visit recorded! +$amount Coins will sync automatically once online."
            }
            else -> if (syncedOnline) {
                "Təbrik edirik! Coin balansınıza və tapşırıqlarınıza avtomatik əlavə olundu."
            } else {
                "Offline ziyarət qeydə alındı! İnternet gələndə +$amount Coin avtomatik köçürüləcək."
            }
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
            pushScheduler?.shutdownNow()
            pushScheduler = null
        } catch (_: Exception) {}
        try {
            if (stepListening) {
                sensorManager?.unregisterListener(this)
                stepListening = false
            }
        } catch (_: Exception) {}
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
