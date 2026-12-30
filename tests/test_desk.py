import json
import sqlite3
import unittest
from cyberquiz.desk import report, queue_reply


class DeskTests(unittest.TestCase):
    def test_same_age_no_cross_format_or_imputed_follows(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.executescript("""
            CREATE TABLE jobs(media_id, plan, slot, status, published_at);
            CREATE TABLE metrics(media_id, age_hours, payload, observed);
        """)
        for i in range(6):
            db.execute(
                "INSERT INTO jobs VALUES (?,?,?,'published',?)",
                (
                    i,
                    json.dumps({"question": str(i)}),
                    "series:x" if i == 5 else None,
                    i,
                ),
            )
            for age in [2, 60, 72]:
                payload = {
                    k: {"data": [{"values": [{"value": v}]}]}
                    for k, v in [("reach", 1000), ("saved", i if age == 72 else 100)]
                }
                db.execute(
                    "INSERT INTO metrics VALUES (?,?,?,?)",
                    (i, age, json.dumps(payload), age),
                )
        data = report(db)
        self.assertEqual(data["Regular"], {"saved": (2, 5)})
        self.assertEqual(data["Peter"], {"saved": (5, 1)})
        self.assertEqual(data["examples"]["above_median"], ["4", "3"])

    def test_explainer_ready_does_not_hide_missing_peter(self):
        text = queue_reply(
            dict(
                queue=dict(
                    ready_count=1, ready=[], animation_queue=[], required="Peter"
                ),
                current_publication_blockers=["Peter_preview_missing"],
                schedule=dict(slots=["10:00", "22:00"], timezone="America/Los_Angeles"),
            )
        )
        self.assertIn("Peter preview missing", text)
        self.assertIn("ready — 1", text)
