"""Един непрекъснат път през целия продукт, плюс настройките от админ панела, които трябва да имат ефект."""
import uuid

from sqlalchemy import text

from app.db import engine
from conftest import PASSWORD, UPLOAD_DIR, fake_ai_json, image_bytes, last_code, upcycle_id


def one(sql, **params):
    with engine.connect() as con:
        return con.execute(text(sql), params).one()


def test_register_scan_share_like_moderate_edit_delete(client, make_user, ai_on, outbox):
    admin = make_user(role="admin")
    email = f"e2e{uuid.uuid4().hex[:12]}@example.com"

    # регистрация -> код -> потвърждение
    r = client.post("/api/auth/register", json={"email": email, "password": PASSWORD, "display_name": "Целият Път", "city": "Русе"})
    assert r.status_code == 201 and r.json()["requires_verification"]
    session = client.post("/api/auth/verify-register", json={"email": email, "code": last_code(outbox, email)}).json()
    me = {"Authorization": f"Bearer {session['access_token']}"}
    user_id = session["profile"]["user_id"]
    assert one("SELECT u.email_verified, p.city, (SELECT count(*) FROM user_settings s WHERE s.user_id = u.id) "
               "FROM users u JOIN profiles p ON p.user_id = u.id WHERE u.id = :i", i=user_id) == (True, "Русе", 1)

    # сканиране с фалшиво AI зрение
    scan = client.post("/api/scans/analyze", headers=me, files={"file": ("a.jpg", image_bytes(), "image/jpeg")}).json()
    photo = UPLOAD_DIR / scan["photo_url"].rsplit("/", 1)[1]
    assert photo.exists() and len([i for i in scan["ideas"] if i["kind"] == "upcycle"]) == 3
    assert client.get("/api/scans/my", headers=me).json()["total"] == 1

    # споделяне -> веднага в собствения Хъб, с категория и търсене
    post = client.post("/api/hub/posts", headers=me, json={"ai_idea_id": upcycle_id(scan), "caption": "уникалнадума"}).json()
    for params in ({}, {"category": "furniture"}, {"q": "уникалнадума"}):
        assert post["id"] in [p["id"] for p in client.get("/api/hub/posts", headers=me, params=params).json()["items"]]

    # модерация, харесване и коментар от друг потребител
    other = make_user()
    assert client.patch(f"/api/admin/hub-posts/{post['id']}", headers=admin.headers, json={"action": "approve"}).status_code == 200
    assert client.patch(f"/api/admin/hub-posts/{post['id']}", headers=admin.headers, json={"action": "feature"}).json()["status"] == "featured"
    assert client.post(f"/api/hub/posts/{post['id']}/like", headers=other.headers).json() == {"liked": True, "likes_count": 1}
    assert client.post(f"/api/hub/posts/{post['id']}/comments", headers=other.headers, json={"body": "браво"}).status_code == 201

    # админ действия върху профила
    patched = client.patch(f"/api/admin/users/{user_id}", headers=admin.headers, json={"is_verified": True, "eco_level": 4}).json()
    assert patched["is_verified"] and patched["eco_level"] == 4
    assert client.patch(f"/api/admin/users/{user_id}", headers=admin.headers, json={"status": "suspended"}).status_code == 200
    assert client.get("/api/profile", headers=me).status_code == 403
    client.patch(f"/api/admin/users/{user_id}", headers=admin.headers, json={"status": "active"})

    # редакция на профил и настройки
    edit = {"display_name": "Ново Име", "city": "Варна", "bio": "Обичам да поправям.", "tools": ["Чук"]}
    assert client.put("/api/profile", headers=me, json=edit).status_code == 200
    profile = client.get("/api/profile", headers=me).json()
    assert {k: profile[k] for k in edit} == edit and (profile["scans_count"], profile["hub_posts_count"]) == (1, 1)
    assert client.put("/api/profile", headers=me, json={"bio": ""}).json()["bio"] == ""
    prefs = {"theme": "dark_moss", "notify_hub_activity": False}
    client.put("/api/settings", headers=me, json=prefs)
    saved = client.get("/api/settings", headers=me).json()
    assert {k: saved[k] for k in prefs} == prefs

    # изтриване
    assert client.request("DELETE", "/api/profile/me", headers=me, json={"password": PASSWORD}).json() == {"deleted": True}
    assert one("SELECT count(*) FROM users WHERE id = :i", i=user_id) == (0,)
    assert one("SELECT count(*) FROM hub_posts WHERE id = :i", i=post["id"]) == (0,)
    assert not photo.exists()


def test_admin_settings_really_change_behaviour(client, make_user, ai_on):
    admin, user = make_user(role="admin"), make_user()
    original = client.get("/api/admin/settings", headers=admin.headers).json()
    try:
        change = {
            "cities": ["Тестград"],
            "item_categories": [{"id": "furniture", "name": "Мебелки"}],
            "safety_rules": [{"id": "electric_block", "text": "Без ремонт на ток", "enabled": True},
                             {"id": "sharp_edges", "text": "Изключено правило", "enabled": False}],
            "disposal_guidelines": [{"city": "*", "material": "тест", "guidance": "УникаленСъвет"}],
        }
        assert client.put("/api/admin/settings", headers=admin.headers, json=change).status_code == 200
        assert client.get("/api/public/config").json() == {"cities": ["Тестград"], "categories": change["item_categories"]}

        ai_on.behaviour = lambda *_: fake_ai_json(category="electronics")
        scan = client.post("/api/scans/analyze", headers=user.headers, files={"file": ("a.jpg", image_bytes(), "image/jpeg")}).json()
        prompt = ai_on.calls[-1]["prompt"]
        assert "Без ремонт на ток" in prompt and "Изключено правило" not in prompt and "УникаленСъвет" in prompt
        repair = next(i for i in scan["ideas"] if i["kind"] == "repair")
        assert len(repair["steps"]) == 1 and "електротехник" in repair["steps"][0]["text"]
        assert "Електрическа опасност" in scan["safety_flags"]

        duplicate = [change["disposal_guidelines"][0]] * 2
        assert client.put("/api/admin/settings", headers=admin.headers, json={"disposal_guidelines": duplicate}).status_code == 422
    finally:
        keys = ("cities", "item_categories", "safety_rules", "disposal_guidelines")
        client.put("/api/admin/settings", headers=admin.headers, json={k: original[k] for k in keys})
