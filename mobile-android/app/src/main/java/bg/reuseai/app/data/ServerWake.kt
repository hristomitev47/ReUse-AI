package bg.reuseai.app.data

import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

/**
 * Безплатният Render "заспива" след около 15 минути без заявки и първата след това чака до около минута.
 * waiting е true, докато чакаме отговор от сървър, който може да спи: при първата заявка и след дълга пауза.
 * Обикновена бавна заявка (напр. AI анализ) към буден сървър не показва бележката.
 */
class ServerWake(private val now: () -> Long, private val sleepAfterMillis: Long = 10 * 60_000L) {
    private var lastAnswer: Long? = null
    private var pending = 0
    private val state = MutableStateFlow(false)
    val waiting: StateFlow<Boolean> = state.asStateFlow()

    @Synchronized
    fun requestStarted() {
        pending++
        val last = lastAnswer
        if (last == null || now() - last >= sleepAfterMillis) state.value = true
    }

    /** answered = получен е HTTP отговор (какъвто и да е код). */
    @Synchronized
    fun requestFinished(answered: Boolean) {
        pending--
        if (answered) lastAnswer = now()
        if (answered || pending == 0) state.value = false
    }
}
