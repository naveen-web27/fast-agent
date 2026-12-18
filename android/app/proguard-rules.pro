# The page bridge receives messages through androidx.webkit's WebMessageListener; keep its callback intact.
-keep class * implements androidx.webkit.WebViewCompat$WebMessageListener { *; }
