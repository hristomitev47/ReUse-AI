package bg.reuseai.app.data

import android.content.Context
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import kotlinx.coroutines.flow.first

private val Context.dataStore by preferencesDataStore(name = "reuse_ai_session")

/** Пази JWT токена локално (DataStore). */
class TokenStore(private val context: Context) {
    private val key = stringPreferencesKey("jwt")

    suspend fun load(): String? = context.dataStore.data.first()[key]

    suspend fun save(token: String) {
        context.dataStore.edit { it[key] = token }
    }

    suspend fun clear() {
        context.dataStore.edit { it.remove(key) }
    }
}
