"""Разпознаване: трудни снимки, няколко предмета, несигурност и измислени марки. AI доставчикът е заменен."""
import io

import pytest
from PIL import Image, ImageStat

from app import ai
from app.images import AI_MAX_SIDE, MAX_SIDE, image_for_ai
from conftest import fake_ai_json, image_bytes


def mean(data):
    return ImageStat.Stat(Image.open(io.BytesIO(data)).convert("L")).mean[0]


def jpeg(colour, size=(3000, 2000), **save):
    out = io.BytesIO()
    Image.new("RGB", size, colour).save(out, "JPEG", **save)
    return out.getvalue()


def test_dark_photo_is_brightened_and_large_photo_resized():
    data, mime = image_for_ai(jpeg((30, 30, 30)))
    assert mime == "image/jpeg" and 60 < mean(data) < 90
    assert max(Image.open(io.BytesIO(data)).size) == AI_MAX_SIDE > MAX_SIDE


def test_normal_photo_keeps_its_brightness_and_loses_metadata():
    exif = Image.Exif()
    exif[0x010F] = "SecretCamera"
    data, _ = image_for_ai(jpeg((150, 150, 150), exif=exif))
    assert abs(mean(data) - 150) < 3 and b"SecretCamera" not in data


def run(client, make_user, monkeypatch, **reply):
    monkeypatch.setattr(ai, "_call", lambda *a: fake_ai_json(**reply))
    user = make_user()
    r = client.post("/api/scans/analyze", headers=user.headers, files={"file": ("a.jpg", image_bytes(), "image/jpeg")})
    assert r.status_code == 200, r.text
    mine = client.get("/api/scans/my", headers=user.headers).json()["items"][0]
    assert mine["recognition"] == r.json()["recognition"]  # записано е
    return r.json()


def test_multiple_objects_are_returned_and_named_in_the_summary(client, make_user, ai_on, monkeypatch):
    body = run(client, make_user, monkeypatch, confidence=0.9, colors=["кафяв"], condition="fair", other_objects=[
        {"name": "Настолна лампа", "category": "electronics", "confidence": 0.8},
        {"name": "Нещо метално", "category": "spaceship", "condition": "broken", "confidence": 0.2}])
    others = body["recognition"]["other_objects"]
    assert [(o["name"], o["uncertain"]) for o in others] == [("Настолна лампа", False), ("Нещо метално", True)]
    assert (others[1]["category"], others[1]["condition"]) == ("other", "unknown")
    assert "Настолна лампа" in body["ai_summary"] and "Нещо метално (?)" in body["ai_summary"]
    assert body["recognition"]["condition"] == "fair" and body["recognition"]["uncertain"] is False


@pytest.mark.parametrize("confidence", [0.35, 35])
def test_uncertain_identification_is_clearly_marked(client, make_user, ai_on, monkeypatch, confidence):
    body = run(client, make_user, monkeypatch, confidence=confidence, uncertainty_reasons=["тъмна снимка"])
    assert body["recognition"]["uncertain"] is True and body["recognition"]["confidence"] == 0.35
    assert body["ai_summary"].startswith("⚠") and "35%" in body["ai_summary"]


def test_brand_without_visible_evidence_is_removed(client, make_user, ai_on, monkeypatch):
    body = run(client, make_user, monkeypatch, title="Стол IKEA", brand="IKEA", brand_evidence=None,
               other_objects=[{"name": "Телефон Nokia", "brand": "Nokia", "confidence": 0.9}])
    assert body["recognition"]["brand"] is None and body["title"] == "Стол"
    assert body["recognition"]["other_objects"][0]["brand"] is None and "Nokia" not in body["ai_summary"]


def test_brand_with_evidence_is_kept(client, make_user, ai_on, monkeypatch):
    body = run(client, make_user, monkeypatch, title="Бормашина Bosch", brand="Bosch", brand_evidence="надпис BOSCH")
    assert body["recognition"]["brand"] == "Bosch" and body["title"] == "Бормашина Bosch"


def test_reply_without_the_new_fields_still_works(client, make_user, ai_on, monkeypatch):
    body = run(client, make_user, monkeypatch)
    assert body["ai_summary"] == "Здрав стол." and body["recognition"]["confidence"] is None
    assert body["recognition"]["other_objects"] == [] and body["recognition"]["uncertain"] is False


def test_prompt_forbids_invention_and_asks_for_the_new_fields():
    prompt = ai.build_prompt([], "", "")
    for part in ("НИКОГА не измисляй", "brand_evidence", "confidence", "other_objects", "condition", "разхвърлян фон"):
        assert part in prompt


def test_nulls_and_broken_entries_do_not_fail_the_scan(client, make_user, ai_on, monkeypatch):
    body = run(client, make_user, monkeypatch, colors=None, uncertainty_reasons=None, brand=5, confidence="high",
               other_objects=[None, "лампа", {"category": "toys"}, {"name": "  "},
                              {"name": "Ваза", "colors": None, "materials": [None, "стъкло"], "brand": 7, "uncertain": "yes"}])
    found = body["recognition"]
    assert found["colors"] == [] and found["brand"] is None and found["confidence"] is None
    assert [(o["name"], o["materials"], o["uncertain"]) for o in found["other_objects"]] == [("Ваза", ["стъкло"], True)]
    assert run(client, make_user, monkeypatch, other_objects=None)["recognition"]["other_objects"] == []


@pytest.mark.parametrize("title, brand, expected", [
    ("Стол Ikea, дървен", "IKEA", "Стол дървен"),
    ("Тенджера (TEFAL)", "Tefal", "Тенджера"),
    ("Колона Bang & Olufsen", "bang & olufsen", "Колона"),
    ("Algae lamp LG", "LG", "Algae lamp"),
])
def test_unsupported_brand_is_removed_as_whole_words_in_any_case(title, brand, expected):
    result = ai.finalize(ai.AIResult(title=title, brand=brand, repairability=5))
    assert result.title == expected and result.brand is None
