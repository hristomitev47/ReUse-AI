package bg.reuseai.app.data

import bg.reuseai.app.BuildConfig
import com.jakewharton.retrofit2.converter.kotlinx.serialization.asConverterFactory
import kotlinx.serialization.SerializationException
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.jsonObject
import okhttp3.HttpUrl.Companion.toHttpUrl
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.OkHttpClient
import okhttp3.logging.HttpLoggingInterceptor
import retrofit2.HttpException
import retrofit2.Retrofit
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.HTTP
import retrofit2.http.Header
import retrofit2.http.Multipart
import retrofit2.http.POST
import retrofit2.http.PUT
import retrofit2.http.Part
import retrofit2.http.Path
import retrofit2.http.Query
import java.io.IOException
import java.io.InterruptedIOException
import java.util.concurrent.TimeUnit

const val PAGE_SIZE = 20

interface ApiService {
    @POST("api/auth/register") suspend fun register(@Body body: RegisterRequest): AuthStepDto
    @POST("api/auth/login") suspend fun login(@Body body: LoginRequest): AuthStepDto
    @POST("api/auth/verify-register") suspend fun verifyRegister(@Body body: VerifyRequest): TokenDto
    @POST("api/auth/verify-login") suspend fun verifyLogin(@Body body: VerifyRequest): TokenDto
    @POST("api/auth/resend-code") suspend fun resendCode(@Body body: ResendRequest): AuthStepDto
    @POST("api/auth/unsubscribe") suspend fun setEmailOptIn(@Body body: OptInRequest): OptInDto
    @POST("api/profile/me/delete-code") suspend fun deleteCode(): SentDto
    @HTTP(method = "DELETE", path = "api/profile/me", hasBody = true)
    suspend fun deleteAccount(@Body body: DeleteAccountRequest): DeletedDto
    @GET("api/auth/me") suspend fun me(): ProfileDto
    @GET("api/public/config") suspend fun config(): ConfigDto

    @Multipart
    @POST("api/scans/analyze")
    suspend fun analyze(@Header("Idempotency-Key") key: String, @Part file: MultipartBody.Part): ScanDto
    @GET("api/scans/my") suspend fun myScans(@Query("page") page: Int, @Query("limit") limit: Int): PageDto<ScanDto>

    @GET("api/hub/posts")
    suspend fun posts(
        @Query("category") category: String?, @Query("q") q: String?,
        @Query("page") page: Int, @Query("limit") limit: Int,
    ): PageDto<PostDto>
    @POST("api/hub/posts") suspend fun createPost(@Header("Idempotency-Key") key: String, @Body body: PostCreate): PostDto
    @POST("api/hub/posts/{id}/like") suspend fun like(@Path("id") id: String): LikeDto
    @GET("api/hub/posts/{id}/comments")
    suspend fun comments(@Path("id") id: String, @Query("page") page: Int, @Query("limit") limit: Int): PageDto<CommentDto>
    @POST("api/hub/posts/{id}/comments") suspend fun addComment(@Path("id") id: String, @Body body: CommentCreate): CommentDto

    @GET("api/profile") suspend fun profile(): ProfileDto
    @PUT("api/profile") suspend fun updateProfile(@Body body: ProfileUpdate): ProfileDto
    @GET("api/settings") suspend fun settings(): SettingsDto
    @PUT("api/settings") suspend fun updateSettings(@Body body: SettingsDto): SettingsDto
}

/** Грешка от API-то с готово за показване българско съобщение. */
class ApiException(val code: Int, override val message: String, val aiNotConfigured: Boolean = false) : Exception(message)

object Net {
    /** JWT в паметта — запазва се в DataStore от TokenStore. */
    @Volatile var token: String? = null

    val json = Json { ignoreUnknownKeys = true; coerceInputValues = true; explicitNulls = false; encodeDefaults = true }

    /** За бележката "Свързване със сървъра…" (виж ServerWake). */
    val wake = ServerWake({ android.os.SystemClock.elapsedRealtime() })

    // Щедри таймаути: безплатният Render "спи" и първата заявка може да отнеме около минута.
    internal val client = OkHttpClient.Builder()
        .connectTimeout(75, TimeUnit.SECONDS)
        .readTimeout(75, TimeUnit.SECONDS)
        .writeTimeout(75, TimeUnit.SECONDS)
        .callTimeout(150, TimeUnit.SECONDS)
        .addInterceptor { chain ->
            val t = token
            val api = BuildConfig.API_BASE_URL.toHttpUrl()
            val ours = chain.request().url.host == api.host && chain.request().url.port == api.port
            val req = if (t != null && ours) chain.request().newBuilder().header("Authorization", "Bearer $t").build() else chain.request()
            if (!ours) return@addInterceptor chain.proceed(req)
            wake.requestStarted()
            var answered = false
            try {
                chain.proceed(req).also { answered = true }
            } finally {
                wake.requestFinished(answered)
            }
        }
        .apply {
            // BASIC: само метод и адрес — без заглавки (токен) и тела (пароли).
            if (BuildConfig.DEBUG) addInterceptor(HttpLoggingInterceptor().apply { level = HttpLoggingInterceptor.Level.BASIC })
        }
        .build()

    val api: ApiService = Retrofit.Builder()
        .baseUrl(BuildConfig.API_BASE_URL)
        .client(client)
        .addConverterFactory(json.asConverterFactory("application/json".toMediaType()))
        .build()
        .create(ApiService::class.java)

    fun absoluteUrl(path: String?): String? = path?.let { BuildConfig.API_BASE_URL.trimEnd('/') + it }

    /** Превръща всяко изключение в ApiException със смислено съобщение. */
    fun toApiException(e: Throwable): ApiException = when (e) {
        is ApiException -> e
        is HttpException -> parseHttp(e)
        is InterruptedIOException -> ApiException(0, "Сървърът не отговори навреме. Опитай пак.") // вкл. SocketTimeoutException
        is IOException -> ApiException(0, "Няма връзка със сървъра. Провери интернета и опитай пак след малко.")
        is SerializationException -> ApiException(-1, "Сървърът върна неразбираем отговор.")
        else -> ApiException(-1, "Възникна неочаквана грешка.")
    }

    private fun parseHttp(e: HttpException): ApiException {
        var msg = "Грешка ${e.code()}"
        var ai = false
        try {
            val root = json.parseToJsonElement(e.response()?.errorBody()?.string().orEmpty()).jsonObject
            when (val detail = root["detail"]) {
                is JsonPrimitive -> detail.contentOrNull?.let { msg = it }
                is JsonObject -> {
                    ai = detail["ai_configured"]?.let { (it as? JsonPrimitive)?.contentOrNull == "false" } ?: false
                    msg = (detail["message"] as? JsonPrimitive)?.contentOrNull ?: msg
                }
                is JsonArray, null -> {}
            }
            val errors = root["errors"] as? JsonArray
            if (errors != null && errors.isNotEmpty()) {
                msg = errors.joinToString("\n") { ((it as? JsonObject)?.get("message") as? JsonPrimitive)?.contentOrNull.orEmpty() }
            }
        } catch (_: Exception) { /* празно/не-JSON тяло */ }
        val retryAfter = e.response()?.headers()?.get("Retry-After")?.toIntOrNull()
        if (e.code() == 429 && retryAfter != null) msg += " (опитай след ${waitText(retryAfter)})"
        return ApiException(e.code(), msg, ai)
    }

    internal fun waitText(seconds: Int): String = when {
        seconds < 120 -> "$seconds сек."
        seconds < 7200 -> "${seconds / 60} мин."
        else -> "${seconds / 3600} часа"
    }
}
