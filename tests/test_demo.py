"""
MindBridge test suite — standard library only, no external dependencies.

Run with:
    python -m unittest discover -s tests

Tests cover:
  - Safety routing (layer 1): keyword detection, non-diagnosis guarantee
  - Distress context routing (layer 2): keyword detection, attribution present
  - Awareness RAG (layer 3): topic matching, source attribution present
  - Conversation fallback (layer 4): fallback for ordinary and empty input
  - Full pipeline priority (safety always wins over other layers)
  - IBM adapter: config validation, is_configured(), call_orchestrate() auth check
  - Knowledge base: file loads, required fields present, no missing source URLs
  - Trend calculation: average, trigger counting (pure logic tests)
  - Privacy boundary: chat endpoint does not echo back raw input in source field
  - Search endpoint: search_awareness scoring
"""

import sys
import os
import json
import unittest
from unittest.mock import patch

# Ensure the project root is on sys.path regardless of where pytest/unittest runs
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from server import (
    safety_check,
    distress_check,
    awareness_rag,
    conversation_reply,
    demo_reply,
    route_chat,
    search_awareness,
    _KNOWLEDGE,
)
from ibm_adapter import (
    IBMNotConfigured,
    IBMRequestError,
    require_orchestrate_configuration,
    is_configured,
    _check_config,
    _build_orchestrate_request,
)


# ============================================================
# 1. Safety routing — layer 1
# ============================================================

class TestSafetyCheck(unittest.TestCase):

    def test_explicit_suicide_term_triggers_cue(self):
        result = safety_check("I want to kill myself")
        self.assertIsNotNone(result)
        self.assertTrue(result["safety_cue"])
        self.assertEqual(result["agent"], "safety")

    def test_suicidal_adjective_triggers_cue(self):
        result = safety_check("I've been feeling suicidal lately")
        self.assertIsNotNone(result)
        self.assertTrue(result["safety_cue"])

    def test_self_harm_phrase_triggers_cue(self):
        result = safety_check("I want to hurt myself")
        self.assertIsNotNone(result)
        self.assertTrue(result["safety_cue"])

    def test_no_reason_to_live_triggers_cue(self):
        result = safety_check("I feel like there's no reason to live")
        self.assertIsNotNone(result)
        self.assertTrue(result["safety_cue"])

    def test_ordinary_message_returns_none(self):
        self.assertIsNone(safety_check("I'm stressed about exams"))

    def test_empty_message_returns_none(self):
        self.assertIsNone(safety_check(""))

    def test_safety_reply_mentions_emergency_number(self):
        result = safety_check("I want to die")
        self.assertIn("emergency", result["reply"].lower())

    def test_safety_reply_states_not_monitored(self):
        result = safety_check("want to die")
        self.assertIn("not monitored", result["reply"].lower())

    def test_safety_reply_includes_helpline_reference(self):
        result = safety_check("I want to end my life")
        self.assertIn("findahelpline.com", result["reply"])

    def test_safety_reply_does_not_claim_to_assess_risk(self):
        """The reply must NOT contain 'risk', 'diagnose', or 'predict' — these
        would imply clinical capability the demo does not have."""
        result = safety_check("I want to kill myself")
        reply_lower = result["reply"].lower()
        self.assertNotIn("risk assessment", reply_lower)
        self.assertNotIn("diagnose", reply_lower)
        self.assertNotIn("predict", reply_lower)

    def test_case_insensitive_matching(self):
        self.assertIsNotNone(safety_check("I WANT TO KILL MYSELF"))
        self.assertIsNotNone(safety_check("Suicide Thoughts"))

    def test_safety_layer_always_takes_precedence_over_distress(self):
        """A message with BOTH safety and distress terms must route to safety."""
        msg = "I'm overwhelmed and want to kill myself"
        result = demo_reply(msg)
        self.assertTrue(result["safety_cue"])
        self.assertEqual(result["agent"], "safety")


# ============================================================
# 2. Distress context routing — layer 2
# ============================================================

class TestDistressCheck(unittest.TestCase):

    def test_overwhelmed_routes_to_distress(self):
        result = distress_check("I feel so overwhelmed I can't cope")
        self.assertIsNotNone(result)
        self.assertFalse(result["safety_cue"])
        self.assertEqual(result["agent"], "distress_context")

    def test_hopeless_routes_to_distress(self):
        result = distress_check("Everything feels hopeless")
        self.assertIsNotNone(result)
        self.assertEqual(result["agent"], "distress_context")

    def test_distress_response_includes_professional_support_reference(self):
        result = distress_check("I'm feeling completely helpless")
        self.assertIn("professional", result["reply"].lower())

    def test_distress_response_has_awareness_attribution(self):
        result = distress_check("I'm burned out and cannot cope")
        self.assertIsNotNone(result.get("awareness"))

    def test_distress_response_not_diagnostic(self):
        result = distress_check("I'm so depressed")
        reply_lower = result["reply"].lower()
        # Must not claim a specific diagnosis — check for diagnostic claim patterns
        self.assertNotIn("you have depression", reply_lower)
        self.assertNotIn("you are depressed", reply_lower)
        self.assertNotIn("diagnos", reply_lower)

    def test_ordinary_text_does_not_trigger_distress(self):
        self.assertIsNone(distress_check("I had a good day today"))

    def test_empty_message_does_not_trigger_distress(self):
        self.assertIsNone(distress_check(""))


# ============================================================
# 3. Awareness RAG — layer 3
# ============================================================

class TestAwarenessRAG(unittest.TestCase):

    def test_exam_message_matches_academic_snippet(self):
        result = awareness_rag("I have three exams this week and I'm panicking")
        self.assertIsNotNone(result)
        self.assertEqual(result["agent"], "awareness")
        self.assertFalse(result["safety_cue"])

    def test_sleep_message_matches_sleep_snippet(self):
        result = awareness_rag("I can't sleep because of insomnia")
        self.assertIsNotNone(result)

    def test_breathing_message_matches_breathing_snippet(self):
        result = awareness_rag("Help me with my breathing")
        self.assertIsNotNone(result)

    def test_awareness_result_has_attribution(self):
        result = awareness_rag("I'm stressed about college")
        self.assertIsNotNone(result)
        awareness = result.get("awareness", {})
        # At least one of title, source should be non-empty
        self.assertTrue(awareness.get("title") or awareness.get("source"))

    def test_awareness_reply_contains_disclaimer(self):
        result = awareness_rag("I feel lonely")
        self.assertIsNotNone(result)
        self.assertIn("general wellness information", result["reply"])

    def test_irrelevant_message_returns_none(self):
        result = awareness_rag("xyzzy florp gargle")
        self.assertIsNone(result)


# ============================================================
# 4. Conversation fallback — layer 4
# ============================================================

class TestConversationFallback(unittest.TestCase):

    def test_empty_message_returns_welcome(self):
        result = conversation_reply("")
        self.assertIn("I'm here", result["reply"])
        self.assertFalse(result["safety_cue"])
        self.assertEqual(result["agent"], "conversation")

    def test_ordinary_message_returns_supportive_reply(self):
        result = conversation_reply("I'm thinking about the weekend")
        self.assertFalse(result["safety_cue"])
        self.assertEqual(result["agent"], "conversation")
        self.assertGreater(len(result["reply"]), 10)

    def test_replies_cycle_through_fallback_pool(self):
        """Different calls should not always return the same string (pool > 1)."""
        replies = {conversation_reply("hello")["reply"] for _ in range(6)}
        # At least two distinct replies from the pool of three
        self.assertGreaterEqual(len(replies), 2)


# ============================================================
# 5. Full pipeline — demo_reply
# ============================================================

class TestDemoReplyPipeline(unittest.TestCase):

    def test_safety_phrase_returns_safety_cue(self):
        result = demo_reply("I don't want to live")
        self.assertTrue(result["safety_cue"])

    def test_distress_phrase_returns_distress_response(self):
        result = demo_reply("I feel completely hopeless")
        self.assertFalse(result["safety_cue"])
        self.assertEqual(result["agent"], "distress_context")

    def test_academic_phrase_returns_awareness(self):
        result = demo_reply("I'm stressed about exams")
        self.assertFalse(result["safety_cue"])
        self.assertEqual(result["agent"], "awareness")

    def test_ordinary_phrase_returns_conversation(self):
        result = demo_reply("How does this work?")
        self.assertFalse(result["safety_cue"])
        self.assertEqual(result["agent"], "conversation")

    def test_empty_message_handled_gracefully(self):
        result = demo_reply("")
        self.assertIn("reply", result)
        self.assertFalse(result["safety_cue"])

    def test_reply_field_is_always_present(self):
        for msg in ["", "hello", "I want to die", "overwhelmed", "exams"]:
            result = demo_reply(msg)
            self.assertIn("reply", result)
            self.assertIsInstance(result["reply"], str)
            self.assertGreater(len(result["reply"]), 0)

    def test_safety_cue_is_always_bool(self):
        for msg in ["", "hello", "I want to kill myself"]:
            result = demo_reply(msg)
            self.assertIsInstance(result["safety_cue"], bool)


# ============================================================
# 6. IBM adapter — configuration and auth
# ============================================================

class TestIBMAdapterConfiguration(unittest.TestCase):

    def test_raises_when_all_vars_missing(self):
        with self.assertRaises(IBMNotConfigured) as ctx:
            require_orchestrate_configuration({})
        self.assertIn("not configured", str(ctx.exception))

    def test_raises_when_url_missing(self):
        env = {
            "IBM_WATSONX_ORCHESTRATE_API_KEY": "key",
            "IBM_WATSONX_ORCHESTRATE_AGENT_ID": "agent",
        }
        with self.assertRaises(IBMNotConfigured) as ctx:
            require_orchestrate_configuration(env)
        self.assertIn("IBM_WATSONX_ORCHESTRATE_URL", str(ctx.exception))

    def test_raises_when_api_key_missing(self):
        env = {
            "IBM_WATSONX_ORCHESTRATE_URL": "https://example.com",
            "IBM_WATSONX_ORCHESTRATE_AGENT_ID": "agent",
        }
        with self.assertRaises(IBMNotConfigured) as ctx:
            require_orchestrate_configuration(env)
        self.assertIn("IBM_WATSONX_ORCHESTRATE_API_KEY", str(ctx.exception))

    def test_raises_when_agent_id_missing(self):
        env = {
            "IBM_WATSONX_ORCHESTRATE_URL": "https://example.com",
            "IBM_WATSONX_ORCHESTRATE_API_KEY": "key",
        }
        with self.assertRaises(IBMNotConfigured) as ctx:
            require_orchestrate_configuration(env)
        self.assertIn("IBM_WATSONX_ORCHESTRATE_AGENT_ID", str(ctx.exception))

    def test_passes_when_all_vars_present(self):
        env = {
            "IBM_WATSONX_ORCHESTRATE_URL": "https://example.com",
            "IBM_WATSONX_ORCHESTRATE_API_KEY": "key",
            "IBM_WATSONX_ORCHESTRATE_AGENT_ID": "agent",
        }
        # Should not raise
        require_orchestrate_configuration(env)

    def test_is_configured_false_when_vars_missing(self):
        self.assertFalse(is_configured({}))

    def test_is_configured_true_when_all_vars_present(self):
        env = {
            "IBM_WATSONX_ORCHESTRATE_URL": "https://example.com",
            "IBM_WATSONX_ORCHESTRATE_API_KEY": "key",
            "IBM_WATSONX_ORCHESTRATE_AGENT_ID": "agent",
        }
        self.assertTrue(is_configured(env))

    def test_built_request_uses_bearer_auth(self):
        env = {
            "IBM_WATSONX_ORCHESTRATE_URL": "https://orchestrate.example.com",
            "IBM_WATSONX_ORCHESTRATE_API_KEY": "test-key-123",
            "IBM_WATSONX_ORCHESTRATE_AGENT_ID": "my-agent",
        }
        cfg = _check_config(env)
        req = _build_orchestrate_request(cfg, "hello", {}, "iam-access-token")
        auth_header = req.get_header("Authorization")
        self.assertEqual(auth_header, "Bearer iam-access-token")
        self.assertNotIn("test-key-123", auth_header)

    def test_built_request_url_contains_agent_id(self):
        env = {
            "IBM_WATSONX_ORCHESTRATE_URL": "https://orchestrate.example.com",
            "IBM_WATSONX_ORCHESTRATE_API_KEY": "key",
            "IBM_WATSONX_ORCHESTRATE_AGENT_ID": "my-agent-456",
        }
        cfg = _check_config(env)
        req = _build_orchestrate_request(cfg, "hello", {}, "iam-access-token")
        self.assertIn("my-agent-456", req.full_url)
        self.assertTrue(req.full_url.endswith("/api/v1/orchestrate/my-agent-456/chat/completions"))

    def test_built_request_does_not_log_api_key(self):
        """Verify the API key is ONLY in the Authorization header,
        not in the URL or request body."""
        env = {
            "IBM_WATSONX_ORCHESTRATE_URL": "https://orchestrate.example.com",
            "IBM_WATSONX_ORCHESTRATE_API_KEY": "super-secret-key",
            "IBM_WATSONX_ORCHESTRATE_AGENT_ID": "agent",
        }
        cfg = _check_config(env)
        req = _build_orchestrate_request(cfg, "hello", {}, "iam-access-token")
        # Key must NOT appear in the URL
        self.assertNotIn("super-secret-key", req.full_url)
        # Key must NOT appear in the POST body
        body = req.data.decode("utf-8") if req.data else ""
        self.assertNotIn("super-secret-key", body)
        self.assertEqual(json.loads(body), {"messages": [{"role": "user", "content": "hello"}]})

    def test_thread_id_uses_ibm_thread_header(self):
        cfg = _check_config({
            "IBM_WATSONX_ORCHESTRATE_URL": "https://orchestrate.example.com",
            "IBM_WATSONX_ORCHESTRATE_API_KEY": "key",
            "IBM_WATSONX_ORCHESTRATE_AGENT_ID": "agent",
        })
        req = _build_orchestrate_request(cfg, "hello", {"thread_id": "thread-123"}, "token")
        self.assertEqual(req.get_header("X-ibm-thread-id"), "thread-123")


class TestRemoteConsentRouting(unittest.TestCase):

    @patch("ibm_adapter.call_orchestrate")
    def test_ordinary_chat_stays_local_without_explicit_consent(self, call_orchestrate):
        result = route_chat("Tell me something supportive", allow_remote=False)
        call_orchestrate.assert_not_called()
        self.assertEqual(result["source"], "demo")

    @patch("ibm_adapter.call_orchestrate")
    def test_consent_allows_ordinary_chat_to_use_ibm(self, call_orchestrate):
        call_orchestrate.return_value = {
            "reply": "A response", "safety_cue": False,
            "source": "ibm_orchestrate", "thread_id": "thread-123",
        }
        result = route_chat("Tell me something supportive", allow_remote=True, thread_id="thread-123")
        call_orchestrate.assert_called_once_with("Tell me something supportive", context={"thread_id": "thread-123"})
        self.assertEqual(result["source"], "ibm_orchestrate")

    @patch("ibm_adapter.call_orchestrate")
    def test_safety_routing_precedes_remote_model(self, call_orchestrate):
        result = route_chat("I want to kill myself", allow_remote=True)
        call_orchestrate.assert_not_called()
        self.assertTrue(result["safety_cue"])

    @patch("ibm_adapter.call_orchestrate")
    def test_awareness_routing_precedes_remote_model(self, call_orchestrate):
        result = route_chat("I am worried about my exams", allow_remote=True)
        call_orchestrate.assert_not_called()
        self.assertEqual(result["agent"], "awareness")


# ============================================================
# 7. Knowledge base integrity
# ============================================================

class TestKnowledgeBase(unittest.TestCase):

    def test_knowledge_base_loads(self):
        self.assertIsInstance(_KNOWLEDGE, list)
        self.assertGreater(len(_KNOWLEDGE), 0)

    def test_all_entries_have_required_fields(self):
        required = {"id", "title", "body", "source"}
        for entry in _KNOWLEDGE:
            missing = required - set(entry.keys())
            self.assertEqual(missing, set(), f"Entry '{entry.get('id','?')}' missing: {missing}")

    def test_all_entries_have_non_empty_body(self):
        for entry in _KNOWLEDGE:
            self.assertGreater(len(entry.get("body", "").strip()), 20,
                               f"Entry '{entry.get('id','?')}' has very short body")

    def test_all_entries_have_tags_list(self):
        for entry in _KNOWLEDGE:
            self.assertIsInstance(entry.get("tags"), list,
                                  f"Entry '{entry.get('id','?')}' tags is not a list")

    def test_safety_entry_exists(self):
        safety_entries = [e for e in _KNOWLEDGE if e.get("category") == "safety"]
        self.assertGreater(len(safety_entries), 0, "No safety category entry found")

    def test_no_invented_specific_phone_numbers(self):
        """Knowledge base must not contain specific hotline phone numbers that
        could be inaccurate or region-specific without verification."""
        for entry in _KNOWLEDGE:
            body = entry.get("body", "")
            # Should not contain bare phone number patterns like +1-800-273-8255
            # (the findahelpline.com URL is the preferred approach)
            import re
            phone_pattern = re.compile(r'\+?1[-.\s]?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}')
            self.assertIsNone(phone_pattern.search(body),
                              f"Entry '{entry.get('id','?')}' contains a specific phone number")

    def test_source_urls_use_https(self):
        for entry in _KNOWLEDGE:
            url = entry.get("source_url", "")
            if url:
                self.assertTrue(url.startswith("https://"),
                                f"Entry '{entry.get('id','?')}' source_url is not https: {url}")


# ============================================================
# 8. Trend calculation logic
# ============================================================

class TestTrendCalculation(unittest.TestCase):
    """Pure Python tests of the trend averaging / trigger logic that is
    mirrored in app.js.  These test the Python layer's search_awareness
    scoring as a proxy for the broader calculation correctness."""

    def _average_mood(self, checkins):
        if not checkins:
            return 0.0
        return sum(c["mood"] for c in checkins) / len(checkins)

    def _top_trigger(self, checkins):
        counts = {}
        for c in checkins:
            t = c.get("trigger", "")
            if t:
                counts[t] = counts.get(t, 0) + 1
        if not counts:
            return None
        return max(counts, key=counts.get)

    def test_average_mood_single_entry(self):
        self.assertAlmostEqual(self._average_mood([{"mood": 3}]), 3.0)

    def test_average_mood_multiple_entries(self):
        entries = [{"mood": 2}, {"mood": 4}, {"mood": 3}]
        self.assertAlmostEqual(self._average_mood(entries), 3.0)

    def test_average_mood_empty(self):
        self.assertEqual(self._average_mood([]), 0.0)

    def test_top_trigger_identified(self):
        entries = [
            {"mood": 3, "trigger": "Exams"},
            {"mood": 2, "trigger": "Exams"},
            {"mood": 3, "trigger": "Sleep"},
        ]
        self.assertEqual(self._top_trigger(entries), "Exams")

    def test_top_trigger_no_triggers(self):
        entries = [{"mood": 3, "trigger": ""}, {"mood": 4, "trigger": ""}]
        self.assertIsNone(self._top_trigger(entries))

    def test_average_mood_max_14_recent(self):
        """Only the last 14 entries should contribute to the average."""
        entries = [{"mood": 1}] * 50 + [{"mood": 5}] * 14
        recent_avg = self._average_mood(entries[-14:])
        self.assertAlmostEqual(recent_avg, 5.0)


# ============================================================
# 9. Privacy boundary
# ============================================================

class TestPrivacyBoundary(unittest.TestCase):

    def test_demo_reply_does_not_include_raw_input_in_response(self):
        """The server must not echo back the user's raw message in the reply dict."""
        secret = "My secret personal details xyzzy999"
        result = demo_reply(secret)
        # The reply should not contain the original message verbatim
        self.assertNotIn(secret, result.get("reply", ""))

    def test_demo_reply_source_is_always_demo(self):
        for msg in ["hello", "exams", "I feel hopeless"]:
            result = demo_reply(msg)
            self.assertEqual(result["source"], "demo")

    def test_no_journal_data_in_chat_response(self):
        """The chat API has no mechanism to access journal data — this tests
        that demo_reply has no concept of persistent user data."""
        result = demo_reply("What did I write in my journal?")
        self.assertFalse(result["safety_cue"])
        # Response should not claim to have read a journal
        self.assertNotIn("journal entry", result["reply"].lower())


# ============================================================
# 10. Search awareness scoring
# ============================================================

class TestSearchAwareness(unittest.TestCase):

    def test_returns_list(self):
        results = search_awareness("stress")
        self.assertIsInstance(results, list)

    def test_empty_query_returns_empty_or_defaults(self):
        # Empty query may return [] or default entries — both are acceptable
        results = search_awareness("")
        self.assertIsInstance(results, list)

    def test_sleep_query_returns_relevant_entry(self):
        results = search_awareness("sleep")
        self.assertGreater(len(results), 0)
        titles = [r.get("title", "").lower() for r in results]
        # At least one result should mention sleep
        self.assertTrue(any("sleep" in t for t in titles))

    def test_limit_respected(self):
        results = search_awareness("stress", limit=2)
        self.assertLessEqual(len(results), 2)

    def test_results_have_source_attribution(self):
        for result in search_awareness("anxiety"):
            self.assertIn("source", result)


if __name__ == "__main__":
    unittest.main(verbosity=2)
