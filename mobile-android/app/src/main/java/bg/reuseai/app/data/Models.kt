package bg.reuseai.app.data

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/** Обвивка на страницирани списъци от API-то. */
@Serializable
data class PageDto<T>(
    val items: List<T> = emptyList(),
    val total: Int = 0,
    val page: Int = 1,
    val pages: Int = 0,
    @SerialName("has_next") val hasNext: Boolean = false,
)

/** Добавя следваща страница без дубликати (новите записи на сървъра изместват страниците). */
fun <T> appendPage(current: List<T>, next: List<T>, id: (T) -> String): List<T> = (current + next).distinctBy(id)

@Serializable
data class RegisterRequest(
    val email: String,
    val password: String,
    @SerialName("display_name") val displayName: String,
    val city: String,
    val tools: List<String>,
    @SerialName("email_marketing_opt_in") val emailMarketingOptIn: Boolean = false,
)

/** Отговор на register/login: или „изпратихме код“, или (само админ в локална разработка) директно токен. */
@Serializable
data class AuthStepDto(
    @SerialName("requires_verification") val requiresVerification: Boolean = false,
    val email: String? = null,
    @SerialName("resend_after_seconds") val resendAfterSeconds: Int = 60,
    @SerialName("access_token") val accessToken: String? = null,
    val role: String? = null,
    val profile: ProfileDto? = null,
)

@Serializable
data class VerifyRequest(val email: String, val code: String)

@Serializable
data class ResendRequest(val email: String, val purpose: String)

@Serializable
data class OptInRequest(@SerialName("opt_in") val optIn: Boolean)

@Serializable
data class OptInDto(@SerialName("email_marketing_opt_in") val emailMarketingOptIn: Boolean)

@Serializable
data class DeleteAccountRequest(val password: String? = null, val code: String? = null)

@Serializable
data class SentDto(val sent: Boolean = false)

@Serializable
data class DeletedDto(val deleted: Boolean = false)

@Serializable
data class LoginRequest(val email: String, val password: String)

@Serializable
data class ProfileDto(
    @SerialName("user_id") val userId: String,
    val email: String,
    val role: String,
    @SerialName("is_verified") val isVerified: Boolean = false,
    @SerialName("display_name") val displayName: String,
    val city: String = "",
    @SerialName("avatar_url") val avatarUrl: String? = null,
    @SerialName("email_verified") val emailVerified: Boolean = false,
    @SerialName("email_marketing_opt_in") val emailMarketingOptIn: Boolean = false,
    val tools: List<String> = emptyList(),
    val skills: List<String> = emptyList(),
    @SerialName("eco_level") val ecoLevel: Int = 1,
    @SerialName("eco_points") val ecoPoints: Int = 0,
    @SerialName("kg_saved") val kgSaved: Double = 0.0,
    @SerialName("co2_saved_kg") val co2SavedKg: Double = 0.0,
    @SerialName("eur_saved") val eurSaved: Double = 0.0,
    @SerialName("streak_days") val streakDays: Int = 0,
    @SerialName("scans_count") val scansCount: Int = 0,
    @SerialName("hub_posts_count") val hubPostsCount: Int = 0,
)

@Serializable
data class TokenDto(
    @SerialName("access_token") val accessToken: String,
    val role: String,
    val profile: ProfileDto,
)

@Serializable
data class ProfileUpdate(
    @SerialName("display_name") val displayName: String? = null,
    val city: String? = null,
    val tools: List<String>? = null,
)

@Serializable
data class SettingsDto(
    val theme: String = "warm_linen",
    @SerialName("auto_dark_in_evening") val autoDarkInEvening: Boolean = true,
    @SerialName("larger_text") val largerText: Boolean = false,
    @SerialName("notify_hub_activity") val notifyHubActivity: Boolean = true,
    @SerialName("notify_new_ideas") val notifyNewIdeas: Boolean = true,
    @SerialName("profile_public") val profilePublic: Boolean = true,
    @SerialName("show_city_in_posts") val showCityInPosts: Boolean = true,
)

@Serializable
data class StepDto(val n: Int = 0, val text: String = "", val tool: String? = null)

@Serializable
data class IdeaDto(
    val id: String,
    val kind: String,
    val title: String,
    val description: String? = null,
    val steps: List<StepDto> = emptyList(),
    @SerialName("required_tools") val requiredTools: List<String> = emptyList(),
    val difficulty: String = "easy",
    @SerialName("est_minutes") val estMinutes: Int? = null,
)

@Serializable
data class ScanDto(
    val id: String,
    val title: String,
    val category: String = "other",
    val materials: List<String> = emptyList(),
    val repairability: Int? = null,
    @SerialName("safety_flags") val safetyFlags: List<String> = emptyList(),
    @SerialName("disposal_tip") val disposalTip: String? = null,
    @SerialName("ai_summary") val aiSummary: String? = null,
    @SerialName("photo_url") val photoUrl: String? = null,
    @SerialName("created_at") val createdAt: String = "",
    val ideas: List<IdeaDto> = emptyList(),
)

@Serializable
data class PostCreate(
    @SerialName("ai_idea_id") val aiIdeaId: String,
    val caption: String? = null,
)

@Serializable
data class PostDto(
    val id: String,
    @SerialName("author_name") val authorName: String,
    @SerialName("author_city") val authorCity: String? = null,
    val caption: String? = null,
    val category: String = "other",
    val status: String = "approved",
    @SerialName("likes_count") val likesCount: Int = 0,
    @SerialName("comments_count") val commentsCount: Int = 0,
    @SerialName("liked_by_me") val likedByMe: Boolean = false,
    @SerialName("photo_url") val photoUrl: String? = null,
    val idea: IdeaDto,
    @SerialName("item_title") val itemTitle: String = "",
    @SerialName("created_at") val createdAt: String = "",
)

@Serializable
data class LikeDto(val liked: Boolean, @SerialName("likes_count") val likesCount: Int)

@Serializable
data class CommentCreate(val body: String)

@Serializable
data class CommentDto(
    val id: String,
    @SerialName("author_name") val authorName: String,
    val body: String,
    @SerialName("created_at") val createdAt: String = "",
)

val CATEGORY_LABELS = linkedMapOf(
    "furniture" to "Мебели",
    "electronics" to "Електроника",
    "textile" to "Текстил",
    "kitchenware" to "Кухня",
    "toys" to "Играчки",
    "tools" to "Инструменти",
    "other" to "Други",
)

val CITIES = listOf("София", "Пловдив", "Варна", "Бургас", "Стара Загора", "Русе", "Друг")
val TOOL_OPTIONS = listOf("Чук", "Отвертки", "Бормашина", "Шкурка", "Лепило", "Ножовка", "Ножица за плат", "Шевна машина", "Поялник", "Ролетка")
