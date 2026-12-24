"""Two set-up requests at once (a fresh notebook open in two windows) gave the
second a 500: both passed the "is a password set" check before either wrote
(audit b2)."""

from __future__ import annotations

import threading
import time

from fastapi.testclient import TestClient

from tessellate.api import routes_auth


def test_the_second_of_two_set_ups_is_told_the_password_is_set(client, monkeypatch):
    real = routes_auth._hash_password

    def slow(password):
        time.sleep(0.3)  # hold both past the check, as bcrypt does
        return real(password)

    monkeypatch.setattr(routes_auth, "_hash_password", slow)
    answers = []

    def set_up():
        other = TestClient(client.app, raise_server_exceptions=False)
        answers.append(other.post("/auth/setup", json={"password": "testpassword123"}))

    windows = [threading.Thread(target=set_up) for _ in range(2)]
    for window in windows:
        window.start()
    for window in windows:
        window.join()
    assert sorted(a.status_code for a in answers) == [200, 400]
    assert next(a for a in answers if a.status_code == 400).json()["detail"] == "A password is already set."
