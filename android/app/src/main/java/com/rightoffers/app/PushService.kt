package com.rightoffers.app

import com.google.firebase.messaging.FirebaseMessagingService
import com.google.firebase.messaging.RemoteMessage

/** Receives the server's data-only messages ({title, body, url}) and shows them as notifications. */
class PushService : FirebaseMessagingService() {
    override fun onMessageReceived(message: RemoteMessage) {
        val data = message.data
        Push.show(this, data["title"].orEmpty(), data["body"].orEmpty(), data["url"])
    }

    override fun onNewToken(token: String) {
        // Topic subscriptions belong to the token; join them again with the new one.
        Push.start(this)
    }
}
