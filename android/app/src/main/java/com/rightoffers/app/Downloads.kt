package com.rightoffers.app

import android.Manifest
import android.app.DownloadManager
import android.content.ContentValues
import android.content.pm.PackageManager
import android.media.MediaScannerConnection
import android.net.Uri
import android.os.Build
import android.os.Environment
import android.provider.MediaStore
import android.util.Base64
import android.webkit.CookieManager
import android.webkit.URLUtil
import android.webkit.WebView
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.content.ContextCompat
import org.json.JSONObject
import java.io.File
import java.io.IOException
import java.util.concurrent.Executors

/** Saves files the website creates (posters, QR cards, PDFs, CSVs) into Downloads/RightOffers. */
class Downloads(private val activity: ComponentActivity) {
    private val io = Executors.newSingleThreadExecutor()
    private var pending: (() -> Unit)? = null
    private val storagePermission = activity.registerForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        val job = pending
        pending = null
        if (granted) job?.invoke() else toast(activity.getString(R.string.storage_denied))
    }

    /** Called by the page bridge with a base64 file the page built in memory. */
    fun saveBase64(rawName: String?, rawMime: String?, base64: String?) {
        if (base64.isNullOrEmpty()) return toast(activity.getString(R.string.download_failed))
        if (base64.length > MAX_BASE64_CHARS) return toast(activity.getString(R.string.file_too_large))
        val name = WebPolicy.safeFileName(rawName)
        val mime = WebPolicy.baseMime(rawMime)
        withStorage {
            io.execute {
                val bytes = try { Base64.decode(base64, Base64.DEFAULT) } catch (_: IllegalArgumentException) { null }
                val saved = bytes != null && write(name, mime, bytes)
                activity.runOnUiThread {
                    toast(if (saved) activity.getString(R.string.saved_file, name) else activity.getString(R.string.download_failed))
                }
            }
        }
    }

    /** WebView DownloadListener: regular https files, plus blob:/data: links the bridge did not catch. */
    fun fromListener(view: WebView, url: String, contentDisposition: String?, mimeType: String?) {
        val name = URLUtil.guessFileName(url, contentDisposition, mimeType)
        when {
            url.startsWith("blob:") -> view.evaluateJavascript(
                "window.__rightOffersSave && window.__rightOffersSave(${JSONObject.quote(url)}, ${JSONObject.quote(name)})", null,
            )
            url.startsWith("data:") -> saveDataUrl(url, name)
            url.startsWith("https://") -> enqueue(view, url, name, mimeType)
        }
    }

    private fun saveDataUrl(url: String, name: String) {
        val header = url.substringBefore(',').removePrefix("data:")
        val payload = url.substringAfter(',', "")
        val base64 = if (header.endsWith(";base64")) payload else Base64.encodeToString(Uri.decode(payload).toByteArray(), Base64.NO_WRAP)
        saveBase64(name, header.substringBefore(';'), base64)
    }

    private fun enqueue(view: WebView, url: String, name: String, mimeType: String?) {
        val request = DownloadManager.Request(Uri.parse(url))
            .setMimeType(WebPolicy.baseMime(mimeType))
            .addRequestHeader("User-Agent", view.settings.userAgentString)
            .setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED)
            .setDestinationInExternalPublicDir(Environment.DIRECTORY_DOWNLOADS, "$FOLDER/$name")
        CookieManager.getInstance().getCookie(url)?.let { request.addRequestHeader("Cookie", it) }
        withStorage {
            val manager = activity.getSystemService(DownloadManager::class.java)
            try {
                manager.enqueue(request)
                toast(activity.getString(R.string.downloading))
            } catch (_: Exception) {
                toast(activity.getString(R.string.download_failed))
            }
        }
    }

    private fun withStorage(job: () -> Unit) {
        val legacy = Build.VERSION.SDK_INT < Build.VERSION_CODES.Q
        if (!legacy || ContextCompat.checkSelfPermission(activity, Manifest.permission.WRITE_EXTERNAL_STORAGE) == PackageManager.PERMISSION_GRANTED) {
            job()
        } else {
            pending = job
            storagePermission.launch(Manifest.permission.WRITE_EXTERNAL_STORAGE)
        }
    }

    private fun write(name: String, mime: String, bytes: ByteArray): Boolean =
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) writeMediaStore(name, mime, bytes) else writeLegacy(name, mime, bytes)

    private fun writeMediaStore(name: String, mime: String, bytes: ByteArray): Boolean {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.Q) return false
        val resolver = activity.contentResolver
        val values = ContentValues().apply {
            put(MediaStore.Downloads.DISPLAY_NAME, name)
            put(MediaStore.Downloads.MIME_TYPE, mime)
            put(MediaStore.Downloads.RELATIVE_PATH, "${Environment.DIRECTORY_DOWNLOADS}/$FOLDER")
            put(MediaStore.Downloads.IS_PENDING, 1)
        }
        val uri = resolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values) ?: return false
        return try {
            resolver.openOutputStream(uri)?.use { it.write(bytes) } ?: throw IOException("No output stream")
            resolver.update(uri, ContentValues().apply { put(MediaStore.Downloads.IS_PENDING, 0) }, null, null)
            true
        } catch (_: Exception) {
            resolver.delete(uri, null, null)
            false
        }
    }

    @Suppress("DEPRECATION")
    private fun writeLegacy(name: String, mime: String, bytes: ByteArray): Boolean = try {
        val dir = File(Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS), FOLDER).apply { mkdirs() }
        var file = File(dir, name)
        var copy = 1
        while (file.exists()) file = File(dir, "${name.substringBeforeLast('.')} (${copy++})" + name.substringAfterLast('.', "").let { if (it.isEmpty()) "" else ".$it" })
        file.writeBytes(bytes)
        MediaScannerConnection.scanFile(activity, arrayOf(file.path), arrayOf(mime), null)
        true
    } catch (_: Exception) {
        false
    }

    private fun toast(text: String) = Toast.makeText(activity, text, Toast.LENGTH_LONG).show()

    fun shutdown() = io.shutdown()

    private companion object {
        const val FOLDER = "RightOffers"
        const val MAX_BASE64_CHARS = 60 * 1024 * 1024
    }
}
