import unittest
from ibm_adapter import IBMNotConfigured, require_orchestrate_configuration
from server import demo_reply


class DemoTests(unittest.TestCase):
    def test_ordinary_chat_is_non_diagnostic(self):
        result = demo_reply("I feel overwhelmed about exams")
        self.assertFalse(result["safety_cue"])
        self.assertIn("small next step", result["reply"])

    def test_safety_phrase_returns_human_support_guidance(self):
        result = demo_reply("I don't want to live")
        self.assertTrue(result["safety_cue"])
        self.assertIn("local emergency", result["reply"])
        self.assertIn("not monitored", result["reply"])

    def test_empty_input_is_supported(self):
        self.assertIn("I'm here", demo_reply("")["reply"])

    def test_ibm_adapter_fails_closed_when_unconfigured(self):
        with self.assertRaises(IBMNotConfigured) as error:
            require_orchestrate_configuration({})
        self.assertIn("not configured", str(error.exception))


if __name__ == "__main__":
    unittest.main()
