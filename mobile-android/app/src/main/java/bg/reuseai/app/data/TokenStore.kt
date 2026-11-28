package bg.reuseai.app.data

import android.content.Context
import android.content.SharedPreferences
import androidx.security.crypto.EncryptedSharedPreferences
import androidx.security.crypto.MasterKey
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.File

private const val PREFS = "reuse_ai_secure_session"
private const val TOKEN = "jwt"

/**
 * JWT токенът се пази криптиран: ключът (MasterKey, AES-256-GCM) стои в Android Keystore и не напуска устройството.
 * Профил и имейл не се кешират на диска. Старият некриптиран DataStore файл се изтрива.
 */
class TokenStore(private val context: Context) {

    private val prefs: SharedPreferences by lazy {
        File(context.filesDir, "datastore/reuse_ai_session.preferences_pb").delete() // наследеният чист токен
        try {
            open()
        } catch (_: Exception) { // повреден ключ/файл (напр. след възстановяване): започваме начисто -> нов вход
            context.deleteSharedPreferences(PREFS)
            open()
        }
    }

    private fun open(): SharedPreferences = EncryptedSharedPreferences.create(
        context,
        PREFS,
        MasterKey.Builder(context).setKeyScheme(MasterKey.KeyScheme.AES256_GCM).build(),
        EncryptedSharedPreferences.PrefKeyEncryptionScheme.AES256_SIV,
        EncryptedSharedPreferences.PrefValueEncryptionScheme.AES256_GCM,
    )

    suspend fun load(): String? = withContext(Dispatchers.IO) { runCatching { prefs.getString(TOKEN, null) }.getOrNull() }

    suspend fun save(token: String) = withContext(Dispatchers.IO) {
        prefs.edit().putString(TOKEN, token).commit()
        Unit
    }

    suspend fun clear() = withContext(Dispatchers.IO) {
        prefs.edit().remove(TOKEN).commit()
        Unit
    }
}
