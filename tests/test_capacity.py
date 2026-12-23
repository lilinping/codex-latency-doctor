import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from codex_latency_doctor.capacity import route


class CapacityTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.catalog = self.home / "models_cache.json"
        models = [dict(slug=name, visibility="list", context_window=100, input_modalities=["text"],
                       supported_reasoning_levels=[{"effort": "xhigh"}])
                  for name in ("gpt-6.3-astra", "gpt-6.2-sol", "gpt-6.2-astra", "gpt-6.3-hidden")]
        models[-1]["visibility"] = "hide"
        self.catalog.write_text(json.dumps(dict(fetched_at=datetime.now(timezone.utc).isoformat(), models=models)))

    def choose(self, error="server_overloaded", **kw):
        return route(self.home, error, "gpt-6.3-astra", "xhigh", **kw)

    def test_quota_with_prior_overload_is_not_capacity(self):
        for error in ("error_kind=insufficient_quota; previous error: server_overloaded",
                      'HTTP 429 {"error":{"code":"insufficient_quota","message":"server_overloaded"}}',
                      "insufficient_quota"):
            with self.subTest(error=error):
                self.assertEqual(self.choose(error)["status"], "not_model_capacity")

    def test_nearest(self):
        choice = self.choose("Selected model is at capacity. Please try a different model.")
        self.assertEqual(choice["model"], "gpt-6.2-astra")
        self.assertFalse(choice["applied"])
        self.assertEqual(self.choose(exclude=["gpt-6.2-astra"])["model"], "gpt-6.2-sol")

    def test_incompatible(self):
        self.assertNotIn("model", self.choose(modalities=["audio"]))
        self.assertNotIn("model", route(self.home, "server_overloaded", "gpt-6.3-astra", "max"))

    def test_other_failures(self):
        for error in ("status=429 server_overloaded", "policy_capacity_unavailable", "tls handshake eof"):
            self.assertNotIn("model", self.choose(error))

    def test_cache_missing_or_old(self):
        self.catalog.write_text('{"fetched_at":"2000-01-01T00:00:00Z"}')
        self.assertEqual(self.choose()["status"], "refresh_catalog")
        self.catalog.unlink()
        self.assertEqual(self.choose()["status"], "catalog_unavailable")
