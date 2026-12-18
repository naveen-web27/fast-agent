package com.rightoffers.app

import android.Manifest
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import androidx.core.content.edit
import com.google.firebase.FirebaseApp
import com.google.firebase.messaging.FirebaseMessaging

/**
 * "New offers near you" notifications through Firebase topics: every app joins "everyone" and "area-<first 3 PIN
 * digits>" for the area the visitor picked on the site. The server never sees device tokens or locations.
 */
object Push {
    const val EXTRA_OPEN_URL = "com.rightoffers.app.OPEN_URL"
    private const val CHANNEL_ID = "offers"
    private const val PREFS = "push"
    private const val KEY_AREA_TOPIC = "area_topic"
    private const val KEY_ASKED = "asked_permission"

    fun available(context: Context) = FirebaseApp.getApps(context).isNotEmpty()

    /** Re-joins the topics on every start (cheap and idempotent), so a reinstall or token change heals itself. */
    fun start(context: Context) {
        if (!available(context)) return
        ensureChannel(context)
        val messaging = FirebaseMessaging.getInstance()
        messaging.subscribeToTopic(EVERYONE_TOPIC)
        prefs(context).getString(KEY_AREA_TOPIC, null)?.let(messaging::subscribeToTopic)
    }

    /** The visitor picked an area on the site: move from the old district topic to the new one. */
    fun setArea(context: Context, pincode: String) {
        if (!available(context) || !PINCODE.matches(pincode)) return
        val prefs = prefs(context)
        val topic = WebPolicy.areaTopic(pincode)
        val old = prefs.getString(KEY_AREA_TOPIC, null)
        if (old == topic) return
        val messaging = FirebaseMessaging.getInstance()
        messaging.subscribeToTopic(topic).addOnSuccessListener {
            prefs.edit { putString(KEY_AREA_TOPIC, topic) }
            if (old != null) messaging.unsubscribeFromTopic(old)
        }
    }

    /** Android 13+ asks once; returns true when the app should show the system prompt now. */
    fun shouldAskPermission(context: Context): Boolean {
        if (!available(context) || Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU) return false
        if (ContextCompat.checkSelfPermission(context, Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED) return false
        val prefs = prefs(context)
        if (prefs.getBoolean(KEY_ASKED, false)) return false
        prefs.edit { putBoolean(KEY_ASKED, true) }
        return true
    }

    fun show(context: Context, title: String, body: String, url: String?) {
        if (title.isBlank() || !NotificationManagerCompat.from(context).areNotificationsEnabled()) return
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU &&
            ContextCompat.checkSelfPermission(context, Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) return
        ensureChannel(context)
        val target = url?.takeIf { WebPolicy.appReturnUrl(it) != null } ?: BuildConfig.START_URL
        val open = Intent(context, MainActivity::class.java)
            .putExtra(EXTRA_OPEN_URL, target)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP)
        val id = (title + body).hashCode()
        val tap = PendingIntent.getActivity(context, id, open, PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
        val notification = NotificationCompat.Builder(context, CHANNEL_ID)
            .setSmallIcon(R.drawable.ic_stat_offer)
            .setColor(ContextCompat.getColor(context, R.color.notification_accent))
            .setContentTitle(title.take(100))
            .setContentText(body.take(300))
            .setStyle(NotificationCompat.BigTextStyle().bigText(body.take(300)))
            .setContentIntent(tap)
            .setAutoCancel(true)
            .setPriority(NotificationCompat.PRIORITY_DEFAULT)
            .build()
        try {
            NotificationManagerCompat.from(context).notify(id, notification)
        } catch (_: SecurityException) {
            // Permission was withdrawn between the check and the post.
        }
    }

    private fun ensureChannel(context: Context) {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O) return
        val channel = NotificationChannel(CHANNEL_ID, context.getString(R.string.push_channel_name), NotificationManager.IMPORTANCE_DEFAULT)
            .apply { description = context.getString(R.string.push_channel_description) }
        context.getSystemService(NotificationManager::class.java).createNotificationChannel(channel)
    }

    private fun prefs(context: Context) = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)

    private const val EVERYONE_TOPIC = "everyone"
    private val PINCODE = Regex("^[1-9][0-9]{5}$")
}
