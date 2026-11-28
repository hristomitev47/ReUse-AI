package bg.reuseai.app

import android.app.Application
import android.net.Uri
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import bg.reuseai.app.data.ApiException
import bg.reuseai.app.data.AppConfig
import bg.reuseai.app.data.AuthStepDto
import bg.reuseai.app.data.DeleteAccountRequest
import bg.reuseai.app.data.OptInRequest
import bg.reuseai.app.data.ResendRequest
import bg.reuseai.app.data.VerifyRequest
import bg.reuseai.app.data.CommentCreate
import bg.reuseai.app.data.CommentDto
import bg.reuseai.app.data.ImageUtils
import bg.reuseai.app.data.LoginRequest
import bg.reuseai.app.data.Net
import bg.reuseai.app.data.PAGE_SIZE
import bg.reuseai.app.data.PostCreate
import bg.reuseai.app.data.PostDto
import bg.reuseai.app.data.ProfileDto
import bg.reuseai.app.data.ProfileUpdate
import bg.reuseai.app.data.RegisterRequest
import bg.reuseai.app.data.ScanDto
import bg.reuseai.app.data.SettingsDto
import bg.reuseai.app.data.TokenDto
import bg.reuseai.app.data.TokenStore
import bg.reuseai.app.data.appendPage
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.RequestBody.Companion.toRequestBody
import java.util.Calendar
import java.util.UUID

enum class Route { Home, Ideas, Hub, Profile, Settings }
enum class AuthScreen { Login, Register, Verify }

/** Чакащ код: purpose е "register" или "login". */
data class PendingCode(val email: String, val purpose: String, val resendAvailableAt: Long)

class AppViewModel(app: Application) : AndroidViewModel(app) {
    private val store = TokenStore(app)

    // --- сесия ---
    var booting by mutableStateOf(true); private set
    var bootError by mutableStateOf<String?>(null); private set
    var profile by mutableStateOf<ProfileDto?>(null); private set
    var authScreen by mutableStateOf(AuthScreen.Login)
    var authBusy by mutableStateOf(false); private set
    var authError by mutableStateOf<String?>(null)
    var authNotice by mutableStateOf<String?>(null); private set
    var pendingCode by mutableStateOf<PendingCode?>(null); private set

    // --- профил: имейли и изтриване ---
    var accountBusy by mutableStateOf(false); private set
    var accountMessage by mutableStateOf<String?>(null); private set
    var deleteError by mutableStateOf<String?>(null); private set
    var deleteCodeSent by mutableStateOf(false); private set

    // --- навигация ---
    var route by mutableStateOf(Route.Home)

    // --- настройки ---
    var settings by mutableStateOf(SettingsDto())
        private set
    /** false, докато не са прочетени от сървъра — иначе един превключвател би презаписал всичко със стойности по подразбиране. */
    var settingsLoaded by mutableStateOf(false); private set
    var settingsBusy by mutableStateOf(false); private set
    var settingsError by mutableStateOf<String?>(null); private set

    val darkTheme: Boolean
        get() {
            if (profile == null) return false // екранът за вход винаги е светъл
            val hour = Calendar.getInstance().get(Calendar.HOUR_OF_DAY)
            return settings.theme == "dark_moss" || (settings.autoDarkInEvening && (hour >= 20 || hour < 6))
        }

    // --- сканиране ---
    var scans by mutableStateOf<List<ScanDto>>(emptyList()); private set
    var scansLoading by mutableStateOf(false); private set
    var scansError by mutableStateOf<String?>(null); private set
    var scansHasNext by mutableStateOf(false); private set
    private var scansPage = 0
    private var scansJob: Job? = null
    var currentScan by mutableStateOf<ScanDto?>(null); private set
    var analyzing by mutableStateOf(false); private set
    var scanError by mutableStateOf<ApiException?>(null)
    /** Снимка, чийто анализ не успя — може да се опита пак със СЪЩИЯ Idempotency-Key. */
    private var pendingScan: Pair<String, ByteArray>? = null
    var canRetryScan by mutableStateOf(false); private set
    var selectedIdeaId by mutableStateOf<String?>(null)
    var shareBusy by mutableStateOf(false); private set
    var shareMessage by mutableStateOf<String?>(null)
    private var shareKey: Pair<PostCreate, String>? = null

    // --- хъб ---
    var posts by mutableStateOf<List<PostDto>>(emptyList()); private set
    var hubLoading by mutableStateOf(false); private set
    var hubError by mutableStateOf<String?>(null); private set
    var hubHasNext by mutableStateOf(false); private set
    private var hubPage = 0
    private var hubJob: Job? = null
    var hubCategory by mutableStateOf<String?>(null); private set
    var expandedPostId by mutableStateOf<String?>(null); private set
    var comments by mutableStateOf<List<CommentDto>>(emptyList()); private set
    var commentsLoading by mutableStateOf(false); private set
    var commentsError by mutableStateOf<String?>(null); private set
    private var commentsJob: Job? = null
    private var commentsPage = 0
    var commentsHasOlder by mutableStateOf(false); private set
    var likingIds by mutableStateOf<Set<String>>(emptySet()); private set
    var commentSending by mutableStateOf(false); private set

    // --- профил ---
    var profileBusy by mutableStateOf(false); private set
    var profileMessage by mutableStateOf<String?>(null)

    var hubQuery by mutableStateOf(""); private set

    init {
        restoreSession()
        loadConfig()
    }

    fun loadConfig() {
        viewModelScope.launch { call { Net.api.config() }.onSuccess { AppConfig.apply(it) } }
    }

    fun searchHub(query: String) {
        hubQuery = query.take(60)
        expandedPostId = null
        posts = emptyList(); hubHasNext = false
        loadHub()
    }

    fun restoreSession() {
        viewModelScope.launch {
            booting = true; bootError = null
            val saved = store.load()
            if (saved != null) {
                Net.token = saved
                call { Net.api.me() }.onSuccess {
                    profile = it
                    loadAll()
                }.onFailure {
                    val code = (it as? ApiException)?.code
                    // при липса на връзка токенът се пази и предлагаме повторен опит
                    if (code == 401 || code == 403) clearSession() else bootError = msg(it)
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

    fun login(email: String, password: String) =
        startAuth("login", email) { Net.api.login(LoginRequest(email.trim(), password)) }

    fun register(name: String, email: String, password: String, city: String, tools: List<String>, news: Boolean) =
        startAuth("register", email) {
            Net.api.register(RegisterRequest(email.trim(), password, name.trim(), city, tools, news))
        }

    private fun startAuth(purpose: String, email: String, request: suspend () -> AuthStepDto) = authBusyWhile {
        call(request).onSuccess { step ->
            val token = step.accessToken
            val user = step.profile
            if (step.requiresVerification) {
                pendingCode = PendingCode(step.email ?: email.trim(), purpose, resendAt(step.resendAfterSeconds))
                authScreen = AuthScreen.Verify
            } else if (token != null && user != null) {
                onToken(TokenDto(token, step.role.orEmpty(), user))
            }
        }.onFailure { authError = msg(it) }
    }

    fun verifyCode(code: String) {
        val pending = pendingCode ?: return
        authBusyWhile {
            val request = VerifyRequest(pending.email, code)
            call { if (pending.purpose == "register") Net.api.verifyRegister(request) else Net.api.verifyLogin(request) }
                .onSuccess { pendingCode = null; onToken(it) }
                .onFailure { authError = msg(it) }
        }
    }

    fun resendCode() {
        val pending = pendingCode ?: return
        authBusyWhile {
            call { Net.api.resendCode(ResendRequest(pending.email, pending.purpose)) }
                .onSuccess {
                    pendingCode = pending.copy(resendAvailableAt = resendAt(it.resendAfterSeconds))
                    authNotice = "Изпратихме нов код."
                }.onFailure { authError = msg(it) }
        }
    }

    fun cancelVerification() {
        pendingCode = null
        authError = null; authNotice = null
        authScreen = AuthScreen.Login
    }

    fun openAuth(screen: AuthScreen) {
        authError = null; authNotice = null
        authScreen = screen
    }

    private fun resendAt(seconds: Int) = System.currentTimeMillis() + seconds * 1000L

    private fun authBusyWhile(block: suspend () -> Unit) {
        if (authBusy) return
        authBusy = true
        viewModelScope.launch {
            authError = null; authNotice = null
            block()
            authBusy = false
        }
    }

    // ---------------- имейл предпочитания и изтриване ----------------
    fun setEmailOptIn(value: Boolean) = accountBusyWhile {
        accountMessage = null
        call { Net.api.setEmailOptIn(OptInRequest(value)) }.onSuccess {
            profile = profile?.copy(emailMarketingOptIn = it.emailMarketingOptIn)
            accountMessage = if (it.emailMarketingOptIn) "Абониран/а си за информационни имейли." else "Отписан/а си."
        }.onFailure { accountMessage = msg(it) }
    }

    fun sendDeleteCode() = accountBusyWhile {
        deleteError = null
        call { Net.api.deleteCode() }.onSuccess { deleteCodeSent = true }.onFailure { deleteError = msg(it) }
    }

    fun deleteAccount(password: String?, code: String?) = accountBusyWhile {
        deleteError = null
        call { Net.api.deleteAccount(DeleteAccountRequest(password, code)) }.onSuccess {
            resetSession() // изтрива и токена от DataStore
            authNotice = "Профилът и всичките ти данни са изтрити."
        }.onFailure { deleteError = msg(it) }
    }

    fun dismissDelete() {
        deleteError = null
        deleteCodeSent = false
    }

    private fun accountBusyWhile(block: suspend () -> Unit) {
        if (accountBusy) return
        accountBusy = true
        viewModelScope.launch {
            block()
            accountBusy = false
        }
    }

    private suspend fun clearSession() {
        Net.token = null
        store.clear()
        profile = null
    }

    fun logout() {
        viewModelScope.launch { resetSession() }
    }

    private suspend fun resetSession() {
            // незавършени заявки на излизащия потребител не бива да попълнят данни след изхода
            scansJob?.cancel(); hubJob?.cancel(); commentsJob?.cancel()
            scansLoading = false
            clearSession()
            bootError = null
            scans = emptyList(); scansPage = 0; scansHasNext = false; scansError = null
            currentScan = null; pendingScan = null; canRetryScan = false; scanError = null; shareKey = null; shareMessage = null
            posts = emptyList(); hubPage = 0; hubHasNext = false; hubError = null; hubLoading = false
            expandedPostId = null; comments = emptyList(); likingIds = emptySet()
            settings = SettingsDto(); settingsLoaded = false; settingsError = null
            profileMessage = null
            hubQuery = ""; hubCategory = null
            accountMessage = null; deleteError = null; deleteCodeSent = false
            pendingCode = null; authError = null; authNotice = null
            authScreen = AuthScreen.Login
            route = Route.Home
    }

    // ---------------- данни ----------------
    private fun loadAll() {
        loadScans(); loadHub(); loadSettings()
    }

    fun loadScans() = fetchScans(1)

    fun loadMoreScans() {
        if (scansHasNext) fetchScans(scansPage + 1)
    }

    private fun fetchScans(page: Int) {
        if (scansLoading) return
        scansLoading = true
        scansJob = viewModelScope.launch {
            scansError = null
            call { Net.api.myScans(page, PAGE_SIZE) }.onSuccess { result ->
                scans = appendPage(if (page == 1) emptyList() else scans, result.items) { it.id }
                scansPage = result.page
                scansHasNext = result.hasNext
            }.onFailure { scansError = msg(it) }
            scansLoading = false
        }
    }

    fun loadSettings() {
        viewModelScope.launch {
            settingsError = null
            call { Net.api.settings() }
                .onSuccess { settings = it; settingsLoaded = true }
                .onFailure { settingsError = msg(it) }
        }
    }

    fun refreshProfile() {
        viewModelScope.launch { call { Net.api.profile() }.onSuccess { profile = it }.onFailure { profileMessage = msg(it) } }
    }

    fun loadHub() = fetchHub(1)

    fun loadMoreHub() {
        if (hubHasNext && !hubLoading) fetchHub(hubPage + 1)
    }

    private fun fetchHub(page: Int) {
        hubJob?.cancel() // стар отговор (друга категория) не бива да презапише новия
        hubLoading = true
        hubJob = viewModelScope.launch {
            hubError = null
            call { Net.api.posts(hubCategory, hubQuery.trim().ifEmpty { null }, page, PAGE_SIZE) }.onSuccess { result ->
                posts = appendPage(if (page == 1) emptyList() else posts, result.items) { it.id }
                hubPage = result.page
                hubHasNext = result.hasNext
            }.onFailure { hubError = msg(it) }
            hubLoading = false
        }
    }

    fun selectHubCategory(category: String?) {
        hubCategory = category
        expandedPostId = null
        posts = emptyList(); hubHasNext = false
        loadHub()
    }

    fun toggleLike(post: PostDto) {
        if (post.id in likingIds) return
        likingIds = likingIds + post.id
        viewModelScope.launch {
            call { Net.api.like(post.id) }.onSuccess { r ->
                posts = posts.map { if (it.id == post.id) it.copy(likedByMe = r.liked, likesCount = r.likesCount) else it }
            }.onFailure { hubError = msg(it) }
            likingIds = likingIds - post.id
        }
    }

    fun toggleComments(post: PostDto) {
        if (expandedPostId == post.id) {
            expandedPostId = null
            return
        }
        expandedPostId = post.id
        loadComments(post.id)
    }

    fun loadComments(postId: String) {
        commentsJob?.cancel()
        comments = emptyList()
        commentsPage = 0
        commentsHasOlder = false
        fetchComments(postId, 1)
    }

    fun loadOlderComments(postId: String) {
        if (commentsHasOlder && !commentsLoading) fetchComments(postId, commentsPage + 1)
    }

    private fun fetchComments(postId: String, page: Int) {
        commentsError = null
        commentsLoading = true
        commentsJob = viewModelScope.launch {
            call { Net.api.comments(postId, page, PAGE_SIZE) }.onSuccess { result ->
                comments = appendPage(result.items, comments) { it.id } // по-старите отпред
                commentsPage = result.page
                commentsHasOlder = result.hasNext
            }.onFailure { commentsError = msg(it) }
            commentsLoading = false
        }
    }

    fun sendComment(postId: String, body: String, onDone: () -> Unit) {
        if (body.isBlank() || commentSending) return
        commentSending = true
        viewModelScope.launch {
            commentsError = null
            call { Net.api.addComment(postId, CommentCreate(body.trim())) }.onSuccess { c ->
                if (expandedPostId == postId) comments = comments + c
                posts = posts.map { if (it.id == postId) it.copy(commentsCount = it.commentsCount + 1) else it }
                onDone()
            }.onFailure { hubError = msg(it) }
            commentSending = false
        }
    }

    // ---------------- сканиране ----------------
    fun analyze(uri: Uri, deleteAfterRead: () -> Unit = {}) {
        if (analyzing) return
        analyzing = true
        viewModelScope.launch {
            scanError = null; shareMessage = null; canRetryScan = false
            val bytes = withContext(Dispatchers.IO) {
                runCatching { ImageUtils.toJpeg(getApplication(), uri) }.getOrNull().also { deleteAfterRead() }
            }
            if (bytes == null) {
                scanError = ApiException(-1, "Снимката не може да се прочете.")
                analyzing = false
                return@launch
            }
            upload(UUID.randomUUID().toString() to bytes)
        }
    }

    fun retryScan() {
        val pending = pendingScan ?: return
        if (analyzing) return
        analyzing = true
        viewModelScope.launch {
            scanError = null; canRetryScan = false
            upload(pending)
        }
    }

    private suspend fun upload(pending: Pair<String, ByteArray>) {
        pendingScan = pending
        val (key, bytes) = pending
        val part = MultipartBody.Part.createFormData("file", "scan.jpg", bytes.toRequestBody("image/jpeg".toMediaType()))
        call { Net.api.analyze(key, part) }.onSuccess { scan ->
            pendingScan = null
            currentScan = scan
            selectedIdeaId = scan.ideas.firstOrNull { it.kind == "upcycle" }?.id
            scans = appendPage(listOf(scan), scans) { it.id }
            route = Route.Ideas
            refreshProfile()
        }.onFailure {
            val error = it as? ApiException ?: ApiException(-1, msg(it))
            scanError = error
            // 0 = мрежа/таймаут; 409 = още се обработва; 502/504 = AI грешка
            canRetryScan = error.code in listOf(0, 409, 502, 504)
        }
        analyzing = false
    }

    fun openScan(scan: ScanDto) {
        currentScan = scan
        selectedIdeaId = scan.ideas.firstOrNull { it.kind == "upcycle" }?.id
        shareMessage = null
        route = Route.Ideas
    }

    fun sharePost(caption: String) {
        val id = selectedIdeaId ?: return
        if (shareBusy) return
        shareBusy = true
        val body = PostCreate(id, caption.trim().ifEmpty { null })
        // Същото съдържание -> същият ключ, за да не създаде повторен опит втора публикация.
        val key = shareKey?.takeIf { it.first == body }?.second ?: UUID.randomUUID().toString()
        shareKey = body to key
        viewModelScope.launch {
            shareMessage = null
            call { Net.api.createPost(key, body) }.onSuccess {
                shareMessage = "Споделено! Идеята чака одобрение от модератор."
                posts = appendPage(listOf(it), posts) { p -> p.id }
                refreshProfile()
            }.onFailure { shareMessage = msg(it) }
            shareBusy = false
        }
    }

    // ---------------- профил и настройки ----------------
    fun saveProfile(update: ProfileUpdate, onSaved: () -> Unit = {}) {
        if (profileBusy) return
        profileBusy = true
        viewModelScope.launch {
            profileMessage = null
            call { Net.api.updateProfile(update) }.onSuccess {
                profile = it
                profileMessage = "Профилът е запазен."
                onSaved()
            }.onFailure { profileMessage = msg(it) }
            profileBusy = false
        }
    }

    fun updateSettings(new: SettingsDto) {
        if (!settingsLoaded || settingsBusy) return
        val old = settings
        settingsBusy = true
        settings = new // веднага — за да се вижда промяната на темата
        viewModelScope.launch {
            settingsError = null
            call { Net.api.updateSettings(new) }.onSuccess { settings = it }.onFailure {
                settings = old
                settingsError = msg(it)
            }
            settingsBusy = false
        }
    }
}
