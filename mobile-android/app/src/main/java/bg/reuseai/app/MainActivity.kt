package bg.reuseai.app

import android.Manifest
import android.net.Uri
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.viewModels
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.core.content.FileProvider
import bg.reuseai.app.data.Net
import bg.reuseai.app.ui.AppBottomBar
import coil.Coil
import coil.ImageLoader
import bg.reuseai.app.ui.AuthScaffold
import bg.reuseai.app.ui.EmptyState
import bg.reuseai.app.ui.ErrorState
import bg.reuseai.app.ui.ReButton
import bg.reuseai.app.ui.Mascot
import bg.reuseai.app.ui.Tab
import bg.reuseai.app.ui.screens.AccountActions
import bg.reuseai.app.ui.screens.VerifyCodeScreen
import bg.reuseai.app.ui.screens.HomePhotoScreen
import bg.reuseai.app.ui.screens.HubScreen
import bg.reuseai.app.ui.screens.IdeasScreen
import bg.reuseai.app.ui.screens.LoginScreen
import bg.reuseai.app.ui.screens.ProfileScreen
import bg.reuseai.app.ui.screens.RegisterScreen
import bg.reuseai.app.ui.screens.SettingsScreen
import bg.reuseai.app.ui.theme.ForestSage
import bg.reuseai.app.ui.theme.Linen
import bg.reuseai.app.ui.theme.ReUseTheme
import bg.reuseai.app.ui.theme.TextMuted
import bg.reuseai.app.ui.theme.TextPrimary
import kotlinx.coroutines.delay
import java.io.File
import java.util.UUID

class MainActivity : ComponentActivity() {
    private val vm: AppViewModel by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // Снимките минават през нашия клиент (с токена) и не се записват некриптирани на диска.
        Coil.setImageLoader(ImageLoader.Builder(applicationContext).okHttpClient { Net.client }.diskCache(null).build())
        setContent {
            ReUseTheme(dark = vm.darkTheme) {
                Box(Modifier.fillMaxSize()) {
                    Root(vm)
                    if (!vm.booting) ServerWakeNote(Modifier.align(Alignment.TopCenter)) // при старт текстът вече е на екрана
                }
            }
        }
    }
}

/** Появява се, само ако сървърът не отговори до 2 секунди (напр. "спящ" Render). */
@Composable
private fun ServerWakeNote(modifier: Modifier) {
    val waiting by Net.wake.waiting.collectAsState()
    var visible by remember { mutableStateOf(false) }
    LaunchedEffect(waiting) {
        if (waiting) delay(2_000)
        visible = waiting
    }
    if (visible) {
        Column(
            modifier.statusBarsPadding().padding(12.dp).background(ForestSage, RoundedCornerShape(16.dp)).padding(horizontal = 16.dp, vertical = 10.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Text("Свързване със сървъра…", color = Linen)
            Text("Първото свързване може да отнеме до минута.", color = Linen, textAlign = TextAlign.Center)
        }
    }
}

@Composable
private fun Root(vm: AppViewModel) {
    val profile = vm.profile
    when {
        vm.booting -> Box(Modifier.fillMaxSize().background(Linen), contentAlignment = Alignment.Center) {
            Column(horizontalAlignment = Alignment.CenterHorizontally) {
                Mascot(120.dp)
                CircularProgressIndicator(color = ForestSage)
                Text("Свързване със сървъра…", color = TextMuted)
                Text("Първото свързване може да отнеме до минута.", color = TextMuted)
            }
        }
        profile == null && vm.bootError != null -> AuthScaffold {
            EmptyState("Не успях да се свържа", "Влизането ти е запазено.")
            ErrorState(vm.bootError.orEmpty(), vm::restoreSession)
            ReButton("Вход с друг профил", onClick = vm::logout, filled = false)
        }
        profile == null -> when (vm.authScreen) {
            AuthScreen.Login -> LoginScreen(
                busy = vm.authBusy, error = vm.authError, notice = vm.authNotice, onLogin = vm::login,
                onGoRegister = { vm.openAuth(AuthScreen.Register) },
            )
            AuthScreen.Register -> RegisterScreen(
                busy = vm.authBusy, error = vm.authError, onRegister = vm::register,
                onBack = { vm.openAuth(AuthScreen.Login) },
            )
            AuthScreen.Verify -> {
                val pending = vm.pendingCode
                if (pending == null) {
                    vm.openAuth(AuthScreen.Login)
                } else {
                    BackHandler { vm.cancelVerification() }
                    VerifyCodeScreen(
                        email = pending.email, isRegistration = pending.purpose == "register",
                        resendAvailableAt = pending.resendAvailableAt, busy = vm.authBusy, error = vm.authError,
                        notice = vm.authNotice, onVerify = vm::verifyCode, onResend = vm::resendCode,
                        onBack = vm::cancelVerification,
                    )
                }
            }
        }
        else -> MainShell(vm, profile)
    }
}

@Composable
private fun MainShell(vm: AppViewModel, profile: bg.reuseai.app.data.ProfileDto) {
    val context = LocalContext.current
    var chooser by remember { mutableStateOf(false) }
    var cameraUri by remember { mutableStateOf<Uri?>(null) }

    var cameraFile by remember { mutableStateOf<File?>(null) }

    val takePicture = rememberLauncherForActivityResult(ActivityResultContracts.TakePicture()) { ok ->
        val uri = cameraUri
        val file = cameraFile
        // Оригиналът (с EXIF/GPS) не остава в кеша след прочитане.
        if (ok && uri != null) vm.analyze(uri) { file?.delete() } else file?.delete()
    }
    val pickImage = rememberLauncherForActivityResult(ActivityResultContracts.GetContent()) { uri ->
        if (uri != null) vm.analyze(uri)
    }

    fun launchCamera() {
        val dir = File(context.cacheDir, "images").apply { mkdirs() }
        val file = File(dir, "scan_${UUID.randomUUID()}.jpg").apply { createNewFile() }
        cameraFile = file
        val uri = FileProvider.getUriForFile(context, "${context.packageName}.fileprovider", file)
        cameraUri = uri
        takePicture.launch(uri)
    }
    val cameraPermission = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        if (granted) launchCamera() else vm.scanError = bg.reuseai.app.data.ApiException(-1, "Без достъп до камерата можеш да избереш снимка от галерията.")
    }

    val account = AccountActions(
        optIn = profile.emailMarketingOptIn, busy = vm.accountBusy, message = vm.accountMessage,
        deleteError = vm.deleteError, codeSent = vm.deleteCodeSent, onOptIn = vm::setEmailOptIn,
        onSendDeleteCode = vm::sendDeleteCode, onDelete = vm::deleteAccount, onDismissDelete = vm::dismissDelete,
    )

    BackHandler(enabled = vm.route == Route.Settings) { vm.route = Route.Profile }
    BackHandler(enabled = vm.route != Route.Home && vm.route != Route.Settings) { vm.route = Route.Home }

    val activeTab = when (vm.route) {
        Route.Home -> Tab.Home
        Route.Ideas -> Tab.Ideas
        Route.Hub -> Tab.Hub
        Route.Profile, Route.Settings -> Tab.Profile
    }

    Column(Modifier.fillMaxSize().background(Linen).statusBarsPadding()) {
        Box(Modifier.weight(1f)) {
            when (vm.route) {
                Route.Home -> HomePhotoScreen(
                    profile = profile, scans = vm.scans, analyzing = vm.analyzing, scanError = vm.scanError,
                    onScan = { chooser = true }, onOpenScan = vm::openScan,
                    scansLoading = vm.scansLoading, scansError = vm.scansError, scansHasNext = vm.scansHasNext,
                    onReload = vm::loadScans, onLoadMore = vm::loadMoreScans,
                    canRetryScan = vm.canRetryScan, onRetryScan = vm::retryScan,
                )
                Route.Ideas -> IdeasScreen(
                    scan = vm.currentScan, userTools = profile.tools, selectedIdeaId = vm.selectedIdeaId,
                    onSelectIdea = { vm.selectedIdeaId = it }, shareBusy = vm.shareBusy, shareMessage = vm.shareMessage,
                    onShare = vm::sharePost, onScan = { chooser = true },
                )
                Route.Hub -> HubScreen(
                    posts = vm.posts, loading = vm.hubLoading, error = vm.hubError, category = vm.hubCategory,
                    onCategory = vm::selectHubCategory, onLike = vm::toggleLike, expandedId = vm.expandedPostId,
                    comments = vm.comments, commentsLoading = vm.commentsLoading, onToggleComments = vm::toggleComments,
                    onSendComment = vm::sendComment, hasNext = vm.hubHasNext, onReload = vm::loadHub,
                    onLoadMore = vm::loadMoreHub, likingIds = vm.likingIds, commentSending = vm.commentSending,
                    commentsError = vm.commentsError, onReloadComments = vm::loadComments,
                    hasOlderComments = vm.commentsHasOlder, onOlderComments = vm::loadOlderComments,
                    query = vm.hubQuery, onSearch = vm::searchHub,
                )
                Route.Profile -> ProfileScreen(
                    profile = profile, busy = vm.profileBusy, message = vm.profileMessage, onSave = vm::saveProfile,
                    onSettings = { vm.route = Route.Settings }, onLogout = vm::logout, account = account,
                )
                Route.Settings -> SettingsScreen(
                    profile = profile, settings = vm.settings, onSettings = vm::updateSettings, onCity = vm::saveProfile,
                    onBack = { vm.route = Route.Profile }, loaded = vm.settingsLoaded, busy = vm.settingsBusy,
                    error = vm.settingsError, onReload = vm::loadSettings,
                    cityBusy = vm.profileBusy, cityMessage = vm.profileMessage, account = account,
                )
            }
            if (vm.analyzing) {
                // clickable поглъща докосванията, за да не се натискат бутони под покривалото.
                Box(
                    Modifier.fillMaxSize().background(Linen.copy(alpha = 0.85f))
                        .clickable(interactionSource = remember { MutableInteractionSource() }, indication = null) {},
                    contentAlignment = Alignment.Center,
                ) {
                    Column(horizontalAlignment = Alignment.CenterHorizontally) {
                        Mascot(140.dp)
                        CircularProgressIndicator(color = ForestSage)
                        Text("Майстор Ежко разглежда вещта…", color = TextPrimary)
                    }
                }
            }
        }
        AppBottomBar(active = activeTab, onSelect = { tab ->
            when (tab) {
                Tab.Home -> vm.route = Route.Home
                Tab.Ideas -> vm.route = Route.Ideas
                Tab.Scan -> if (!vm.analyzing) chooser = true
                Tab.Hub -> { vm.route = Route.Hub; vm.loadHub() }
                Tab.Profile -> { vm.route = Route.Profile; vm.refreshProfile() }
            }
        })
    }

    if (chooser) {
        AlertDialog(
            onDismissRequest = { chooser = false },
            title = { Text("Снимай вещ") },
            text = { Text("Направи снимка или избери от галерията.", color = TextMuted) },
            confirmButton = {
                TextButton(onClick = { chooser = false; cameraPermission.launch(Manifest.permission.CAMERA) }) { Text("Камера") }
            },
            dismissButton = {
                TextButton(onClick = { chooser = false; pickImage.launch("image/*") }) { Text("Галерия") }
            },
        )
    }
}
