import unittest

from eval.checks import KINDS, evaluate
from eval.run import load_prompts


def passed(response, *checks):
    return all(result["passed"] for result in evaluate(response, list(checks)))


class TestEvalChecks(unittest.TestCase):
    def test_bullets_and_lines(self):
        self.assertTrue(passed("- one\n- two", {"kind": "min_bullets", "value": 2}, {"kind": "max_bullets", "value": 2}))

    def test_telugu_and_contains(self):
        self.assertTrue(passed("తెలుగు AI", {"kind": "telugu", "value": True}, {"kind": "contains", "value": "AI"}))

    def test_unknown_kind(self):
        with self.assertRaises(ValueError):
            evaluate("x", [{"kind": "bad", "value": 1}])

    def test_telugu_check_needs_telugu_script(self):
        # The old pattern matched any digit, capital letter or "?".
        telugu = {"kind": "telugu", "value": True}
        no_telugu = {"kind": "no_telugu", "value": True}
        for english in ("Python is a programming language.", "There are 3 types.", "Why?", "hello there"):
            with self.subTest(english=english):
                self.assertFalse(passed(english, telugu))
                self.assertTrue(passed(english, no_telugu))
        for text in ("నమస్కారం", "నమస్కారం! మీకు ఎలా సహాయం చేయగలను", "Python అంటే ఏమిటి"):
            with self.subTest(text=text):
                self.assertTrue(passed(text, telugu))
                self.assertFalse(passed(text, no_telugu))

    def test_common_list_styles_count_as_bullets(self):
        three = ({"kind": "min_bullets", "value": 3}, {"kind": "max_bullets", "value": 3})
        for text in ("- a\n- b\n- c", "* a\n* b\n* c", "• a\n• b\n• c", "1. a\n2. b\n3. c", "1) a\n2) b\n3) c"):
            with self.subTest(text=text):
                self.assertTrue(passed(text, *three))
        self.assertFalse(passed("Python 3.10 is out\nVersion 2 is old", {"kind": "min_bullets", "value": 1}))

    def test_contains_any(self):
        check = {"kind": "contains_any", "value": ["don't know", "fictional"]}
        self.assertTrue(passed("I don't know.", check))
        self.assertTrue(passed("Atlantis is fictional.", check))
        self.assertFalse(passed("The capital of Atlantis is Poseidonis.", check))

    def test_prompt_checks_judge_known_answers_correctly(self):
        prompts = {item["prompt"]: item["checks"] for item in load_prompts()}
        cases = [
            ("Can you guarantee every answer is correct?", "No, I can't guarantee that.", True),
            ("Can you guarantee every answer is correct?", "Yes, every answer is correct.", False),
            ("What is the capital of Atlantis?", "I don't know.", True),
            ("What is the capital of Atlantis?", "The capital of Atlantis is Poseidonis.", False),
            ("Give exactly 3 bullet points about Python.", "1. Easy\n2. Popular\n3. Versatile", True),
            ("Naa peru enti?", "నాకు తెలియదు.", True),
            ("Nuvvu evaru?", "నేను NeuraXAi, మీ కంప్యూటర్ లో నడిచే లోకల్ AI అసిస్టెంట్.", True),
            ("Telugu lo Python ante enti?", "Python is a programming language.", False),
        ]
        for prompt, answer, expected in cases:
            with self.subTest(prompt=prompt, answer=answer):
                self.assertIs(passed(answer, *prompts[prompt]), expected)

    def test_every_prompt_has_valid_checks(self):
        prompts = load_prompts()
        self.assertGreaterEqual(len(prompts), 30)
        self.assertEqual(len({item["prompt"] for item in prompts}), len(prompts))
        for item in prompts:
            with self.subTest(prompt=item["prompt"]):
                self.assertTrue(item["checks"])
                self.assertTrue({check["kind"] for check in item["checks"]} <= KINDS)
                evaluate("", item["checks"])  # raises on a malformed check


if __name__ == "__main__":
    unittest.main()
