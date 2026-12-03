"""IT-NFR4-03: verification and profile photo addresses can't be guessed.

Photo URLs use long, random tokens to protect private images.
"""
import re

from sqlmodel import select

from conftest import habit_id, make_jpeg, upload
from models import Photo, today_ksa

MIN_TOKEN_LENGTH = 32
URLSAFE = re.compile(r"^[A-Za-z0-9_-]+$")
PHOTO_URL = re.compile(r"^/photos/(?P<token>[^/]+)\.jpg$")


def _this_month():
    return today_ksa().strftime("%Y-%m")


def _photo_tokens(client):
    r = client.get("/habit-logs", params={"month": _this_month()})
    assert r.status_code == 200, r.text

    tokens = []
    for log in r.json():
        match = PHOTO_URL.match(log["image_url"])
        assert match, f"unexpected image_url: {log['image_url']!r}"
        tokens.append(match.group("token"))

    return tokens


def token_from(url):
    match = PHOTO_URL.match(url or "")
    assert match, f"Not a photo address: {url!r}"
    return match.group("token")


def test_photo_token_in_image_url_is_long_and_random(client, db):
    r = upload(client, habit_id(db, "Reading"))
    assert r.status_code == 200, r.text
    assert r.json()["verification_status"] == "verified"

    [token] = _photo_tokens(client)

    assert len(token) >= MIN_TOKEN_LENGTH
    assert URLSAFE.match(token)

    photo = client.get(f"/photos/{token}.jpg")
    assert photo.status_code == 200
    assert photo.headers["content-type"] == "image/jpeg"


def test_each_verified_photo_gets_its_own_token(client, db, fake_ai):
    fake_ai("reading")
    assert upload(client, habit_id(db, "Reading")).status_code == 200

    fake_ai("walking")
    assert upload(client, habit_id(db, "Walking")).status_code == 200

    tokens = _photo_tokens(client)

    assert len(tokens) == 2
    assert len(set(tokens)) == 2
    assert all(len(token) >= MIN_TOKEN_LENGTH for token in tokens)


def test_profile_photo_has_a_long_different_token(client, db):
    upload(client, habit_id(db, "Reading"))

    [verification] = db.exec(
        select(Photo).where(Photo.kind == "verification")
    ).all()
    verification_token = verification.token

    r = client.post(
        "/users/me/photo",
        files={
            "file": (
                "me.jpg",
                make_jpeg((800, 600)),
                "image/jpeg",
            )
        },
    )
    assert r.status_code == 200, r.text

    profile_token = token_from(r.json()["profile_image_url"])

    assert len(verification_token) >= MIN_TOKEN_LENGTH
    assert len(profile_token) >= MIN_TOKEN_LENGTH
    assert verification_token != profile_token

    assert client.get(
        f"/photos/{verification_token}.jpg"
    ).status_code == 200

    assert client.get(
        f"/photos/{profile_token}.jpg"
    ).status_code == 200


def test_a_guessed_or_shortened_token_is_404(client, db):
    upload(client, habit_id(db, "Reading"))
    [token] = _photo_tokens(client)

    assert client.get(f"/photos/{token[:-1]}.jpg").status_code == 404
    assert client.get(f"/photos/{token[:16]}.jpg").status_code == 404
    assert client.get(
        "/photos/" + "A" * MIN_TOKEN_LENGTH + ".jpg"
    ).status_code == 404