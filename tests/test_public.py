"""The public site shows made-up names, no links to a creator's videos, and never lets visitors pile up."""
import numpy as np
import pytest

pytest.importorskip("httpx")          # only this test needs it
from fastapi.testclient import TestClient
from spendright import server


class Shop:
    def __init__(self, n=8000): self.C, self.video = {c: dict(name=f"Real Person {c}", channel=f"UC{c}") for c in range(n)}, ["abc"]


def test_every_creator_gets_a_different_made_up_name():
    a, b = server.disguise(Shop()), server.disguise(Shop())
    names = [r["name"] for r in a.C.values()]
    assert len(set(names)) == 8000 and not any("Real" in n for n in names) and all(len(n.split()) == 2 for n in names)
    assert names == [r["name"] for r in b.C.values()] and a.video is None and a.C[5]["real"] == "Real Person 5"


def test_public_mode_needs_no_key_and_limits_waiting(monkeypatch):
    far = TestClient(server.app, client=("203.0.113.9", 5000))
    assert far.get("/").status_code == 403
    monkeypatch.setattr(server, "PUBLIC", True)
    assert far.get("/").status_code == 200
    held = 0
    while server.waiting.acquire(blocking=False): held += 1
    try:
        with pytest.raises(server.HTTPException) as e: server.stream(lambda note: 1)
        assert held == 6 and e.value.status_code == 503
    finally:
        for _ in range(held): server.waiting.release()
    for _ in range(8): server.stream(lambda note: 1); __import__("time").sleep(.05)          # finished visitors free their place
