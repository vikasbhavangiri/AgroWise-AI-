import os
import re
import sqlite3
import tempfile
import unittest
from unittest import mock
from datetime import date

import app as application


class AuthenticationTests(unittest.TestCase):
    def setUp(self):
        self.original_db_path = application.DB_PATH
        self.temp_dir = tempfile.TemporaryDirectory()
        application.DB_PATH = os.path.join(self.temp_dir.name, "test.db")
        application.init_db()
        application.app.config.update(TESTING=True)
        self.client = application.app.test_client()

    def tearDown(self):
        application.DB_PATH = self.original_db_path
        self.temp_dir.cleanup()

    def csrf_token(self, client, path):
        response = client.get(path)
        match = re.search(
            r'name="csrf_token" value="([^"]+)"',
            response.get_data(as_text=True),
        )
        self.assertIsNotNone(match)
        return match.group(1)

    def register(self, client, email):
        token = self.csrf_token(client, "/register")
        return client.post("/register", data={
            "csrf_token": token,
            "email": email,
            "password": "StrongPass123",
            "confirm_password": "StrongPass123",
        })

    def test_registration_hashes_password_and_protects_app_pages(self):
        response = self.client.post("/register", data={
            "email": "farmer@example.com",
            "password": "StrongPass123",
            "confirm_password": "StrongPass123",
        })
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.register(self.client, "farmer@example.com").status_code, 302)

        with application.db() as con:
            user = con.execute(
                "SELECT password_hash FROM users WHERE email = ?",
                ("farmer@example.com",),
            ).fetchone()
        self.assertIsNotNone(user)
        self.assertNotEqual(user["password_hash"], "StrongPass123")
        self.assertEqual(self.client.get("/planner").status_code, 200)
        self.assertEqual(self.client.get("/api/weather").status_code, 400)
        self.assertEqual(self.client.post("/api/predict", json={}).status_code, 400)

        anonymous = application.app.test_client()
        self.assertEqual(anonymous.get("/planner").status_code, 302)
        response = anonymous.get("/api/weather")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.get_json()["error"], "Please log in to continue.")

    def test_legacy_user_table_rejects_duplicate_email_registration(self):
        with application.db() as con:
            con.execute("DROP TABLE users")
            con.execute("""
                CREATE TABLE users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    email TEXT NOT NULL,
                    password_hash TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
            """)
        application.init_db()

        self.assertEqual(self.register(self.client, "farmer@example.com").status_code, 302)
        logout_token = self.csrf_token(self.client, "/dashboard")
        self.assertEqual(
            self.client.post("/logout", data={"csrf_token": logout_token}).status_code,
            302,
        )

        duplicate = self.register(self.client, "FARMER@example.com")
        self.assertEqual(duplicate.status_code, 200)
        self.assertIn(
            "An account with that email already exists.",
            duplicate.get_data(as_text=True),
        )
        with application.db() as con:
            count = con.execute(
                "SELECT COUNT(*) AS count FROM users"
            ).fetchone()["count"]
        self.assertEqual(count, 1)

    def test_existing_legacy_duplicate_emails_do_not_allow_more_registrations(self):
        with application.db() as con:
            con.execute("DROP TABLE users")
            con.execute("""
                CREATE TABLE users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    email TEXT NOT NULL,
                    password_hash TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
            """)
            con.executemany(
                "INSERT INTO users (email, password_hash, created_at) VALUES (?, ?, ?)",
                [
                    (
                        "farmer@example.com",
                        application.generate_password_hash("FirstPass123"),
                        "2024-01-01",
                    ),
                    (
                        "FARMER@example.com",
                        application.generate_password_hash("SecondPass123"),
                        "2024-01-02",
                    ),
                ],
            )
        application.init_db()

        duplicate = self.register(self.client, "farmer@example.com")
        self.assertEqual(duplicate.status_code, 200)
        login_token = self.csrf_token(self.client, "/login")
        login = self.client.post("/login", data={
            "csrf_token": login_token,
            "email": "farmer@example.com",
            "password": "SecondPass123",
        })
        self.assertEqual(login.status_code, 302)
        self.assertEqual(self.client.get("/planner").status_code, 200)
        with application.db() as con:
            count = con.execute(
                "SELECT COUNT(*) AS count FROM users"
            ).fetchone()["count"]
        self.assertEqual(count, 2)

    def test_recommendations_are_private_to_their_account(self):
        self.assertEqual(self.register(self.client, "first@example.com").status_code, 302)
        payload = {
            "farm_name": "My Farm", "location": "Tumakuru", "crop": "Rice",
            "soil": "Sandy", "area_acres": "1", "moisture": "35",
            "temperature": "30", "humidity": "55", "rainfall": "0",
        }
        with mock.patch.object(application, "load_model", return_value=object()), \
             mock.patch.object(application, "predict_water_depth", return_value=2.5):
            prediction = self.client.post("/api/predict", json=payload)
        self.assertEqual(prediction.status_code, 200)
        record_id = prediction.get_json()["id"]

        second_client = application.app.test_client()
        self.assertEqual(self.register(second_client, "second@example.com").status_code, 302)
        self.assertIn("No recommendations yet", second_client.get("/dashboard").get_data(as_text=True))
        with application.db() as con:
            second_user_id = con.execute(
                "SELECT id FROM users WHERE email = ?", ("second@example.com",)
            ).fetchone()["id"]
            con.execute("""
                INSERT INTO recommendations
                (created_at,farm_name,location,crop,soil,area_acres,moisture,temperature,
                 humidity,rainfall,water_depth_mm,water_litres,advice,user_id,growth_stage,account_key)
                SELECT created_at,farm_name,location,crop,soil,area_acres,moisture,temperature,
                       humidity,rainfall,water_depth_mm,water_litres,advice,?,growth_stage,NULL
                FROM recommendations WHERE id = ?
            """, (second_user_id, record_id))
        second_history = second_client.get("/history").get_data(as_text=True)
        self.assertIn("No history available yet", second_history)
        self.assertNotIn("Tumakuru", second_history)
        self.assertEqual(second_client.delete(f"/api/history/{record_id}").status_code, 404)

        with application.db() as con:
            owner_id = con.execute(
                "SELECT user_id FROM recommendations WHERE id = ?", (record_id,)
            ).fetchone()["user_id"]
            user_id = con.execute(
                "SELECT id FROM users WHERE email = ?", ("first@example.com",)
            ).fetchone()["id"]
        self.assertEqual(owner_id, user_id)

    def test_dashboard_uses_latest_recommendation_for_irrigation_guidance(self):
        self.assertEqual(self.register(self.client, "dashboard@example.com").status_code, 302)
        payload = {
            "farm_name": "North Field", "location": "Tumakuru", "crop": "Maize",
            "soil": "Loamy", "area_acres": "1", "moisture": "35",
            "temperature": "30", "humidity": "55", "rainfall": "0",
            "growth_stage": "Flowering / Fruiting",
        }
        with mock.patch.object(application, "load_model", return_value=object()), \
             mock.patch.object(application, "predict_water_depth", return_value=2.5):
            prediction = self.client.post("/api/predict", json=payload)
        self.assertEqual(prediction.status_code, 200)
        self.assertEqual(prediction.get_json()["water_litres"], 10117.1)

        page = self.client.get("/dashboard").get_data(as_text=True)
        self.assertIn("CURRENT WATER STATUS", page)
        self.assertIn("WHY TIMELY IRRIGATION MATTERS", page)
        self.assertNotIn("WATER BUDGET", page)
        self.assertNotIn("Available water vs. estimated demand", page)
        self.assertIn("Follow today's recommendation", page)
        self.assertIn("Flowering / Fruiting", page)
        self.assertIn("Field check schedule", page)
        self.assertNotIn("Weather forecast", page)
        self.assertNotIn('id="weatherPanel"', page)
        self.assertIn(f'data-location="{payload["location"]}"', page)
        self.assertNotIn("AI ADVISOR", page)
        planner = self.client.get("/planner").get_data(as_text=True)
        self.assertNotIn("Available stored water", planner)
        self.assertNotIn("Available water balance", planner)

    def test_advisor_explains_owned_recommendation_and_rejects_other_accounts(self):
        self.assertEqual(self.register(self.client, "advisor@example.com").status_code, 302)
        payload = {
            "farm_name": "Demo Farm", "location": "Tumakuru", "crop": "Rice",
            "soil": "Clay", "area_acres": "1", "moisture": "65",
            "temperature": "27", "humidity": "70", "rainfall": "12",
        }
        with mock.patch.object(application, "load_model", return_value=object()), \
             mock.patch.object(application, "predict_water_depth", return_value=0.5):
            prediction = self.client.post("/api/predict", json=payload)
        record_id = prediction.get_json()["id"]

        explanation = self.client.post("/api/advisor", json={
            "record_id": record_id, "question": "Why was irrigation postponed?"
        })
        self.assertEqual(explanation.status_code, 200)
        self.assertEqual(explanation.get_json()["status"], "postponed")
        self.assertIn("low irrigation depth", explanation.get_json()["answer"])
        self.assertIn("65% soil moisture", explanation.get_json()["answer"])

        other_client = application.app.test_client()
        self.assertEqual(self.register(other_client, "other-advisor@example.com").status_code, 302)
        self.assertEqual(other_client.post("/api/advisor", json={
            "record_id": record_id, "question": "Explain this"
        }).status_code, 404)

    def test_weekly_schedule_contains_seven_date_entries(self):
        schedule = application.build_weekly_schedule(0.5, date(2026, 12, 6))
        self.assertEqual(len(schedule), 7)
        self.assertTrue(schedule[0]["is_today"])
        self.assertEqual(schedule[0]["date"], "Sun, Dec 6")
        self.assertTrue(all(item["action"] == "Check soil moisture" for item in schedule))

    def test_today_guidance_prioritizes_forecast_rain_and_reports_clear_day_amount(self):
        rainy = application.build_today_guidance(5, 8000, 0.1)
        self.assertEqual(rainy["status"], "rain")
        self.assertIn("Do not irrigate today", rainy["message"])

        clear = application.build_today_guidance(5, 8000, 0)
        self.assertEqual(clear["status"], "irrigate")
        self.assertIn("8,000 L today", clear["message"])

        unknown = application.build_today_guidance(5, 8000)
        self.assertNotIn("No rain is forecast", unknown["message"])
        self.assertIn("Check today's forecast", unknown["message"])

    def test_prediction_api_returns_rain_aware_daily_action(self):
        self.assertEqual(self.register(self.client, "rain-plan@example.com").status_code, 302)
        payload = {
            "farm_name": "Demo Farm", "location": "Tumakuru", "crop": "Maize",
            "soil": "Loamy", "area_acres": "1", "moisture": "30",
            "temperature": "30", "humidity": "55", "rainfall": "0",
            "today_rain_mm": "0.5",
        }
        with mock.patch.object(application, "load_model", return_value=object()), \
             mock.patch.object(application, "predict_water_depth", return_value=5):
            rainy = self.client.post("/api/predict", json=payload).get_json()
            payload["today_rain_mm"] = "0"
            clear = self.client.post("/api/predict", json=payload).get_json()

        self.assertEqual(rainy["today_guidance"]["status"], "rain")
        self.assertIn("Do not irrigate today", rainy["today_guidance"]["message"])
        self.assertEqual(clear["today_guidance"]["status"], "irrigate")
        self.assertIn("L today", clear["today_guidance"]["message"])

    def test_prediction_api_runs_with_bundled_model(self):
        self.assertEqual(self.register(self.client, "model-plan@example.com").status_code, 302)
        response = self.client.post("/api/predict", json={
            "farm_name": "My Farm",
            "location": "Athani, Karnataka, India",
            "crop": "Rice",
            "soil": "Sandy",
            "area_acres": 1,
            "root_zone_wetness_fraction": 0.12,
            "temperature": 22.6,
            "humidity": 57,
            "rainfall": 0,
            "today_rain_mm": 0,
        })

        self.assertEqual(response.status_code, 200, response.get_json())
        self.assertGreater(response.get_json()["water_litres"], 0)

    def test_prediction_model_type_error_is_reported_as_server_error(self):
        self.assertEqual(self.register(self.client, "model-error@example.com").status_code, 302)
        with mock.patch.object(application, "load_model", return_value=object()), \
             mock.patch.object(
                 application,
                 "predict_water_depth",
                 side_effect=TypeError("__init__() takes exactly 4 positional arguments"),
             ):
            response = self.client.post("/api/predict", json={
                "farm_name": "My Farm",
                "location": "Athani",
                "crop": "Rice",
                "soil": "Sandy",
                "area_acres": 1,
                "temperature": 22.6,
                "humidity": 57,
                "rainfall": 0,
            })

        self.assertEqual(response.status_code, 500)
        self.assertIn("Prediction failed", response.get_json()["error"])

    def test_existing_recommendations_table_is_migrated(self):
        with application.db() as con:
            con.execute("DROP TABLE recommendations")
            con.execute("""
                CREATE TABLE recommendations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    farm_name TEXT NOT NULL,
                    location TEXT NOT NULL,
                    crop TEXT NOT NULL,
                    soil TEXT NOT NULL,
                    area_acres REAL NOT NULL,
                    moisture REAL NOT NULL,
                    temperature REAL NOT NULL,
                    humidity REAL NOT NULL,
                    rainfall REAL NOT NULL,
                    water_depth_mm REAL NOT NULL,
                    water_litres REAL NOT NULL,
                    advice TEXT NOT NULL
                )
            """)
        application.init_db()
        with application.db() as con:
            columns = {row["name"] for row in con.execute("PRAGMA table_info(recommendations)")}
        self.assertIn("user_id", columns)
        self.assertIn("growth_stage", columns)
        self.assertIn("account_key", columns)
        self.assertNotIn("available_water_litres", columns)

    def test_login_accepts_email_case_insensitively(self):
        self.assertEqual(self.register(self.client, "farmer@example.com").status_code, 302)
        logout_token = self.csrf_token(self.client, "/dashboard")
        self.assertEqual(self.client.post("/logout", data={"csrf_token": logout_token}).status_code, 302)
        self.assertEqual(self.client.get("/planner").status_code, 302)
        token = self.csrf_token(self.client, "/login")
        response = self.client.post("/login", data={
            "csrf_token": token,
            "email": "FARMER@example.com",
            "password": "StrongPass123",
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.location.endswith("/planner"))
        self.assertEqual(self.client.get("/planner").status_code, 200)


if __name__ == "__main__":
    unittest.main()
