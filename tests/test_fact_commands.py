import tempfile
import unittest
from pathlib import Path
from unittest import mock

import app as app_module
from core import memory
from core.facts import parse


class TestFactCommands(unittest.TestCase):
    def setUp(self):
        temporary_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_dir.cleanup)
        patcher = mock.patch.object(
            memory, "MEMORY_FILE", str(Path(temporary_dir.name) / "memory.json")
        )
        patcher.start()
        self.addCleanup(patcher.stop)
        self.client = app_module.app.test_client()

    def chat(self, message, memory_on=True):
        return self.client.post(
            "/chat", json={"message": message, "memory": memory_on}
        ).get_data(as_text=True)

    def test_parser_examples(self):
        cases = [
            ("Remember that I know Python and Flask", ("add", "skills", ["Python", "Flask"])),
            ("My goal is to become an AI Engineer", ("add", "goals", ["to become an AI Engineer"])),
            ("What skills do I have?", ("list", "skills", None)),
            ("Remove cricket from my hobbies", ("remove", "hobbies", "cricket")),
            ("Show all my saved memories", ("all", None, None)),
        ]
        for message, expected in cases:
            with self.subTest(message=message):
                self.assertEqual(parse(message), expected)

    def test_add_list_remove_duplicate_and_memory_off(self):
        self.assertIn("Saved Python, Flask", self.chat("Remember that I know Python and Flask"))
        self.assertEqual("Python, Flask", self.chat("What skills do I have?"))
        self.assertIn("already saved", self.chat("Remember that I know Python"))
        self.assertIn("not saved", self.chat("Remove cricket from my hobbies"))
        self.assertIn("Saved to become an AI Engineer", self.chat("My goal is to become an AI Engineer"))
        self.assertIn("skills: Python, Flask", self.chat("Show all my saved memories"))
        self.assertIn("Memory is off", self.chat("Remember that I know Django", memory_on=False))
        self.assertNotIn("Django", self.chat("What skills do I have?"))


    def test_commands_ignore_spacing_and_trailing_punctuation(self):
        cases = [
            ("Remember that I know Docker.", ("add", "skills", ["Docker"])),
            ("Remember that I know Node.js and C++!", ("add", "skills", ["Node.js", "C++"])),
            ("What skills do I have", ("list", "skills", None)),
            ("what skills do i have ?", ("list", "skills", None)),
            ("Show all my saved memories.", ("all", None, None)),
            ("  Show   all my saved memories!  ", ("all", None, None)),
            ("Remove flask from my skills.", ("remove", "skills", "flask")),
            ("Remove Docker. from my skills", ("remove", "skills", "Docker")),
            ("My goal is to become an AI Engineer.", ("add", "goals", ["to become an AI Engineer"])),
            ("Remember that I know ...", None),
        ]
        for message, expected in cases:
            with self.subTest(message=message):
                self.assertEqual(parse(message), expected)

    def test_goals_are_kept_whole_and_lists_accept_oxford_commas(self):
        self.assertEqual(
            parse("My goal is to build and ship my own AI startup"),
            ("add", "goals", ["to build and ship my own AI startup"]),
        )
        self.assertEqual(
            parse("Remember that I know Git, Linux, and Bash"),
            ("add", "skills", ["Git", "Linux", "Bash"]),
        )

    def test_punctuated_remove_is_a_command_not_a_chat_message(self):
        # Before: the trailing full stop sent this to the model, which could
        # claim a removal that never happened.
        self.chat("Remember that I know Python and Flask")
        with mock.patch.object(app_module, "ask_llm_stream") as llm:
            self.assertEqual(self.chat("Remove flask from my skills."), "Removed flask from skills.")
            self.assertEqual(self.chat("What skills do I have"), "Python")
        llm.assert_not_called()

    def test_values_saved_with_punctuation_before_this_fix_still_match(self):
        memory.add_fact("skills", "Docker.")  # how "Remember that I know Docker." used to save
        self.assertIn("already saved", self.chat("Remember that I know docker"))
        self.assertEqual(self.chat("Remove Docker from my skills"), "Removed Docker from skills.")
        self.assertEqual(memory.get_facts(), {})

    def test_suggestions_skip_values_saved_with_punctuation(self):
        from core.facts import suggested_facts
        self.assertEqual(
            suggested_facts('[{"category": "skills", "value": "Docker"}]', {"skills": ["Docker."]}), []
        )
