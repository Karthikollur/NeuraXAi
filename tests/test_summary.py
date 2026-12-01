import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

import app as app_module
from core import config, memory
from core.llm import OllamaError
from core.summary import _SUMMARY_TARGET_CHARS, _shorten, maybe_summarize


class TestRollingSummary(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        patcher = mock.patch.object(memory, "MEMORY_FILE", str(Path(self.temp.name) / "memory.json"))
        patcher.start()
        self.addCleanup(patcher.stop)

    def add_long_turns(self, session_id=1):
        for number in range(4):
            memory.save_message("user", f"question {number} " + "x" * 120, session_id)
            memory.save_message("assistant", f"answer {number} " + "y" * 120, session_id)

    def test_summary_is_created_once_and_reused(self):
        self.add_long_turns()
        with mock.patch("core.summary.ask_llm", return_value="Earlier discussion summary.") as summarize:
            self.assertEqual(maybe_summarize(1, 400), "Earlier discussion summary.")
            first = memory.get_session_summary(1)
            self.assertIsNotNone(first)
            self.assertEqual(maybe_summarize(1, 400), None)

        self.assertEqual(summarize.call_count, 1)
        self.assertIn("question 0", summarize.call_args.args[0][1]["content"])

    def test_summary_failure_keeps_chat_memory_usable(self):
        self.add_long_turns()
        with mock.patch("core.summary.ask_llm", side_effect=OllamaError("offline")):
            with self.assertRaisesRegex(OllamaError, "offline"):
                maybe_summarize(1, 400)

        self.assertIsNone(memory.get_session_summary(1))
        self.assertEqual(len(memory.get_session_messages(1)), 8)

    def test_deleting_session_removes_its_summary(self):
        session = memory.create_session()["id"]
        self.add_long_turns(session)
        with mock.patch("core.summary.ask_llm", return_value="summary"):
            maybe_summarize(session, 400)

        self.assertTrue(memory.delete_session(session))
        # A deleted session has no summary record; the next lookup is empty.
        self.assertIsNone(memory.get_session_summary(session))

    def add_turn(self, number, session_id=1):
        memory.save_message("user", f"question {number} " + "x" * 120, session_id)
        memory.save_message("assistant", f"answer {number} " + "y" * 120, session_id)

    def test_summary_is_not_regenerated_every_turn(self):
        # Before: once over budget, every new turn pushed messages out of the
        # recent window and triggered another model call.
        budget, ran = 1200, []
        with mock.patch("core.summary.ask_llm", return_value="Earlier discussion summary.") as summarize:
            for number in range(20):
                self.add_turn(number)
                before = summarize.call_count
                maybe_summarize(1, budget)
                if summarize.call_count > before:
                    ran.append(number)
        self.assertGreaterEqual(len(ran), 2)
        self.assertLessEqual(len(ran), 20 // 2)
        self.assertTrue(all(later - earlier >= 2 for earlier, later in zip(ran, ran[1:])), ran)

    def test_only_one_summary_per_session_runs_at_a_time(self):
        self.add_long_turns()
        started, release = threading.Event(), threading.Event()

        def slow_summary(messages):
            started.set()
            release.wait(5)
            return "Earlier discussion summary."

        with mock.patch("core.summary.ask_llm", side_effect=slow_summary) as summarize:
            first = threading.Thread(target=maybe_summarize, args=(1, 400))
            first.start()
            self.assertTrue(started.wait(5))
            # A second request for the same session while the first is running is skipped.
            self.assertIsNone(maybe_summarize(1, 400))
            release.set()
            first.join(5)
        self.assertEqual(summarize.call_count, 1)

    def test_older_summary_never_replaces_a_newer_one(self):
        memory.save_session_summary(1, "Covers 1-8.", 8)
        memory.save_session_summary(1, "Covers 1-4.", 4)
        self.assertEqual(memory.get_session_summary(1), {"content": "Covers 1-8.", "through_message_id": 8})
        memory.save_session_summary(1, "Covers 1-12.", 12)
        self.assertEqual(memory.get_session_summary(1)["through_message_id"], 12)

    def test_long_summaries_are_cut_at_a_sentence_end(self):
        text = "First point is settled. " * 80
        shortened = _shorten(text)
        self.assertLessEqual(len(shortened), _SUMMARY_TARGET_CHARS)
        self.assertTrue(shortened.endswith("settled."), shortened[-30:])
        self.assertEqual(_shorten("Short summary."), "Short summary.")


class TestRollingSummaryInChat(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        for patcher in (
            mock.patch.object(memory, "MEMORY_FILE", str(Path(temp.name) / "memory.json")),
            mock.patch.object(config, "CONTEXT_CHARS", 600),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.stream = mock.patch.object(
            app_module, "ask_llm_stream", side_effect=lambda *a, **k: iter(["A reply."])
        ).start()
        self.summarize = mock.patch(
            "core.summary.ask_llm", return_value="Earlier discussion summary."
        ).start()
        self.addCleanup(mock.patch.stopall)
        self.client = app_module.app.test_client()
        for number in range(6):
            memory.save_message("user", f"question {number} " + "x" * 120)
            memory.save_message("assistant", f"answer {number} " + "y" * 120)

    def test_reply_finishes_before_the_summary_is_made(self):
        response = self.client.post("/chat", json={"message": "Explain Python", "memory": True})
        self.assertEqual(response.get_data(as_text=True), "A reply.")
        # The whole reply has been delivered and nothing has waited on the summarizer.
        self.summarize.assert_not_called()

        response.close()
        self.summarize.assert_called_once()
        self.assertEqual(memory.get_session_summary(1)["content"], "Earlier discussion summary.")

    def test_memory_off_never_reads_or_writes_the_summary(self):
        memory.save_session_summary(1, "Private summary.", 4)

        response = self.client.post("/chat", json={"message": "Explain Python", "memory": False})
        self.assertEqual(response.get_data(as_text=True), "A reply.")
        response.close()

        system_prompt = self.stream.call_args.args[0][0]["content"]
        self.assertNotIn("Private summary.", system_prompt)
        self.summarize.assert_not_called()
        self.assertEqual(memory.get_session_summary(1)["content"], "Private summary.")


if __name__ == "__main__":
    unittest.main()
