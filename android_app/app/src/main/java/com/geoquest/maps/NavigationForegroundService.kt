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
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.RectF
import android.location.Location
import android.location.LocationListener
import android.location.LocationManager
import android.os.Build
import android.os.Bundle
import android.os.IBinder
import android.os.PowerManager
import android.view.View
import android.widget.RemoteViews
import androidx.core.app.NotificationCompat
import androidx.core.content.ContextCompat

class NavigationForegroundService : Service(), LocationListener {

    companion object {
        const val CHANNEL_ID = "geoquest_live_navigation_v2"
        const val NOTIFICATION_ID = 7001
        const val ACTION_START_OR_UPDATE = "com.geoquest.maps.ACTION_START_OR_UPDATE"
        const val ACTION_STOP = "com.geoquest.maps.ACTION_STOP"
        const val ACTION_STOP_FROM_NOTIF = "com.geoquest.maps.ACTION_STOP_FROM_NOTIF"
        const val EXTRA_TITLE = "extra_title"
        const val EXTRA_BODY = "extra_body"
        const val EXTRA_MANEUVER = "extra_maneuver"

        @Volatile
        var isRunning: Boolean = false
    }

    private var locationManager: LocationManager? = null
    private var wakeLock: PowerManager.WakeLock? = null
    private var gpsListening = false

    override fun onCreate() {
        super.onCreate()
        createNotificationChannel()
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        val action = intent?.action ?: ACTION_START_OR_UPDATE

        if (action == ACTION_STOP || action == ACTION_STOP_FROM_NOTIF) {
            if (action == ACTION_STOP_FROM_NOTIF) {
                MainActivity.notifyNavigationStoppedFromNotification()
            }
            stopNavigationService()
            return START_NOT_STICKY
        }

        val title = intent?.getStringExtra(EXTRA_TITLE) ?: "GeoQuest Naviqasiya"
        val body = intent?.getStringExtra(EXTRA_BODY) ?: "Canlı yol tarifi aktivdir..."
        val maneuver = intent?.getStringExtra(EXTRA_MANEUVER) ?: "straight"

        val hasLocation = ContextCompat.checkSelfPermission(
            this, Manifest.permission.ACCESS_FINE_LOCATION
        ) == PackageManager.PERMISSION_GRANTED || ContextCompat.checkSelfPermission(
            this, Manifest.permission.ACCESS_COARSE_LOCATION
        ) == PackageManager.PERMISSION_GRANTED

        if (!hasLocation) {
            stopSelf()
            return START_NOT_STICKY
        }

        val notification = buildNotification(title, body, maneuver)
        try {
            if (!isRunning) {
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                    startForeground(
                        NOTIFICATION_ID,
                        notification,
                        ServiceInfo.FOREGROUND_SERVICE_TYPE_LOCATION
                    )
                } else {
                    startForeground(NOTIFICATION_ID, notification)
                }
                isRunning = true
                acquireWakeLock()
                startNativeLocationUpdates()
            } else {
                val nm = getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
                nm.notify(NOTIFICATION_ID, notification)
            }
        } catch (e: Exception) {
            stopSelf()
            return START_NOT_STICKY
        }

        return START_STICKY
    }

    private fun getManeuverIconRes(maneuver: String): Int {
        val m = maneuver.lowercase()
        return when {
            m.contains("uturn") -> R.drawable.ic_nav_uturn
            m.contains("roundabout") -> R.drawable.ic_nav_roundabout
            m.contains("slight-right") || m.contains("keep-right") -> R.drawable.ic_nav_slight_right
            m.contains("slight-left") || m.contains("keep-left") -> R.drawable.ic_nav_slight_left
            m.contains("right") -> R.drawable.ic_nav_right
            m.contains("left") -> R.drawable.ic_nav_left
            m == "arrive" -> R.drawable.ic_nav_arrive
            else -> R.drawable.ic_nav_straight
        }
    }

    private fun renderLargeTurnBitmap(iconRes: Int): Bitmap? {
        return try {
            val size = 128
            val bmp = Bitmap.createBitmap(size, size, Bitmap.Config.ARGB_8888)
            val canvas = Canvas(bmp)

            // Google Maps kimi şık tünd-yaşıl dairəvi dönüş nişanı fonu
            val bgPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
                color = Color.parseColor("#047857")
                style = Paint.Style.FILL
            }
            canvas.drawRoundRect(RectF(4f, 4f, (size - 4).toFloat(), (size - 4).toFloat()), 28f, 28f, bgPaint)

            val drawable = ContextCompat.getDrawable(this, iconRes)?.mutate()
            if (drawable != null) {
                val pad = 22
                drawable.setBounds(pad, pad, size - pad, size - pad)
                drawable.draw(canvas)
            }
            bmp
        } catch (_: Exception) {
            null
        }
    }

    private fun buildNotification(title: String, body: String, maneuver: String): Notification {
        val openIntent = Intent(this, MainActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_CLEAR_TOP
        }
        val openPending = PendingIntent.getActivity(
            this,
            0,
            openIntent,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )

        val stopIntent = Intent(this, NavigationForegroundService::class.java).apply {
            action = ACTION_STOP_FROM_NOTIF
        }
        val stopPending = PendingIntent.getService(
            this,
            1,
            stopIntent,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )

        val iconRes = getManeuverIconRes(maneuver)

        // Mətni yol talimatı və qalan məsafə (ETA) hissələrinə ayır
        val parts = body.split(" · ")
        val instructionText = parts.firstOrNull()?.takeIf { it.isNotBlank() } ?: body
        val etaText = if (parts.size > 1) parts.drop(1).joinToString(" · ") else ""

        val collapsedViews = RemoteViews(packageName, R.layout.notification_nav_collapsed).apply {
            setTextViewText(R.id.notif_distance, title)
            setTextViewText(R.id.notif_instruction, instructionText)
            setImageViewResource(R.id.notif_turn_icon, iconRes)
        }

        val expandedViews = RemoteViews(packageName, R.layout.notification_nav_expanded).apply {
            setTextViewText(R.id.notif_distance, title)
            setTextViewText(R.id.notif_instruction, instructionText)
            if (etaText.isNotBlank()) {
                setViewVisibility(R.id.notif_eta, View.VISIBLE)
                setTextViewText(R.id.notif_eta, etaText)
            } else {
                setViewVisibility(R.id.notif_eta, View.GONE)
            }
            setImageViewResource(R.id.notif_turn_icon, iconRes)
            setOnClickPendingIntent(R.id.notif_exit_btn, stopPending)
        }

        val liveExtras = Bundle().apply {
            // Android 16+ / dəstəkləyən One UI cihazlarda üst durum çubuğunda "↑ 55 m" canlı həb üçün
            putBoolean("android.requestPromotedOngoing", true)
            putCharSequence("android.shortCriticalText", title)
        }

        val builder = NotificationCompat.Builder(this, CHANNEL_ID)
            .setSmallIcon(iconRes)
            .setContentTitle(title)
            .setContentText(body)
            .setCustomContentView(collapsedViews)
            .setCustomBigContentView(expandedViews)
            .setContentIntent(openPending)
            .setOngoing(true)
            .setOnlyAlertOnce(true)
            .setSilent(true)
            .setShowWhen(false)
            .setColorized(true)
            .setColor(Color.parseColor("#0D3B2E"))
            .setCategory(NotificationCompat.CATEGORY_NAVIGATION)
            .setVisibility(NotificationCompat.VISIBILITY_PUBLIC)
            .setPriority(NotificationCompat.PRIORITY_DEFAULT)
            .addExtras(liveExtras)

        return builder.build()
    }

    private fun createNotificationChannel() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val channel = NotificationChannel(
                CHANNEL_ID,
                "Canlı Naviqasiya",
                NotificationManager.IMPORTANCE_DEFAULT
            ).apply {
                description = "Arxa planda canlı yol tarifi və dönüş bildirişləri"
                setShowBadge(false)
                setSound(null, null)
                enableVibration(false)
                lockscreenVisibility = Notification.VISIBILITY_PUBLIC
            }
            val nm = getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
            nm.createNotificationChannel(channel)
        }
    }

    private fun acquireWakeLock() {
        try {
            if (wakeLock == null) {
                val pm = getSystemService(Context.POWER_SERVICE) as PowerManager
                wakeLock = pm.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "GeoQuest::LiveNavWakeLock")
                wakeLock?.setReferenceCounted(false)
            }
            if (wakeLock?.isHeld == false) {
                wakeLock?.acquire(3 * 60 * 60 * 1000L) // max 3 saat
            }
        } catch (_: Exception) {}
    }

    private fun startNativeLocationUpdates() {
        if (gpsListening) return
        try {
            val lm = getSystemService(Context.LOCATION_SERVICE) as LocationManager
            locationManager = lm
            if (ContextCompat.checkSelfPermission(
                    this, Manifest.permission.ACCESS_FINE_LOCATION
                ) == PackageManager.PERMISSION_GRANTED
            ) {
                if (lm.isProviderEnabled(LocationManager.GPS_PROVIDER)) {
                    lm.requestLocationUpdates(LocationManager.GPS_PROVIDER, 2000L, 2f, this)
                    gpsListening = true
                }
                if (lm.isProviderEnabled(LocationManager.NETWORK_PROVIDER)) {
                    lm.requestLocationUpdates(LocationManager.NETWORK_PROVIDER, 4000L, 5f, this)
                    gpsListening = true
                }
            }
        } catch (_: Exception) {}
    }

    override fun onLocationChanged(location: Location) {
        MainActivity.deliverBackgroundLocation(
            location.latitude,
            location.longitude,
            location.accuracy.toDouble(),
            if (location.hasSpeed()) location.speed.toDouble() else null
        )
    }

    @Deprecated("Deprecated in Android API")
    override fun onStatusChanged(provider: String?, status: Int, extras: Bundle?) {}
    override fun onProviderEnabled(provider: String) {}
    override fun onProviderDisabled(provider: String) {}

    private fun stopNavigationService() {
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
        stopNavigationService()
        super.onDestroy()
    }

    override fun onBind(intent: Intent?): IBinder? = null
}
