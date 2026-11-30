import unittest

from core.prompt import SYSTEM_PROMPT, build_messages


class TestPromptConstruction(unittest.TestCase):
    def test_messages_start_with_system_and_end_with_latest_user(self):
        messages = build_messages("What is Python?", "english")
        self.assertEqual(messages[0]["role"], "system")
        self.assertTrue(messages[0]["content"].startswith(SYSTEM_PROMPT.strip()))
        self.assertEqual(messages[-1], {"role": "user", "content": "What is Python?"})

    def test_system_message_preserves_format_and_language_rules(self):
        english = build_messages("Explain Python in bullet points", "english")[0]["content"]
        telugu = build_messages("Python ante enti", "telugu")[0]["content"]
        self.assertIn("- Answer ONLY in bullet points", english)
        self.assertIn("Answer ONLY in English.", english)
        self.assertIn("Answer ONLY in Telugu.", telugu)

    def test_system_message_includes_name_and_facts(self):
        messages = build_messages("Explain Python", "english", user_name="Alex", facts={"skills": ["Python", "Flask"]})
        self.assertIn("- The user's name is Alex.", messages[0]["content"])
        self.assertIn("- skills: Python, Flask", messages[0]["content"])

    def test_history_is_role_tagged(self):
        history = [{"role": "user", "content": "I like Python"}, {"role": "assistant", "content": "Python is a language."}]
        messages = build_messages("Explain functions", "english", history=history)
        self.assertEqual(messages[1:-1], history)

    def test_budget_trims_oldest_complete_turns_first(self):
        history = []
        for number in range(100):
            history.extend([{"role": "user", "content": f"old question {number}"}, {"role": "assistant", "content": f"old answer {number}"}])
        messages = build_messages("latest question", "english", history=history, budget=900)
        contents = [message["content"] for message in messages]
        self.assertNotIn("old question 0", contents)
        self.assertIn("old question 99", contents)
        self.assertEqual(messages[-1]["content"], "latest question")
        self.assertLessEqual(sum(len(item["role"]) + len(item["content"]) + 8 for item in messages), 900)


if __name__ == "__main__":
    unittest.main()
