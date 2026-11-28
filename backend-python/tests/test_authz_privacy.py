"""Изолация между потребители (аналог на Row-Level Security, наложен в заявките)."""
import uuid

from conftest import upcycle_id


def share(client, account, scan_json, caption="Моя идея", n=0):
    r = client.post("/api/hub/posts", headers=account.headers, json={"ai_idea_id": upcycle_id(scan_json, n), "caption": caption})
    assert r.status_code == 201, r.text
    return r.json()


def feed_ids(client, account):
    return {p["id"] for p in client.get("/api/hub/posts", params={"limit": 50}, headers=account.headers).json()["items"]}


def moderate(client, admin, post_id, action):
    assert client.patch(f"/api/admin/hub-posts/{post_id}", headers=admin.headers, json={"action": action}).status_code == 200


def test_pending_post_is_invisible_and_untouchable_for_others(client, make_user, scan):
    author, stranger = make_user(), make_user()
    post = share(client, author, scan(author))
    url = f"/api/hub/posts/{post['id']}"
    assert post["id"] in feed_ids(client, author)
    assert post["id"] not in feed_ids(client, stranger)
    assert client.post(f"{url}/like", headers=stranger.headers).status_code == 404
    assert client.get(f"{url}/comments", headers=stranger.headers).status_code == 404
    assert client.post(f"{url}/comments", headers=stranger.headers, json={"body": "здрасти"}).status_code == 404


def test_approval_opens_and_removal_closes_access(client, make_user, scan):
    author, stranger, admin = make_user(), make_user(), make_user(role="admin")
    post = share(client, author, scan(author))
    moderate(client, admin, post["id"], "approve")
    assert client.post(f"/api/hub/posts/{post['id']}/like", headers=stranger.headers).status_code == 200
    moderate(client, admin, post["id"], "remove")
    for account in (stranger, author):
        assert client.get(f"/api/hub/posts/{post['id']}/comments", headers=account.headers).status_code == 404


def test_scans_are_private_to_their_owner(client, make_user, scan):
    owner, stranger = make_user(), make_user()
    mine = scan(owner)
    assert [s["id"] for s in client.get("/api/scans/my", headers=owner.headers).json()["items"]] == [mine["id"]]
    assert client.get("/api/scans/my", headers=stranger.headers).json()["items"] == []
    # опит за "user_id" в заявката не променя нищо
    assert client.get("/api/scans/my", params={"user_id": owner.id}, headers=stranger.headers).json()["total"] == 0


def test_cannot_publish_another_users_idea(client, make_user, scan):
    owner, thief = make_user(), make_user()
    r = client.post("/api/hub/posts", headers=thief.headers, json={"ai_idea_id": upcycle_id(scan(owner))})
    assert r.status_code == 404


def test_privacy_settings_are_enforced_for_other_users(client, make_user, scan):
    author, viewer, admin = make_user("Милена Тайна", city="Варна"), make_user(), make_user(role="admin")
    post = share(client, author, scan(author))
    moderate(client, admin, post["id"], "approve")
    client.post(f"/api/hub/posts/{post['id']}/comments", headers=author.headers, json={"body": "коментар"})

    def seen_by(account):
        items = client.get("/api/hub/posts", params={"limit": 50}, headers=account.headers).json()["items"]
        card = next(p for p in items if p["id"] == post["id"])
        comment = client.get(f"/api/hub/posts/{post['id']}/comments", headers=account.headers).json()["items"][0]
        return card["author_name"], card["author_city"], comment["author_name"]

    assert seen_by(viewer) == ("Милена Тайна", "Варна", "Милена Тайна")
    client.put("/api/settings", headers=author.headers, json={"show_city_in_posts": False})
    assert seen_by(viewer) == ("Милена Тайна", None, "Милена Тайна")
    client.put("/api/settings", headers=author.headers, json={"profile_public": False})
    assert seen_by(viewer) == ("Анонимен съсед", None, "Анонимен съсед")
    assert seen_by(author) == ("Милена Тайна", "Варна", "Милена Тайна")  # авторът вижда себе си


def test_hub_responses_never_contain_emails_or_hashes(client, make_user, scan):
    author, viewer, admin = make_user(), make_user(), make_user(role="admin")
    post = share(client, author, scan(author))
    moderate(client, admin, post["id"], "approve")
    client.post(f"/api/hub/posts/{post['id']}/comments", headers=viewer.headers, json={"body": "браво"})
    for url in ("/api/hub/posts", f"/api/hub/posts/{post['id']}/comments"):
        body = client.get(url, headers=viewer.headers).text
        assert author.email not in body and "$2b$" not in body and "password" not in body


def test_moderation_logs_and_user_list_are_admin_only(client, make_user):
    user = make_user()
    for url in ("/api/admin/users", "/api/admin/export/csv", "/api/admin/db-status"):
        assert client.get(url, headers=user.headers).status_code == 403


def test_profile_and_settings_only_expose_the_caller(client, make_user):
    a, b = make_user("Анна"), make_user("Борис")
    assert client.get("/api/profile", headers=a.headers).json()["email"] == a.email
    assert client.get("/api/profile", params={"user_id": b.id}, headers=a.headers).json()["user_id"] == a.id
    assert client.get(f"/api/profile/{b.id}", headers=a.headers).status_code == 404


def test_unknown_post_id_is_404(client, make_user):
    assert client.post(f"/api/hub/posts/{uuid.uuid4()}/like", headers=make_user().headers).status_code == 404


def test_admin_cannot_suspend_an_admin(client, make_user):
    admin, other = make_user(role="admin"), make_user(role="admin")
    r = client.patch(f"/api/admin/users/{other.id}", headers=admin.headers, json={"status": "suspended"})
    assert r.status_code == 400


def test_csv_export_neutralises_formulas(client, make_user):
    admin = make_user(role="admin")
    make_user('=HYPERLINK("http://evil")')
    body = client.get("/api/admin/export/csv", headers=admin.headers).text
    assert "'=HYPERLINK" in body and ',"=HYPERLINK' not in body
