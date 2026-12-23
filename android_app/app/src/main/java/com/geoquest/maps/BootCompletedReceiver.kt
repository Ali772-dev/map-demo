package com.geoquest.maps

import android.Manifest
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import androidx.core.content.ContextCompat

class BootCompletedReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent?) {
        if (intent?.action != Intent.ACTION_BOOT_COMPLETED) return
        NotificationPollWorker.schedulePeriodic(context)
        val prefs = context.getSharedPreferences(BackgroundExplorerService.PREFS_NAME, Context.MODE_PRIVATE)
        val enabled = prefs.getBoolean(BackgroundExplorerService.KEY_ENABLED, true)
        val hasFine = ContextCompat.checkSelfPermission(
            context, Manifest.permission.ACCESS_FINE_LOCATION
        ) == PackageManager.PERMISSION_GRANTED
        if (enabled && hasFine) {
            val svcIntent = Intent(context, BackgroundExplorerService::class.java).apply {
                action = BackgroundExplorerService.ACTION_START
            }
            try {
                ContextCompat.startForegroundService(context, svcIntent)
            } catch (_: Exception) {}
        }
    }
}
