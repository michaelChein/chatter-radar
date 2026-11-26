"""The task feed: a token-protected list of tasks (never their messages) that other apps can show and mark done."""
import importlib
import os
import sys
from datetime import datetime, timedelta, timezone

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
T = {"Authorization": "Bearer feedtok"}


def _app(tmp_path, monkeypatch, token="feedtok"):
    monkeypatch.setenv("RADAR_DB", str(tmp_path / "t.db"))
    monkeypatch.setenv("RADAR_PASSWORD", "pw")
    monkeypatch.setenv("RADAR_DISABLE_ANALYZER", "1")
    if token:
        monkeypatch.setenv("RADAR_FEED_TOKEN", token)
    else:
        monkeypatch.delenv("RADAR_FEED_TOKEN", raising=False)
    from app import db
    importlib.reload(db)
    import app.store, app.analyzer, app.main
    for m in (app.store, app.analyzer, app.main):
        importlib.reload(m)
    return db, app.main.app


def _task(db, title, status="open", due=None, start=None, details=None, updated=None, message=None):
    now = updated or db.now_iso()
    with db.tx() as conn:
        tid = conn.execute("INSERT INTO tasks (category_key, title, details, due_date, start_time, status, created_at, updated_at) "
                           "VALUES ('other',?,?,?,?,?,?,?)", (title, details, due, start, status, now, now)).lastrowid
        if message:
            sid = conn.execute("INSERT INTO sources (name, match_pattern, created_at) VALUES ('Class 4B','4B',?)", (now,)).lastrowid
            mid = conn.execute("INSERT INTO messages (source_id, channel, chat_name, sender, body, sent_at, ingested_at, dedup_key) "
                               "VALUES (?,'whatsapp','Class 4B','Dana',?,?,?,?)", (sid, message, now, now, f"k{tid}")).lastrowid
            conn.execute("INSERT INTO task_messages (task_id, message_id) VALUES (?,?)", (tid, mid))
    return tid


@pytest.fixture()
def feed(tmp_path, monkeypatch):
    db, app = _app(tmp_path, monkeypatch)
    from fastapi.testclient import TestClient
    with TestClient(app) as c:
        yield c, db


def test_feed_lists_open_and_recently_done_tasks_only(feed):
    c, db = feed
    old = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat(timespec="seconds")
    a = _task(db, "Return the drill", due="2026-12-04", start="18:00", details="To Gil")
    b = _task(db, "Pay the committee")
    _task(db, "Old done", status="done", updated=old)
    d = _task(db, "Fresh done", status="done")
    _task(db, "Not a task", status="irrelevant")
    r = c.get("/api/feed", headers=T).json()
    assert r["name"] == "Chatter Radar" and "http" in r["description"]
    assert r["done_url"] == "/api/feed/{id}/done" and r["reopen_url"] == "/api/feed/{id}/reopen"
    assert r["items"] == [
        {"id": str(a), "text": "Return the drill", "done": False, "due": "2026-12-04 18:00", "note": "To Gil"},
        {"id": str(b), "text": "Pay the committee", "done": False},
        {"id": str(d), "text": "Fresh done", "done": True},
    ]


def test_feed_never_includes_chat_messages(feed):
    c, db = feed
    _task(db, "Bring 20 NIS", message="Dana: everyone bring 20 NIS, my secret phone is 050")
    body = c.get("/api/feed", headers=T).text
    assert "Bring 20 NIS" in body and "secret" not in body and "Dana" not in body


def test_feed_marks_done_and_reopens(feed):
    c, db = feed
    tid = _task(db, "Return the drill")
    assert c.post(f"/api/feed/{tid}/done", headers=T).json() == {"id": str(tid), "done": True}
    assert db.rows("SELECT status FROM tasks WHERE id = ?", (tid,))[0]["status"] == "done"
    assert c.post(f"/api/feed/{tid}/reopen", headers=T).json() == {"id": str(tid), "done": False}
    assert db.rows("SELECT status FROM tasks WHERE id = ?", (tid,))[0]["status"] == "open"
    assert c.post("/api/feed/99999/done", headers=T).status_code == 404


def test_feed_needs_its_token_not_the_password(feed):
    c, db = feed
    assert c.get("/api/feed").status_code == 401
    assert c.get("/api/feed", headers={"Authorization": "Bearer wrong"}).status_code == 401
    assert c.post("/api/login", json={"password": "pw"}).status_code == 204
    assert c.get("/api/feed").status_code == 401            # a signed-in browser is not enough
    assert c.get("/api/tasks", headers=T).status_code == 200  # the cookie, not the token
    c.cookies.clear()
    assert c.get("/api/tasks", headers=T).status_code == 401  # the token opens only the feed


def test_feed_is_off_without_a_token(tmp_path, monkeypatch):
    db, app = _app(tmp_path, monkeypatch, token=None)
    from fastapi.testclient import TestClient
    with TestClient(app) as c:
        assert c.get("/api/feed", headers=T).status_code == 404
        assert c.get("/api/feed", headers={"Authorization": "Bearer "}).status_code == 404
