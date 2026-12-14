import sqlite3
import unittest
from unittest.mock import patch, Mock
from cyberquiz import agent, cloudflare as cf


class MigrationTests(unittest.TestCase):
    def test_reference_is_private_and_idempotent(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        with patch.object(cf, "agent_turn") as model:
            for i in (1, 2):
                agent.run(
                    db, i, 44, f"https://www.instagram.com/reel/ABC_123-/?ref={i}"
                )
            model.assert_not_called()
        self.assertEqual(
            db.execute("SELECT user_id,shortcode FROM reel_references").fetchall(),
            [(44, "ABC_123-")],
        )

    def test_review_and_agent_reserve_mistral_rates(self):
        with patch.object(cf, "request") as req:
            req.return_value.json.return_value = {
                "success": True,
                "result": {"response": '{"answer":8}'},
            }
            messages = [{"role": "user", "content": "x" * 1000}]
            cf.agent_turn(None, "chat", messages, [])
            cf.llm(None, "audit", messages, model=cf.REVIEW)
            for call in req.call_args_list:
                self.assertEqual(call.args[3], cf.EDITOR)
                self.assertGreater(call.args[5], 50)
                self.assertEqual(call.args[4]["messages"], messages)

    def test_retired_model_is_not_transient(self):
        response = Mock(ok=False, status_code=502)
        response.json.return_value = {"error": "5028: deprecated private data"}
        with (
            patch.object(cf, "reserve"),
            patch.object(
                cf,
                "secrets",
                return_value={
                    "CF_WORKER_URL": "https://example.invalid",
                    "CF_WORKER_TOKEN": "test",
                },
            ),
            patch.object(cf, "http") as client,
        ):
            client.return_value.post.return_value = response
            with self.assertRaisesRegex(RuntimeError, "retired") as exc:
                cf.request(None, "op", "control", cf.EDITOR, {}, 100)
            self.assertNotIsInstance(exc.exception, cf.CloudflareRequestError)
            self.assertNotIn("private", str(exc.exception))
