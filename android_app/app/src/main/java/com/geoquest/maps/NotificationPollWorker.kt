package com.geoquest.maps

import android.Manifest
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.location.Location
import android.location.LocationManager
import android.os.Build
import android.webkit.CookieManager
import androidx.core.app.NotificationCompat
import androidx.core.content.ContextCompat
import androidx.work.Constraints
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.NetworkType
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.Worker
import androidx.work.WorkerParameters
import org.json.JSONArray
import org.json.JSONObject
import java.io.BufferedReader
import java.io.InputStreamReader
import java.net.HttpURLConnection
import java.net.URL
import java.util.Locale
import java.util.concurrent.TimeUnit

class NotificationPollWorker(
    appContext: Context,
    workerParams: WorkerParameters
) : Worker(appContext, workerParams) {

    companion object {
        private const val UNIQUE_WORK_NAME = "geoquest_notif_poll_15m"

        fun schedulePeriodic(context: Context) {
            try {
                val constraints = Constraints.Builder()
                    .setRequiredNetworkType(NetworkType.CONNECTED)
                    .build()

                val request = PeriodicWorkRequestBuilder<NotificationPollWorker>(
                    15, TimeUnit.MINUTES
                )
                    .setConstraints(constraints)
                    .build()

                WorkManager.getInstance(context.applicationContext).enqueueUniquePeriodicWork(
                    UNIQUE_WORK_NAME,
                    ExistingPeriodicWorkPolicy.KEEP,
                    request
                )
            } catch (_: Exception) {}
        }
    }

    override fun doWork(): Result {
        val ctx = applicationContext
        val prefs = ctx.getSharedPreferences(BackgroundExplorerService.PREFS_NAME, Context.MODE_PRIVATE)

        // Son bilinən koordinatları oxu; yoxdursa sistemin son GPS konumuna bax
        var lat = prefs.getString(BackgroundExplorerService.KEY_LAST_LAT, null)?.toDoubleOrNull()
        var lng = prefs.getString(BackgroundExplorerService.KEY_LAST_LNG, null)?.toDoubleOrNull()

        if (lat == null || lng == null) {
            val loc = getBestLastKnownLocation(ctx)
            if (loc != null) {
                lat = loc.latitude
                lng = loc.longitude
                prefs.edit()
                    .putString(BackgroundExplorerService.KEY_LAST_LAT, lat.toString())
                    .putString(BackgroundExplorerService.KEY_LAST_LNG, lng.toString())
                    .apply()
            }
        }

        val afterId = prefs.getInt(BackgroundExplorerService.KEY_LAST_PUSH_ID, 0)
        val baseUrl = BuildConfig.SERVER_URL.trimEnd('/')
        val sb = StringBuilder("$baseUrl/locations/notifications/poll/?after_id=$afterId")
        if (lat != null && lng != null) {
            sb.append("&lat=").append(String.format(Locale.US, "%.6f", lat))
            sb.append("&lng=").append(String.format(Locale.US, "%.6f", lng))
        }

        var conn: HttpURLConnection? = null
        return try {
            val url = URL(sb.toString())
            conn = (url.openConnection() as HttpURLConnection).apply {
                requestMethod = "GET"
                connectTimeout = 10000
                readTimeout = 10000
                try {
                    val cookies = CookieManager.getInstance().getCookie(baseUrl)
                    if (!cookies.isNullOrBlank()) {
                        setRequestProperty("Cookie", cookies)
                    }
                } catch (_: Exception) {}
            }

            if (conn.responseCode !in 200..299) {
                return Result.retry()
            }

            val body = BufferedReader(InputStreamReader(conn.inputStream, Charsets.UTF_8)).use { it.readText() }
            val json = JSONObject(body)

            val rulesArr = json.optJSONArray("auto_rules")
            if (rulesArr != null) {
                prefs.edit().putString(BackgroundExplorerService.KEY_AUTO_RULES_JSON, rulesArr.toString()).apply()
            }

            ensureChannel(ctx)

            val latestId = json.optInt("latest_id", afterId)
            val seenSet = prefs.getStringSet(BackgroundExplorerService.KEY_SEEN_PUSH_IDS, emptySet())?.toMutableSet()
                ?: mutableSetOf()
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

                    showNotification(ctx, 9000 + nid, title, text, focusLat, focusLng, spotId)
                }
            }

            val trimmedSeen = if (seenSet.size > 80) seenSet.toList().takeLast(80).toSet() else seenSet
            prefs.edit()
                .putInt(BackgroundExplorerService.KEY_LAST_PUSH_ID, maxOf(afterId, latestId))
                .putStringSet(BackgroundExplorerService.KEY_SEEN_PUSH_IDS, trimmedSeen)
                .apply()

            if (lat != null && lng != null) {
                checkAutoGeoRules(ctx, lat, lng)
            }

            Result.success()
        } catch (_: Exception) {
            Result.retry()
        } finally {
            conn?.disconnect()
        }
    }

    private fun getBestLastKnownLocation(ctx: Context): Location? {
        val hasFine = ContextCompat.checkSelfPermission(
            ctx, Manifest.permission.ACCESS_FINE_LOCATION
        ) == PackageManager.PERMISSION_GRANTED
        val hasCoarse = ContextCompat.checkSelfPermission(
            ctx, Manifest.permission.ACCESS_COARSE_LOCATION
        ) == PackageManager.PERMISSION_GRANTED
        if (!hasFine && !hasCoarse) return null

        return try {
            val lm = ctx.getSystemService(Context.LOCATION_SERVICE) as LocationManager
            val gps = if (hasFine) lm.getLastKnownLocation(LocationManager.GPS_PROVIDER) else null
            val net = lm.getLastKnownLocation(LocationManager.NETWORK_PROVIDER)
            when {
                gps != null && net != null -> if (gps.time >= net.time) gps else net
                gps != null -> gps
                else -> net
            }
        } catch (_: Exception) {
            null
        }
    }

    private fun checkAutoGeoRules(ctx: Context, userLat: Double, userLng: Double) {
        val prefs = ctx.getSharedPreferences(BackgroundExplorerService.PREFS_NAME, Context.MODE_PRIVATE)
        val rawRules = prefs.getString(BackgroundExplorerService.KEY_AUTO_RULES_JSON, null) ?: return
        val cooldownJson = try {
            JSONObject(prefs.getString(BackgroundExplorerService.KEY_AUTO_RULE_COOLDOWNS, "{}") ?: "{}")
        } catch (_: Exception) {
            JSONObject()
        }

        try {
            val arr = JSONArray(rawRules)
            val distResult = FloatArray(1)
            val nowMs = System.currentTimeMillis()
            var changed = false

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
                    val distStr = if (distResult[0] < 1000f) {
                        "${distResult[0].toInt()} m"
                    } else {
                        String.format(Locale.US, "%.1f km", distResult[0] / 1000f)
                    }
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
                    changed = true
                    showNotification(ctx, 9500 + ruleId, title, body, rLat, rLng, spotId)
                }
            }

            if (changed) {
                prefs.edit().putString(BackgroundExplorerService.KEY_AUTO_RULE_COOLDOWNS, cooldownJson.toString()).apply()
            }
        } catch (_: Exception) {}
    }

    private fun ensureChannel(ctx: Context) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val nm = ctx.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
            val ch = NotificationChannel(
                BackgroundExplorerService.CHANNEL_ADMIN_PUSH,
                "Bölgəsəl Təkliflər və Bildirişlər",
                NotificationManager.IMPORTANCE_HIGH
            ).apply {
                description = "Bölgənizə və yaxınlıqdakı məkanlara uyğun bildirişlər"
                enableVibration(true)
            }
            nm.createNotificationChannel(ch)
        }
    }

    private fun showNotification(
        ctx: Context,
        notifId: Int,
        title: String,
        body: String,
        focusLat: Double,
        focusLng: Double,
        spotId: Int
    ) {
        val openIntent = Intent(ctx, MainActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_CLEAR_TOP
            if (!focusLat.isNaN() && !focusLng.isNaN()) {
                putExtra(BackgroundExplorerService.EXTRA_FOCUS_LAT, focusLat)
                putExtra(BackgroundExplorerService.EXTRA_FOCUS_LNG, focusLng)
            }
            if (spotId > 0) {
                putExtra(BackgroundExplorerService.EXTRA_FOCUS_SPOT_ID, spotId)
            }
        }
        val openPending = PendingIntent.getActivity(
            ctx, notifId, openIntent, PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )

        val notif = NotificationCompat.Builder(ctx, BackgroundExplorerService.CHANNEL_ADMIN_PUSH)
            .setSmallIcon(R.mipmap.ic_launcher)
            .setContentTitle(title)
            .setContentText(body)
            .setStyle(NotificationCompat.BigTextStyle().bigText(body))
            .setContentIntent(openPending)
            .setAutoCancel(true)
            .setPriority(NotificationCompat.PRIORITY_HIGH)
            .setCategory(NotificationCompat.CATEGORY_RECOMMENDATION)
            .build()

        val nm = ctx.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        nm.notify(notifId, notif)
    }
}
