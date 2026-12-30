"""Keep one quality-checked Reel staged; refill without minute polling."""

import datetime as dt
import json
from zoneinfo import ZoneInfo
from .store import config, now, worker_lock


def ensure(db, recover_preflight=False):
    from .production import make

    with worker_lock():
        cfg = config()
        if cfg.get("emergency_pause") or not cfg.get("generation_enabled"):
            return "paused"
        if db.execute(
            "SELECT 1 FROM jobs WHERE approved=1 AND status IN ('rendered','container_created') "
            "AND COALESCE(slot,'') NOT LIKE 'series:%' LIMIT 1"
        ).fetchone():
            from .incidents import resolve

            resolve(db, "readiness")
            resolve(db, "production", phase="held_quality")
            return "ready"
        if db.execute(
            "SELECT 1 FROM jobs WHERE status IN ('voice','rendering','publish_unknown','container_submitting') LIMIT 1"
        ).fetchone():
            return "in_progress"
        db.execute(
            "CREATE TABLE IF NOT EXISTS readiness_attempts(id INTEGER PRIMARY KEY,created TEXT,status TEXT,job TEXT,error TEXT)"
        )
        if "error" not in {
            r[1] for r in db.execute("PRAGMA table_info(readiness_attempts)")
        }:
            db.execute("ALTER TABLE readiness_attempts ADD COLUMN error TEXT")
        db.commit()
        last = db.execute(
            "SELECT created,status,job FROM readiness_attempts ORDER BY id DESC LIMIT 1"
        ).fetchone()
        from .quality import REVIEW_VERSION

        prior = (
            db.execute("SELECT plan FROM jobs WHERE id=?", (last[2],)).fetchone()
            if last and last[2] and last[1] == "held_quality"
            else None
        )
        review_upgraded = bool(
            prior
            and json.loads(prior[0] or "{}").get("quality", {}).get("review_version", 0)
            < REVIEW_VERSION
        )
        clock = dt.datetime.now(dt.timezone.utc)
        last_publication = db.execute(
            "SELECT MAX(published_at) FROM jobs WHERE status='published'"
        ).fetchone()[0]
        publication_recovered = bool(
            last and last_publication and last_publication > last[0]
        )
        research_recovered = bool(
            last
            and last[2] is None
            and db.execute(
                "SELECT 1 FROM incidents WHERE component='research' AND resolved>? LIMIT 1",
                (last[0],),
            ).fetchone()
        )
        if (
            last
            and last[1] != "complete"
            and not (recover_preflight and last[2] is None)
            and not review_upgraded
            and not research_recovered
            and not publication_recovered
            and (clock - dt.datetime.fromisoformat(last[0])).total_seconds() < 1800
        ):
            return "backoff"
        local = clock.astimezone(ZoneInfo(cfg["timezone"]))
        # Free rejected drafts have a separate cap from media/paid attempts.
        # A failed editor must not consume the entire day's production allowance.
        attempts = [
            r
            for r in db.execute("SELECT id,created FROM readiness_attempts")
            if dt.datetime.fromisoformat(r[1])
            .astimezone(ZoneInfo(cfg["timezone"]))
            .date()
            == local.date()
        ]
        drafted = 0
        for entry in attempts:
            jobs = db.execute(
                "SELECT id,status FROM jobs WHERE slot=? OR slot LIKE ?",
                ("buffer:" + str(entry[0]), "buffer:" + str(entry[0]) + ":%"),
            ).fetchall()
            # A confirmed post proves recovery. Earlier failed drafts must not
            # starve the following slot; provider and media caps still span today.
            drafted += bool(jobs) and (
                not last_publication or entry["created"] > last_publication
            )
        start = local.replace(hour=0, minute=0, second=0, microsecond=0)
        produced = db.execute(
            "SELECT count(*) FROM jobs j WHERE j.created>=? AND "
            "(j.status NOT IN ('held_quality','failed','rejected','drafting') "
            "OR EXISTS (SELECT 1 FROM charges c WHERE c.job=j.id))",
            (start.astimezone(dt.timezone.utc).isoformat(),),
        ).fetchone()[0]
        if produced >= cfg["posts_per_day"] + 1 or drafted >= cfg.get(
            "daily_draft_attempt_limit", 2 * (cfg["posts_per_day"] + 1)
        ):
            return "daily_limit"
        cursor = db.execute(
            "INSERT INTO readiness_attempts(created,status) VALUES(?,?)",
            (now(), "started"),
        )
        ident = cursor.lastrowid
        db.commit()
        try:
            job = make(db, slot="buffer:" + str(ident))
            row = db.execute(
                "SELECT status,approved,plan FROM jobs WHERE id=?", (job,)
            ).fetchone()
            complete = row and row["status"] == "rendered" and row["approved"]
            issues = (
                json.loads(row["plan"] or "{}")
                .get("quality", {})
                .get("editorial", {})
                .get("issues", [])
                if row
                else []
            )
            db.execute(
                "UPDATE readiness_attempts SET status=?,job=?,error=? WHERE id=?",
                (
                    "complete" if complete else "held_quality",
                    job,
                    json.dumps(issues)[:500] if issues else None,
                    ident,
                ),
            )
            db.commit()
            if complete:
                from .incidents import resolve

                resolve(db, "readiness")
            return job if complete else "held"
        except Exception as exc:
            from .incidents import record
            from .scout import ResearchDeferred

            detail = type(exc).__name__ + (
                ": " + str(exc)[:240]
                if isinstance(exc, (ValueError, RuntimeError))
                else ""
            )
            record(db, "readiness", "generation", None, detail)
            db.execute(
                "UPDATE readiness_attempts SET status=?,error=? WHERE id=?",
                (
                    "deferred:research"
                    if isinstance(exc, ResearchDeferred)
                    else "failed:" + type(exc).__name__,
                    type(exc).__name__
                    + (
                        ": " + str(exc)[:240]
                        if isinstance(exc, (ValueError, RuntimeError))
                        else ""
                    ),
                    ident,
                ),
            )
            db.commit()
            return "held"
