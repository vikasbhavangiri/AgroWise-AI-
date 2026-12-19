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


if __name__ == "__main__":
    unittest.main()
