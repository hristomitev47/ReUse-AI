import re
from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent

# Твърд таван за качване — конфигурацията може само да го намали.
HARD_MAX_UPLOAD_MB = 5

_PLACEHOLDER_PREFIXES = ("смени-ме", "change-me", "changeme", "change_me", "secret", "password", "your-", "your_", "example")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BASE_DIR / ".env", extra="ignore")

    # "production" добавя още проверки (виж validate_settings) и спира /docs и демо данните.
    app_env: Literal["development", "production"] = "development"

    database_url: str = "postgresql+psycopg://reuse_ai:reuse_ai_pass@127.0.0.1:5432/reuse_ai"
    # local: снимките са файлове в uploads/. db: в таблица media_blobs (за облак с временен диск).
    storage_mode: Literal["local", "db"] = "local"
    # Ако в базата няма администратор, се създава с ADMIN_CONTACT_EMAIL и тази парола (поне 12 знака).
    admin_bootstrap_password: SecretStr = SecretStr("")
    # Имейли през HTTPS (Brevo) за хостинги, които блокират SMTP (напр. безплатния план на Render).
    brevo_api_key: SecretStr = SecretStr("")
    # Имейли през HTTPS към Google Apps Script на пощата на проекта (scripts/google-apps-script-email.js).
    email_webhook_url: str = ""
    email_webhook_secret: SecretStr = SecretStr("")
    # Render ги задава сам.
    render_external_hostname: str = ""
    render_external_url: str = ""

    @field_validator("email_webhook_url")
    @classmethod
    def trim_url(cls, v: str) -> str:
        return v.strip()

    @field_validator("database_url")
    @classmethod
    def use_psycopg3(cls, v: str) -> str:
        """Neon/Render дават postgres:// или postgresql://."""
        for prefix in ("postgres://", "postgresql://"):
            if v.startswith(prefix):
                return "postgresql+psycopg://" + v[len(prefix):]
        return v

    jwt_secret: str = ""
    # Криптиране в покой — само от .env (scripts/make_env.py ги генерира). Загубен ключ = загубени данни.
    data_encryption_key: SecretStr = SecretStr("")
    blind_index_key: SecretStr = SecretStr("")
    backup_encryption_key: SecretStr = SecretStr("")

    # Cloudflare
    turnstile_secret_key: SecretStr = SecretStr("")
    turnstile_verify_url: str = "https://challenges.cloudflare.com/turnstile/v0/siteverify"
    trust_cloudflare_headers: bool = False  # CF-Connecting-IP само от локалния cloudflared / доверено прокси
    cors_origin_patterns: str = ""  # напр. https://*.workers.dev,https://*.pages.dev
    jwt_expire_minutes: int = 60 * 24 * 7
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    # Приети стойности на Host заглавката (защита срещу DNS rebinding / Host injection).
    allowed_hosts: str = "localhost,127.0.0.1,10.0.2.2"
    # IP адреси/мрежи на reverse proxy, чийто X-Forwarded-For се приема. Празно = не се вярва на никого.
    trusted_proxies: str = ""

    ai_provider: str = "gemini"
    ai_model: str = "gemini-3.8-flash"
    anthropic_api_key: str = ""
    openai_api_key: str = ""
    gemini_api_key: str = ""
    ai_timeout_seconds: float = 25.0

    # Тавани за разход на AI (0 = спира напълно AI анализа)
    max_user_scans_per_day: int = 15
    max_global_ai_calls_per_day: int = 200
    max_monthly_ai_spend_eur: float = 10.0
    ai_cost_per_call_eur: float = 0.01  # ОЦЕНКА за едно извикване, не фактурирана сума

    upload_dir: str = "uploads"
    max_upload_mb: int = HARD_MAX_UPLOAD_MB

    # Ограничения на заявките (брой за прозорец)
    rate_login_per_min: int = 10
    rate_login_failures_per_15min: int = 10
    rate_register_per_10min: int = 5
    rate_feed_per_min: int = 120
    rate_post_per_min: int = 5
    rate_write_per_min: int = 40
    rate_scan_per_min: int = 6

    # --- имейл (Gmail SMTP). SMTP_PASSWORD се чете САМО от средата / backend-python/.env ---
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_user: str = "reuseai.project@gmail.com"
    smtp_password: SecretStr = SecretStr("")  # SecretStr: не се показва в repr/логове
    email_from: str = "ReUse AI <reuseai.project@gmail.com>"
    admin_contact_email: str = "reuseai.project@gmail.com"
    public_api_url: str = "http://127.0.0.1:8000"  # основа на линковете за отписване
    # Към тези домейни НИКОГА не се изпраща (демо акаунтите от seed.sql са на чужди/несъществуващи домейни).
    local_only_email_domains: str = "example.com,example.net,example.org,example.bg,reuseai.bg"
    # Само за локална разработка: администраторът влиза без код. Забранено в production.
    skip_admin_email_code: bool = False

    code_ttl_minutes: int = 10
    code_resend_cooldown_seconds: int = 60
    max_codes_per_hour: int = 5
    rate_verify_per_min: int = 10
    rate_public_per_min: int = 60
    rate_media_per_min: int = 300  # снимки и /health
    rate_admin_request_per_hour: int = 3
    max_admin_request_emails_per_day: int = 30

    cache_ttl_seconds: int = 30
    body_read_timeout_seconds: float = 30.0

    @property
    def smtp_secret(self) -> str:
        # Google показва паролата на групи с интервали, а често се поставя и в кавички — махаме и двете.
        value = self.smtp_password.get_secret_value().strip().strip("\"'")
        return "".join(value.split())

    @property
    def webhook_secret(self) -> str:
        return self.email_webhook_secret.get_secret_value().strip()

    @property
    def local_only_domains(self) -> set[str]:
        return {d.strip().lower() for d in self.local_only_email_domains.split(",") if d.strip()}

    @property
    def cors_regex(self) -> str:
        """file:// и null за Electron + шаблоните от CORS_ORIGIN_PATTERNS ('*' = един или повече поддомейни)."""
        parts = ["file://", "null"]
        for pattern in self.cors_origin_patterns.split(","):
            pattern = pattern.strip().rstrip("/")
            if pattern:
                parts.append(r"[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*".join(re.escape(p) for p in pattern.split("*")))
        return "^(" + "|".join(parts) + ")$"

    @property
    def cors_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def allowed_hosts_list(self) -> list[str]:
        hosts = [h.strip() for h in self.allowed_hosts.split(",") if h.strip()]
        return hosts + ([self.render_external_hostname] if self.render_external_hostname else [])

    @property
    def upload_path(self) -> Path:
        p = Path(self.upload_dir)
        return p if p.is_absolute() else BASE_DIR / p

    @property
    def max_upload_bytes(self) -> int:
        return max(1, min(self.max_upload_mb, HARD_MAX_UPLOAD_MB)) * 1024 * 1024

    @property
    def ai_key(self) -> str:
        keys = {"anthropic": self.anthropic_api_key, "openai": self.openai_api_key, "gemini": self.gemini_api_key}
        return keys.get(self.ai_provider.lower(), "")


def validate_settings(s: Settings) -> None:
    """Отказва стартиране със слаби тайни. Проверката за JWT_SECRET важи във ВСИЧКИ режими."""
    secret = s.jwt_secret
    if len(secret) < 32 or len(set(secret)) < 10 or secret.lower().startswith(_PLACEHOLDER_PREFIXES):
        raise RuntimeError(
            "JWT_SECRET липсва или е слаб. Задай случаен низ от поне 32 символа: "
            'python -c "import secrets; print(secrets.token_urlsafe(48))"'
        )
    if "*" in s.cors_list or "*" in s.allowed_hosts_list:
        raise RuntimeError("CORS_ORIGINS и ALLOWED_HOSTS не може да съдържат '*'.")
    for pattern in filter(None, (p.strip() for p in s.cors_origin_patterns.split(","))):
        # "*" само като ляв поддомейн под истински домейн: https://*.pages.dev
        host = pattern.removeprefix("https://")
        if not pattern.startswith("https://") or host.count("*") != 1 or not host.startswith("*.") or "." not in host[2:]:
            raise RuntimeError(f"CORS_ORIGIN_PATTERNS: невалиден шаблон '{pattern}' (пример: https://*.pages.dev).")
    if s.email_webhook_url:
        url = urlsplit(s.email_webhook_url)
        local_test = s.app_env == "development" and url.scheme == "http" and url.hostname in ("127.0.0.1", "localhost")
        if not url.hostname or not (url.scheme == "https" or local_test):
            raise RuntimeError("EMAIL_WEBHOOK_URL трябва да е https://... (адресът на Apps Script, завършващ на /exec).")
        if len(s.webhook_secret) < 32:
            raise RuntimeError("EMAIL_WEBHOOK_SECRET липсва или е под 32 знака.")
    if s.app_env == "production" and "reuse_ai_pass" in s.database_url:
        raise RuntimeError("APP_ENV=production: смени паролата по подразбиране в DATABASE_URL.")
    if s.app_env == "production":
        if s.skip_admin_email_code:
            raise RuntimeError("APP_ENV=production: SKIP_ADMIN_EMAIL_CODE не е позволен.")
        if not (s.email_webhook_url or s.brevo_api_key.get_secret_value() or s.smtp_secret):
            raise RuntimeError("APP_ENV=production: задай EMAIL_WEBHOOK_URL, BREVO_API_KEY или SMTP_PASSWORD — "
                               "иначе кодовете не се изпращат.")


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    validate_settings(s)
    from .crypto import decode_key  # тук, за да няма цикличен import

    for name in ("data_encryption_key", "blind_index_key"):
        decode_key(getattr(s, name).get_secret_value(), name.upper())
    return s
