"""Качване на снимки: размер, магически байтове, премахване на EXIF/GPS, смаляване."""
import io

import pytest
from PIL import Image

from app import photos
from app.db import SessionLocal
from app.images import MAX_SIDE, InvalidImage, process_image
from conftest import UPLOAD_DIR, image_bytes, stored_photo

MB = 1024 * 1024


def upload(client, account, data, content_type="image/jpeg", name="a.jpg"):
    return client.post("/api/scans/analyze", headers=account.headers, files={"file": (name, data, content_type)})


@pytest.mark.parametrize("name,data", [
    ("windows exe", b"MZ\x90\x00" + b"\x00" * 200),
    ("svg with script", b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'),
    ("xxe xml", b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY e SYSTEM "file:///etc/passwd">]><x>&e;</x>'),
    ("html", b"<!doctype html><script>alert(1)</script>"),
    ("gif", b"GIF89a" + b"\x00" * 50),
    ("jpeg magic only", b"\xff\xd8\xff" + b"MZ" * 100),
    ("truncated jpeg", image_bytes()[:150]),
    ("empty", b""),
])
def test_disguised_files_rejected(client, make_user, ai_on, name, data):
    r = upload(client, make_user(), data)  # лъжливо име и Content-Type
    assert r.status_code == 415, name
    assert ai_on.calls == []


def test_wrong_declared_content_type_rejected(client, make_user):
    assert upload(client, make_user(), image_bytes(), content_type="text/html").status_code == 415


def test_file_over_5mb_rejected(client, make_user, ai_on):
    r = upload(client, make_user(), b"\xff\xd8\xff" + b"0" * (5 * MB + 10))
    assert r.status_code == 413 and ai_on.calls == []


def test_huge_request_rejected_before_it_is_parsed(client, make_user):
    assert upload(client, make_user(), b"0" * (7 * MB)).status_code == 413


def test_configuration_cannot_raise_the_ceiling(client, make_user, settings):
    settings(max_upload_mb=50)
    assert upload(client, make_user(), b"\xff\xd8\xff" + b"0" * (5 * MB + 10)).status_code == 413


def test_decompression_bomb_rejected():
    with pytest.raises(InvalidImage):
        process_image(image_bytes("PNG", size=(9000, 9000), mode="L"))


def test_exif_gps_and_xmp_are_removed_before_ai_and_disk(client, make_user, ai_on):
    exif = Image.Exif()
    exif[0x010F] = "SecretCameraMaker"
    exif[0x8825] = {1: "N", 2: (42.0, 41.0, 51.0), 3: "E", 4: (23.0, 19.0, 19.0)}  # GPS IFD
    xmp = b'<x:xmpmeta xmlns:x="adobe:ns:meta/">SecretXmpLocation</x:xmpmeta>'
    original = image_bytes(exif=exif, xmp=xmp)
    assert b"SecretCameraMaker" in original and b"SecretXmpLocation" in original
    r = upload(client, make_user(), original)
    assert r.status_code == 200
    with SessionLocal() as db:
        stored, _ = photos.read_private(db, stored_photo(r.json()["id"]).name)
    for blob in (stored, ai_on.calls[0]["image"]):
        assert b"SecretCameraMaker" not in blob and b"SecretXmpLocation" not in blob
        img = Image.open(io.BytesIO(blob))
        assert dict(img.getexif()) == {}


def test_appended_payload_does_not_survive_reencoding():
    out, _, _ = process_image(image_bytes() + b"<?php system($_GET['c']); ?>")
    assert b"<?php" not in out


def test_large_photo_downscaled_to_max_side():
    out, mime, ext = process_image(image_bytes(size=(4000, 3000)))
    img = Image.open(io.BytesIO(out))
    assert (img.size, mime, ext) == ((MAX_SIDE, 960), "image/jpeg", "jpg")


def test_orientation_applied_before_metadata_is_dropped():
    exif = Image.Exif()
    exif[0x0112] = 6  # снимано завъртяно на 90°
    out, _, _ = process_image(image_bytes(size=(400, 200), exif=exif))
    assert Image.open(io.BytesIO(out)).size == (200, 400)


def test_transparent_png_becomes_webp():
    out, mime, ext = process_image(image_bytes("PNG", mode="RGBA"))
    assert (mime, ext, out[:4], out[8:12]) == ("image/webp", "webp", b"RIFF", b"WEBP")


def test_stored_filename_is_random_and_served_safely(client, make_user, ai_on):
    user = make_user()
    r = upload(client, user, image_bytes(), name="../../evil.exe")
    url = r.json()["photo_url"]
    name = stored_photo(r.json()["id"]).name
    assert len(name.split(".")[0]) == 32 and name.endswith(".jpg.enc") and "evil" not in url
    served = client.get(url, headers=user.headers)
    assert served.status_code == 200
    assert served.headers["X-Content-Type-Options"] == "nosniff"
    assert "default-src 'none'" in served.headers["Content-Security-Policy"] and served.headers["Cache-Control"] == "no-store"


def test_without_ai_key_nothing_is_invented_or_stored(client, make_user):
    before = set(UPLOAD_DIR.rglob("*"))
    r = upload(client, make_user(), image_bytes())
    assert r.status_code == 503 and r.json()["detail"]["ai_configured"] is False
    assert set(UPLOAD_DIR.rglob("*")) == before
