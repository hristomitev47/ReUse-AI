# ReUse AI — интелигентен помощник за повторна употреба на вещи

Снимаш вещ → AI разпознава материала, преценява ремонтируемостта и предлага ремонт, преправяне или подходящо
предаване. Най-добрите идеи се споделят в **Еко Хъба**, а администраторите ги модерират от десктоп панел.

| Част | Папка | Технологии |
|---|---|---|
| Мобилно приложение | `mobile-android/` | Kotlin, Jetpack Compose, Retrofit, DataStore, Coil |
| Админ панел (PC) | `admin-electron/` | Electron, React, TypeScript, Vite, Tailwind |
| API | `backend-python/` | FastAPI, SQLAlchemy 2, Pydantic v2, bcrypt, PyJWT |
| База данни | `database/` | PostgreSQL 16 (`schema.sql`, `seed.sql`) |
| Уеб визуален макет | `src/` (корен) | React + Vite (само макет, без логика) |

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
| `install-portable-postgres.bat` | По желание: сваля преносим PostgreSQL в `.tools\` (без администраторски права) |

### PostgreSQL — кой вариант се използва
`start-backend.bat` опитва по ред:
1. вече работещ PostgreSQL на `127.0.0.1:5432`;
2. **Docker** — `docker compose up -d postgres` (виж `docker-compose.yml`);
3. преносим PostgreSQL в `.tools\pgsql` (инсталира се с `install-portable-postgres.bat`).

Ако ползваш собствен PostgreSQL, създай празна база `reuse_ai` и задай `DATABASE_URL` в `backend-python\.env`
(пример има в `.env.example`). Схемата и началните данни се прилагат автоматично при всеки старт (идемпотентно).

## Достъп

Паролите са в **`CREDENTIALS.txt`** (в `.gitignore` — не го качвай и не го споделяй).

* **Админ панел:** `admin@reuseai.bg` + паролата от `CREDENTIALS.txt`
* **Демо потребители в приложението:** например `milena.dimitrova@example.bg` (паролата е в `CREDENTIALS.txt`)
* **Нови регистрации** от телефона се записват в SQL и се виждат в панела след бутона **„Обнови“**.
* Смяна на админ паролата: генерирай bcrypt хеш и обнови реда на `admin@reuseai.bg` в таблица `users`, или задай
  нова парола в `database/seed.sql` преди първо стартиране на нова база. **Сменяй всички начални пароли преди публикуване.**

## AI сканиране

Анализът на снимки ползва реален AI доставчик. Добави **един** ключ в `backend-python\.env` и рестартирай бекенда:

```env
AI_PROVIDER=anthropic        # anthropic | openai | gemini
AI_MODEL=claude-sonnet-5-5
ANTHROPIC_API_KEY=...
```

Без ключ `POST /api/scans/analyze` връща **503** с `{ "detail": { "ai_configured": false, "warning": ..., "message": ... } }` —
приложението показва ясно съобщение, а резултатите не се измислят.

## API (накратко)

Документация: <http://127.0.0.1:8000/docs>

* Auth: `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me`
* Сканиране: `POST /api/scans/analyze`, `GET /api/scans/my`
* Хъб: `GET/POST /api/hub/posts`, `POST /api/hub/posts/{id}/like`, `GET/POST /api/hub/posts/{id}/comments`
* Профил: `GET/PUT /api/profile`, `GET/PUT /api/settings`
* Админ (само роля `admin`): `/api/admin/dashboard`, `users`, `hub-posts`, `scans`, `settings`, `db-status`, `export/csv`

## Сигурност

JWT (ролята се чете от базата при всяка заявка), bcrypt, `require_admin` за `/api/admin/*`, ограничаване на заявките,
проверка на качените снимки (JPEG/PNG/WebP по съдържание, до 8 MB), само параметризирани SQL заявки, CORS списък,
CSV защита от формули, общ обработчик на грешки без технически детайли, тайни само в `.env`.
Мобилното приложение допуска HTTP само в debug билд и само към `10.0.2.2` / `127.0.0.1` / `localhost`.

## Структура на базата

`users`, `profiles`, `user_settings`, `scanned_items`, `ai_ideas`, `hub_posts` (→ `ai_ideas`), `hub_post_likes`,
`hub_comments`, `admin_moderation_logs`, `system_settings`, `disposal_guidelines`.

## Ръчно стартиране

```bat
:: бекенд
cd backend-python
.venv\Scripts\python -m uvicorn app.main:app --port 8000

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

Състояние на разработката и какво е тествано: `PROGRESS.txt`.
