"""Phone mode opens the app to the local network, so other devices must show the key first."""
import pytest

pytest.importorskip("httpx")          # only this test needs it
from fastapi.testclient import TestClient
from spendright import server


def test_other_devices_need_the_key():
    far = TestClient(server.app, client=("192.168.1.9", 5000), follow_redirects=False)
    assert far.get("/").status_code == 403 and far.get("/api/record").status_code == 403 and far.get("/static/app.js").status_code == 403
    assert far.get("/?key=wrong").status_code == 403
    r = far.get(f"/?key={server.KEY}")
    assert r.status_code == 307 and "HttpOnly" in r.headers["set-cookie"] and server.KEY not in r.headers["location"]
    assert far.get("/").status_code == 200
    assert TestClient(server.app, client=("127.0.0.1", 5000)).get("/manifest.webmanifest").json()["display"] == "standalone"
