"""Gets a fresh Firebase ID token for the load-test account (tokens last 1 hour).

Usage (from the backend folder):
    python loadtest/get_token.py loadtest@example.com 'the-password'

FIREBASE_WEB_API_KEY: the public "apiKey" from lib/firebase_options.dart
(set it as an environment variable, or paste it below). It is not a secret.

Prints the token, and also calls /users/sync once so the account has a row
in the database. Then:
    macOS/Linux:  export GROWY_TEST_TOKEN=<token>
    Windows:      $env:GROWY_TEST_TOKEN="<token>"      (PowerShell)
"""
import os
import sys

import requests

API_KEY = os.environ.get("FIREBASE_WEB_API_KEY", "")
BASE = os.environ.get("GROWY_BASE_URL", "https://growy-api.onrender.com")


def main():
    if len(sys.argv) != 3 or not API_KEY:
        sys.exit("Usage: FIREBASE_WEB_API_KEY=... python loadtest/get_token.py <email> <password>")
    email, password = sys.argv[1], sys.argv[2]
    r = requests.post(
        f"https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key={API_KEY}",
        json={"email": email, "password": password, "returnSecureToken": True},
        timeout=30,
    )
    if not r.ok:
        sys.exit(f"Firebase login failed: {r.status_code} {r.text}")
    token = r.json()["idToken"]

    sync = requests.post(f"{BASE}/users/sync", headers={"Authorization": f"Bearer {token}"}, timeout=120)
    print(f"/users/sync -> {sync.status_code}", file=sys.stderr)
    print(token)


if __name__ == "__main__":
    main()
