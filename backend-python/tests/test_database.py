"""Индекси, ограничения на ниво SQL и идемпотентност на схемата."""
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.db import engine
from app.init_db import init_db
from app.models import Base

REQUIRED_INDEXES = {
    "idx_scanned_items_user": "(user_id, created_at DESC)",
    "idx_hub_posts_status_category": "(status, category, created_at DESC)",
    "idx_hub_comments_post": "(post_id, created_at)",
    "idx_profiles_city": "(city)",
    "uq_users_email": "lower(email)",
}


def indexes():
    with engine.connect() as con:
        return dict(con.execute(text("SELECT indexname, indexdef FROM pg_indexes WHERE schemaname='public'")).all())


def test_required_indexes_exist_with_expected_columns():
    existing = indexes()
    for name, columns in REQUIRED_INDEXES.items():
        assert columns in existing[name], f"{name}: {existing.get(name)}"


def test_models_and_schema_declare_the_same_indexes():
    declared = {i.name for table in Base.metadata.tables.values() for i in table.indexes}
    assert declared <= set(indexes()), declared - set(indexes())


def test_every_foreign_key_is_covered_by_an_index():
    sql = """
    SELECT c.conrelid::regclass::text, a.attname FROM pg_constraint c
    JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = c.conkey[1]
    WHERE c.contype = 'f' AND c.connamespace = 'public'::regnamespace
      AND NOT EXISTS (SELECT 1 FROM pg_index i WHERE i.indrelid = c.conrelid AND i.indkey[0] = c.conkey[1])
    """
    with engine.connect() as con:
        assert con.execute(text(sql)).all() == []


def test_models_match_database_columns():
    with engine.connect() as con:
        rows = con.execute(text("SELECT table_name, column_name FROM information_schema.columns WHERE table_schema='public'")).all()
    for table in Base.metadata.tables.values():
        assert {c.name for c in table.columns} == {c for t, c in rows if t == table.name}, table.name


def test_schema_and_seed_can_run_repeatedly():
    init_db()
    init_db()
    with engine.connect() as con:
        invalid = con.execute(text("SELECT conname FROM pg_constraint WHERE conname LIKE 'ck\\_%' AND NOT convalidated")).all()
        names = set(con.execute(text("SELECT conname FROM pg_constraint WHERE conname LIKE 'ck\\_%'")).scalars())
    assert invalid == []
    assert {"ck_users_email_len", "ck_profiles_display_name", "ck_hub_posts_caption_len", "ck_hub_comments_body_len"} <= names


def insert_user(con, email):
    user_id = uuid.uuid4()
    con.execute(text("INSERT INTO users (id, email, password_hash) VALUES (:i, :e, 'x')"), {"i": user_id, "e": email})
    return user_id


@pytest.mark.parametrize("name", ["a", "x" * 53, "ab\x07cd", "line\nbreak"])
def test_database_rejects_bad_display_name_even_without_the_api(name):
    with pytest.raises(Exception) as caught, engine.begin() as con:
        user_id = insert_user(con, f"{uuid.uuid4().hex}@example.com")
        con.execute(text("INSERT INTO profiles (user_id, display_name) VALUES (:i, :n)"), {"i": user_id, "n": name})
    assert "ck_profiles_display_name" in str(caught.value) or "value too long" in str(caught.value)


def test_database_rejects_long_email_and_duplicate_email():
    with pytest.raises(IntegrityError), engine.begin() as con:
        insert_user(con, "a" * 250 + "@x.com")
    email = f"{uuid.uuid4().hex}@example.com"
    with pytest.raises(IntegrityError), engine.begin() as con:
        insert_user(con, email)
        insert_user(con, email.upper())


def test_database_rejects_double_like_and_long_comment():
    post = "00000004-0000-4000-8000-000000000001"
    user = "00000001-0000-4000-8000-000000000003"  # seed: вече е харесал тази публикация
    with pytest.raises(IntegrityError), engine.begin() as con:
        con.execute(text("INSERT INTO hub_post_likes (post_id, user_id) VALUES (:p, :u)"), {"p": post, "u": user})
    with pytest.raises(IntegrityError), engine.begin() as con:
        con.execute(text("INSERT INTO hub_comments (post_id, author_id, body) VALUES (:p, :u, :b)"), {"p": post, "u": user, "b": "x" * 501})


def test_statement_timeout_is_configured():
    with engine.connect() as con:
        assert con.execute(text("SHOW statement_timeout")).scalar_one() == "15s"
        assert con.execute(text("SHOW lock_timeout")).scalar_one() == "10s"
