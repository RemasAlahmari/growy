"""NFR4 Privacy: verification photo addresses can't be guessed.

Test ID in the Growy outcome table: IT-NFR4-03 (Student 2).

A saved verification photo is served at GET /photos/<token>.jpg with no login,
so the token itself is what keeps the photo private. These tests go through
the real API (TestClient + in-memory SQLite + fake Gemini from conftest.py)
and check the token that /habit-logs hands to the app.

Run from the backend folder:
    pytest -v tests/test_photo_token.py
"""
import re

from conftest import habit_id, upload
from models import today_ksa

MIN_TOKEN_LENGTH = 32
# secrets.token_urlsafe() only uses these characters (URL-safe base64).
URLSAFE = re.compile(r"^[A-Za-z0-9_-]+$")
PHOTO_URL = re.compile(r"^/photos/(?P<token>[^/]+)\.jpg$")


def _this_month():
    # /habit-logs filters by the Saudi-time completion date, like the existing tests.
    return today_ksa().strftime("%Y-%m")


def _photo_tokens(client):
    r = client.get("/habit-logs", params={"month": _this_month()})
    assert r.status_code == 200, r.text
    tokens = []
    for log in r.json():
        m = PHOTO_URL.match(log["image_url"])
        assert m, f"unexpected image_url: {log['image_url']!r}"
        tokens.append(m.group("token"))
    return tokens


def test_photo_token_in_image_url_is_at_least_32_characters(client, db):
    r = upload(client, habit_id(db, "Reading"))  # default fake AI: verified
    assert r.status_code == 200, r.text
    assert r.json()["verification_status"] == "verified"

    [token] = _photo_tokens(client)
    assert len(token) >= MIN_TOKEN_LENGTH, f"token is only {len(token)} characters"
    assert URLSAFE.match(token), f"token has unexpected characters: {token!r}"

    # The address really serves the photo, so this is the token that protects it.
    photo = client.get(f"/photos/{token}.jpg")
    assert photo.status_code == 200
    assert photo.headers["content-type"] == "image/jpeg"


def test_each_verified_photo_gets_its_own_token(client, db, fake_ai):
    # Two verified habits on the same day → two different, long tokens.
    fake_ai("reading")
    assert upload(client, habit_id(db, "Reading")).status_code == 200
    fake_ai("walking")
    assert upload(client, habit_id(db, "Walking")).status_code == 200

    tokens = _photo_tokens(client)
    assert len(tokens) == 2
    assert len(set(tokens)) == 2, "two photos share a token"
    assert all(len(t) >= MIN_TOKEN_LENGTH for t in tokens)


def test_a_guessed_or_shortened_token_is_404(client, db):
    upload(client, habit_id(db, "Reading"))
    [token] = _photo_tokens(client)

    assert client.get(f"/photos/{token[:-1]}.jpg").status_code == 404   # one character short
    assert client.get(f"/photos/{token[:16]}.jpg").status_code == 404   # half the token
    assert client.get("/photos/" + "A" * MIN_TOKEN_LENGTH + ".jpg").status_code == 404
