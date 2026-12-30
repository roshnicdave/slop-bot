"""Read-only Telegram answers and measured evidence for the regular editor."""

import datetime as dt
import json
import statistics
from .learning import metric


def report(db):
    """One age-matched observation per Reel. Never impute missing metrics."""
    groups = {"Regular": [], "Peter": []}
    rows = db.execute("""
        SELECT j.slot, j.plan, (SELECT payload FROM metrics m WHERE m.media_id=j.media_id
        AND age_hours BETWEEN 60 AND 84 ORDER BY abs(age_hours-72), observed DESC LIMIT 1)
        FROM jobs j WHERE status='published' ORDER BY published_at DESC LIMIT 40
    """)
    for slot, plan, payload in rows:
        if not payload:
            continue
        try:
            data = json.loads(payload)
            question = json.loads(plan or "{}").get("question", "")
            reach = metric(data, "reach")
            if not reach or reach < 100:
                continue
            rates = {
                k: 1000 * v / reach
                for k in ("follows", "saved", "shares")
                if (v := metric(data, k)) is not None
            }
        except (ValueError, TypeError, AttributeError):
            continue
        key = "Peter" if (slot or "").startswith("series:") else "Regular"
        groups[key].append((" ".join(str(question).split())[:100], rates))
    result = {}
    for name, posts in groups.items():
        summary = {}
        for key in ("follows", "saved", "shares"):
            samples = [(r[key], q) for q, r in posts if key in r]
            if samples:
                summary[key] = (
                    round(statistics.median(v for v, _ in samples), 2),
                    len(samples),
                )
        result[name] = summary
    # Descriptive examples only. Do not promote a single post to a winning rule.
    for key in ("follows", "saved", "shares"):
        samples = sorted(
            ((r[key], q) for q, r in groups["Regular"] if key in r and q), reverse=True
        )
        if len(samples) >= 5 and samples[1][0] > statistics.median(
            v for v, _ in samples
        ):
            result["examples"] = {
                "metric_per_1000": key,
                "n": len(samples),
                "above_median": [q for _, q in samples[:2]],
            }
            break
    return result


def growth_reply(db):
    evidence = report(db)
    lines = ["Median per 1,000 reached around 72h (last 40 posts)"]
    for name in ("Regular", "Peter"):
        rates = evidence[name]
        parts = [f"{v:g} {k} (n={n})" for k, (v, n) in rates.items()]
        lines.append(name + " — " + (", ".join(parts) or "no comparable data"))
    if not any("follows" in evidence[k] for k in ("Regular", "Peter")):
        lines.append(
            "Per-Reel follows unavailable. Saves don’t establish who followed."
        )
    recent = dict(
        db.execute(
            "SELECT day, followers FROM account_snapshots ORDER BY day DESC LIMIT 15"
        )
    )
    if recent:
        day = max(recent)
        start = (dt.date.fromisoformat(day) - dt.timedelta(days=7)).isoformat()
        if start in recent:
            lines.append(
                f"Account {start} to {day} — {recent[day] - recent[start]:+d} net followers."
            )
    if "examples" in evidence:
        ex = evidence["examples"]
        lines.append(
            f"Regular openings above median for {ex['metric_per_1000']} per reach"
        )
        lines.extend(ex["above_median"])
    return "\n".join(lines)


def queue_reply(state):
    queue = state["queue"]
    lines = [f"Regular explainers ready — {queue['ready_count']}"]
    if queue["ready"]:
        lines.append(" ".join((queue["ready"][0].get("question") or "").split()))
    for item in queue["animation_queue"]:
        lines.append(f"{item['title']} — {item['review']}")
        if item["review"] == "reviewing" and item.get("until"):
            from zoneinfo import ZoneInfo

            until = dt.datetime.fromisoformat(item["until"])
            zone = ZoneInfo(state["schedule"]["timezone"])
            lines.append(
                "Review ends " + until.astimezone(zone).strftime("%b %d %H:%M %Z")
            )
    if not queue["animation_queue"]:
        lines.append("Peter queue empty.")
    if queue.get("required"):
        lines.append("Next required format — " + queue["required"])
    blocks = state["current_publication_blockers"]
    if blocks:
        lines.append("Waiting on " + ", ".join(x.replace("_", " ") for x in blocks))
    schedule = state["schedule"]
    lines.append(
        "Daily slots " + ", ".join(schedule["slots"]) + " " + schedule["timezone"]
    )
    return "\n".join(lines)
