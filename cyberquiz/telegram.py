"""Fast allowlisted control process. Expensive work is durably queued elsewhere."""

import json
import os
import random
import sqlite3
import tempfile
import time


from .store import ROOT, connect, config, now
from .providers import secrets
from .network import http


def tables(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS telegram_updates(id INTEGER PRIMARY KEY, user_id INTEGER, command TEXT, status TEXT, result TEXT, created TEXT);
    CREATE TABLE IF NOT EXISTS telegram_chats(user_id INTEGER PRIMARY KEY, chat_id INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS notices(event TEXT, chat_id INTEGER, status TEXT, PRIMARY KEY(event,chat_id));
    CREATE TABLE IF NOT EXISTS control(key TEXT PRIMARY KEY,value TEXT);
    CREATE TABLE IF NOT EXISTS telegram_media(job TEXT PRIMARY KEY,file_id TEXT NOT NULL,created TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS telegram_latency(update_id INTEGER PRIMARY KEY,received REAL,replied REAL,seconds REAL);
    """)
    db.commit()


def api(method, payload=None, files=None, timeout=35):
    token = secrets()["TELEGRAM_BOT_TOKEN"]
    # Never include the token-bearing URL in errors or logs.
    try:
        r = http().post(
            "https://api.telegram.org/bot" + token + "/" + method,
            data=payload or {},
            files=files,
            timeout=timeout,
        )
        data = r.json()
    except Exception:
        raise RuntimeError("Telegram transport failed") from None
    if not r.ok or not data.get("ok"):
        raise RuntimeError("Telegram request failed (HTTP " + str(r.status_code) + ")")
    return data["result"]


def send(chat, text):
    return api(
        "sendMessage",
        {"chat_id": chat, "text": text[:4000], "disable_web_page_preview": "true"},
        timeout=(3, 6),
    )


def video(chat, job):
    import re

    if not re.fullmatch("[a-f0-9]{12}", job):
        raise ValueError("Invalid preview job identifier")
    path = ROOT / "out" / job / "reel.mp4"
    db = connect()
    tables(db)
    cached = db.execute(
        "SELECT file_id FROM telegram_media WHERE job=?", (job,)
    ).fetchone()
    row = db.execute("SELECT plan,status FROM jobs WHERE id=?", (job,)).fetchone()
    caption = (
        json.loads(row["plan"])["question"].replace("\n", " ")
        if row and row["plan"]
        else "Quiz preview"
    )
    payload = {"chat_id": chat, "caption": caption, "supports_streaming": "true"}
    if cached:
        result = api("sendVideo", {**payload, "video": cached[0]}, timeout=30)
    elif path.exists():
        with path.open("rb") as handle:
            result = api("sendVideo", payload, files={"video": handle}, timeout=90)
        db.execute(
            "INSERT OR REPLACE INTO telegram_media VALUES(?,?,?)",
            (job, result["video"]["file_id"], now()),
        )
        db.commit()
    else:
        from .agent import event_reply

        message = event_reply(
            db,
            "missing-preview:" + job + ":" + str(chat),
            {
                "preview_job": job,
                "available": False,
                "reason": "No local media or Telegram file ID remains.",
            },
        )
        db.close()
        return send(chat, message)
    db.execute(
        "INSERT OR REPLACE INTO control VALUES(?,?)", ("last_preview:" + str(chat), job)
    )
    db.commit()
    if row and row["status"] == "preview":
        from .maintenance import erase_media

        erase_media(ROOT / "out" / job)
    db.close()
    return result


def notify(db, event, message):
    tables(db)
    from .notice_policy import prepare, relevant, current_facts

    prepare(db)
    # The provider that failed to answer cannot reliably compose its own alert.
    plain_text = None
    if event.startswith("chat-failed:"):
        plain_text = (
            "I received a message but couldn't finish the reply. "
            "Some actions may already have completed. Check status before retrying."
        )
    db.execute(
        "INSERT OR IGNORE INTO notice_texts(event,facts,created,state,text) VALUES(?,?,?,'pending',?)",
        (event, message, now(), plain_text),
    )
    db.commit()
    row = db.execute("SELECT * FROM notice_texts WHERE event=?", (event,)).fetchone()
    if not relevant(db, row):
        return
    message = current_facts(db, row)
    cached = (row["text"], row["attempts"], row["next_attempt"])
    if cached[0]:
        message = cached[0]
    else:
        if cached[2] and cached[2] > now():
            return
        db.execute(
            "UPDATE notice_texts SET attempts=attempts+1 WHERE event=?", (event,)
        )
        db.commit()
        try:
            import hashlib
            from .agent import event_reply

            message = event_reply(
                db,
                "notice:"
                + hashlib.sha256(event.encode()).hexdigest()[:20]
                + ":"
                + str(cached[1]),
                message,
            )
        except Exception:
            import datetime as dt

            clock = dt.datetime.now(dt.timezone.utc)
            retry = clock + dt.timedelta(minutes=30)
            if (cached[1] + 1) % 3 == 0:
                retry = (clock + dt.timedelta(days=1)).replace(
                    hour=0, minute=5, second=0, microsecond=0
                )
            db.execute(
                "UPDATE notice_texts SET next_attempt=? WHERE event=?",
                (retry.isoformat(), event),
            )
            db.commit()
            return  # Durable facts remain pending when AI or its quota is unavailable.
        db.execute("UPDATE notice_texts SET text=? WHERE event=?", (message, event))
        db.commit()
    # The state can change while the LLM is composing.
    if not relevant(
        db, db.execute("SELECT * FROM notice_texts WHERE event=?", (event,)).fetchone()
    ):
        return
    owner = config().get("telegram_owner_user_id")
    for row in db.execute("SELECT chat_id FROM telegram_chats").fetchall():
        chat = row[0]
        if not event.startswith("published:") and chat != owner:
            continue
        try:
            db.execute("INSERT INTO notices VALUES(?,?,?)", (event, chat, "sending"))
            db.commit()
        except sqlite3.IntegrityError:
            continue
        try:
            send(chat, message)
            db.execute(
                'UPDATE notices SET status="sent" WHERE event=? AND chat_id=?',
                (event, chat),
            )
            db.commit()
        except RuntimeError:
            # Unknown send outcomes are recorded; do not create a message storm.
            db.execute(
                'UPDATE notices SET status="uncertain" WHERE event=? AND chat_id=?',
                (event, chat),
            )
            db.commit()

    targets = [
        r[0]
        for r in db.execute("SELECT chat_id FROM telegram_chats")
        if event.startswith("published:") or r[0] == owner
    ]
    if targets and all(
        db.execute(
            "SELECT 1 FROM notices WHERE event=? AND chat_id=?", (event, chat)
        ).fetchone()
        for chat in targets
    ):
        db.execute("UPDATE notice_texts SET state='delivered' WHERE event=?", (event,))
        db.commit()


def retry_notifications(db):
    from .notice_policy import prune

    tables(db)
    prune(db)
    for row in db.execute(
        "SELECT event,facts FROM notice_texts WHERE state='pending' AND (next_attempt IS NULL OR next_attempt<=?) ORDER BY created DESC LIMIT 2",
        (now(),),
    ).fetchall():
        notify(db, row[0], row[1])


def update_config(values):
    import fcntl

    with (ROOT / "data" / "config.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        cfg = config()
        cfg.update(values)
        fd, temp = tempfile.mkstemp(dir=ROOT, prefix=".config-")
        with os.fdopen(fd, "w") as handle:
            json.dump(cfg, handle, indent=2)
        os.replace(temp, ROOT / "config.json")
    from .wakeup import signal

    signal()


def handle(db, update):
    msg = update.get("message", {})
    user = msg.get("from", {}).get("id")
    chat = msg.get("chat", {})
    if (
        user not in config().get("telegram_allowed_user_ids", [])
        or chat.get("type") != "private"
        or chat.get("id") != user
    ):
        return
    text = msg.get("text", "").strip()[:1500]
    if (
        not text
        and msg.get("reply_to_message")
        and user == config().get("telegram_owner_user_id")
    ):
        parent_id = msg["reply_to_message"].get("message_id")
        if db.execute(
            "SELECT 1 FROM control WHERE key=?", (f"series-preview:{user}:{parent_id}",)
        ).fetchone():
            text = "Attachment feedback: " + msg.get("caption", "")[:1400]
    if not text:
        return
    db.execute("INSERT OR REPLACE INTO telegram_chats VALUES(?,?)", (user, chat["id"]))
    db.commit()
    if db.execute(
        "SELECT 1 FROM telegram_updates WHERE id=?", (update["update_id"],)
    ).fetchone():
        return
    db.execute(
        "INSERT OR IGNORE INTO telegram_latency(update_id,received) VALUES(?,?)",
        (update["update_id"], time.time()),
    )
    db.commit()
    import re

    credential = re.search(
        r"\bsk-[A-Za-z0-9_-]{20,}|\b\d{7,}:[A-Za-z0-9_-]{25,}|\bEAA[A-Za-z0-9]{40,}|\bIGQ[A-Za-z0-9_-]{40,}|(?i:api[_ -]?key|access[_ -]?token|client[_ -]?secret)\s*[:=]\s*[A-Za-z0-9_:-]{20,}",
        text,
    )
    if credential:
        from .agent import event_reply

        message = event_reply(
            db,
            "credential-warning:" + str(update["update_id"]),
            {
                "credential_detected": True,
                "stored": False,
                "required_handling": "Use the private connection workflow, not Telegram chat.",
            },
        )
        send(user, message)
        return
    # Only a direct owner reply to a registered private preview is a review.
    # Approval records a decision. It never calls the agent or creates a job.
    parent = msg.get("reply_to_message") or {}
    if parent.get("message_id") and user == config().get("telegram_owner_user_id"):
        key = f"series-preview:{user}:{parent['message_id']}"
        preview = db.execute("SELECT value FROM control WHERE key=?", (key,)).fetchone()
        if preview:
            decision = "approved" if text.casefold() == "approve" else "changes"
            receipt = {"video": preview[0], "decision": decision, "at": now()}
            db.execute(
                "INSERT OR REPLACE INTO control VALUES(?,?)",
                (key + ":review", json.dumps(receipt)),
            )
            db.execute(
                "INSERT INTO telegram_updates VALUES(?,?,?,?,?,?)",
                (
                    update["update_id"],
                    user,
                    text,
                    "series_review",
                    json.dumps(receipt),
                    now(),
                ),
            )
            db.commit()
            from .wakeup import signal

            signal()
            active = (
                db.execute(
                    "SELECT 1 FROM jobs WHERE slot=? AND status IN ('series_wait','rendered','container_created')",
                    ("series:" + preview[0],),
                ).fetchone()
                if config().get("series_enabled")
                else None
            )
            if active:
                send(
                    user,
                    "Approved for the evening slot."
                    if decision == "approved"
                    else "Feedback saved. This cut is on hold for revision.",
                )
            else:
                send(user, "Review recorded. This preview is outside the active queue.")
            return
    db.execute(
        "INSERT INTO telegram_updates VALUES(?,?,?,?,?,?)",
        (update["update_id"], user, text, "received", None, now()),
    )
    db.commit()
    db.execute(
        'UPDATE telegram_updates SET status="queuedchat" WHERE id=?',
        (update["update_id"],),
    )
    db.commit()


def mark_replied(db, ident):
    replied = time.time()
    db.execute(
        "UPDATE telegram_latency SET replied=?,seconds=?-received WHERE update_id=?",
        (replied, replied, ident),
    )
    db.commit()


def main():
    db = connect()
    tables(db)
    delay = 2
    while True:
        row = db.execute(
            'SELECT value FROM control WHERE key="telegram_offset"'
        ).fetchone()
        offset = int(row[0]) if row else 0
        try:
            updates = api(
                "getUpdates",
                {
                    "offset": offset,
                    "timeout": 25,
                    "allowed_updates": json.dumps(["message"]),
                },
                timeout=32,
            )
            for item in updates:
                handle(db, item)
                db.execute(
                    "INSERT OR REPLACE INTO control VALUES(?,?)",
                    ("telegram_offset", str(item["update_id"] + 1)),
                )
                db.commit()
            db.execute(
                "INSERT OR REPLACE INTO control VALUES(?,?)",
                ("telegram_last_poll", now()),
            )
            db.commit()
            delay = 2
        except Exception as exc:
            db.execute(
                "INSERT OR REPLACE INTO control VALUES(?,?)",
                ("telegram_poll_error", type(exc).__name__ + ":" + now()),
            )
            db.commit()
            # Never log token-bearing exception text. Telegram READ retry is safe.
            time.sleep(delay + random.random())
            delay = min(delay * 2, 60)


if __name__ == "__main__":
    main()
