package bg.reuseai.app.data

import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Protocol
import okhttp3.Request
import okhttp3.ResponseBody.Companion.toResponseBody
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import retrofit2.HttpException
import retrofit2.Response
import java.io.IOException
import java.net.SocketTimeoutException

class NetworkAndImageTest {
    private fun httpError(code: Int, body: String, retryAfter: String? = null): ApiException {
        val raw = okhttp3.Response.Builder()
            .request(Request.Builder().url("http://localhost/").build())
            .protocol(Protocol.HTTP_1_1).code(code).message("x")
        retryAfter?.let { raw.header("Retry-After", it) }
        return Net.toApiException(HttpException(Response.error<Any>(body.toResponseBody("application/json".toMediaType()), raw.build())))
    }

    @Test
    fun timeoutsAreExplicitAndBounded() {
        val client: OkHttpClient = Net.client
        assertEquals(60_000, client.connectTimeoutMillis)
        assertEquals(60_000, client.readTimeoutMillis)
        assertEquals(60_000, client.writeTimeoutMillis)
        assertEquals(150_000, client.callTimeoutMillis)
    }

    @Test
    fun timeoutAndOfflineHaveDifferentFriendlyMessages() {
        val timeout = Net.toApiException(SocketTimeoutException("read timed out"))
        val offline = Net.toApiException(IOException("ECONNREFUSED 10.0.2.2"))
        assertTrue(timeout.message.contains("навреме"))
        assertTrue(offline.message.contains("Няма връзка"))
        assertFalse(offline.message.contains("ECONNREFUSED"))
    }

    @Test
    fun rateLimitShowsWaitTime() {
        val error = httpError(429, """{"detail":"Твърде много заявки."}""", "90")
        assertEquals(429, error.code)
        assertEquals("Твърде много заявки. (опитай след 90 сек.)", error.message)
        assertEquals("5 мин.", Net.waitText(300))
        assertEquals("3 часа", Net.waitText(11_000))
    }

    @Test
    fun serverDetailAndAiFlagAreParsed() {
        val ai = httpError(503, """{"detail":{"ai_configured":false,"message":"Няма ключ"}}""")
        assertTrue(ai.aiNotConfigured)
        assertEquals("Няма ключ", ai.message)
        assertEquals("Грешка 502", httpError(502, "<html>bad gateway</html>").message)
    }

    @Test
    fun paginationEnvelopeParses() {
        val page = Net.json.decodeFromString(
            PageDto.serializer(CommentDto.serializer()),
            """{"items":[{"id":"1","author_name":"А","body":"б"}],"total":21,"page":1,"limit":20,"pages":2,"has_next":true}""",
        )
        assertEquals(21, page.total)
        assertTrue(page.hasNext)
        assertEquals("1", page.items.single().id)
    }

    @Test
    fun appendingPagesRemovesDuplicates() {
        assertEquals(listOf("a", "b", "c"), appendPage(listOf("a", "b"), listOf("b", "c")) { it })
    }

    @Test
    fun loginStepParsesBothShapes() {
        val code = Net.json.decodeFromString(AuthStepDto.serializer(),
            """{"requires_verification":true,"email":"a@b.bg","resend_after_seconds":60}""")
        assertTrue(code.requiresVerification)
        assertEquals(null, code.accessToken)
        val token = Net.json.decodeFromString(AuthStepDto.serializer(),
            """{"access_token":"t","role":"admin","profile":{"user_id":"1","email":"a@b.bg","role":"admin","display_name":"А"}}""")
        assertFalse(token.requiresVerification)
        assertEquals("t", token.accessToken)
        assertEquals("", token.profile?.city)
    }

    @Test
    fun deleteRequestSendsOnlyTheChosenProof() {
        assertEquals("""{"password":"p"}""", Net.json.encodeToString(DeleteAccountRequest.serializer(), DeleteAccountRequest(password = "p")))
        assertEquals("""{"code":"123456"}""", Net.json.encodeToString(DeleteAccountRequest.serializer(), DeleteAccountRequest(code = "123456")))
    }

    @Test
    fun sharedPoliciesAreCompleteAndNameTheSupportAddress() {
        val policies = Policies.parse(java.io.File("../../website/src/content/policies.json").readText())
        assertEquals(SUPPORT_EMAIL, policies.contact)
        for (id in listOf("privacy", "terms", "refund", "cookies", "delete_data")) {
            val document = policies.document(id)
            assertTrue(id, document != null && document.sections.isNotEmpty())
        }
        assertEquals("100% Безплатно · Без скрити такси", policies.document("refund")?.summary)
    }

    @Test
    fun resendCountdownRoundsUpAndNeverGoesNegative() {
        assertEquals(60, secondsLeft(60_000, 0))
        assertEquals(1, secondsLeft(1_000, 999))
        assertEquals(0, secondsLeft(1_000, 5_000))
    }

    @Test
    fun photosAreDownscaledNeverUpscaled() {
        assertEquals(1280 to 960, ImageUtils.targetSize(4000, 3000))
        assertEquals(960 to 1280, ImageUtils.targetSize(3000, 4000))
        assertEquals(640 to 480, ImageUtils.targetSize(640, 480))
        assertEquals(1, ImageUtils.sampleSize(1000, 800))
        assertEquals(2, ImageUtils.sampleSize(4000, 3000))
        assertEquals(4, ImageUtils.sampleSize(8000, 6000))
    }
}
