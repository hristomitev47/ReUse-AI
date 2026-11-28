-- ReUse AI — PostgreSQL схема (Фаза 2). Идемпотентна: безопасно се изпълнява при всеки старт на бекенда.
-- Няма географски/картови таблици — функцията „Карта“ не е част от продукта.
-- Категории и статуси са TEXT + CHECK (вместо ENUM), за да е лесно да се добавят нови стойности.

-- ---------------------------------------------------------------------------
-- users — акаунти и автентикация
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS users (
    id             UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    password_hash  TEXT NOT NULL,                              -- bcrypt; никога парола в чист вид
    role           TEXT NOT NULL DEFAULT 'user'   CHECK (role IN ('user', 'moderator', 'admin')),
    status         TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'suspended', 'deleted')),
    is_verified    BOOLEAN NOT NULL DEFAULT FALSE,             -- потвърден от администратор (значка „Верифициран“)
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_login_at  TIMESTAMPTZ
);
COMMENT ON TABLE  users IS 'Акаунти в ReUse AI (мобилно приложение и административен панел).';
COMMENT ON COLUMN users.status IS 'suspended = блокиран от модератор; deleted = меко изтриване (GDPR).';

-- ---------------------------------------------------------------------------
-- profiles — публичен профил (1:1 с users)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS profiles (
    user_id        UUID PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    display_name   VARCHAR(60) NOT NULL,
    city           VARCHAR(80) NOT NULL DEFAULT 'София',
    neighborhood   VARCHAR(80),
    avatar_url     TEXT,
    tools          TEXT[] NOT NULL DEFAULT '{}',               -- „Инструменти у дома“
    skills         TEXT[] NOT NULL DEFAULT '{}',
    eco_level      SMALLINT NOT NULL DEFAULT 1 CHECK (eco_level BETWEEN 1 AND 10),  -- 4 = „Майстор на вещите“
    eco_points     INTEGER  NOT NULL DEFAULT 0 CHECK (eco_points >= 0),
    kg_saved       NUMERIC(8,2) NOT NULL DEFAULT 0,
    co2_saved_kg   NUMERIC(8,2) NOT NULL DEFAULT 0,
    eur_saved      NUMERIC(8,2) NOT NULL DEFAULT 0,
    streak_days    INTEGER NOT NULL DEFAULT 0,
    updated_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);
COMMENT ON TABLE  profiles IS 'Профил и Еко-паспорт; броят сканирания и публикации се смята в реално време от scanned_items / hub_posts.';
COMMENT ON COLUMN profiles.tools IS 'Филтрира стъпките за ремонт според наличните инструменти.';

-- ---------------------------------------------------------------------------
-- user_settings — комфорт за очите, град, известия, поверителност (1:1 с users)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS user_settings (
    user_id               UUID PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    theme                 TEXT NOT NULL DEFAULT 'warm_linen' CHECK (theme IN ('warm_linen', 'dark_moss')),
    auto_dark_in_evening  BOOLEAN NOT NULL DEFAULT TRUE,
    larger_text           BOOLEAN NOT NULL DEFAULT FALSE,
    notify_hub_activity   BOOLEAN NOT NULL DEFAULT TRUE,
    notify_new_ideas      BOOLEAN NOT NULL DEFAULT TRUE,
    profile_public        BOOLEAN NOT NULL DEFAULT TRUE,
    show_city_in_posts    BOOLEAN NOT NULL DEFAULT TRUE,
    updated_at            TIMESTAMPTZ NOT NULL DEFAULT now()
);
COMMENT ON TABLE user_settings IS 'Потребителски настройки; създава се заедно с users в една транзакция.';

-- ---------------------------------------------------------------------------
-- scanned_items — снимки, анализирани от AI
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS scanned_items (
    id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id          UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    photo_url        TEXT,
    title            VARCHAR(120) NOT NULL,
    category         TEXT NOT NULL DEFAULT 'other'
                     CHECK (category IN ('furniture', 'electronics', 'textile', 'kitchenware', 'toys', 'tools', 'other')),
    materials        TEXT[] NOT NULL DEFAULT '{}',
    repairability    SMALLINT CHECK (repairability BETWEEN 0 AND 10),
    safety_flags     TEXT[] NOT NULL DEFAULT '{}',
    disposal_tip     TEXT,
    ai_summary       TEXT,
    ai_model         VARCHAR(80),
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);
-- Допълнителни данни от разпознаването (само добавяне; старите редове остават NULL).
ALTER TABLE scanned_items ADD COLUMN IF NOT EXISTS recognition JSONB;
CREATE INDEX IF NOT EXISTS idx_scanned_items_user     ON scanned_items (user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_scanned_items_category ON scanned_items (category);
COMMENT ON TABLE  scanned_items IS 'Всяко сканиране на вещ със снимка и AI диагноза.';
COMMENT ON COLUMN scanned_items.disposal_tip IS 'Само текст: как да се изхвърли/предаде вещта, ако не може да се поправи.';

-- ---------------------------------------------------------------------------
-- ai_ideas — идеи за ремонт / преправяне / подаряване
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS ai_ideas (
    id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    scanned_item_id  UUID NOT NULL REFERENCES scanned_items(id) ON DELETE CASCADE,
    kind             TEXT NOT NULL CHECK (kind IN ('repair', 'upcycle', 'donate', 'dispose')),
    title            VARCHAR(140) NOT NULL,
    description      TEXT,
    steps            JSONB NOT NULL DEFAULT '[]'::jsonb,       -- [{"n":1,"text":"...","tool":"Отвертка"}]
    required_tools   TEXT[] NOT NULL DEFAULT '{}',
    difficulty       TEXT NOT NULL DEFAULT 'easy' CHECK (difficulty IN ('easy', 'medium', 'hard')),
    est_minutes      INTEGER CHECK (est_minutes > 0),
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_ai_ideas_item ON ai_ideas (scanned_item_id);
COMMENT ON TABLE ai_ideas IS 'AI идеи по сканирана вещ. Потребителят може да публикува идея в Еко Хъба (hub_posts).';

-- ---------------------------------------------------------------------------
-- hub_posts — публикации в Еко Хъба, винаги базирани на AI идея
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS hub_posts (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    author_id       UUID NOT NULL REFERENCES users(id)    ON DELETE CASCADE,
    ai_idea_id      UUID NOT NULL REFERENCES ai_ideas(id) ON DELETE CASCADE,
    caption         VARCHAR(500),
    category        TEXT NOT NULL DEFAULT 'other'
                    CHECK (category IN ('furniture', 'electronics', 'textile', 'kitchenware', 'toys', 'tools', 'other')),
    status          TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'featured', 'removed')),
    likes_count     INTEGER NOT NULL DEFAULT 0 CHECK (likes_count >= 0),
    comments_count  INTEGER NOT NULL DEFAULT 0 CHECK (comments_count >= 0),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (author_id, ai_idea_id)
);
CREATE INDEX IF NOT EXISTS idx_hub_posts_feed     ON hub_posts (status, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_hub_posts_category ON hub_posts (category);
COMMENT ON TABLE  hub_posts IS 'Еко Хъб: потребителите споделят AI идеи. Новите публикации са pending до модерация.';
COMMENT ON COLUMN hub_posts.status IS 'featured = „Избор на Ежко“, подчертана от модератор.';

-- ---------------------------------------------------------------------------
-- hub_post_likes — едно харесване на потребител за публикация
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS hub_post_likes (
    post_id     UUID NOT NULL REFERENCES hub_posts(id) ON DELETE CASCADE,
    user_id     UUID NOT NULL REFERENCES users(id)     ON DELETE CASCADE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (post_id, user_id)
);
COMMENT ON TABLE hub_post_likes IS 'Предотвратява повторно харесване; hub_posts.likes_count се поддържа от приложението.';

-- ---------------------------------------------------------------------------
-- hub_comments — коментари към публикации
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS hub_comments (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    post_id     UUID NOT NULL REFERENCES hub_posts(id) ON DELETE CASCADE,
    author_id   UUID NOT NULL REFERENCES users(id)     ON DELETE CASCADE,
    parent_id   UUID REFERENCES hub_comments(id) ON DELETE CASCADE,
    body        VARCHAR(1000) NOT NULL,
    is_removed  BOOLEAN NOT NULL DEFAULT FALSE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_hub_comments_post ON hub_comments (post_id, created_at);
COMMENT ON TABLE hub_comments IS 'Коментари и отговори под публикациите в Хъба.';

-- ---------------------------------------------------------------------------
-- admin_moderation_logs — одитен журнал на модераторските действия
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS admin_moderation_logs (
    id                 BIGSERIAL PRIMARY KEY,
    admin_id           UUID NOT NULL REFERENCES users(id),
    action             TEXT NOT NULL CHECK (action IN ('approve', 'feature', 'remove', 'restore', 'suspend_user', 'unsuspend_user', 'verify_user', 'edit_user')),
    target_post_id     UUID REFERENCES hub_posts(id)     ON DELETE SET NULL,
    target_comment_id  UUID REFERENCES hub_comments(id)  ON DELETE SET NULL,
    target_user_id     UUID REFERENCES users(id)         ON DELETE SET NULL,
    reason             VARCHAR(300),
    created_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_moderation_logs_admin ON admin_moderation_logs (admin_id, created_at DESC);
COMMENT ON TABLE admin_moderation_logs IS 'Журнал: кой администратор какво е одобрил, избрал, премахнал или редактирал.';

-- ---------------------------------------------------------------------------
-- system_settings — системна конфигурация (категории, правила за безопасност, градове)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS system_settings (
    key         TEXT PRIMARY KEY,
    value       JSONB NOT NULL,
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
COMMENT ON TABLE system_settings IS 'Редактируема от админ панела конфигурация: item_categories, safety_rules, cities.';

-- ---------------------------------------------------------------------------
-- disposal_guidelines — справочник: как се предава/изхвърля по материал и град
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS disposal_guidelines (
    id        SERIAL PRIMARY KEY,
    city      TEXT NOT NULL,                  -- '*' = за всички градове
    material  TEXT NOT NULL,                  -- напр. 'текстил', 'електроника (ЕЕО)'
    guidance  TEXT NOT NULL,                  -- кратък текстов съвет (без карта)
    UNIQUE (city, material)
);
COMMENT ON TABLE disposal_guidelines IS 'Справочни правила за предаване на отпадъци по градове; ползват се в текстовия съвет за изхвърляне.';

-- ===========================================================================
-- Укрепване (hardening): квоти за AI, идемпотентност, индекси и ограничения.
-- Всичко тук е идемпотентно и безопасно върху вече съществуваща база.
-- ===========================================================================

-- ai_usage_logs — всяко извикване към платения AI доставчик (дневни/месечни тавани)
CREATE TABLE IF NOT EXISTS ai_usage_logs (
    id            BIGSERIAL PRIMARY KEY,
    user_id       UUID REFERENCES users(id) ON DELETE SET NULL,   -- изтриването на профил не нулира тавана
    provider      VARCHAR(20) NOT NULL,
    model         VARCHAR(80) NOT NULL,
    status        TEXT NOT NULL DEFAULT 'reserved' CHECK (status IN ('reserved', 'success', 'failed')),
    est_cost_eur  NUMERIC(10,5) NOT NULL DEFAULT 0 CHECK (est_cost_eur >= 0),
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
COMMENT ON TABLE ai_usage_logs IS 'Брояч за таваните на AI разхода; est_cost_eur е оценка, не фактурирана сума.';

-- idempotency_keys — защита от двойно изпращане (сканиране, публикация)
CREATE TABLE IF NOT EXISTS idempotency_keys (
    user_id       UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    endpoint      VARCHAR(40)  NOT NULL,
    idem_key      VARCHAR(128) NOT NULL,
    request_hash  VARCHAR(64)  NOT NULL,
    resource_id   UUID,                                           -- NULL = още се обработва
    created_at    TIMESTAMPTZ  NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, endpoint, idem_key)
);

-- Индекси за външни ключове и чести филтри
CREATE INDEX IF NOT EXISTS idx_users_created              ON users (created_at DESC);
CREATE INDEX IF NOT EXISTS idx_profiles_city              ON profiles (city);
CREATE INDEX IF NOT EXISTS idx_scanned_items_created      ON scanned_items (created_at DESC);
CREATE INDEX IF NOT EXISTS idx_hub_posts_status_category  ON hub_posts (status, category, created_at DESC);  -- status = модерационен статус
CREATE INDEX IF NOT EXISTS idx_hub_posts_idea             ON hub_posts (ai_idea_id);
CREATE INDEX IF NOT EXISTS idx_hub_post_likes_user        ON hub_post_likes (user_id);
CREATE INDEX IF NOT EXISTS idx_hub_comments_author        ON hub_comments (author_id);
CREATE INDEX IF NOT EXISTS idx_hub_comments_parent        ON hub_comments (parent_id);
CREATE INDEX IF NOT EXISTS idx_moderation_logs_post       ON admin_moderation_logs (target_post_id);
CREATE INDEX IF NOT EXISTS idx_moderation_logs_comment    ON admin_moderation_logs (target_comment_id);
CREATE INDEX IF NOT EXISTS idx_moderation_logs_user       ON admin_moderation_logs (target_user_id);
CREATE INDEX IF NOT EXISTS idx_ai_usage_user_created      ON ai_usage_logs (user_id, created_at);
CREATE INDEX IF NOT EXISTS idx_ai_usage_created           ON ai_usage_logs (created_at);
CREATE INDEX IF NOT EXISTS idx_idempotency_created        ON idempotency_keys (created_at);

-- Ограничения на дължините. NOT VALID: важат веднага за нови/променени редове, без да чупят заварени данни;
-- след това се опитваме да ги валидираме и за старите.
DO $$
DECLARE
    c RECORD;
BEGIN
    FOR c IN SELECT * FROM (VALUES
        ('profiles',     'ck_profiles_display_name', $e$char_length(display_name) BETWEEN 2 AND 52 AND display_name !~ '[[:cntrl:]]'$e$),
        ('hub_posts',    'ck_hub_posts_caption_len', 'caption IS NULL OR char_length(caption) <= 500'),
        ('hub_comments', 'ck_hub_comments_body_len', 'char_length(body) BETWEEN 1 AND 500')
    ) AS t(tbl, name, expr)
    LOOP
        IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = c.name AND conrelid = c.tbl::regclass) THEN
            EXECUTE format('ALTER TABLE %I ADD CONSTRAINT %I CHECK (%s) NOT VALID', c.tbl, c.name, c.expr);
        END IF;
        IF EXISTS (SELECT 1 FROM pg_constraint WHERE conname = c.name AND conrelid = c.tbl::regclass AND NOT convalidated) THEN
            BEGIN
                EXECUTE format('ALTER TABLE %I VALIDATE CONSTRAINT %I', c.tbl, c.name);
            EXCEPTION WHEN check_violation THEN
                RAISE WARNING 'Има заварени редове, нарушаващи %; ограничението важи само за нови записи.', c.name;
            END;
        END IF;
    END LOOP;
END $$;

-- ===========================================================================
-- Имейл потвърждение, предпочитания, кандидатури за админ (Част 2)
-- ===========================================================================
ALTER TABLE users ADD COLUMN IF NOT EXISTS email_verified          BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE users ADD COLUMN IF NOT EXISTS email_marketing_opt_in  BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE users ADD COLUMN IF NOT EXISTS unsubscribed_at         TIMESTAMPTZ;

-- Минимизиране на данните: градът е по желание ('' = непосочен).
ALTER TABLE profiles ALTER COLUMN city SET DEFAULT '';
COMMENT ON COLUMN profiles.neighborhood IS 'Не се събира повече (минимизиране на данните); заварените стойности не се показват.';

-- Еднократни 6-цифрени кодове. Пази се само HMAC-SHA256, никога самият код.
CREATE TABLE IF NOT EXISTS email_verification_codes (
    id             BIGSERIAL PRIMARY KEY,
    user_id        UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    purpose        TEXT NOT NULL CHECK (purpose IN ('register', 'login', 'delete_account')),
    code_hash      VARCHAR(64) NOT NULL,
    attempts_left  SMALLINT NOT NULL DEFAULT 5 CHECK (attempts_left BETWEEN 0 AND 5),
    expires_at     TIMESTAMPTZ NOT NULL,
    used_at        TIMESTAMPTZ,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_email_codes_user    ON email_verification_codes (user_id, purpose, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_email_codes_created ON email_verification_codes (created_at);

-- Кандидатури за администратор/модератор от публичния сайт
CREATE TABLE IF NOT EXISTS admin_applications (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    full_name   VARCHAR(80)   NOT NULL,
    city        VARCHAR(80)   NOT NULL DEFAULT '',
    status      TEXT NOT NULL DEFAULT 'new' CHECK (status IN ('new', 'reviewing', 'approved', 'rejected')),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_admin_applications_status ON admin_applications (status, created_at DESC);

-- ===========================================================================
-- Криптиране в покой: чувствителните полета са само AES-256-GCM шифротекст (enc:v1:...).
-- Старите колони в чист вид се прехвърлят и изтриват от app/migrate_encryption.py.
-- ===========================================================================
ALTER TABLE users              ADD COLUMN IF NOT EXISTS email_encrypted      TEXT;
ALTER TABLE users              ADD COLUMN IF NOT EXISTS email_blind_index    VARCHAR(64);
ALTER TABLE profiles           ADD COLUMN IF NOT EXISTS bio_encrypted        TEXT;
ALTER TABLE admin_applications ADD COLUMN IF NOT EXISTS email_encrypted      TEXT;
ALTER TABLE admin_applications ADD COLUMN IF NOT EXISTS email_blind_index    VARCHAR(64);
ALTER TABLE admin_applications ADD COLUMN IF NOT EXISTS reason_encrypted     TEXT;
ALTER TABLE admin_applications ADD COLUMN IF NOT EXISTS experience_encrypted TEXT;
ALTER TABLE scanned_items      ADD COLUMN IF NOT EXISTS photo_file           TEXT;  -- име в uploads/private/ (.enc)
ALTER TABLE scanned_items      ADD COLUMN IF NOT EXISTS public_photo_url     TEXT;  -- само докато е в одобрена публикация
CREATE UNIQUE INDEX IF NOT EXISTS uq_users_email_blind_index  ON users (email_blind_index);
CREATE INDEX IF NOT EXISTS idx_admin_applications_email_index ON admin_applications (email_blind_index);

-- Снимки в базата (STORAGE_MODE=db): оцеляват при рестарт на облачен сървър с временен диск.
CREATE TABLE IF NOT EXISTS media_blobs (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id       UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    is_public     BOOLEAN NOT NULL DEFAULT FALSE,
    content_type  VARCHAR(40) NOT NULL,
    data          BYTEA NOT NULL,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_media_blobs_user ON media_blobs (user_id);
