import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from cyberquiz import series, store, telegram
from cyberquiz.__main__ import publish_due


class SeriesTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "data").mkdir()
        self.db = store.connect(self.root / "data/db")
        self.addCleanup(self.db.close)
        telegram.tables(self.db)
        self.cfg = {
            "series_enabled": True,
            "publishing_enabled": True,
            "generation_enabled": True,
            "posts_per_day": 2,
            "slots": ["08:00", "20:00"],
            "timezone": "UTC",
            "telegram_owner_user_id": 8,
            "telegram_allowed_user_ids": [8],
            "preview_recipient_user_ids": [8],
        }
        self.clock = dt.datetime.now(dt.UTC).replace(
            hour=20, minute=0, second=0, microsecond=0
        )
        self.meta = {
            "title": "One",
            "question": "Why?",
            "core_claim": "A",
            "lesson": "L",
            "source_url": "https://example.org/",
            "caption": "C",
        }
        for path, value in [(series, "ROOT"), (store, "ROOT")]:
            self.enterContext(patch.object(path, value, self.root))
        self.enterContext(patch.object(series, "config", return_value=self.cfg))
        self.enterContext(patch.object(telegram, "config", return_value=self.cfg))
        self.enterContext(
            patch.object(series, "inspect_video", return_value={"decode_ok": True})
        )
        self.enterContext(patch.object(telegram, "send"))
        self.api = self.enterContext(patch.object(telegram, "api"))
        self.submit = self.enterContext(patch("cyberquiz.instagram.publish"))
        self.db.execute(
            "INSERT INTO jobs(topic,id,status,approved,created) VALUES('a','regular','rendered',1,'1')"
        )
        self.db.execute(
            "INSERT INTO jobs(topic,created,id,status,published_at) VALUES('b','0','first','published',?)",
            (self.clock.replace(hour=8).isoformat(),),
        )
        self.db.commit()

    def stage(self, n, **extra):
        self.api.return_value = {
            "message_id": n,
            "chat": {"id": 8},
            "date": int(self.clock.timestamp()),
        }
        return series.stage(self.db, dict(self.meta, **extra), str(n).encode())

    def reply(self, n, text, update_id=None):
        telegram.handle(
            self.db,
            {
                "update_id": update_id or n,
                "message": dict(
                    text=text,
                    chat={"id": 8, "type": "private"},
                    reply_to_message={"message_id": n},
                    **{"from": {"id": 8}},
                ),
            },
        )

    def test_missed_animation_prevents_back_to_back_quizzes(self):
        self.assertFalse(publish_due(self.db, self.cfg, self.clock))
        self.stage(5)
        self.assertFalse(publish_due(self.db, self.cfg, self.clock))
        tomorrow = self.clock.replace(hour=8) + dt.timedelta(days=1)
        self.assertFalse(publish_due(self.db, self.cfg, tomorrow))
        self.submit.assert_not_called()
        self.reply(5, "approve")
        self.assertTrue(publish_due(self.db, self.cfg, tomorrow.replace(hour=20)))
        self.submit.assert_called_once_with(self.db, series.pending(self.db)["id"])

    def test_animation_cannot_repeat_even_if_morning_missed(self):
        self.db.execute("UPDATE jobs SET slot='series:previous' WHERE id='first'")
        self.db.commit()
        self.stage(8)
        self.reply(8, "approve")
        self.assertFalse(publish_due(self.db, self.cfg, self.clock))
        self.submit.assert_not_called()
        tomorrow = self.clock.replace(hour=8) + dt.timedelta(days=1)
        self.assertTrue(publish_due(self.db, self.cfg, tomorrow))
        self.submit.assert_called_once_with(self.db, "regular")

    def test_no_response_requires_full_hour_and_live_poll(self):
        self.stage(1)
        plan = json.loads(series.pending(self.db)["plan"])
        deadline = self.clock + dt.timedelta(hours=1)
        self.assertFalse(series.eligible(self.db, plan, deadline))
        self.db.execute(
            "INSERT INTO control VALUES('telegram_last_poll',?)",
            (deadline.isoformat(),),
        )
        self.assertFalse(
            series.eligible(self.db, plan, deadline - dt.timedelta(seconds=1))
        )
        self.assertTrue(series.eligible(self.db, plan, deadline))
        self.assertFalse(
            series.eligible(self.db, plan, deadline + dt.timedelta(minutes=5))
        )

    def test_feedback_holds_and_replacement_needs_own_review(self):
        first = self.stage(40)
        self.reply(40, "Show both laptops")
        self.assertFalse(
            publish_due(self.db, self.cfg, self.clock + dt.timedelta(hours=2))
        )
        second = self.stage(41, replaces=first)
        self.assertFalse(publish_due(self.db, self.cfg, self.clock))
        self.reply(41, "approve")
        self.assertTrue(publish_due(self.db, self.cfg, self.clock))
        self.submit.assert_called_once_with(self.db, second)
        self.assertEqual((self.root / "out" / second / "reel.mp4").read_bytes(), b"41")
        self.assertFalse((self.root / "data/series" / (first + ".mp4")).exists())

    def test_missing_morning_never_substitutes_quiz_at_night(self):
        self.db.execute("DELETE FROM jobs WHERE id='first'")
        self.db.commit()
        self.assertFalse(publish_due(self.db, self.cfg, self.clock))
        self.submit.assert_not_called()

    def test_preview_ahead_does_not_displace_approved_episode(self):
        first = self.stage(55)
        with self.assertRaises(ValueError):
            self.stage(56, after=first)
        self.reply(55, "approve")
        second = self.stage(56, after=first)
        self.reply(56, "More movement")
        self.assertEqual(series.editing(self.db)["id"], second)
        new = self.stage(57, replaces=second)
        self.assertEqual([r["id"] for r in series.queue(self.db)], [first, new])
        with self.assertRaises(ValueError):
            self.stage(58, after=first)
        self.assertTrue(publish_due(self.db, self.cfg, self.clock))
        self.submit.assert_called_once_with(self.db, first)

    def test_three_cut_buffer_stops_at_feedback_or_capacity(self):
        first = self.stage(60)
        self.reply(60, "approve")
        second = self.stage(61, after=first)
        self.assertIsNone(series.append_after(self.db))
        self.reply(61, "approve")
        self.assertEqual(series.append_after(self.db), second)
        with self.assertRaises(ValueError):
            self.stage(62, after=first)
        third = self.stage(63, after=second)
        self.reply(63, "approve")
        self.assertIsNone(series.append_after(self.db))
        with self.assertRaises(ValueError):
            self.stage(64, after=third)
        self.reply(61, "Hold this", update_id=65)
        self.assertEqual(series.editing(self.db)["id"], second)
        self.assertEqual(
            [r["id"] for r in series.queue(self.db)], [first, second, third]
        )

    def test_replaced_bytes_cannot_ship(self):
        job = self.stage(7)
        self.reply(7, "approve")
        (self.root / "data/series" / (job + ".mp4")).write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "differs"):
            publish_due(self.db, self.cfg, self.clock)
        self.submit.assert_not_called()
