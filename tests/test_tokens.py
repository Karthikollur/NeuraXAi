import unittest

from core.tokens import estimate_tokens, message_tokens


class TestTokenEstimate(unittest.TestCase):
    def test_ascii_counts_three_characters_per_token(self):
        self.assertEqual(estimate_tokens(""), 0)
        self.assertEqual(estimate_tokens("abc"), 1)
        self.assertEqual(estimate_tokens("abcd"), 2)
        self.assertEqual(estimate_tokens("x" * 300), 100)

    def test_other_scripts_count_one_token_per_utf8_byte(self):
        telugu = "తెలుగు"  # 6 characters, 3 bytes each
        self.assertEqual(estimate_tokens(telugu), len(telugu.encode("utf-8")))
        self.assertEqual(estimate_tokens(telugu), 3 * len(telugu))
        self.assertEqual(estimate_tokens("café"), 1 + 2)  # "caf" + the 2-byte "é"

    def test_mixed_text_and_message_overhead(self):
        self.assertEqual(estimate_tokens("Python లో"), estimate_tokens("Python ") + estimate_tokens("లో"))
        self.assertEqual(message_tokens({"role": "user", "content": "abc"}), 1 + 4)


if __name__ == "__main__":
    unittest.main()
