import unittest
from unittest.mock import patch, Mock
import app as aalaya


class TestAalayaApp(unittest.TestCase):
    def setUp(self):
        aalaya.app.config["TESTING"] = True
        self.client = aalaya.app.test_client()

    def test_index_and_static_assets(self):
        res = self.client.get("/")
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"/static/styles.css", res.data)
        self.assertIn(b"/static/app.js", res.data)

        css = self.client.get("/static/styles.css")
        self.assertEqual(css.status_code, 200)
        js = self.client.get("/static/app.js")
        self.assertEqual(js.status_code, 200)

    @patch("app.requests.get")
    def test_health_with_ollama_ready(self, mock_get):
        mock_resp = Mock()
        mock_resp.json.return_value = {"models": [{"name": "qwen2.5:3b"}]}
        mock_get.return_value = mock_resp

        res = self.client.get("/api/health")
        data = res.get_json()
        self.assertEqual(res.status_code, 200)
        self.assertTrue(data["ollama"])
        self.assertTrue(data["model_ready"])

    @patch("app.requests.get", side_effect=ConnectionError("offline"))
    def test_health_when_ollama_offline(self, _mock_get):
        res = self.client.get("/api/health")
        data = res.get_json()
        self.assertEqual(res.status_code, 200)
        self.assertFalse(data["ollama"])
        self.assertFalse(data["model_ready"])

    def test_assess_validation_error(self):
        res = self.client.post("/api/assess", json={"city": "", "issue": ""})
        self.assertEqual(res.status_code, 400)
        self.assertIn("error", res.get_json())

    @patch("app.geocode", return_value=None)
    def test_assess_unknown_location(self, _mock_geocode):
        res = self.client.post("/api/assess", json={"city": "Nowhereville", "issue": "damp wall"})
        self.assertEqual(res.status_code, 404)

    @patch("app.weather_for", return_value={
        "humidity": 85, "rain_next_3d": 25.0, "rain_probability": 80,
        "temperature": 30, "wind": 12, "rain_now": 0, "source": "mock"
    })
    @patch("app.geocode", return_value={
        "name": "Chennai, Tamil Nadu, India", "latitude": 13.08, "longitude": 80.27
    })
    def test_assess_prioritizes_highest_urgency_and_context(self, _mock_geo, _mock_wx):
        res = self.client.post("/api/assess", json={
            "city": "Chennai",
            "issue": "water leak near sparking socket",
            "age": "25+",
            "floor": "Top floor",
            "material": "Brick masonry",
        })
        data = res.get_json()
        self.assertEqual(res.status_code, 200)
        self.assertEqual(data["category"], "Electrical safety")
        self.assertEqual(data["urgency"], "Critical")
        self.assertLessEqual(data["risk_index"], 95)
        joined_evidence = " ".join(data["evidence"])
        self.assertIn("Top floor", joined_evidence)
        self.assertIn("Brick masonry", joined_evidence)

    @patch("app.requests.get")
    def test_weather_for_handles_none_values(self, mock_get):
        mock_resp = Mock()
        mock_resp.json.return_value = {
            "current": {"temperature_2m": 28, "relative_humidity_2m": 70, "precipitation": 0, "wind_speed_10m": 5, "time": "2026-01-01T00:00"},
            "daily": {"precipitation_sum": [None, 4.5, None], "precipitation_probability_max": [None, 50]},
        }
        mock_get.return_value = mock_resp

        wx = aalaya.weather_for(13.08, 80.27)
        self.assertEqual(wx["rain_next_3d"], 4.5)
        self.assertEqual(wx["rain_probability"], 50)

    @patch("app.requests.post")
    @patch("app.geocode", return_value={"name": "Chennai", "latitude": 13.08, "longitude": 80.27})
    def test_technicians_success_and_dedup(self, _mock_geo, mock_post):
        mock_resp = Mock()
        mock_resp.json.return_value = {
            "elements": [
                {"type": "node", "id": 1, "lat": 13.0, "lon": 80.2, "tags": {"name": "FixIt", "craft": "plumber"}},
                {"type": "node", "id": 2, "lat": 13.0, "lon": 80.2, "tags": {"name": "FixIt", "craft": "plumber"}},
                {"type": "node", "id": 3, "lat": 13.1, "lon": 80.2, "tags": {"craft": "plumber"}},
            ]
        }
        mock_post.return_value = mock_resp

        res = self.client.post("/api/technicians", json={"city": "Chennai", "trade": "plumber"})
        data = res.get_json()
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(data["results"]), 1)
        self.assertEqual(data["results"][0]["name"], "FixIt")
        self.assertFalse(data["results"][0]["verified"])

    def test_chat_empty_and_fallback(self):
        empty = self.client.post("/api/chat", json={"messages": []})
        self.assertEqual(empty.status_code, 400)

        with patch("app.ollama_chat", side_effect=ConnectionError("no ollama")):
            res = self.client.post("/api/chat", json={"messages": [{"role": "user", "content": "Hello"}]})
            data = res.get_json()
            self.assertEqual(res.status_code, 200)
            self.assertEqual(data["mode"], "setup-needed")

    @patch("app.gemini_chat", return_value="Check roof drains and ventilation.")
    def test_chat_cloud_gemini_mode(self, _mock_gemini):
        with patch.object(aalaya, "GEMINI_API_KEY", "test-key"):
            health = self.client.get("/api/health").get_json()
            self.assertTrue(health["cloud_ai"])
            self.assertTrue(health["model_ready"])

            res = self.client.post("/api/chat", json={"messages": [{"role": "user", "content": "Damp tip?"}]})
            data = res.get_json()
            self.assertEqual(res.status_code, 200)
            self.assertEqual(data["mode"], "cloud-ai")
            self.assertIn("ventilation", data["reply"])


if __name__ == "__main__":
    unittest.main()
