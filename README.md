# ReUse AI ♻️

Културата „счупи се – хвърли го“ и планираното остаряване превръщат поправими домакински вещи в отпадък, защото хората не знаят дали и как да ги спасят.
ReUse AI превръща една снимка в стъпки за ремонт от изкуствен интелект, идеи за повторна употреба и споделяне с общността.

## Разпознаване от снимка

- Освен основната вещ AI описва до 7 други предмета; имената им се добавят към описанието.
- Марка се приема само ако на снимката личи надпис или лого. При увереност под 60% описанието започва с предупреждение.
- Тъмните снимки се изсветляват преди анализа.
- Марката, цветовете, състоянието и увереността идват от API в полето `recognition`; приложенията още не ги показват отделно.

## Технологии

| Част | Технологии |
|---|---|
| Мобилно приложение | Android Studio, Kotlin, Jetpack Compose, Retrofit, Coil |
| Админ панел (PC) | Electron, React, TypeScript, Vite, Tailwind |
| Уебсайт | React, TypeScript, React Bits, Kokonut UI, Cloudflare Workers |
| Бекенд | Python, FastAPI, SQLAlchemy, Gemini 3.8 Flash Vision (`google-genai`), Gmail SMTP |
| Сигурност | AES-256-GCM, JWT, bcrypt, Cloudflare Turnstile |
| Облак | PostgreSQL в Neon + API в Render (локално: PostgreSQL 16) |

## Структура

```text
mobile-android/   Android приложение
admin-electron/   админ панел за компютър
website/          публичен сайт (+ текстовете на политиките)
backend-python/   FastAPI API, тестове, Dockerfile
database/         schema.sql, reference.sql, seed.sql (демо)
scripts/          стартиране, APK, архивиране, тунел
start-all.bat · stop-all.bat · render.yaml · docker-compose.yml
```

## Пускане в облака

**1. Neon (база):** създай проект и копирай connection string-а (`postgresql://...?sslmode=require`).

**2. Render (API):** *New → Blueprint* → това хранилище (`render.yaml`). Попълни:

| Променлива | Стойност |
|---|---|
| `DATABASE_URL` | от Neon |
| `DATA_ENCRYPTION_KEY`, `BLIND_INDEX_KEY` | по 32 случайни байта в base64 (`python scripts/make_env.py` ги прави в `.env`) |
| `ADMIN_BOOTSTRAP_PASSWORD` | поне 12 знака; след първия старт я изтрий |
| `EMAIL_WEBHOOK_URL`, `EMAIL_WEBHOOK_SECRET` | имейлите по HTTPS, виж по-долу |
| `GEMINI_API_KEY`, `TURNSTILE_SECRET_KEY`, `CORS_ORIGINS` | AI, защита на формата, адресът на сайта |

> ⚠ **Безплатният Render блокира SMTP.** Кодовете тръгват от `reuseai.project@gmail.com` през Google Apps Script:
> инструкциите са в началото на `scripts/google-apps-script-email.js` (лимит около 100 имейла на ден).
> Резерви: `BREVO_API_KEY`, а локално `SMTP_PASSWORD`. Услугата „заспива“: първата заявка отнема около минута.

Проверка: `https://<услугата>.onrender.com/health` → `200`. Ако кодовете не пристигат, виж в лога на Render
редовете `ИМЕЙЛ:` — показват кои пътища за изпращане вижда сървърът (без тайни).


**3. Android и админ панел:** сложи адреса в `mobile-android/gradle.properties` →
`REUSE_CLOUD_API_URL=https://<услугата>.onrender.com/`, после `scripts\build-apk.bat`.
За админ панела: `VITE_API_BASE_URL=...` в `admin-electron/.env.local`.

## Локален старт (Windows)

Нужни: Python 3.11+, Node 20+, Android Studio. Без PostgreSQL: `scripts\install-portable-postgres.bat`.

| Команда | Какво прави |
|---|---|
| `start-all.bat` | бекенд + админ панел + емулатор (сочи локалния бекенд) |
| `stop-all.bat` | спира всичко |
| `scripts\start-phone.bat` | приложението на истински телефон по USB (`nobuild` — само отваря) |
| `scripts\start-website.bat` | сайтът на <http://localhost:5174> |
| `scripts\build-apk.bat [URL]` | APK към облака в сайта; `http://` адрес — само локален тест. Не публикувай, ако предупреди |
| `scripts\backup-db.bat`, `scripts\restore-db.bat` | криптиран архив `backups\*.sql.enc` и възстановяване |
| `scripts\start-cloudflare-tunnel.bat` | временен HTTPS адрес към локалния API |

**Локално с базата в Neon:** сложи адреса в `DATABASE_URL` — `start-backend.bat` тогава не пуска локален PostgreSQL.
Render трябва да получи **същите** ключове за криптиране. `backup-db.bat` иска `pg_dump` поне колкото сървъра
(преносимият е 16, Neon е по-нов) — дотогава разчитай на възстановяването в Neon.

**Админ вход:** `reuseai.project@gmail.com` (същият адрес, който праща кодовете) + паролата от `CREDENTIALS.txt`.

Тайните са само в `backend-python\.env` (пример: `.env.example`). **Пази копие на ключовете за криптиране** — без тях
данните са загубени. Локално, ако имейлът не тръгне, кодът се изписва в прозореца на бекенда.
Gmail изисква 16-знакова „парола за приложения“; проверка в `backend-python`:
`.venv\Scripts\python -m app.email_service test`.

## Сигурност и поверителност

- **Вход:** bcrypt + 6-цифрен код от `reuseai.project@gmail.com` (еднократен, 5 опита), после JWT (само HS256).
- **Криптиране:** AES-256-GCM за имейли, „За мен“, кандидатури, снимки и архиви; търсене по HMAC blind index.
- **Достъп:** всеки вижда само своите данни; `/api/admin/*` само за администратор; Turnstile на публичната форма.
- **Лимити:** ограничение на заявките (429) и дневни/месечни тавани за разхода за AI.
- **HTTP:** строг HTTP/1.1, лимити на тяло и връзки. Бавни **заглавки** uvicorn не прекъсва — не излагай API-то без
  прокси отпред (Cloudflare/Render).
- **Качвания:** проверка по съдържание, до 5 MB, пре-кодиране без EXIF/GPS.
- **GDPR:** събират се минимум данни; изтриване на профила с всички данни и отписване от имейли.
- **Проверки:** `pytest`, вкл. истински криптиран архив → възстановяване; `npm test` в `website/` и `admin-electron/`.

Тестовете ползват само PostgreSQL на този компютър (никога Neon):

```bat
powershell -ExecutionPolicy Bypass -File scripts\start_postgres.ps1
cd backend-python
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m pytest tests
```

Състояние и история на проверките: `PROGRESS.txt`. Политиките са чернови и не са правен съвет.
Контакт: reuseai.project@gmail.com
