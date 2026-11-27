package bg.reuseai.app

import android.app.Application
import android.net.Uri
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import bg.reuseai.app.data.ApiException
import bg.reuseai.app.data.CommentCreate
import bg.reuseai.app.data.CommentDto
import bg.reuseai.app.data.ImageUtils
import bg.reuseai.app.data.LoginRequest
import bg.reuseai.app.data.Net
import bg.reuseai.app.data.PostCreate
import bg.reuseai.app.data.PostDto
import bg.reuseai.app.data.ProfileDto
import bg.reuseai.app.data.ProfileUpdate
import bg.reuseai.app.data.RegisterRequest
import bg.reuseai.app.data.ScanDto
import bg.reuseai.app.data.SettingsDto
import bg.reuseai.app.data.TokenDto
import bg.reuseai.app.data.TokenStore
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.RequestBody.Companion.toRequestBody
import java.util.Calendar

enum class Route { Home, Ideas, Hub, Profile, Settings }
enum class AuthScreen { Login, Register }

class AppViewModel(app: Application) : AndroidViewModel(app) {
    private val store = TokenStore(app)

    // --- сесия ---
    var booting by mutableStateOf(true); private set
    var profile by mutableStateOf<ProfileDto?>(null); private set
    var authScreen by mutableStateOf(AuthScreen.Login)
    var authBusy by mutableStateOf(false); private set
    var authError by mutableStateOf<String?>(null)

    // --- навигация ---
    var route by mutableStateOf(Route.Home)

    // --- настройки ---
    var settings by mutableStateOf(SettingsDto())
        private set

    val darkTheme: Boolean
        get() {
            if (profile == null) return false // екранът за вход винаги е светъл
            val hour = Calendar.getInstance().get(Calendar.HOUR_OF_DAY)
            return settings.theme == "dark_moss" || (settings.autoDarkInEvening && (hour >= 20 || hour < 6))
        }

    // --- сканиране ---
    var scans by mutableStateOf<List<ScanDto>>(emptyList()); private set
    var currentScan by mutableStateOf<ScanDto?>(null); private set
    var analyzing by mutableStateOf(false); private set
    var scanError by mutableStateOf<ApiException?>(null)
    var selectedIdeaId by mutableStateOf<String?>(null)
    var shareBusy by mutableStateOf(false); private set
    var shareMessage by mutableStateOf<String?>(null)

    // --- хъб ---
    var posts by mutableStateOf<List<PostDto>>(emptyList()); private set
    var hubLoading by mutableStateOf(false); private set
    var hubError by mutableStateOf<String?>(null); private set
    var hubCategory by mutableStateOf<String?>(null); private set
    var expandedPostId by mutableStateOf<String?>(null); private set
    var comments by mutableStateOf<List<CommentDto>>(emptyList()); private set
    var commentsLoading by mutableStateOf(false); private set

    // --- профил ---
    var profileBusy by mutableStateOf(false); private set
    var profileMessage by mutableStateOf<String?>(null)

    init {
        viewModelScope.launch {
            val saved = store.load()
            if (saved != null) {
                Net.token = saved
                call { Net.api.me() }.onSuccess {
                    profile = it
                    loadAll()
                }.onFailure {
                    if ((it as? ApiException)?.code == 401 || (it as? ApiException)?.code == 403) clearSession()
                    // при липса на връзка оставаме на екрана за вход с токена запазен
                }
            }
            booting = false
        }
    }

    private suspend fun <T> call(block: suspend () -> T): Result<T> = try {
        Result.success(block())
    } catch (e: CancellationException) {
        throw e
    } catch (e: Throwable) {
        val ex = Net.toApiException(e)
        if (ex.code == 401 && profile != null) logout()
        Result.failure(ex)
    }

    private fun msg(e: Throwable) = (e as? ApiException)?.message ?: "Неочаквана грешка."

    // ---------------- автентикация ----------------
    private suspend fun onToken(t: TokenDto) {
        Net.token = t.accessToken
        store.save(t.accessToken)
        profile = t.profile
        route = Route.Home
        authError = null
        loadAll()
    }

    fun login(email: String, password: String) {
        viewModelScope.launch {
            authBusy = true; authError = null
            call { Net.api.login(LoginRequest(email.trim(), password)) }
                .onSuccess { onToken(it) }.onFailure { authError = msg(it) }
            authBusy = false
        }
    }

    fun register(name: String, email: String, password: String, city: String, tools: List<String>) {
        viewModelScope.launch {
            authBusy = true; authError = null
            call { Net.api.register(RegisterRequest(email.trim(), password, name.trim(), city, tools)) }
                .onSuccess { onToken(it) }.onFailure { authError = msg(it) }
            authBusy = false
        }
    }

    private suspend fun clearSession() {
        Net.token = null
        store.clear()
        profile = null
    }

    fun logout() {
        viewModelScope.launch {
            clearSession()
            scans = emptyList(); currentScan = null; posts = emptyList(); expandedPostId = null
            settings = SettingsDto()
            authScreen = AuthScreen.Login
            route = Route.Home
        }
    }

    // ---------------- данни ----------------
    private fun loadAll() {
        loadScans(); loadHub(); loadSettings()
    }

    fun loadScans() {
        viewModelScope.launch { call { Net.api.myScans() }.onSuccess { scans = it } }
    }

    fun loadSettings() {
        viewModelScope.launch { call { Net.api.settings() }.onSuccess { settings = it } }
    }

    fun refreshProfile() {
        viewModelScope.launch { call { Net.api.profile() }.onSuccess { profile = it } }
    }

    fun loadHub() {
        viewModelScope.launch {
            hubLoading = true; hubError = null
            call { Net.api.posts(hubCategory, null) }.onSuccess { posts = it }.onFailure { hubError = msg(it) }
            hubLoading = false
        }
    }

    fun selectHubCategory(category: String?) {
        hubCategory = category
        expandedPostId = null
        loadHub()
    }

    fun toggleLike(post: PostDto) {
        viewModelScope.launch {
            call { Net.api.like(post.id) }.onSuccess { r ->
                posts = posts.map { if (it.id == post.id) it.copy(likedByMe = r.liked, likesCount = r.likesCount) else it }
            }
        }
    }

    fun toggleComments(post: PostDto) {
        if (expandedPostId == post.id) {
            expandedPostId = null
            return
        }
        expandedPostId = post.id
        comments = emptyList()
        viewModelScope.launch {
            commentsLoading = true
            call { Net.api.comments(post.id) }.onSuccess { comments = it }
            commentsLoading = false
        }
    }

    fun sendComment(postId: String, body: String, onDone: () -> Unit) {
        if (body.isBlank()) return
        viewModelScope.launch {
            call { Net.api.addComment(postId, CommentCreate(body.trim())) }.onSuccess { c ->
                comments = comments + c
                posts = posts.map { if (it.id == postId) it.copy(commentsCount = it.commentsCount + 1) else it }
                onDone()
            }.onFailure { hubError = msg(it) }
        }
    }

    // ---------------- сканиране ----------------
    fun analyze(uri: Uri) {
        viewModelScope.launch {
            analyzing = true; scanError = null; shareMessage = null
            val bytes = withContext(Dispatchers.IO) { runCatching { ImageUtils.toJpeg(getApplication(), uri) }.getOrNull() }
            if (bytes == null) {
                scanError = ApiException(-1, "Снимката не може да се прочете.")
                analyzing = false
                return@launch
            }
            val part = MultipartBody.Part.createFormData("file", "scan.jpg", bytes.toRequestBody("image/jpeg".toMediaType()))
            call { Net.api.analyze(part) }.onSuccess { scan ->
                currentScan = scan
                selectedIdeaId = scan.ideas.firstOrNull { it.kind == "upcycle" }?.id
                scans = listOf(scan) + scans
                route = Route.Ideas
                refreshProfile()
            }.onFailure { scanError = it as? ApiException ?: ApiException(-1, msg(it)) }
            analyzing = false
        }
    }

    fun openScan(scan: ScanDto) {
        currentScan = scan
        selectedIdeaId = scan.ideas.firstOrNull { it.kind == "upcycle" }?.id
        shareMessage = null
        route = Route.Ideas
    }

    fun sharePost(caption: String) {
        val id = selectedIdeaId ?: return
        viewModelScope.launch {
            shareBusy = true; shareMessage = null
            call { Net.api.createPost(PostCreate(id, caption.trim().ifEmpty { null })) }.onSuccess {
                shareMessage = "Споделено! Идеята чака одобрение от модератор."
                posts = listOf(it) + posts
                refreshProfile()
            }.onFailure { shareMessage = msg(it) }
            shareBusy = false
        }
    }

    // ---------------- профил и настройки ----------------
    fun saveProfile(update: ProfileUpdate) {
        viewModelScope.launch {
            profileBusy = true; profileMessage = null
            call { Net.api.updateProfile(update) }.onSuccess {
                profile = it
                profileMessage = "Профилът е запазен."
            }.onFailure { profileMessage = msg(it) }
            profileBusy = false
        }
    }

    fun updateSettings(new: SettingsDto) {
        val old = settings
        settings = new // веднага — за да се вижда промяната на темата
        viewModelScope.launch {
            call { Net.api.updateSettings(new) }.onSuccess { settings = it }.onFailure {
                settings = old
                profileMessage = msg(it)
            }
        }
    }
}
