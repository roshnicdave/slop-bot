import argparse
import datetime as dt
import json
import shutil
import sys

from .store import ROOT, connect, config, now, worker_lock
from . import providers, content


def make(db, recent=False, slot=None):
    from .production import make as visual_make

    return visual_make(db, slot=slot)


def continue_publication(db, cfg):
    """Complete known containers across window boundaries without fresh submissions."""
    if not cfg["publishing_enabled"] or cfg.get("emergency_pause"):
        return
    from .instagram import ContainerUploadFailed, publish

    for pending in db.execute(
        "SELECT id FROM jobs WHERE approved=1 AND status='container_created'"
    ).fetchall():
        try:
            publish(db, pending["id"])
        except ContainerUploadFailed:
            # A failed upload has left the container queue. Recheck the schedule.
            continue


def publish_due(db, cfg, clock=None):
    from .schedule import next_post_at

    if not cfg.get("publishing_enabled") or cfg.get("emergency_pause"):
        return False
    continue_publication(db, cfg)
    clock = clock or dt.datetime.now(dt.timezone.utc)
    published = [
        dt.datetime.fromisoformat(r[0])
        for r in db.execute(
            "SELECT published_at FROM jobs WHERE published_at IS NOT NULL"
        )
    ]
    due = next_post_at(cfg, published, clock)
    if due is None or clock < due:
        return False
    if db.execute(
        "SELECT 1 FROM jobs WHERE status IN ('publish_unknown','container_submitting')"
    ).fetchone():
        return False
    from . import series

    animation = series.evening(cfg, published, clock)
    required = series.next_animation(db, cfg)
    if required is not None and animation != required:
        return False
    if animation:
        row = series.select(db, clock)
    else:
        row = db.execute(
            "SELECT id FROM jobs WHERE approved=1 AND status='rendered' "
            "AND COALESCE(slot,'') NOT LIKE 'series:%' ORDER BY created LIMIT 1"
        ).fetchone()
    if not row:
        return False
    from .instagram import ContainerUploadFailed, publish

    try:
        publish(db, row["id"])
    except ContainerUploadFailed:
        return False
    return True


def tick(db):
    try:
        return _tick(db)
    finally:
        from .health import check

        check(db)


def _tick(db):
    with worker_lock(blocking=False) as locked:
        if not locked:
            return
        from .maintenance import cleanup, backup

        cleanup(db)
        from .production import refresh_visuals

        refresh_visuals(db)
        from .telegram import retry_notifications

        retry_notifications(db)
        backup(db)
        from .timing_plan import apply

        apply(db)
        cfg = config()
        if not cfg.get("emergency_pause"):
            from .production import recover

            recover(db)
        if cfg["publishing_enabled"]:
            from .instagram import refresh_token_if_due

            refresh_token_if_due()
            cfg = config()
        posted = publish_due(db, cfg)
        sources = db.execute("SELECT MAX(fetched) FROM sources").fetchone()[0]
        if (
            not sources
            or (
                dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(sources)
            ).total_seconds()
            > 43200
        ):
            try:
                content.refresh_sources(db)
            except Exception:
                pass  # primary-source outage must not block verified queued posts
        if cfg.get("generation_enabled") and not cfg.get("emergency_pause"):
            from .scout import daily

            try:
                daily(db)
            except Exception:
                pass  # Research records its own incident; ready posts can continue.
        if cfg["publishing_enabled"]:
            from .instagram import insights

            marker = ROOT / "data" / "last-insights.txt"
            if cfg["publishing_enabled"] and (
                not marker.exists()
                or (
                    dt.datetime.now(dt.timezone.utc)
                    - dt.datetime.fromisoformat(marker.read_text())
                ).total_seconds()
                > 21600
            ):
                try:
                    insights(db)
                    marker.write_text(now())
                except Exception as exc:
                    from .incidents import record

                    record(db, "insights", "collection", None, type(exc).__name__)
                else:
                    from .incidents import resolve

                    resolve(db, "insights", phase="collection")
        from .readiness import ensure

        ensure(db)
        if not posted and publish_due(db, config()):
            ensure(db)


def report(db):
    cutoff = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=31)).isoformat()
    reserved = db.execute(
        "SELECT COALESCE(SUM(reserved),0) FROM charges WHERE created>=?", (cutoff,)
    ).fetchone()[0]
    rows = []
    for r in db.execute(
        "SELECT id,status,approved,topic,created FROM jobs ORDER BY created DESC LIMIT 20"
    ):
        job = dict(r)
        charges = [
            dict(x)
            for x in db.execute(
                "SELECT kind,reserved,actual,status,request_id FROM charges WHERE job=?",
                (r["id"],),
            )
        ]
        job["charges"] = charges
        rows.append(job)
    return {
        "budget_usd": config()["monthly_budget_usd"],
        "reserved_31_days_usd": reserved / 1e6,
        "remaining_usd": round(config()["monthly_budget_usd"] - reserved / 1e6, 6),
        "jobs": rows,
    }


def main():
    parser = argparse.ArgumentParser(
        description="Low-cost, source-backed cyber quiz Reels"
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor")
    sub.add_parser("sources")
    sub.add_parser("report")
    sub.add_parser("tick")
    sub.add_parser("insights")
    sub.add_parser("audit")
    sub.add_parser("analyze")
    p = sub.add_parser("make")
    p.add_argument("--recent", action="store_true")
    for command in ["approve", "publish", "render"]:
        p = sub.add_parser(command)
        p.add_argument("job")
    args = parser.parse_args()
    db = connect()
    if args.command == "doctor":
        print(
            json.dumps(
                {
                    "ffmpeg": bool(shutil.which("ffmpeg")),
                    "ffprobe": bool(shutil.which("ffprobe")),
                    "cloudflare_connected": bool(
                        providers.secrets().get("CF_WORKER_URL")
                    ),
                    "paid_providers_enabled": config().get(
                        "paid_providers_enabled", False
                    ),
                    "instagram_connected": bool(
                        providers.secrets().get("IG_ACCESS_TOKEN")
                    ),
                },
                indent=2,
            )
        )

    elif args.command == "sources":
        print(content.refresh_sources(db))
    elif args.command == "make":
        make(db, args.recent)
    elif args.command == "analyze":
        from .learning import analyze

        print(json.dumps(analyze(db), indent=2))
    elif args.command == "report":
        print(json.dumps(report(db), indent=2))
    elif args.command == "audit":
        data = providers.balances()
        p = ROOT / "data" / "latest-usage.json"
        p.write_text(json.dumps(data, indent=2))
        print(str(p))
    elif args.command == "tick":
        tick(db)
    elif args.command == "approve":
        row = db.execute("SELECT status FROM jobs WHERE id=?", (args.job,)).fetchone()
        if not row or row[0] != "rendered":
            raise ValueError("Approve only rendered videos after review")
        db.execute("UPDATE jobs SET approved=1 WHERE id=?", (args.job,))
        db.commit()
        print("Approved " + args.job)
    elif args.command == "render":
        with worker_lock():
            row = db.execute("SELECT * FROM jobs WHERE id=?", (args.job,)).fetchone()
            if (
                not row
                or row["media_id"]
                or row["container_id"]
                or row["status"] not in ("rendered", "rendering", "failed", "voice")
            ):
                raise ValueError("Rerender only unpublished production jobs")
            p = json.loads(row["plan"])
            folder = ROOT / "out" / args.job
            if p.get("visual"):
                if not p.get("quality", {}).get("passed"):
                    raise ValueError("Quality review has not passed")
                from .visual import render
                from .quality import artifact

                path = render(folder)
                p["quality"]["artifact"] = artifact(folder)
                (folder / "plan.json").write_text(json.dumps(p, indent=2))
                (folder / "quality.json").write_text(json.dumps(p["quality"], indent=2))
            else:
                from .render import render

                path = render(folder)
            db.execute(
                "UPDATE jobs SET status=?,plan=? WHERE id=?",
                ("rendered", json.dumps(p), args.job),
            )
            db.commit()
            print(path)
    elif args.command == "publish":
        from .instagram import publish

        print(publish(db, args.job))
    elif args.command == "insights":
        from .instagram import insights

        insights(db)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        # Keep credentials, provider responses and URLs out of normal service logs.
        print(
            f"Stopped: {type(exc).__name__}: {str(exc) if isinstance(exc, (ValueError, AssertionError, RuntimeError)) else 'see saved job state; no paid retry'}",
            file=sys.stderr,
        )
        sys.exit(1)
