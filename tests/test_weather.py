from concurrent.futures import ThreadPoolExecutor
import threading
import time
import unittest
from unittest import mock

from modules import weather


class WeatherLocationTests(unittest.TestCase):
    def test_trailing_comma_and_accented_exact_match_select_correct_place(self):
        places = [
            {
                "name": "Nalwari",
                "admin1": "Rajasthan",
                "country_code": "IN",
                "feature_code": "PPL",
            },
            {
                "name": "Nālwar",
                "admin1": "Karnataka",
                "country_code": "IN",
                "feature_code": "PPL",
            },
        ]

        response = mock.Mock()
        response.json.return_value = {"results": places}
        with mock.patch.object(weather.requests, "get", return_value=response) as search:
            result = weather._find_indian_place("Nalwar,")

        self.assertEqual(search.call_args.kwargs["params"]["name"], "Nalwar")
        self.assertEqual(result["name"], "Nālwar")
        self.assertEqual(result["admin1"], "Karnataka")


class WeatherCacheTests(unittest.TestCase):
    def setUp(self):
        with weather._weather_lock:
            weather._weather_cache.clear()
            weather._weather_rate_limited_until = 0.0

    def test_reuses_recent_weather_for_same_place_case_insensitively(self):
        result = {"place": "Hassan, India", "temperature": 28}
        with mock.patch.object(weather, "_fetch_weather", return_value=result) as fetch:
            first = weather.get_weather("Hassan")
            second = weather.get_weather(" hassan ")

        self.assertEqual(first, result)
        self.assertEqual(second, result)
        self.assertEqual(fetch.call_count, 1)

    def test_rate_limit_cooldown_prevents_more_upstream_requests(self):
        response = mock.Mock(status_code=429, headers={})
        error = weather.requests.HTTPError("Too many requests", response=response)
        with mock.patch.object(weather, "_fetch_weather", side_effect=error) as fetch:
            with self.assertRaises(weather.WeatherRateLimitError):
                weather.get_weather("Hassan")
            with self.assertRaises(weather.WeatherRateLimitError):
                weather.get_weather("Tumakuru")

        self.assertEqual(fetch.call_count, 1)

    def test_simultaneous_requests_share_one_upstream_lookup(self):
        result = {"place": "Hassan, India", "temperature": 28}
        started = threading.Event()
        release = threading.Event()

        def fetch_weather(*args):
            started.set()
            release.wait(timeout=2)
            return result

        with mock.patch.object(weather, "_fetch_weather", side_effect=fetch_weather) as fetch:
            with ThreadPoolExecutor(max_workers=4) as executor:
                requests = [
                    executor.submit(weather.get_weather, "Hassan")
                    for _ in range(4)
                ]
                self.assertTrue(started.wait(timeout=1))
                time.sleep(0.05)
                release.set()
                results = [request.result(timeout=3) for request in requests]

        self.assertEqual(results, [result] * 4)
        self.assertEqual(fetch.call_count, 1)


if __name__ == "__main__":
    unittest.main()
