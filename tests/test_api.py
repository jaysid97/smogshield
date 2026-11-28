"""Integration tests for SmogShield FastAPI endpoints and security headers."""

import unittest
from fastapi.testclient import TestClient

from app.aqi_service import clear_aqi_cache
from app.main import app


class TestAPI(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_health_and_security_headers(self):
        resp = self.client.get("/api/health")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["status"], "ok")
        self.assertEqual(resp.headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(resp.headers.get("X-Frame-Options"), "DENY")
        self.assertIn("default-src 'self'", resp.headers.get("Content-Security-Policy", ""))

    def test_index_serves_html(self):
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("SmogShield", resp.text)

    def test_static_cache_control_header(self):
        resp = self.client.get("/static/styles.css")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.headers.get("Cache-Control"), "public, max-age=3600")

    def test_aqi_endpoint_uses_cache(self):
        clear_aqi_cache()
        first = self.client.get("/api/aqi", params={"city": "Delhi"})
        second = self.client.get("/api/aqi", params={"city": "delhi"})
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(first.json(), second.json())

    def test_plan_endpoint_with_explicit_aqi(self):
        payload = {
            "city": "Delhi",
            "aqi": 340,
            "household_size": 4,
            "vulnerabilities": ["infants_children", "asthma_copd"],
            "home_type": "apartment",
            "cooking_fuel": "gas",
            "commute_mode": "solo_car",
            "budget_tier": "low",
            "has_air_purifier": False,
        }
        resp = self.client.post("/api/plan", json=payload)
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["impact"]["aqi_used"], 340)
        self.assertEqual(data["impact"]["risk_level"], "Hazardous")
        self.assertGreater(len(data["daily_routine"]), 0)
        self.assertGreater(len(data["iaq_hacks"]), 0)
        self.assertGreater(len(data["sustainable_alternatives"]), 0)

    def test_plan_endpoint_rejects_invalid_aqi(self):
        resp = self.client.post("/api/plan", json={"city": "Delhi", "aqi": 5000})
        self.assertEqual(resp.status_code, 422)

    def test_chat_endpoint_contextual_answer(self):
        payload = {
            "question": "Can my kids play in the park today?",
            "profile": {
                "city": "Delhi",
                "aqi": 310,
                "household_size": 4,
                "vulnerabilities": ["infants_children"],
            },
        }
        resp = self.client.post("/api/chat", json=payload)
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["aqi_context"], 310)
        self.assertIn("310", data["answer"])
        self.assertGreaterEqual(len(data["key_takeaways"]), 2)


if __name__ == "__main__":
    unittest.main()
