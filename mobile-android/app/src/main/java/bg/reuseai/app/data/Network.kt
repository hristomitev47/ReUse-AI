package bg.reuseai.app.data

import bg.reuseai.app.BuildConfig
import com.jakewharton.retrofit2.converter.kotlinx.serialization.asConverterFactory
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.jsonObject
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.OkHttpClient
import okhttp3.logging.HttpLoggingInterceptor
import retrofit2.HttpException
import retrofit2.Retrofit
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.Multipart
import retrofit2.http.POST
import retrofit2.http.PUT
import retrofit2.http.Part
import retrofit2.http.Path
import retrofit2.http.Query
import java.io.IOException
import java.util.concurrent.TimeUnit

interface ApiService {
    @POST("api/auth/register") suspend fun register(@Body body: RegisterRequest): TokenDto
    @POST("api/auth/login") suspend fun login(@Body body: LoginRequest): TokenDto
    @GET("api/auth/me") suspend fun me(): ProfileDto

    @Multipart
    @POST("api/scans/analyze") suspend fun analyze(@Part file: MultipartBody.Part): ScanDto
    @GET("api/scans/my") suspend fun myScans(): List<ScanDto>

    @GET("api/hub/posts") suspend fun posts(@Query("category") category: String?, @Query("q") q: String?): List<PostDto>
    @POST("api/hub/posts") suspend fun createPost(@Body body: PostCreate): PostDto
    @POST("api/hub/posts/{id}/like") suspend fun like(@Path("id") id: String): LikeDto
    @GET("api/hub/posts/{id}/comments") suspend fun comments(@Path("id") id: String): List<CommentDto>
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

    private val client = OkHttpClient.Builder()
        .connectTimeout(15, TimeUnit.SECONDS)
        .readTimeout(120, TimeUnit.SECONDS) // AI анализът може да отнеме време
        .writeTimeout(60, TimeUnit.SECONDS)
        .addInterceptor { chain ->
            val t = token
            val req = if (t != null) chain.request().newBuilder().header("Authorization", "Bearer $t").build() else chain.request()
            chain.proceed(req)
        }
        .apply {
            if (BuildConfig.DEBUG) addInterceptor(HttpLoggingInterceptor().apply { level = HttpLoggingInterceptor.Level.BASIC })
        }
        .build()

    val api: ApiService = Retrofit.Builder()
        .baseUrl(BuildConfig.BASE_URL)
        .client(client)
        .addConverterFactory(json.asConverterFactory("application/json".toMediaType()))
        .build()
        .create(ApiService::class.java)

    fun absoluteUrl(path: String?): String? = path?.let { BuildConfig.BASE_URL.trimEnd('/') + it }

    /** Превръща всяко изключение в ApiException със смислено съобщение. */
    fun toApiException(e: Throwable): ApiException = when (e) {
        is ApiException -> e
        is HttpException -> parseHttp(e)
        is IOException -> ApiException(0, "Няма връзка със сървъра. Провери дали бекендът работи (start-backend.bat) и опитай пак.")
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
        return ApiException(e.code(), msg, ai)
    }
}
