package com.rightoffers.app

import com.rightoffers.app.WebPolicy.Frame
import com.rightoffers.app.WebPolicy.Route
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class WebPolicyTest {
    private fun main(scheme: String, host: String? = null, path: String? = "/") = WebPolicy.route(scheme, host, path, Frame.MAIN)

    @Test
    fun rightOffersAndCheckoutStayInApp() {
        assertEquals(Route.STAY, main("https", "rightoffers.in"))
        assertEquals(Route.STAY, main("https", "WWW.RightOffers.in"))
        assertEquals(Route.STAY, main("https", "api.razorpay.com"))
    }

    @Test
    fun onlyRightOffersPagesStayInTheApp() {
        for (path in listOf("/", "", null, "/pages/offers.html", "/o/abc", "/s/shop1", "/m/shop1", "/v/0f8c2d6e-1b2a-4c3d-9e8f-123456789abc", "/pages/privacy.html",
            "/pages/terms.html", "/pages/refunds.html", "/pages/delete-account.html", "/api/v1/offers/menu/x.pdf")) {
            assertEquals(path.toString(), Route.STAY, main("https", "rightoffers.in", path))
        }
        for (path in listOf("/pages/marketplace.html", "/pages/workers.html", "/pages/thirumanam.html", "/pages/auth.html")) {
            assertEquals(path, Route.EXTERNAL, main("https", "rightoffers.in", path))
            assertEquals(path, Route.EXTERNAL, WebPolicy.route("https", "rightoffers.in", path, Frame.POPUP_NEW))
        }
        assertEquals(Route.EXTERNAL, main("https", "rightoffers.in", "/o/../pages/marketplace.html"))
    }

    @Test
    fun lookalikeAndOtherSitesOpenOutside() {
        for (host in listOf("evil.rightoffers.in", "rightoffers.in.evil.com", "rightconnect.app", "wa.me", "maps.google.com")) {
            assertEquals(host, Route.EXTERNAL, main("https", host))
        }
        assertEquals(Route.EXTERNAL, main("http", "rightoffers.in"))
        assertEquals(Route.EXTERNAL, main("https", "razorpay.com.evil.com"))
    }

    @Test
    fun appSchemesOpenTheRightApp() {
        for (scheme in listOf("tel", "mailto", "sms", "whatsapp", "geo", "upi", "market", "tez", "phonepe", "paytmmp")) {
            assertEquals(scheme, Route.EXTERNAL, main(scheme, null, null))
        }
        assertEquals(Route.INTENT, main("intent", "pay"))
    }

    @Test
    fun dangerousSchemesAreBlocked() {
        for (scheme in listOf("javascript", "file", "content", "")) assertEquals(scheme, Route.BLOCK, main(scheme))
        assertEquals(Route.BLOCK, WebPolicy.route(null, null, null, Frame.MAIN))
        assertEquals(Route.STAY, main("blob"))
        assertEquals(Route.STAY, main("about"))
    }

    @Test
    fun googleSignInLeavesTheWebView() {
        assertEquals(Route.SIGN_IN, main("https", "abcd.supabase.co", "/auth/v1/authorize"))
        assertEquals(Route.SIGN_IN, main("https", "auth.example.com", "/auth/v1/authorize"))
        assertEquals(Route.SIGN_IN, main("https", "accounts.google.com", "/o/oauth2/auth"))
        assertEquals(Route.EXTERNAL, main("https", "abcd.supabase.co", "/auth/v1/callback"))
    }

    @Test
    fun framesLoadWebButNotOtherApps() {
        assertEquals(Route.STAY, WebPolicy.route("https", "www.youtube.com", "/embed/x", Frame.SUBFRAME))
        assertEquals(Route.EXTERNAL, WebPolicy.route("upi", "pay", null, Frame.SUBFRAME))
        assertEquals(Route.INTENT, WebPolicy.route("intent", "pay", null, Frame.SUBFRAME))
    }

    @Test
    fun checkoutFrameCanOpenUpiAppsWithoutATap() {
        for (scheme in listOf("upi", "intent", "tez", "phonepe", "paytmmp", "UPI")) assertTrue(scheme, WebPolicy.frameMayOpenApp(scheme, false))
        for (scheme in listOf("tel", "mailto", "market", "whatsapp", null)) assertFalse(scheme.toString(), WebPolicy.frameMayOpenApp(scheme, false))
        assertTrue(WebPolicy.frameMayOpenApp("tel", true))
    }

    @Test
    fun popupsSplitPaymentFromSharing() {
        assertEquals(Route.STAY, WebPolicy.route("https", "api.razorpay.com", "/", Frame.POPUP_NEW))
        assertEquals(Route.EXTERNAL, WebPolicy.route("https", "wa.me", "/", Frame.POPUP_NEW))
        assertEquals(Route.APP, WebPolicy.route("https", "rightoffers.in", "/o/x", Frame.POPUP_NEW))
        assertEquals(Route.STAY, WebPolicy.route("https", "netbanking.examplebank.com", "/", Frame.POPUP_TRUSTED))
        assertEquals(Route.APP, WebPolicy.route("https", "rightoffers.in", "/", Frame.POPUP_TRUSTED))
        assertEquals(Route.EXTERNAL, WebPolicy.route("upi", "pay", null, Frame.POPUP_TRUSTED))
    }

    @Test
    fun redirectIsReplacedWithoutTouchingOtherParameters() {
        val url = "https://x.supabase.co/auth/v1/authorize?provider=google&redirect_to=https%3A%2F%2Frightoffers.in%2F" +
            "&code_challenge=a-b_c&scopes=email+profile#frag"
        val rewritten = WebPolicy.withRedirect(url, "in.rightoffers.app://auth-callback")
        assertEquals(
            "https://x.supabase.co/auth/v1/authorize?provider=google&code_challenge=a-b_c&scopes=email+profile" +
                "&redirect_to=in.rightoffers.app%3A%2F%2Fauth-callback#frag",
            rewritten,
        )
        assertEquals("in.rightoffers.app://auth-callback", WebPolicy.queryParam(rewritten, "redirect_to"))
        assertEquals("https://rightoffers.in/", WebPolicy.queryParam(url, "redirect_to"))
        assertEquals("email profile", WebPolicy.queryParam(url, "scopes"))
        assertEquals(
            "https://a/authorize?redirect_to=in.rightoffers.app%3A%2F%2Fauth-callback",
            WebPolicy.withRedirect("https://a/authorize", "in.rightoffers.app://auth-callback"),
        )
    }

    @Test
    fun signInOnlyReturnsToRightOffersPages() {
        assertEquals("https://rightoffers.in/pages/offers.html", WebPolicy.appReturnUrl("https://rightoffers.in/pages/offers.html"))
        assertNull(WebPolicy.appReturnUrl("https://evil.example/"))
        assertNull(WebPolicy.appReturnUrl("http://rightoffers.in/"))
        assertNull(WebPolicy.appReturnUrl("not a url"))
        assertNull(WebPolicy.appReturnUrl(null))
    }

    @Test
    fun callbackCarriesSessionBackToThePage() {
        assertEquals(
            "https://rightoffers.in/?ro_signin=1&code=abc",
            WebPolicy.callbackTarget("https://rightoffers.in/", null, "1", "code=abc", null),
        )
        assertEquals(
            "https://rightoffers.in/?ro_signin=1#access_token=t&refresh_token=r",
            WebPolicy.callbackTarget("https://rightoffers.in/", "https://rightoffers.in/", "1", null, "access_token=t&refresh_token=r"),
        )
        assertEquals(
            "https://rightoffers.in/p?x=1&ro_signin=1&code=abc#keep",
            WebPolicy.callbackTarget("https://rightoffers.in/p?x=1#keep", null, "1", "code=abc", ""),
        )
    }

    @Test
    fun signInReturnsToTheSameViewAsAFreshPage() {
        // Keeps the open page's own query; replaces an old marker so the URL always changes and the page reloads.
        assertEquals(
            "https://rightoffers.in/?view=business&ro_signin=2#access_token=t",
            WebPolicy.callbackTarget("https://rightoffers.in/", "https://rightoffers.in/?view=business&ro_signin=1#x", "2", null, "access_token=t"),
        )
        // A different open page does not lend its query.
        assertEquals(
            "https://rightoffers.in/?ro_signin=2#access_token=t",
            WebPolicy.callbackTarget("https://rightoffers.in/", "https://rightoffers.in/pages/terms.html?a=1", "2", null, "access_token=t"),
        )
    }

    @Test
    fun callbackParamsReadErrorsAndTokens() {
        val error = WebPolicy.callbackParams(null, "error=access_denied&error_description=Unable+to+exchange%20code")
        assertEquals("Unable to exchange code", error["error_description"])
        assertEquals("t", WebPolicy.callbackParams(null, "access_token=t&refresh_token=r")["access_token"])
        assertEquals("q", WebPolicy.callbackParams("code=q", "code=f")["code"])
        assertTrue(WebPolicy.callbackParams(null, null).isEmpty())
    }

    @Test
    fun notificationTopicIsThePostalDistrict() {
        // Must match backend/app/features/notifications/rules.py area_topic().
        assertEquals("area-636", WebPolicy.areaTopic("636001"))
        assertEquals("area-600", WebPolicy.areaTopic("600042"))
    }

    @Test
    fun acceptListsBecomeMimeTypes() {
        assertEquals(listOf("image/*"), WebPolicy.mimeTypes(arrayOf("image/*")))
        assertEquals(listOf("application/pdf"), WebPolicy.mimeTypes(arrayOf("application/pdf")))
        assertEquals(listOf("image/png", "image/jpeg"), WebPolicy.mimeTypes(arrayOf(".png, .jpg,.jpeg")))
        assertEquals(emptyList<String>(), WebPolicy.mimeTypes(arrayOf("")))
        assertEquals(emptyList<String>(), WebPolicy.mimeTypes(arrayOf(".heic")))
        assertEquals(emptyList<String>(), WebPolicy.mimeTypes(null))
    }

    @Test
    fun fileNamesAreSafe() {
        assertEquals("shop-poster.png", WebPolicy.safeFileName("shop-poster.png"))
        assertEquals("passwd", WebPolicy.safeFileName("../../etc/passwd"))
        assertEquals("download", WebPolicy.safeFileName("..."))
        assertEquals("download", WebPolicy.safeFileName(null))
        assertEquals("ab.csv", WebPolicy.safeFileName("a\u0000b.csv"))
        val long = WebPolicy.safeFileName("x".repeat(300) + ".pdf")
        assertTrue(long.length <= 120 && long.endsWith(".pdf"))
        assertEquals("text/csv", WebPolicy.baseMime("text/csv;charset=utf-8"))
        assertEquals("application/octet-stream", WebPolicy.baseMime(""))
    }

    @Test
    fun cssColorsParse() {
        assertEquals(0xFF0B1430.toInt(), WebPolicy.parseCssColor("#0b1430"))
        assertEquals(0xFFFFFFFF.toInt(), WebPolicy.parseCssColor("#fff"))
        assertEquals(0xFFF5F6FA.toInt(), WebPolicy.parseCssColor("rgb(245, 246, 250)"))
        assertEquals(0xFF07070C.toInt(), WebPolicy.parseCssColor("rgba(7, 7, 12, 1)"))
        assertNull(WebPolicy.parseCssColor("rgba(0, 0, 0, 0)"))
        assertNull(WebPolicy.parseCssColor("#00000000"))
        assertNull(WebPolicy.parseCssColor("navy"))
        assertNull(WebPolicy.parseCssColor(""))
        assertTrue(WebPolicy.isLight(0xFFF5F6FA.toInt()))
        assertFalse(WebPolicy.isLight(0xFF0B1430.toInt()))
    }
}
