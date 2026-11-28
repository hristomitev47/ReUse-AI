package bg.reuseai.app

import bg.reuseai.app.data.ServerWake
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class ServerWakeTest {
    private var time = 0L
    private val wake = ServerWake({ time }, sleepAfterMillis = 1_000)
    private val waiting get() = wake.waiting.value

    @Test
    fun firstRequestWaitsUntilTheServerAnswers() {
        assertFalse(waiting)
        wake.requestStarted()
        assertTrue(waiting)
        wake.requestFinished(answered = true)
        assertFalse(waiting)
    }

    @Test
    fun slowRequestToAnAwakeServerShowsNothingButALongPauseDoes() {
        wake.requestStarted()
        wake.requestFinished(answered = true)
        time += 999
        wake.requestStarted()
        assertFalse(waiting)
        wake.requestFinished(answered = true)
        time += 1_000
        wake.requestStarted()
        assertTrue(waiting)
    }

    @Test
    fun noteStaysWhileAnotherRequestIsStillWaitingAndGoesWhenAllFail() {
        wake.requestStarted()
        wake.requestStarted()
        wake.requestFinished(answered = false)
        assertTrue(waiting)
        wake.requestFinished(answered = false)
        assertFalse(waiting)
        wake.requestStarted()
        assertTrue(waiting) // никога не е отговорил
    }
}
