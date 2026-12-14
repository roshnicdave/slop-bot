import sqlite3
import unittest
from unittest.mock import patch
from cyberquiz.telegram import tables, handle


class ReplyTests(unittest.TestCase):
    def test_direct_review_does_not_reach_production(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        tables(db)
        db.execute("INSERT INTO control VALUES('series-preview:1:7','episode1')")
        cfg = dict(telegram_owner_user_id=1, telegram_allowed_user_ids=[1, 2])
        with (
            patch("cyberquiz.telegram.config", return_value=cfg),
            patch("cyberquiz.telegram.send") as send,
        ):
            for ident, user, parent, text in [
                (1, 1, 7, "Approve"),
                (1, 1, 7, "Approve"),
                (2, 1, 7, "quicker"),
                (3, 2, 7, "approve"),
                (4, 1, 8, "approve"),
            ]:
                handle(
                    db,
                    {
                        "update_id": ident,
                        "message": {
                            "from": {"id": user},
                            "chat": {"id": user, "type": "private"},
                            "text": text,
                            "reply_to_message": {"message_id": parent},
                        },
                    },
                )
            self.assertEqual(send.call_count, 2)
            self.assertEqual(
                [
                    v[0]
                    for v in db.execute(
                        "SELECT status FROM telegram_updates ORDER BY id"
                    )
                ],
                ["series_review", "series_review", "queuedchat", "queuedchat"],
            )
            self.assertIn(
                "approved",
                db.execute("SELECT result FROM telegram_updates WHERE id=1").fetchone()[
                    0
                ],
            )
            self.assertIn(
                "changes",
                db.execute(
                    "SELECT value FROM control WHERE key LIKE '%:review'"
                ).fetchone()[0],
            )
