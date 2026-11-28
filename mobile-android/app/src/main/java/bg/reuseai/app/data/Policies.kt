package bg.reuseai.app.data

import android.content.Context
import kotlinx.serialization.Serializable

const val SUPPORT_EMAIL = "reuseai.project@gmail.com"

@Serializable
data class PolicySection(val heading: String, val body: List<String>)

@Serializable
data class PolicyDocument(val id: String, val title: String, val summary: String, val sections: List<PolicySection>)

/** Същият файл (website/src/content/policies.json), който показва и уебсайтът. */
@Serializable
data class Policies(val contact: String, val updated: String, val documents: List<PolicyDocument>) {
    fun document(id: String): PolicyDocument? = documents.firstOrNull { it.id == id }

    companion object {
        fun parse(text: String): Policies = Net.json.decodeFromString(serializer(), text)

        fun load(context: Context): Policies? = runCatching {
            parse(context.assets.open("policies.json").bufferedReader().use { it.readText() })
        }.getOrNull()
    }
}

/** Оставащи секунди (закръглени нагоре) до даден момент. */
fun secondsLeft(untilMillis: Long, nowMillis: Long): Int = ((untilMillis - nowMillis + 999) / 1000).coerceAtLeast(0).toInt()
