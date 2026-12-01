import tempfile
import unittest
from pathlib import Path
from unittest import mock

from core import memory
from core.llm import OllamaError
from core.summary import maybe_summarize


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


if __name__ == "__main__":
    unittest.main()
