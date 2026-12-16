"""Versioned, owner-reviewed animations in posting order. The publisher owns all Meta calls."""

import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import uuid
from zoneinfo import ZoneInfo

from .store import ROOT, config, now, transaction, worker_lock

UTC = dt.UTC


def value(db, key):
    row = db.execute("SELECT value FROM control WHERE key=?", (key,)).fetchone()
    return row[0] if row else None


def evening(cfg, published, clock):
    if not cfg.get("series_enabled") or cfg.get("posts_per_day") != 2:
        return False
    zone = ZoneInfo(cfg["timezone"])
    day = clock.astimezone(zone).date()
    local = clock.astimezone(zone)
    # If the morning was missed, do not fill the evening with a quiz.
    second = sorted(cfg["slots"][:2])[1]
    return local.strftime("%H:%M") >= second or any(
        stamp.astimezone(zone).date() == day for stamp in published
    )


def next_animation(db, cfg):
    """Use confirmed publications across midnight. None means either can start."""
    if not cfg.get("series_enabled") or cfg.get("posts_per_day") != 2:
        return None
    last = db.execute(
        "SELECT slot FROM jobs WHERE published_at IS NOT NULL ORDER BY published_at DESC LIMIT 1"
    ).fetchone()
    return None if not last else not (last[0] or "").startswith("series:")


def queue(db):
    return db.execute(
        "SELECT * FROM jobs WHERE slot LIKE 'series:%' AND status IN "
        "('series_wait','rendered','container_created','container_submitting','publish_unknown') "
        "ORDER BY created, id"
    ).fetchall()


def append_after(db):
    rows = queue(db)
    clock = dt.datetime.now(UTC)
    if (
        rows
        and len(rows) < 3
        and all(
            r["status"] == "series_wait" and eligible(db, json.loads(r["plan"]), clock)
            for r in rows
        )
    ):
        return rows[-1]["id"]
    return None


def pending(db):
    return next(iter(queue(db)), None)


def editing(db):
    rows = queue(db)
    for row in rows:
        if (
            row["status"] == "series_wait"
            and state(db, json.loads(row["plan"]), dt.datetime.now(UTC)) == "changes"
        ):
            return row
    return next(iter(rows), None)


def state(db, plan, clock):
    key = plan["review_key"]
    if value(db, key) != plan["sha256"]:
        return "unverified"
    review = json.loads(value(db, key + ":review") or "{}")
    if review:
        if review.get("video") != plan["sha256"]:
            return "unverified"
        return review.get("decision", "unverified")
    until = dt.datetime.fromisoformat(plan["review_until"])
    if clock < until:
        return "reviewing"
    # Do not infer silence when Telegram is disconnected or catching up.
    poll = value(db, "telegram_last_poll")
    if not poll or dt.datetime.fromisoformat(poll) < max(
        until, clock - dt.timedelta(seconds=90)
    ):
        return "awaiting_poll"
    return "elapsed"


def eligible(db, plan, clock):
    return state(db, plan, clock) in ("approved", "elapsed")


def verify(db, plan, path):
    if not eligible(db, plan, dt.datetime.now(UTC)):
        raise ValueError("Series review pending or feedback received")
    if hashlib.sha256(path.read_bytes()).hexdigest() != plan["sha256"]:
        raise ValueError("Series video differs from reviewed copy")


def select(db, clock):
    row = pending(db)
    if not row or row["status"] not in ("series_wait", "rendered"):
        return None
    plan = json.loads(row["plan"])
    if not eligible(db, plan, clock):
        return None
    folder = ROOT / "out" / row["id"]
    folder.mkdir(parents=True, exist_ok=True)
    private = ROOT / "data" / "series" / (row["id"] + ".mp4")
    reel = folder / "reel.mp4"
    if private.exists():
        verify(db, plan, private)
        private.replace(reel)
    verify(db, plan, reel)
    (folder / "plan.json").write_text(json.dumps(plan))
    db.execute("UPDATE jobs SET status='rendered',approved=1 WHERE id=?", (row["id"],))
    db.commit()
    return row


def inspect_video(path):
    # Decode both streams with ffmpeg.
    result = subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-hide_banner",
            "-nostats",
            "-xerror",
            "-threads",
            "1",
            "-i",
            str(path),
            "-map",
            "0:v:0",
            "-map",
            "0:a:0",
            "-af",
            "volumedetect",
            "-f",
            "null",
            "-",
        ],
        check=True,
        capture_output=True,
        text=True,
        timeout=120,
    )
    info = result.stderr.split("Stream mapping:")[0]
    size = re.search(r"Video: h264[^\n]*? (\d{3,5})x(\d{3,5})", info)
    length = re.search(r"Duration: (\d+):(\d+):([0-9.]+)", info)
    peak = re.search(r"max_volume: (-?[0-9.]+) dB", result.stderr)
    if not (
        size and length and "Audio: aac" in info and peak and float(peak[1]) >= -45
    ):
        raise ValueError("Need a decodable H.264/AAC Reel with audible narration")
    seconds = int(length[1]) * 3600 + int(length[2]) * 60 + float(length[3])
    if not (
        8 <= seconds <= 45
        and int(size[1]) >= 720
        and int(size[1]) * 16 == int(size[2]) * 9
    ):
        raise ValueError("Require an 8–45 second vertical Reel")
    return {"decode_ok": True, "duration_seconds": seconds}


def stage(db, meta, video, *, pilot=False):
    from .telegram import api, tables
    from .wakeup import signal

    cfg = config()
    owner = cfg["telegram_owner_user_id"]
    if (
        not owner
        or owner not in cfg["telegram_allowed_user_ids"]
        or owner not in cfg["preview_recipient_user_ids"]
    ):
        raise ValueError("Missing private owner destination")
    if cfg.get("emergency_pause") or not cfg.get("generation_enabled"):
        raise ValueError("Production paused")
    tables(db)
    for k in ("question", "core_claim", "source_url", "caption", "title", "lesson"):
        if not isinstance(meta.get(k), str) or not meta[k].strip():
            raise ValueError("Missing lesson metadata: " + k)
    if not meta["source_url"].startswith("https://") or len(meta["caption"]) > 2100:
        raise ValueError("Invalid source or caption")
    digest = hashlib.sha256(video).hexdigest()
    ident = uuid.uuid4().hex[:12]
    private = ROOT / "data" / "series"
    private.mkdir(mode=0o700, exist_ok=True)
    path = private / (ident + ".mp4")
    with worker_lock():
        rows = queue(db)
        old = next(iter(rows), None)
        if meta.get("after"):
            if meta.get("replaces") or pilot or meta["after"] != append_after(db):
                raise ValueError("Append only behind a cleared queue with space")
            old = None
        elif meta.get("replaces"):
            old = next((r for r in rows if r["id"] == meta["replaces"]), None)
        if old and (
            old["status"] != "series_wait"
            or state(db, json.loads(old["plan"]), dt.datetime.now(UTC)) != "changes"
            or meta.get("replaces") != old["id"]
        ):
            raise ValueError("Existing episode still active")
        if not old and meta.get("replaces"):
            raise ValueError("No matching revision")
        if db.execute(
            "SELECT 1 FROM jobs WHERE slot=?", ("series:" + digest,)
        ).fetchone():
            raise ValueError("Already staged")
        path.write_bytes(video)
        try:
            artifact = inspect_video(path)
            if pilot:
                # One specific video was explicitly approved in the control chat.
                if (
                    digest
                    != "55b51145d9057d50b06114aa6d2e1559eac7ad6e249dac03539bbd1424563620"
                ):
                    raise ValueError("Not the approved pilot")
                mid = value(db, "series-submit:" + digest)
                delivered = dt.datetime.now(UTC)
                if value(db, f"series-preview:{owner}:{mid}") != digest:
                    raise ValueError("Pilot preview mismatch")
            else:
                db.execute(
                    "INSERT INTO control VALUES(?,?)",
                    ("series-submit:" + digest, "sending"),
                )
                db.commit()
                response = api(
                    "sendVideo",
                    {
                        "chat_id": owner,
                        "supports_streaming": "true",
                        "caption": meta["title"][:120]
                        + "\nReply directly with edits within one hour to hold this cut, or APPROVE. No reply clears it for the next scheduled evening slot.",
                    },
                    files={"video": ("preview.mp4", video, "video/mp4")},
                    timeout=60,
                )
                if response["chat"]["id"] != owner:
                    raise ValueError("Preview destination mismatch")
                mid = response["message_id"]
                delivered = dt.datetime.fromtimestamp(response["date"], UTC)
            key = f"series-preview:{owner}:{mid}"
            plan = {
                k: meta[k]
                for k in (
                    "question",
                    "core_claim",
                    "source_url",
                    "caption",
                    "title",
                    "lesson",
                )
            }
            plan.update(
                id=ident,
                family="pre-seed-peter",
                format="low-poly",
                topic=meta["lesson"],
                explanation=meta["core_claim"],
                answer=meta["lesson"],
                sha256=digest,
                review_key=key,
                review_until=(delivered + dt.timedelta(hours=1)).isoformat(),
                quality={"passed": True, "artifact": artifact},
            )
            with transaction(db):
                if old:
                    db.execute(
                        "UPDATE jobs SET status='rejected',approved=0 WHERE id=?",
                        (old["id"],),
                    )
                db.execute(
                    "INSERT OR REPLACE INTO control VALUES(?,?)",
                    ("series-submit:" + digest, str(mid)),
                )
                db.execute("INSERT OR REPLACE INTO control VALUES(?,?)", (key, digest))
                if pilot:
                    db.execute(
                        "INSERT OR IGNORE INTO control VALUES(?,?)",
                        (
                            key + ":review",
                            json.dumps(
                                {
                                    "decision": "approved",
                                    "video": digest,
                                    "at": now(),
                                    "origin": "owner_chat",
                                }
                            ),
                        ),
                    )
                db.execute(
                    "INSERT INTO jobs(id,created,topic,status,plan,slot) VALUES(?,?,?,'series_wait',?,?)",
                    (
                        ident,
                        old["created"] if old else now(),
                        "series:" + meta["lesson"],
                        json.dumps(plan),
                        "series:" + digest,
                    ),
                )
        except BaseException:
            path.unlink(missing_ok=True)
            raise
        if old:
            (private / (old["id"] + ".mp4")).unlink(missing_ok=True)
    signal()
    return ident


if __name__ == "__main__":
    import sys

    from .store import connect

    os.umask(0o077)
    db = connect()
    if sys.argv[1:] == ["status"]:
        row = editing(db)
        if row:
            plan = json.loads(row["plan"])
            feedback = [
                r[0]
                for r in db.execute(
                    "SELECT command FROM telegram_updates WHERE status='series_review' AND json_extract(result,'$.video')=? ORDER BY id",
                    (plan["sha256"],),
                )
            ]
            print(
                json.dumps(
                    {
                        "feedback": feedback,
                        "posting_order": [r["id"] for r in queue(db)],
                        "append_after": append_after(db),
                        "id": row["id"],
                        "title": plan["title"],
                        "status": row["status"],
                        "review": state(db, plan, dt.datetime.now(UTC)),
                        "until": plan["review_until"],
                    }
                )
            )
        else:
            print("No pending animation")
    elif sys.argv[1:] in (["stage"], ["pilot"]):
        meta = json.loads(sys.stdin.buffer.readline(32768))
        print(stage(db, meta, sys.stdin.buffer.read(), pilot=sys.argv[1] == "pilot"))
    else:
        raise SystemExit("Use status, stage or pilot")
