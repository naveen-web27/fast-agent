package com.rightoffers.app

import java.net.URI
import java.net.URLDecoder
import java.net.URLEncoder
import java.util.Locale

/** URL and data rules for the WebView shell. Free of Android types so they run as plain JVM unit tests. */
object WebPolicy {
    val APP_HOSTS = setOf("rightoffers.in", "www.rightoffers.in")
    val APP_ORIGINS = APP_HOSTS.map { "https://$it" }.toSet()
    const val AUTH_CALLBACK_HOST = "auth-callback"
    private const val SUPABASE_AUTHORIZE_PATH = "/auth/v1/authorize"

    enum class Frame { MAIN, SUBFRAME, POPUP_NEW, POPUP_TRUSTED }

    enum class Route {
        /** Let the WebView that asked load it. */
        STAY,
        /** A popup reached a RightOffers page: show it in the main WebView instead. */
        APP,
        /** Google sign-in: open in a Custom Tab, because Google blocks sign-in inside WebViews. */
        SIGN_IN,
        /** Hand to another app (WhatsApp, phone, Maps, UPI, browser). */
        EXTERNAL,
        /** An Android `intent://` link (UPI apps from Razorpay use these). */
        INTENT,
        BLOCK,
    }

    fun isAppHost(host: String?) = host?.lowercase(Locale.ROOT) in APP_HOSTS

    // RightOffers pages the app shows itself. Other pages on the same domain (the RightConnect marketplace, which has
    // AdSense ads, and the astrology/worker pages) open in the browser, so the app stays the RightOffers app.
    private val APP_PAGES = setOf(
        "/", "/index.html", "/pages/offers.html", "/pages/privacy.html", "/pages/terms.html", "/pages/refunds.html",
        "/pages/delete-account.html",
    )
    private val APP_PREFIXES = listOf("/o/", "/s/", "/m/", "/v/", "/api/")

    fun isAppPath(path: String?): Boolean {
        val clean = path?.takeIf { it.isNotEmpty() } ?: "/"
        return clean in APP_PAGES || APP_PREFIXES.any { clean.startsWith(it) && !clean.contains("..") }
    }

    private fun isAppPage(https: Boolean, host: String?, path: String?) = https && isAppHost(host) && isAppPath(path)

    fun isPaymentHost(host: String?): Boolean {
        val h = host?.lowercase(Locale.ROOT) ?: return false
        return h == "razorpay.com" || h.endsWith(".razorpay.com")
    }

    // UPI links Razorpay checkout opens from its frame, often after its own server call (so no longer "a tap").
    private val PAYMENT_APP_SCHEMES = setOf("upi", "intent", "tez", "gpay", "phonepe", "paytmmp", "paytm", "bhim", "credpay")

    /** Frames may only open other apps right after a tap, except UPI payment links (which Razorpay opens itself). */
    fun frameMayOpenApp(scheme: String?, hasGesture: Boolean) =
        hasGesture || scheme?.lowercase(Locale.ROOT) in PAYMENT_APP_SCHEMES

    fun isSupabaseAuthorize(scheme: String?, path: String?) =
        scheme.equals("https", ignoreCase = true) && path == SUPABASE_AUTHORIZE_PATH

    fun route(scheme: String?, host: String?, path: String?, frame: Frame): Route {
        when (scheme?.lowercase(Locale.ROOT)) {
            null, "" -> return Route.BLOCK
            "intent" -> return Route.INTENT
            "about", "blob", "data" -> return Route.STAY
            "javascript", "file", "content" -> return Route.BLOCK
            "http", "https" -> Unit
            else -> return Route.EXTERNAL
        }
        if (frame == Frame.SUBFRAME) return Route.STAY
        val https = scheme.equals("https", ignoreCase = true)
        if (isSupabaseAuthorize(scheme, path) || (https && host.equals("accounts.google.com", ignoreCase = true))) {
            return Route.SIGN_IN
        }
        return when (frame) {
            Frame.MAIN -> if (isAppPage(https, host, path) || (https && isPaymentHost(host))) Route.STAY else Route.EXTERNAL
            Frame.POPUP_NEW -> when {
                isAppPage(https, host, path) -> Route.APP
                https && isPaymentHost(host) -> Route.STAY
                else -> Route.EXTERNAL
            }
            // A payment popup may redirect through bank pages on any host until it closes itself.
            Frame.POPUP_TRUSTED -> when {
                isAppPage(https, host, path) -> Route.APP
                https && !isAppHost(host) -> Route.STAY
                else -> Route.EXTERNAL
            }
            Frame.SUBFRAME -> Route.STAY
        }
    }

    /** Decoded value of the first [name] query parameter, or null. */
    fun queryParam(url: String, name: String): String? {
        val query = url.substringBefore('#').substringAfter('?', "")
        if (query.isEmpty()) return null
        for (pair in query.split('&')) {
            val key = pair.substringBefore('=')
            if (decode(key) == name) return decode(pair.substringAfter('=', ""))
        }
        return null
    }

    /** Replaces (or adds) `redirect_to`, keeping every other parameter byte-for-byte. */
    fun withRedirect(url: String, redirect: String): String {
        val fragment = url.substringAfter('#', "").let { if (it.isEmpty() && !url.contains('#')) "" else "#$it" }
        val base = url.substringBefore('#')
        val path = base.substringBefore('?')
        val params = base.substringAfter('?', "").split('&')
            .filter { it.isNotEmpty() && decode(it.substringBefore('=')) != "redirect_to" }
        return "$path?" + (params + "redirect_to=${URLEncoder.encode(redirect, "UTF-8")}").joinToString("&") + fragment
    }

    /** The page sign-in should return to, only if it is a RightOffers https page. */
    fun appReturnUrl(candidate: String?): String? {
        if (candidate.isNullOrBlank()) return null
        val uri = try { URI(candidate) } catch (_: Exception) { return null }
        return candidate.takeIf { uri.scheme.equals("https", ignoreCase = true) && isAppHost(uri.host) }
    }

    /** Firebase topic for a PIN code's postal district (first 3 digits), matching the server: 636001 -> area-636. */
    fun areaTopic(pincode: String) = "area-${pincode.take(3)}"

    /** Decoded parameters from the app callback's query and #fragment (query wins, as in supabase-js). */
    fun callbackParams(encodedQuery: String?, encodedFragment: String?): Map<String, String> {
        val result = linkedMapOf<String, String>()
        for (part in listOf(encodedFragment, encodedQuery)) {
            for (pair in part.orEmpty().split('&')) {
                if (pair.isEmpty()) continue
                result[decode(pair.substringBefore('='))] = decode(pair.substringAfter('=', ""))
            }
        }
        return result
    }

    /**
     * The page to load after Google sign-in: the page that started it (keeping its own query, e.g. ?view=business),
     * a one-off [SIGN_IN_MARKER] so it is always a fresh page load, then the code/tokens Supabase returned.
     * supabase-js only reads those when the page loads; a change to just the #fragment would not reload it.
     */
    fun callbackTarget(returnUrl: String, currentUrl: String?, nonce: String, encodedQuery: String?, encodedFragment: String?): String {
        val returnPage = returnUrl.substringBefore('#')
        val path = returnPage.substringBefore('?')
        val current = currentUrl?.substringBefore('#')
        val pageQuery = if (current != null && current.substringBefore('?') == path) current.substringAfter('?', "") else returnPage.substringAfter('?', "")
        val params = pageQuery.split('&').filter { it.isNotEmpty() && decode(it.substringBefore('=')) != SIGN_IN_MARKER }.toMutableList()
        params += "$SIGN_IN_MARKER=${URLEncoder.encode(nonce, "UTF-8")}"
        if (!encodedQuery.isNullOrEmpty()) params += encodedQuery
        val fragment = encodedFragment?.takeIf { it.isNotEmpty() } ?: returnUrl.substringAfter('#', "")
        return "$path?" + params.joinToString("&") + (if (fragment.isEmpty()) "" else "#$fragment")
    }

    const val SIGN_IN_MARKER = "ro_signin"

    /** MIME types for an `<input accept>` list; empty means "any file". */
    fun mimeTypes(accept: Array<String>?): List<String> {
        val types = accept.orEmpty().flatMap { it.split(',') }.map { it.trim().lowercase(Locale.ROOT) }.filter { it.isNotEmpty() }
        if (types.isEmpty()) return emptyList()
        val mapped = types.map { if (it.startsWith('.')) EXTENSION_MIME[it.drop(1)] else it.takeIf { type -> '/' in type } }
        return if (mapped.any { it == null }) emptyList() else mapped.filterNotNull().distinct()
    }

    private val EXTENSION_MIME = mapOf(
        "pdf" to "application/pdf", "png" to "image/png", "jpg" to "image/jpeg", "jpeg" to "image/jpeg",
        "webp" to "image/webp", "gif" to "image/gif", "csv" to "text/csv", "txt" to "text/plain",
    )

    fun safeFileName(raw: String?): String {
        val cleaned = raw.orEmpty().substringAfterLast('/').substringAfterLast('\\')
            .filter { it >= ' ' && it !in "<>:\"|?*" }.trim().trimStart('.')
        if (cleaned.isEmpty()) return "download"
        if (cleaned.length <= 120) return cleaned
        val ext = cleaned.substringAfterLast('.', "").take(10)
        return if (ext.isEmpty()) cleaned.take(120) else cleaned.substringBeforeLast('.').take(100) + "." + ext
    }

    fun baseMime(mime: String?): String =
        mime?.substringBefore(';')?.trim()?.lowercase(Locale.ROOT)?.takeIf { '/' in it } ?: "application/octet-stream"

    /** Parses CSS `#rgb`, `#rrggbb`, `#rrggbbaa`, `rgb()` and `rgba()` into an opaque ARGB int; null if unusable. */
    fun parseCssColor(value: String?): Int? {
        val v = value?.trim()?.lowercase(Locale.ROOT) ?: return null
        try {
            if (v.startsWith('#')) {
                val hex = v.drop(1)
                val full = when (hex.length) {
                    3 -> hex.map { "$it$it" }.joinToString("")
                    6 -> hex
                    8 -> if (hex.takeLast(2) == "00") return null else hex.take(6)
                    else -> return null
                }
                return (0xFF000000 or full.toLong(16)).toInt()
            }
            val match = Regex("""rgba?\(([^)]*)\)""").matchEntire(v) ?: return null
            val parts = match.groupValues[1].split(',', ' ', '/').filter { it.isNotBlank() }
            if (parts.size < 3) return null
            if (parts.size >= 4) {
                val alpha = parts[3].let { if (it.endsWith('%')) it.dropLast(1).toFloat() / 100 else it.toFloat() }
                if (alpha < 0.5f) return null
            }
            val (r, g, b) = parts.take(3).map { it.toFloat().toInt().coerceIn(0, 255) }
            return (0xFF shl 24) or (r shl 16) or (g shl 8) or b
        } catch (_: NumberFormatException) {
            return null
        }
    }

    fun isLight(color: Int): Boolean {
        val r = (color shr 16) and 0xFF
        val g = (color shr 8) and 0xFF
        val b = color and 0xFF
        return (0.299 * r + 0.587 * g + 0.114 * b) > 150
    }

    private fun decode(value: String) = try { URLDecoder.decode(value, "UTF-8") } catch (_: IllegalArgumentException) { value }
}
