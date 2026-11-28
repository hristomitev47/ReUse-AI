package bg.reuseai.app.data

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Matrix
import android.media.ExifInterface
import android.net.Uri
import java.io.ByteArrayOutputStream
import kotlin.math.max

object ImageUtils {
    const val MAX_SIDE = 1280
    private const val MAX_BYTES = 4 * 1024 * 1024 // под сървърния таван от 5 MB

    /** Степен на 2 за декодиране с по-малко памет (резултатът остава поне MAX_SIDE по дългата страна). */
    internal fun sampleSize(width: Int, height: Int): Int {
        var sample = 1
        while (max(width, height) / (sample * 2) >= MAX_SIDE) sample *= 2
        return sample
    }

    /** Размери след смаляване до MAX_SIDE; малките снимки не се уголемяват. */
    internal fun targetSize(width: Int, height: Int): Pair<Int, Int> {
        val longest = max(width, height)
        if (longest <= MAX_SIDE) return width to height
        val scale = MAX_SIDE.toFloat() / longest
        return max(1, (width * scale).toInt()) to max(1, (height * scale).toInt())
    }

    private fun rotationDegrees(context: Context, uri: Uri): Float =
        context.contentResolver.openInputStream(uri)?.use {
            when (ExifInterface(it).getAttributeInt(ExifInterface.TAG_ORIENTATION, ExifInterface.ORIENTATION_NORMAL)) {
                ExifInterface.ORIENTATION_ROTATE_90 -> 90f
                ExifInterface.ORIENTATION_ROTATE_180 -> 180f
                ExifInterface.ORIENTATION_ROTATE_270 -> 270f
                else -> 0f
            }
        } ?: 0f

    /**
     * Чете снимка от Uri, смалява я, изправя я според EXIF и я връща като JPEG.
     * Новото кодиране не пренася метаданни (вкл. GPS) — от телефона не излиза местоположение.
     */
    fun toJpeg(context: Context, uri: Uri): ByteArray? {
        val resolver = context.contentResolver
        val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        resolver.openInputStream(uri)?.use { BitmapFactory.decodeStream(it, null, bounds) } ?: Unit
        if (bounds.outWidth <= 0 || bounds.outHeight <= 0) return null
        val opts = BitmapFactory.Options().apply { inSampleSize = sampleSize(bounds.outWidth, bounds.outHeight) }
        var bmp = resolver.openInputStream(uri)?.use { BitmapFactory.decodeStream(it, null, opts) } ?: return null
        val (w, h) = targetSize(bmp.width, bmp.height)
        if (w != bmp.width || h != bmp.height) bmp = Bitmap.createScaledBitmap(bmp, w, h, true)
        val degrees = rotationDegrees(context, uri)
        if (degrees != 0f) {
            bmp = Bitmap.createBitmap(bmp, 0, 0, bmp.width, bmp.height, Matrix().apply { postRotate(degrees) }, true)
        }
        var quality = 82
        while (true) {
            val bytes = ByteArrayOutputStream().use { stream ->
                bmp.compress(Bitmap.CompressFormat.JPEG, quality, stream)
                stream.toByteArray()
            }
            if (bytes.size <= MAX_BYTES || quality <= 50) return bytes
            quality -= 10
        }
    }
}
