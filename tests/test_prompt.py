import unittest

from core.prompt import SYSTEM_PROMPT, build_messages
from core.tokens import message_tokens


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
        # The budget is in estimated tokens (core/tokens.py).
        self.assertLessEqual(sum(message_tokens(item) for item in messages), 900)

    def test_200_message_chat_fits_the_token_budget_in_english_and_telugu(self):
        for label, question, answer in (
            ("English", "please explain python list comprehensions with an example",
             "Here is a clear explanation with a short example of list comprehensions."),
            ("Telugu", "పైథాన్ లో లిస్ట్ కాంప్రహెన్షన్ గురించి ఉదాహరణతో వివరించండి",
             "ఇది పైథాన్ లో లిస్ట్ కాంప్రహెన్షన్ గురించి చిన్న ఉదాహరణతో వివరణ."),
        ):
            history = []
            for number in range(100):
                history += [{"role": "user", "content": f"{number}: {question}"},
                            {"role": "assistant", "content": f"{number}: {answer}"}]
            with self.subTest(language=label):
                messages = build_messages("latest", "english", history=history,
                                          facts={"skills": ["Python"]}, budget=3072)
                self.assertLessEqual(sum(message_tokens(item) for item in messages), 3072)
                self.assertTrue(messages[-2]["content"].startswith("99: "))  # newest turn kept
                self.assertEqual(messages[-1]["content"], "latest")
        # Telugu costs more tokens per character, so fewer of its turns fit.

    def test_oversized_system_message_drops_summary_then_facts(self):
        facts = {"projects": [f"project number {number} with a long description" for number in range(40)]}
        summary = "Earlier we discussed many things. " * 30
        latest = "latest question"

        full = build_messages(latest, "english", facts=facts, summary=summary, budget=10000)
        self.assertIn("CONVERSATION SO FAR", full[0]["content"])
        self.assertIn("KNOWN FACTS", full[0]["content"])

        no_summary = build_messages(latest, "english", facts=facts, summary=summary, budget=900)
        self.assertNotIn("CONVERSATION SO FAR", no_summary[0]["content"])
        self.assertIn("KNOWN FACTS", no_summary[0]["content"])

        bare = build_messages(latest, "english", user_name="Alex", facts=facts, summary=summary, budget=500)
        self.assertNotIn("project number", bare[0]["content"])
        self.assertIn("The user's name is Alex.", bare[0]["content"])  # the name always stays
        self.assertIn("LANGUAGE RULE", bare[0]["content"])
        self.assertEqual(bare[-1]["content"], latest)
        self.assertLessEqual(sum(message_tokens(item) for item in bare), 500)


if __name__ == "__main__":
    unittest.main()
