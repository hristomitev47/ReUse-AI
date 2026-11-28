# ReUse AI — интелигентен помощник за повторна употреба на вещи

Снимаш вещ → AI разпознава материала, преценява ремонтируемостта и предлага ремонт, преправяне или подходящо
предаване. Най-добрите идеи се споделят в **Еко Хъба**, а администраторите ги модерират от десктоп панел.

| Част | Папка | Технологии |
|---|---|---|
| Мобилно приложение | `mobile-android/` | Kotlin, Jetpack Compose, Retrofit, DataStore, Coil |
| Админ панел (PC) | `admin-electron/` | Electron, React, TypeScript, Vite, Tailwind |
| Публичен сайт | `website/` | React, TypeScript, Vite, Tailwind, motion, React Bits, Kokonut UI |
| API | `backend-python/` | FastAPI, SQLAlchemy 2, Pydantic v2, bcrypt, PyJWT |
| База данни | `database/` | PostgreSQL 16 (`schema.sql`, `seed.sql`) |
| Уеб визуален макет | `src/` (корен) | React + Vite (само макет, без логика) |
| Общи текстове | `shared/policies.json` | политиките, показвани от сайта и приложението |

Дизайн: „Warm Linen & Forest Sage“ (`#F5F6F0`, `#FCFDF9`, `#3B6E52`, `#C27852`), талисман **Майстор Ежко**.
Няма функция „Карта“ — съветът за изхвърляне е кратък текст в AI диагнозата.

## Бърз старт (Windows)

Изисквания: **Python 3.11+**, **Node.js 20+**. За мобилното приложение — **Android Studio** (SDK + емулатор).
Базата данни се избира автоматично (виж долу).

```bat
start-all.bat
```

Отваря три прозореца: бекенд, админ панел и Android емулатор. Първото пускане е по-бавно (инсталира зависимости,
билдва приложението).

| Скрипт | Какво прави |
|---|---|
| `start-backend.bat` | `.venv`, зависимости, `backend-python\.env` (със случаен `JWT_SECRET`), PostgreSQL, схема + начални данни, API на `:8000` |
| `start-admin.bat` | Билдва и стартира Electron админ панела |
| `start-emulator.bat [AVD]` | Създава и ползва отделен празен емулатор `ReUseAI_Phone` (не пипа другите ти AVD), стартира го, `adb reverse tcp:8000`, билдва, инсталира и пуска приложението |
| `start-all.bat` | Всичко горе, всяко в свой прозорец |
| `stop-all.bat` | Спира API-то, админ панела и локалния PostgreSQL |
| `start-website.bat` | Публичният сайт на <http://localhost:5174> |
| `build-apk.bat [API_URL]` | Билдва APK и го слага в `website/public/downloads/` |
| `backup-db.bat` / `restore-db.bat` | Архивиране и възстановяване на базата (виж долу) |
| `install-portable-postgres.bat` | По желание: сваля преносим PostgreSQL в `.tools\` (без администраторски права) |

### PostgreSQL — кой вариант се използва
`start-backend.bat` опитва по ред:
1. вече работещ PostgreSQL на `127.0.0.1:5432`;
2. **Docker** — `docker compose up -d postgres` (виж `docker-compose.yml`);
3. преносим PostgreSQL в `.tools\pgsql` (инсталира се с `install-portable-postgres.bat`).

Ако ползваш собствен PostgreSQL, създай празна база `reuse_ai` и задай `DATABASE_URL` в `backend-python\.env`
(пример има в `.env.example`). Схемата и началните данни се прилагат автоматично при всеки старт (идемпотентно).

## Вход с код по имейл (важно)

Регистрацията и всеки вход изискват **6-цифрен код**, изпратен от `reuseai.project@gmail.com`.



* Gmail приема само **парола за приложения** (Google профил → Сигурност → включи двуфакторна защита → „Пароли за
  приложения“), не обикновената парола на профила.
* Проверка без изпращане: `cd backend-python && .venv\Scripts\python -m app.email_service check`;
  с един тестов имейл до проекта: `... -m app.email_service test`.
* **Локално тестване:** ако `SMTP_PASSWORD` е празна, адресът е демо (`@example.*`, `admin@reuseai.bg`) или
  изпращането се провали, кодът се изписва в прозореца на бекенда (`[DEV] Код за ...`). Само при `APP_ENV=development`.
* **Администраторът** въвежда кода в админ панела. По желание локално: `SKIP_ADMIN_EMAIL_CODE=true` (само за роля
  `admin`, само в development; `production` отказва да стартира с него).

## Достъп

Паролите са в **`CREDENTIALS.txt`** (в `.gitignore` — не го качвай и не го споделяй).



## AI сканиране

По подразбиране: **Google Gemini** чрез официалния `google-genai` SDK. В `backend-python\.env`:



Поддържат се и `anthropic` / `openai` (по HTTP). Без ключ `POST /api/scans/analyze` връща ясна грешка и нищо не се измисля.
**С истински ключ още не е тествано** — тестовете ползват подменен транспорт.

Правилата за безопасност от админ панела се добавят към подсказката; „Блокирай ремонт на ток“ се налага и от сървъра
(за категория „електроника“ стъпките се заменят с „потърси електротехник“).

## API (накратко)

Документация (само извън production): <http://127.0.0.1:8000/docs>

* Auth: `POST /api/auth/register`, `verify-register`, `login`, `verify-login`, `resend-code`, `GET /api/auth/me`,
  `GET/POST /api/auth/unsubscribe`
* Изтриване: `POST /api/profile/me/delete-code`, `DELETE /api/profile/me`
* Публични: `GET /api/public/stats`, `GET /api/public/config` (градове и категории от админ панела), `POST /api/public/admin-request`, `POST /api/public/unsubscribe-request`
* Сканиране: `POST /api/scans/analyze`, `GET /api/scans/my`
* Хъб: `GET/POST /api/hub/posts`, `POST /api/hub/posts/{id}/like`, `GET/POST /api/hub/posts/{id}/comments`
* Профил: `GET/PUT /api/profile`, `GET/PUT /api/settings`
* Админ (само роля `admin`): `/api/admin/dashboard`, `users`, `hub-posts`, `scans`, `settings`, `db-status`, `export/csv`, `applications`

## Сигурност — приложени защити

Пътищата са спрямо `backend-python/app/`, освен ако не е посочено друго.

### Удостоверяване и достъп
| Защита | Къде |
|---|---|
| JWT: само `HS256`; задължителни `sub`, `role`, `exp`, `iat`, `type`; `alg=none`, друг алгоритъм и друг тип се отхвърлят | `security.py` |
| Слаб/кратък/шаблонен `JWT_SECRET` спира стартирането във **всички** режими; `CORS_ORIGINS`/`ALLOWED_HOSTS` без `*` | `config.py` (`validate_settings`) |
| `APP_ENV=production`: отказва паролата по подразбиране за базата, спира `/docs`, не зарежда демо акаунти | `config.py`, `main.py`, `init_db.py` |
| bcrypt (cost 12); при несъществуващ имейл се прави проверка срещу фиктивен хеш със същата цена | `security.py` (`verify_password`) |
| `hmac.compare_digest` за сравненията на тип токен и отпечатък на заявка | `security.py`, `idempotency.py` |
| Ролята се чете от базата при всяка заявка; блокиран/изтрит акаунт губи достъп веднага | `deps.py` |
| `require_admin` за целия `/api/admin/*` | `routers/admin.py` |
| Собственост в заявките: сканирания, профил, настройки, споделяне само на своя идея | `routers/scans.py`, `profile.py`, `hub.py` |
| Чужда чакаща или премахната публикация е 404 (списък, харесване, коментари) | `routers/hub.py` (`_visible_to`) |
| „Публичен профил“ и „Показвай града ми“ се налагат от сървъра; имейл не се връща в Хъба | `serializers.py` (`public_author`) |

Защитата на редовете е в приложния слой (аналог на Row-Level Security), не чрез PostgreSQL RLS политики.

### Входни данни, инжекции, XSS
| Защита | Къде |
|---|---|
| Граници: име 2–52, имейл ≤254, описание ≤500, коментар ≤500, биография ≤280 | `schemas.py` + `CHECK` в `database/schema.sql` |
| NUL, контролни и bidi символи се махат преди проверката за дължина (и от отговора на AI) | `sanitize.py`, `schemas.py`, `ai.py` |
| Непознати полета (`role`, `__proto__`, `constructor`, `prototype`…) → 422 | `schemas.py` (`extra="forbid"`) |
| `__proto__`/`constructor`/`prototype` се изхвърлят при четене на JSON в админ панела | `admin-electron/src/net.ts` |
| Само параметризиран SQL; `%` и `_` в търсенето са буквални | `routers/*`, `sanitize.py` |
| Без шаблонен енджин (SSTI); подсказката към AI се попълва с едно минаване | `ai.py` (`build_prompt`) |
| ReDoS: всички регулярни изрази в бекенда са линейни и изброени в тест; клиентите не ползват regex | `tests/test_static_audit.py` |
| CSV защита от формули | `routers/admin.py` (`_safe`) |
| Тайни токени/имена на файлове: `uuid4` / `UUID.randomUUID()` / `crypto`; без `random` и `Math.random` | проверява се статично |

### Electron (`admin-electron/`)
`contextIsolation: true`, `nodeIntegration: false`, `sandbox: true`, без `<webview>`, без нови прозорци и външна
навигация, всички разрешения се отказват (`electron/main.ts`); CSP като `<meta>` в билда (`vite.config.mts`) и като
заглавка; токенът е в `sessionStorage` (`src/api.ts`). Проверка в жив прозорец: `npm run smoke`.

### HTTP, мрежа и ресурси
| Защита | Къде |
|---|---|
| `nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`; `Cache-Control: no-store` и `Vary: Authorization` за всичко под `/api/` | `middleware.py` |
| Тяло: ≤256 KB JSON, ≤5 MB + 64 KB за снимка; бавно тяло → 408; `Content-Length` + `Transfer-Encoding` → 400 | `middleware.py` (`BodyLimitMiddleware`) |
| Строг h11 парсер, `proxy_headers=False`, без `Server` заглавка, `ws="none"`, `limit_concurrency=64`, keep-alive 5 s, само `127.0.0.1` | `serve.py` |
| `X-Forwarded-For` се чете само от `TRUSTED_PROXIES`; `X-Real-IP` не се ползва | `ratelimit.py` (`client_ip`) |
| Проверка на `Host`; CORS списък; без бисквитки (CSRF не е приложим) | `main.py` |
| Грешки без технически детайли; недостъпна база → 503 | `main.py` |
| Таймаути към базата: връзка 5 s, заявка 15 s, ключалка 10 s, пул 10 s | `db.py` |
| Android release е само HTTPS; cleartext единствено в debug към локални адреси; `allowBackup=false`; лог само метод+адрес | `mobile-android/` |

### Имейл кодове, поверителност и профил (Част 2)
| Защита | Къде |
|---|---|
| Кодове с `secrets`; в базата само HMAC-SHA256 с ключ от `JWT_SECRET`; 10 мин; еднократни; 5 опита; ≤5 кода на час; нов код обезсилва стария | `codes.py` |
| Без JWT преди потвърждение; едно и също съобщение за грешен, изтекъл и несъществуващ код | `routers/auth.py` |
| Повторно изпращане: 60 s; само за вече започнат поток (не заобикаля паролата) | `routers/auth.py` |
| SMTP само след `STARTTLS` с проверка на сертификата; паролата е `SecretStr`, не се логва | `email_service.py`, `config.py` |
| HTML на писмата с `html.escape`; нов ред в заглавка е невъзможен | `email_service.py` |
| Информационните имейли минават само през `informational_mail` — с подписан (HMAC) линк за отписване и `List-Unsubscribe` | `email_service.py`, `unsubscribe.py` |
| Изтриване: парола или код; каскадно в SQL, файловете от диска, поправени броячи; админ профил не се трие така | `account.py`, `routers/profile.py` |
| Изтрит демо профил не „възкръсва“ (демо данни само в празна база) | `init_db.py` |
| Събират се само имейл, име, хеш на паролата, по желание град, „За мен“ и инструменти | `schemas.py`; други полета → 422 |
| Кандидатури: проверка, лимит по IP и имейл, без дубликати, дневен таван на писмата; не се праща поща на кандидата | `routers/public.py` |
| Публичната статистика са само три сбора | `routers/public.py` |

„Квартал“ **не се събира и не се показва**; „За мен“ (по желание, до 280 знака) се редактира в профила. За да изчистиш
старите квартали: `UPDATE profiles SET neighborhood = NULL;`

## Публичен сайт (`website/`)

Страници: `/`, `/privacy`, `/terms`, `/refund-policy`, `/cookies`, `/delete-data`, `/unsubscribe`. Контакт навсякъде:
**reuseai.project@gmail.com**. Без бисквитки, без външни заявки (шрифтовете са локални), CSP в билда.

* `components.json` регистрира безплатните `@react-bits` и `@kokonutui`. Инсталирани с `npx shadcn@latest add`:
  `BlurText`, `DotGrid`, `TiltedCard`, `Stack`, `SpotlightCard` (React Bits, MIT + Commons Clause) и `card-flip`,
  `loader`, `promise-toast` (Kokonut UI, MIT). `metric-cards` и `flick-cards` не съществуват в регистъра. Без платени
  `@reactbits-pro` блокове. Промени по тях: преведени са низовете в `promise-toast`; палитрата се подменя в
  `src/index.css`.
* Екранните снимки в `public/screens/` са от истинското приложение с демонстрационни данни.
* Броячите идват от `/api/public/stats`; без бекенд показват „—“ и „Опитай пак“. **CO₂ стойностите са от демо данните
  — приложението още не изчислява спестен CO₂**, затова в production ще бъдат 0.
* Разработка: `start-website.bat` (`/api` се препраща към `127.0.0.1:8000`). Билд: `cd website && npm run build` → `dist/`.
  Хостинг: всички пътища към `index.html`, `/api` към бекенда, `.apk` с тип `application/vnd.android.package-archive`,
  после добави домейна в `ALLOWED_HOSTS` и задай `PUBLIC_API_URL` (за линковете за отписване).

### APK за изтегляне
```bat
build-apk.bat                                  :: само за Android ЕМУЛАТОР (10.0.2.2)
build-apk.bat https://api.tvoyat-domein.bg/    :: за истински телефони, след като API-то е публично с HTTPS
```
Файлът отива в `website/public/downloads/ReUseAI.apk` (не се качва в Git). Това е **debug билд**, подписан с локален
ключ — сайтът го казва. За истинско разпространение трябва release билд с твой ключ за подписване.

## Функционален статус (проверен на 28.11.2026)

Проверено на живо срещу временна база, с фалшиво AI и без изпращане на имейли:

| Приложение | Преминати стъпки |
|---|---|
| Android (емулатор), 29/29 | регистрация → код → повторно изпращане след 60 s; снимка от галерията → идеи → „Публикувай идеята в Хъба“; търсене, категории, харесване, коментар; редакция на профил с „За мен“; тема в SQL; изход; вход с код; токенът оцелява рестарт; изтриване на профила |
| Админ панел, 17/17 | вход с код; табло; верификация, еко ниво, блокиране; одобри / Избор на Ежко / премахни; журнал; кандидатури; настройки; CSV |
| Уебсайт, 21/21 | броячи, 5 екрана, APK, форма с грешка и повторен опит, 6-те страници, без външни заявки |

**Не работи още / не е проверено:**
* Истински имейли — входът в Gmail SMTP се проваля (нужна е 16-знакова „парола за приложения“).
* Истински Gemini анализ — няма `GEMINI_API_KEY`.
* Превключвателите за известия само се записват; приложението още няма известия.
* Настройката `auto_review` няма дефинирано поведение и е скрита в панела.
* Камерата на емулатора (пътят от галерията е проверен), истински телефон, release билд, хостинг.
* Коренните `src/`, `index.html`, `package.json` са **стар макет от Фаза 1** (виж `src/README.md`).

## Криптиране

| Какво | Как | Къде |
|---|---|---|
| Имейл (`users`, `admin_applications`), „За мен“, мотивация и опит | AES-256-GCM, формат `enc:v1:<nonce>:<шифротекст>`, обвързан с колоната | `crypto.py`, `models.py` (`Encrypted`) |
| Вход и уникалност на имейла | HMAC-SHA256 blind index (`email_blind_index`, уникален) | `crypto.blind_index` |
| Снимки от сканиране | `uploads/private/*.enc`; само `GET /api/scans/{id}/photo` за собственика или админ | `photos.py`, `routers/scans.py` |
| Снимки в Хъба | публично некриптирано копие (без EXIF) **само докато** публикацията е одобрена/избрана | `photos.sync_public_copy` |
| Архиви | `.sql.enc` (AES-256-GCM); чистият SQL не се записва на диска | `scripts/encrypt_backup.py`, `tools/db_backup.py` |
| Android токен | `EncryptedSharedPreferences`, ключ в Android Keystore; снимките не се кешират на диска | `data/TokenStore.kt` |
| Админ токен | само в паметта (нов вход след затваряне/презареждане) | `admin-electron/src/api.ts` |
| При пренос | HTTPS чрез Cloudflare; Android release отказва cleartext; HSTS при HTTPS | `middleware.py`, манифестът |

**Ключове** (`DATA_ENCRYPTION_KEY`, `BLIND_INDEX_KEY`, `BACKUP_ENCRYPTION_KEY`): само в `backend-python\.env`, създават се
от `tools\make_env.py`. Бекендът **не стартира без тях**. ⚠ **Запази копие на безопасно място** — без тях данните и архивите
са безвъзвратно загубени. Смяна на ключ (ротация) не е автоматизирана.

**Миграция:** при първия старт `migrate_encryption.py` криптира заварените редове и **изтрива** колоните в чист вид
(репетирано върху копие на базата). Архивите отпреди това (`backups\*.sql`) съдържат имейли в чист вид — криптирай ги с
`scripts\encrypt_backup.py encrypt` или ги изтрий.

**Не е криптирано:** имена, градове, инструменти, публикации и коментари, AI резултати, кандидатско име; локалният
PostgreSQL връзката не ползва TLS (само на `127.0.0.1`). Криптирането пази от изтекла база/архив, не от компрометиран
сървър, който има ключовете. В админ панела имейл се намира само по **целия** адрес.

## Cloudflare

**Сайт** (`website/`):
```bash
cp .env.example .env.production   # VITE_API_BASE_URL, VITE_TURNSTILE_SITE_KEY
npm run build && npx wrangler deploy        # Workers Static Assets (wrangler.jsonc)
```
или Cloudflare Pages с Git: build `npm run build`, output `dist`. Заглавките са в `public/_headers` (`__API_ORIGIN__` се
попълва при билд). Workers приема файлове до 25 MiB (APK-то е ~19 MB).

**Turnstile:** създай widget в таблото на Cloudflare; site key → `VITE_TURNSTILE_SITE_KEY`, secret →
`TURNSTILE_SECRET_KEY`. Без site key production сайтът не позволява изпращане; без secret `production` API връща 503.
В `npm run dev` се ползва тестовият ключ на Cloudflare.

**Tunnel:** `start-cloudflare-tunnel.bat` (инструкции и за постоянен named tunnel са в него). Задай
`TRUST_CLOUDFLARE_HEADERS=true`, добави адреса на сайта в `CORS_ORIGINS` (или `CORS_ORIGIN_PATTERNS`; внимание:
`*.workers.dev` допуска чуждите Workers), `PUBLIC_API_URL`. При named tunnel без `--http-host-header` добави домейна в
`ALLOWED_HOSTS`. Не е тестван с истински тунел (тук няма `cloudflared`) и сайтът не е публикуван.

**След промени:** синхронизирай `website/` в `..\ReUse-AI-Website\` (включително `shared/policies.json` →
`src/content/policies.json`) и **изтрий там `public/_redirects`** — Workers го отхвърля като безкраен цикъл.

## Модел на заплахите

| Заплаха | Състояние | Как е покрита / защо не е приложима | Тест |
|---|---|---|---|
| JWT `alg=none` / algorithm confusion | **Активна защита** | закован `HS256`, задължителни claims | `test_auth_security.py` |
| Timing атака за изброяване на имейли при вход | **Активна защита** | фиктивен bcrypt | `test_auth_security.py` |
| Credential stuffing / brute force | **Активна защита** | лимит по IP и по имейл | `test_auth_security.py`, `test_limits_ai.py` |
| IDOR / заобикаляне на достъпа | **Активна защита** | собственост в заявките, `require_admin` | `test_authz_privacy.py` |
| SQL инжекция | **Активна защита** | параметризирани заявки, `text()` само с константи | `test_static_audit.py` |
| Изброяване / спам чрез имейли и форми | **Активна защита** | лимити, cooldown, дневен таван, без поща към кандидата | `test_email_account.py` |
| XSS / SSTI / prototype pollution | **Активна защита** | React/Compose екраниране, CSP, без шаблони, `extra="forbid"` | `test_static_audit.py`, `net.test.ts`, smoke |
| Злонамерени файлове (exe, SVG, полиглот, bomb) | **Активна защита** | магически байтове, декодиране и пре-кодиране | `test_uploads.py` |
| Изтичане на GPS/EXIF | **Активна защита** | махат се в телефона и пак на сървъра (преди AI и диска) | `test_uploads.py` |
| Източване на AI квота/пари | **Активна защита** | резервация под ключалка, три тавана | `test_limits_ai.py` |
| Request smuggling | **Активна защита** (директен достъп) | h11, отказ на двусмислени заглавки | `test_live_server.py` |
| HTTP/2 rapid reset | **Не е изложено** | uvicorn не говори HTTP/2; при прокси виж долу | `test_live_server.py` |
| Cache poisoning | **Активна защита** | `no-store`, проверка на `Host` | `test_http_hardening.py` |
| Подправени IP заглавки | **Активна защита** | не се вярва без `TRUSTED_PROXIES` | `test_live_server.py` |
| SAML (signature wrapping и пр.) | **Не е изложено** | няма SAML библиотека, крайна точка или SSO | статичен одит, 404 |
| nOAuth (поемане на акаунт чрез имейл claim) | **Не е изложено** | няма OAuth/OIDC вход; самоличността е UUID `sub` от наш токен, не имейл | статичен одит, 404 |
| GraphQL alias / batching злоупотреба | **Не е изложено** | само REST; няма GraphQL зависимост или `/graphql` | статичен одит, 404 |
| Повторна употреба / brute force на имейл код (2FA) | **Активна защита** | `used_at`, 5 опита, ≤5 кода/час, ключалка на реда | `test_email_account.py` |
| Padding oracle | **Не е изложено** | няма симетрично криптиране (CBC/ECB); само bcrypt и HMAC | статичен одит |
| XXE (четене на файлове) | **Не е изложено** | няма XML парсер; SVG/XML качвания се отхвърлят; XML тяло не се приема | `test_uploads.py`, `test_http_hardening.py` |
| WebSocket hijacking | **Изключено** | `ws="none"` + middleware, което затваря всяко ръкостискане | `test_http_hardening.py`, `test_live_server.py` |
| Двойни плащания / абонаменти | **Няма плащания** | няма платежен код; `idempotency.py` е моделът за ползване, ако се добавят | `test_pagination_duplicates.py` |

## Известни ограничения (не са решени)

* Политиките са **чернови, не правен съвет**. Липсват име и адрес на администратора на данни (изискване на GDPR).
* Свободно копие на данните (преносимост) се дава само по имейл — няма бутон за експорт.
* Регистрацията връща 409 за зает имейл — така може да се провери дали имейл съществува (ограничено от лимита).
  Пълното решение изисква потвърждение по имейл.
* Лимитът за грешни пароли по имейл позволява някой нарочно да заключи чужд вход за до 15 минути.
* Ограниченията на заявките и кешът са в паметта на **един** процес (при няколко — Redis).
* Снимките в `/uploads` са достъпни за всеки, който знае произволния (122-битов) адрес.
* JWT не може да се отмени преди изтичане (7 дни); в Android се пази в DataStore без криптиране.
* AI разходът е **оценка** (брой × `AI_COST_PER_CALL_EUR`). Сложи бюджет и при самия доставчик.
* Тялото на заявка (до ~5 MB) се прочита преди проверката на токена.
* Снимка или инструмент може да съдържа инструкции към AI модела (prompt injection); отговорът се валидира по схема и
  се показва само като текст.
* Коментарите не са страницирани — връщат се най-новите 200.
* Няма HTTPS: преди публикуване сложи reverse proxy и смени `BASE_URL` в release билда.
* Преносимият PostgreSQL ползва superuser за приложението; за production създай отделна роля с минимални права.

## Reverse proxy (за production — препоръка, не е тествана тук)

HTTP/2 и TLS трябва да спират в проксито. Пример за nginx (ползвай актуална версия — защитите срещу HTTP/2 rapid reset
са от 1.25.3 нагоре):

```nginx
http2_max_concurrent_streams 64;
keepalive_requests           1000;
client_max_body_size         6m;
client_header_timeout        15s;
client_body_timeout          15s;
limit_conn_zone $binary_remote_addr zone=perip:10m;

location / {
    limit_conn perip 20;
    proxy_pass              http://127.0.0.1:8000;
    proxy_http_version      1.1;
    proxy_request_buffering on;                      # проксито прочита цялата заявка (срещу smuggling/slowloris)
    proxy_set_header        Host $host;
    proxy_set_header        X-Forwarded-For $remote_addr;   # презаписва, не допълва
    proxy_read_timeout      60s;
}
```

После задай `APP_ENV=production`, `TRUSTED_PROXIES=127.0.0.1`, `ALLOWED_HOSTS=твоят.домейн` и силна парола за базата.
Остави `--limit-concurrency` (в `serve.py`) включен.

## Лимити, квоти и таймаути

Всички стойности се сменят в `backend-python\.env` (виж `.env.example`). При превишаване: **429** + `Retry-After`.

| Крайна точка | По IP | По потребител |
|---|---|---|
| `POST /api/auth/login` | 10 / мин | 10 грешни опита / 15 мин (по имейл) |
| `POST /api/auth/register` | 5 / 10 мин | — |
| `verify-*`, `resend-code`, `unsubscribe` | 10 / мин | resend: 1 / 60 s на имейл; ≤5 кода / час |
| `DELETE /api/profile/me` | — | 10 / 15 мин |
| `POST /api/public/admin-request` | 3 / час | 3 / ден на имейл; ≤30 писма / ден общо |
| `GET /api/public/stats` | 60 / мин | кеш 60 s |
| `POST /api/scans/analyze` | 6 / мин | 6 / мин |
| `POST /api/hub/posts` | 40 / мин | 5 / мин |
| `GET /api/hub/posts`, коментари | 120 / мин | 120 / мин |
| харесване, коментар | 120 / мин | 40 / мин |

| AI таван | Настройка | По подразбиране |
|---|---|---|
| Анализи на потребител за ден | `MAX_USER_SCANS_PER_DAY` | 15 |
| Всички извиквания за ден | `MAX_GLOBAL_AI_CALLS_PER_DAY` | 200 |
| Прогнозен разход за месец | `MAX_MONTHLY_AI_SPEND_EUR` | 10 € |
| Оценка за едно извикване | `AI_COST_PER_CALL_EUR` | 0,01 € |

Таваните се следят в `ai_usage_logs` (`quota.py`), периодите са по UTC, неуспешните извиквания също се броят, а `0`
спира AI анализа. Текущото състояние се вижда в **Табло** на админ панела.

**Двойно изпращане** (`idempotency.py`): `Idempotency-Key` на `analyze` и `hub/posts` (24 ч.); без ключ същата снимка до
30 s не се анализира повторно. В базата: уникален `lower(email)`, `PRIMARY KEY (post_id, user_id)` на
`hub_post_likes`, `UNIQUE (author_id, ai_idea_id)` на `hub_posts`. Бутоните са неактивни, докато заявката тече.

**Таймаути:** AI общо 25 s (504 при изтичане); админ панел 25 s (CSV 60 s); Android connect 10 / read 40 / write 30 /
общо 60 s.

## Снимки

Сървър (`images.py`): таван **5 MB** (конфигурацията може само да го намали), само JPEG/PNG/WebP по съдържание,
до 40 мегапиксела, изправяне по EXIF, смаляване до **1280 px**, JPEG q82 (WebP при прозрачност), без EXIF/GPS/XMP.
Android (`data/ImageUtils.kt`): същото смаляване и изправяне преди качване. JSON отговорите над 1 KB са с GZip.

## Индекси, пагинация и кеш

| Индекс (`database/schema.sql`, `models.py`) | Колони |
|---|---|
| `idx_scanned_items_user` | `scanned_items (user_id, created_at DESC)` |
| `idx_hub_posts_status_category` | `hub_posts (status, category, created_at DESC)` — `status` е модерационният статус |
| `idx_hub_comments_post` | `hub_comments (post_id, created_at)` |
| `idx_profiles_city` | `profiles (city)` |
| `uq_users_email` | `users (lower(email))`, уникален |

Всеки външен ключ има индекс (проверява се от тест).

**Пагинация:** `?page=&limit=` (по подразбиране 20, максимум 50) за `/api/hub/posts`, `/api/scans/my`,
`/api/admin/users`, `/api/admin/hub-posts`, `/api/admin/scans`; отговорът е
`{ items, total, page, limit, pages, has_next }`. Админ панелът има бутони за страници, Android — „Покажи още“.
Списъците не правят N+1 заявки, а KPI в таблото са една заявка.

**Кеш:** таблото и системните настройки — 30 s на сървъра (`cache.py`), инвалидира се при запис през API-то (запис
директно в SQL се вижда след изтичането). Админ панелът пази GET отговори 15 s в паметта; всеки запис, изход и бутонът
„Обнови“ ги изчистват. HTTP кеширането на API отговори е изключено.

## Състояния в интерфейса

| Екран | Зареждане | Празно (с Майстор Ежко) | Грешка + повторен опит |
|---|---|---|---|
| Админ: Табло, Потребители, Модерация, Журнал, Настройки, SQL статус | да | да | да |
| Android: Начало, Хъб | да | да | да |
| Android: коментари | да | текст | да |
| Android: Идеи | покривало при анализ | да | повторен опит със същата снимка |
| Android: старт без връзка | да | да | да |
| Android: Настройки | да | — | да |
| Android: Вход, Регистрация, Профил | да | — | съобщение; бутонът остава за нов опит |

## Архивиране и възстановяване

```bat
backup-db.bat                                   :: backups\reuse_ai_ГГГГММДД_ЧЧММСС.sql
restore-db.bat                                  :: най-новият архив (пита за потвърждение: RESTORE)
restore-db.bat backups\reuse_ai_....sql         :: конкретен архив
```

Ползват `pg_dump` / `psql` от `.tools\pgsql\bin`, PATH или `C:\Program Files\PostgreSQL`. Преди възстановяване текущите
данни се записват в `backups\pre_restore_*.sql`; самото възстановяване е в една транзакция. Спри бекенда преди това.
Архивите съдържат лични данни и хешове на пароли (`backups/` е в `.gitignore`). **Качените снимки не са в архива** —
копирай `backend-python\uploads` отделно.

## Тестове

PostgreSQL трябва да работи. Тестовете ползват отделна база `reuse_ai_test` и никога не викат истински AI доставчик.
Тестът за архивиране само **чете** живата база и я възстановява във временна.

```bat
cd backend-python
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m pytest tests

cd ..\website
npm test && npm run build

cd ..\admin-electron
npm test            :: мрежова логика
npm run smoke       :: билд + проверка на защитите в истински Electron прозорец

cd ..\mobile-android
gradlew.bat testDebugUnitTest assembleDebug
```

### Последен проверен резултат (28.11.2026; Windows 11, Python 3.14, PostgreSQL 16.4, Node 24)

```text
backend   483 passed (вкл. криптиране, Turnstile, криптиран архив → възстановяване)
website   npm test 6/6 · npm run build без грешки · npm audit: 0 vulnerabilities
admin     npm test 7/7 · npm run build без грешки · SMOKE OK (12 checks) · npm audit: 0 vulnerabilities
android   testDebugUnitTest 11/11 · assembleDebug BUILD SUCCESSFUL (1 предупреждение: остаряла икона Send)
```

## Структура на базата

`users`, `profiles`, `user_settings`, `scanned_items`, `ai_ideas`, `hub_posts` (→ `ai_ideas`), `hub_post_likes`,
`hub_comments`, `admin_moderation_logs`, `system_settings`, `disposal_guidelines`, `ai_usage_logs`, `idempotency_keys`, `email_verification_codes`, `admin_applications`.

## Ръчно стартиране

```bat
:: бекенд
cd backend-python
.venv\Scripts\python -m app.serve

:: админ панел
cd admin-electron && npm install && npm start

:: Android (емулатор вече стартиран)
cd mobile-android && gradlew.bat installDebug
```

## Проблеми

* **Админ панелът казва „Няма връзка с бекенда“** — стартирай `start-backend.bat` и натисни „Обнови“.
* **Емулаторът е `unauthorized` в adb** — липсва `%USERPROFILE%\.android\adbkey.pub`:
  `adb pubkey %USERPROFILE%\.android\adbkey > %USERPROFILE%\.android\adbkey.pub`, после рестартирай емулатора.
* **Gradle иска JDK 17** — скриптът ползва JBR на Android Studio; иначе задай `JAVA_HOME`.
* **Порт 8000/5432 е зает** — `stop-all.bat` или спри другия процес.
* **„Невалидна или изтекла сесия“ след обновяване** — токените вече изискват поле `type`; влез отново веднъж.
* **429 при тестване** — изчакай посоченото време или увеличи `RATE_*` в `.env`.

Състояние на разработката и какво е тествано: `PROGRESS.txt`.
