from contextlib import contextmanager
from functools import wraps
from flask import Flask, render_template, request, jsonify, redirect, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash
import hmac
import os
import re
import secrets
import sqlite3
import requests
from datetime import datetime, timedelta
from modules.prediction import load_model, predict_water_depth, crop_list
from modules.irrigation import calculate_water_litres
from modules.weather import WeatherRateLimitError, get_weather
from modules.india_locations import get_states, get_districts, find_places
from modules.soil import lookup_soil
from modules.nasa_power import get_recent_power_data

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "database", "agrowise.db")
MODEL_PATH = os.path.join(BASE_DIR, "models", "irrigation_model.joblib")

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY") or secrets.token_hex(32)

CROP_NAMES_KN = {
    "Rice": "ಅಕ್ಕಿ", "Wheat": "ಗೋಧಿ", "Maize": "ಮೆಕ್ಕೆಜೋಳ",
    "Sugarcane": "ಕಬ್ಬು", "Cotton": "ಹತ್ತಿ", "Tomato": "ಟೊಮೆಟೊ",
    "Potato": "ಆಲೂಗಡ್ಡೆ", "Groundnut": "ಶೇಂಗಾ", "Soybean": "ಸೋಯಾಬೀನ್",
    "Onion": "ಈರುಳ್ಳಿ",
}
SOIL_NAMES_KN = {
    "Sandy": "ಮರಳು ಮಣ್ಣು", "Clay": "ಜೇಡಿ ಮಣ್ಣು", "Loamy": "ಲೋಮಿ ಮಣ್ಣು",
    "Silty": "ಸಿಲ್ಟ್ ಮಣ್ಣು", "Black soil": "ಕಪ್ಪು ಮಣ್ಣು", "Red soil": "ಕೆಂಪು ಮಣ್ಣು",
}
GROWTH_STAGES_KN = {
    "Establishment": "ಸ್ಥಾಪನೆ", "Vegetative": "ಸಸ್ಯ ಬೆಳವಣಿಗೆ",
    "Flowering / Fruiting": "ಹೂಬಿಡುವಿಕೆ / ಹಣ್ಣಾಗುವಿಕೆ", "Maturity": "ಪಕ್ವತೆ",
}

@contextmanager
def db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    try:
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()

def init_db():
    with db() as con:
        con.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT NOT NULL COLLATE NOCASE UNIQUE,
            password_hash TEXT NOT NULL,
            created_at TEXT NOT NULL,
            account_key TEXT NOT NULL UNIQUE
        )
        """)
        con.execute("""
        CREATE TABLE IF NOT EXISTS recommendations (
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
            advice TEXT NOT NULL,
            account_key TEXT
        )
        """)
        user_columns = {row["name"] for row in con.execute("PRAGMA table_info(users)")}
        if "account_key" not in user_columns:
            con.execute("ALTER TABLE users ADD COLUMN account_key TEXT")
        for user in con.execute(
            "SELECT id FROM users WHERE account_key IS NULL OR account_key = ''"
        ).fetchall():
            con.execute(
                "UPDATE users SET account_key = ? WHERE id = ?",
                (secrets.token_urlsafe(32), user["id"]),
            )
        con.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_users_account_key ON users(account_key)"
        )
        duplicate_emails = con.execute("""
            SELECT 1
            FROM users
            GROUP BY lower(trim(email))
            HAVING COUNT(*) > 1
            LIMIT 1
        """).fetchone()
        if duplicate_emails:
            app.logger.warning(
                "Existing duplicate email accounts prevent a unique email index; "
                "new registrations will still be checked transactionally."
            )
        else:
            con.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS idx_users_normalized_email "
                "ON users(lower(trim(email)))"
            )

        recommendation_columns = {
            row["name"] for row in con.execute("PRAGMA table_info(recommendations)")
        }
        if "user_id" not in recommendation_columns:
            con.execute(
                "ALTER TABLE recommendations ADD COLUMN user_id INTEGER REFERENCES users(id)"
            )
        if "growth_stage" not in recommendation_columns:
            con.execute(
                "ALTER TABLE recommendations ADD COLUMN growth_stage TEXT NOT NULL DEFAULT 'Vegetative'"
            )
        if "account_key" not in recommendation_columns:
            con.execute("ALTER TABLE recommendations ADD COLUMN account_key TEXT")
        con.execute(
            "CREATE INDEX IF NOT EXISTS idx_recommendations_account_key "
            "ON recommendations(account_key)"
        )

def build_weekly_schedule(water_depth_mm, today=None):
    today = today or datetime.now().date()
    if water_depth_mm < 1:
        actions = ["Check soil moisture"] * 7
    elif water_depth_mm < 4:
        actions = ["Check soil before light irrigation"] + ["Monitor soil moisture"] * 6
    else:
        actions = ["Irrigation recommended"] + ["Check soil moisture"] * 6
    return [
        {
            "date": (today + timedelta(days=offset)).strftime("%a, %b ")
            + str((today + timedelta(days=offset)).day),
            "action": action,
            "is_today": offset == 0,
        }
        for offset, action in enumerate(actions)
    ]

def build_today_guidance(water_depth_mm, water_litres, forecast_rain_mm=None):
    if forecast_rain_mm is None:
        if water_depth_mm < 1:
            message = (
                "The model estimates little immediate water demand. Check today's forecast "
                "and soil moisture; do not irrigate yet."
            )
            status = "wait"
        elif water_depth_mm < 4:
            message = (
                f"The model estimates about {water_litres:,.0f} L. Check today's forecast; "
                "if rain is not expected and the field is dry, apply this amount today."
            )
            status = "check"
        else:
            message = (
                f"The model estimates about {water_litres:,.0f} L. Check today's forecast; "
                "if rain is not expected, irrigate this amount today after checking field conditions."
            )
            status = "irrigate"
        return {"status": status, "message": message}
    if forecast_rain_mm is not None and forecast_rain_mm > 0:
        return {
            "status": "rain",
            "message": (
                f"{forecast_rain_mm:g} mm of rain is forecast today. Do not irrigate today; "
                "recheck soil moisture tomorrow."
            ),
        }
    if water_depth_mm < 1:
        return {
            "status": "wait",
            "message": (
                "No rain is forecast today, but the model estimates little immediate water demand. "
                "Do not irrigate yet; recheck soil moisture."
            ),
        }
    if water_depth_mm < 4:
        return {
            "status": "check",
            "message": (
                f"No rain is forecast today. Check soil moisture; if the field is dry, apply about "
                f"{water_litres:,.0f} L today."
            ),
        }
    return {
        "status": "irrigate",
        "message": (
            f"No rain is forecast today. Irrigate about {water_litres:,.0f} L today, "
            "after checking field conditions."
        ),
    }

def login_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if "user_id" not in session or "account_key" not in session:
            session.pop("user_id", None)
            session.pop("account_key", None)
            session.pop("email", None)
            if request.path.startswith("/api/"):
                return jsonify({"error": "Please log in to continue."}), 401
            if request.method == "GET" and request.endpoint in {"dashboard", "planner", "crops", "history"}:
                session["next_endpoint"] = request.endpoint
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped_view

def csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(32)
    return session["csrf_token"]

def valid_csrf_token():
    token = session.get("csrf_token", "")
    submitted = request.form.get("csrf_token", "")
    return bool(token and submitted and hmac.compare_digest(token, submitted))

@app.context_processor
def inject_template_values():
    return {
        "csrf_token": csrf_token,
        "crop_names_kn": CROP_NAMES_KN,
        "soil_names_kn": SOIL_NAMES_KN,
        "growth_stages_kn": GROWTH_STAGES_KN,
    }

init_db()

@app.route("/")
def home():
    return render_template("index.html", crops=crop_list())

@app.route("/register", methods=["GET", "POST"])
def register():
    if session.get("user_id") and session.get("account_key"):
        return redirect(url_for("dashboard"))
    error = None
    status = 200
    if request.method == "POST":
        if not valid_csrf_token():
            error = "Your form expired. Please try again."
            status = 400
        else:
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            confirm_password = request.form.get("confirm_password", "")
            if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
                error = "Enter a valid email address."
            elif len(password) < 8:
                error = "Password must be at least 8 characters."
            elif len(password) > 128:
                error = "Password must be 128 characters or fewer."
            elif password != confirm_password:
                error = "Passwords do not match."
            else:
                try:
                    account_key = secrets.token_urlsafe(32)
                    with db() as con:
                        con.execute("BEGIN IMMEDIATE")
                        existing_user = con.execute(
                            "SELECT 1 FROM users WHERE lower(trim(email)) = ?",
                            (email,),
                        ).fetchone()
                        if existing_user:
                            error = "An account with that email already exists."
                        else:
                            cur = con.execute(
                                "INSERT INTO users (email, password_hash, created_at, account_key) "
                                "VALUES (?, ?, ?, ?)",
                                (
                                    email, generate_password_hash(password),
                                    datetime.now().isoformat(timespec="seconds"), account_key,
                                ),
                            )
                    if error:
                        return render_template("register.html", error=error), status
                    session.clear()
                    session["user_id"] = cur.lastrowid
                    session["account_key"] = account_key
                    session["email"] = email
                    return redirect(url_for("dashboard"))
                except sqlite3.IntegrityError:
                    with db() as con:
                        existing_user = con.execute(
                            "SELECT 1 FROM users WHERE lower(trim(email)) = ?",
                            (email,),
                        ).fetchone()
                    if existing_user:
                        error = "An account with that email already exists."
                    else:
                        raise
    return render_template("register.html", error=error), status

@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id") and session.get("account_key"):
        return redirect(url_for("dashboard"))
    error = None
    status = 200
    if request.method == "POST":
        if not valid_csrf_token():
            error = "Your form expired. Please try again."
            status = 400
        else:
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            with db() as con:
                users = con.execute(
                    "SELECT id, email, password_hash, account_key FROM users "
                    "WHERE lower(trim(email)) = ? ORDER BY id DESC",
                    (email,),
                ).fetchall()
            user = next(
                (
                    candidate for candidate in users
                    if check_password_hash(candidate["password_hash"], password)
                ),
                None,
            )
            if user is None:
                error = "Email or password is incorrect."
            else:
                next_endpoint = session.get("next_endpoint")
                session.clear()
                session["user_id"] = user["id"]
                session["account_key"] = user["account_key"]
                session["email"] = user["email"]
                if next_endpoint in {"dashboard", "planner", "crops", "history"}:
                    return redirect(url_for(next_endpoint))
                return redirect(url_for("dashboard"))
    return render_template("login.html", error=error), status

@app.route("/logout", methods=["POST"])
@login_required
def logout():
    if not valid_csrf_token():
        return "Your form expired. Please sign in again.", 400
    session.clear()
    return redirect(url_for("home"))

@app.route("/dashboard")
@login_required
def dashboard():
    with db() as con:
        account_key = session["account_key"]
        total = con.execute(
            "SELECT COUNT(*) AS n FROM recommendations WHERE account_key = ?",
            (account_key,),
        ).fetchone()["n"]
        saved = con.execute(
            "SELECT COALESCE(SUM(water_litres),0) AS n FROM recommendations WHERE account_key = ?",
            (account_key,),
        ).fetchone()["n"]
        recent = con.execute(
            "SELECT * FROM recommendations WHERE account_key = ? ORDER BY id DESC LIMIT 5",
            (account_key,),
        ).fetchall()
        latest = con.execute(
            "SELECT * FROM recommendations WHERE account_key = ? ORDER BY id DESC LIMIT 1",
            (account_key,),
        ).fetchone()
    schedule = build_weekly_schedule(latest["water_depth_mm"]) if latest else []
    return render_template(
        "dashboard.html", total=total, saved=round(saved, 1), recent=recent,
        latest=latest, schedule=schedule,
    )

@app.route("/planner")
@login_required
def planner():
    return render_template("planner.html", crops=crop_list())

@app.route("/crops")
@login_required
def crops():
    return render_template("crops.html", crops=crop_list())

@app.route("/history")
@login_required
def history():
    with db() as con:
        rows = con.execute(
            "SELECT * FROM recommendations WHERE account_key = ? ORDER BY id DESC",
            (session["account_key"],),
        ).fetchall()
    return render_template("history.html", rows=rows)

@app.route("/api/india/states")
@login_required
def india_states():
    try:
        return jsonify({"states": get_states()})
    except Exception:
        return jsonify({"error": "India state list is temporarily unavailable. Check your internet connection and try again."}), 502

@app.route("/api/india/districts")
@login_required
def india_districts():
    state = request.args.get("state", "").strip()
    if not state:
        return jsonify({"districts": []})
    try:
        return jsonify({"districts": get_districts(state)})
    except Exception:
        return jsonify({"error": "District list is temporarily unavailable."}), 502

@app.route("/api/india/places")
def india_places():
    try:
        places = find_places(
            request.args.get("name", ""),
            request.args.get("state", ""),
            request.args.get("district", "")
        )
        return jsonify({"places": places})
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception:
        return jsonify({"error": "Village/city lookup is temporarily unavailable. Check the spelling or try again."}), 502

@app.route("/api/nasa-power/recent")
@login_required
def nasa_power_recent():
    try:
        latitude = float(request.args.get("latitude", ""))
        longitude = float(request.args.get("longitude", ""))
        days = int(request.args.get("days", "30"))
        if not (-90 <= latitude <= 90 and -180 <= longitude <= 180 and 7 <= days <= 90):
            raise ValueError
    except (TypeError, ValueError):
        return jsonify({"error": "Valid coordinates and a 7–90 day range are required."}), 400
    try:
        return jsonify(get_recent_power_data(latitude, longitude, days))
    except Exception:
        return jsonify({"error": "NASA POWER daily data is temporarily unavailable for this location."}), 502

@app.route("/api/soil/lookup")
@login_required
def soil_lookup():
    try:
        latitude = float(request.args.get("latitude", ""))
        longitude = float(request.args.get("longitude", ""))
        if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
            raise ValueError
    except (TypeError, ValueError):
        return jsonify({"error": "Valid location coordinates are required."}), 400
    return jsonify(lookup_soil(latitude, longitude))

@app.route("/api/weather")
def weather():
    location = request.args.get("location", "").strip()
    latitude = request.args.get("latitude")
    longitude = request.args.get("longitude")
    if not location and (latitude is None or longitude is None):
        return jsonify({"error": "Select a village or city first."}), 400
    try:
        return jsonify(get_weather(location, latitude, longitude))
    except WeatherRateLimitError as exc:
        return jsonify({"error": str(exc)}), 503, {
            "Retry-After": str(exc.retry_after_seconds)
        }
    except Exception as exc:
        return jsonify({"error": str(exc)}), 502

@app.route("/api/predict", methods=["POST"])
@login_required
def predict():
    data = request.get_json(silent=True) or request.form
    try:
        farm_name = str(data.get("farm_name", "My Farm")).strip()[:80]
        location = str(data.get("location", "")).strip()[:180]
        crop = str(data.get("crop", "")).strip()
        soil = str(data.get("soil", "")).strip()
        growth_stage = str(data.get("growth_stage", "Vegetative")).strip()
        forecast_rain_value = data.get("today_rain_mm")
        # Use NASA POWER's latest GWETROOT value as the model feature when available.
        # If unavailable, use the synthetic training-set median proxy and disclose it.
        wetness_value = data.get("root_zone_wetness_fraction")
        try:
            area = float(data.get("area_acres", 0))
            forecast_rain = (
                None if forecast_rain_value in (None, "")
                else float(forecast_rain_value)
            )
            root_wetness = (
                0.415 if wetness_value in (None, "") else float(wetness_value)
            )
            temperature = float(data.get("temperature", 0))
            humidity = float(data.get("humidity", 0))
            rainfall = float(data.get("rainfall", 0))
        except (TypeError, ValueError) as exc:
            raise ValueError("Planner numeric fields must contain valid numbers.") from exc
        wetness_source = (
            "training-data median fallback (NASA value unavailable)"
            if wetness_value in (None, "")
            else "NASA POWER GWETROOT"
        )
        moisture = root_wetness * 100.0
        if not farm_name or not location:
            raise ValueError("Farm name and location are required.")
        if crop not in crop_list():
            raise ValueError("Select a supported crop.")
        if soil not in ["Sandy", "Clay", "Loamy", "Silty", "Black soil", "Red soil"]:
            raise ValueError("Select a supported soil type.")
        if growth_stage not in ["Establishment", "Vegetative", "Flowering / Fruiting", "Maturity"]:
            raise ValueError("Select a supported crop growth stage.")
        if forecast_rain is not None and not (0 <= forecast_rain <= 500):
            raise ValueError("Today's forecast rainfall must be between 0 and 500 mm.")
        if not (0.01 <= area <= 10000):
            raise ValueError("Farm area must be between 0.01 and 10,000 acres.")
        if not (0 <= root_wetness <= 1 and 0 <= humidity <= 100):
            raise ValueError("Root-zone wetness must be between 0 and 1, and humidity between 0 and 100.")
        if not (-5 <= temperature <= 60 and 0 <= rainfall <= 500):
            raise ValueError("Enter valid temperature and rainfall values.")

        model = load_model(MODEL_PATH)
        depth = predict_water_depth(model, crop, soil, root_wetness, temperature, humidity, rainfall)
        litres = calculate_water_litres(depth, area)
        today_guidance = build_today_guidance(depth, litres, forecast_rain)
        if depth < 1:
            advice = "Soil moisture and recent rainfall indicate that irrigation may not be needed immediately. Recheck soil moisture."
        elif depth < 4:
            advice = "A light irrigation may be sufficient. Monitor the soil before watering."
        else:
            advice = "Irrigation is recommended based on the supplied conditions. Apply water carefully and avoid runoff."

        record = (datetime.now().strftime("%Y-%m-%d %H:%M"), farm_name, location, crop, soil,
                  area, moisture, temperature, humidity, rainfall, depth, litres, advice)
        with db() as con:
            cur = con.execute("""INSERT INTO recommendations
            (created_at,farm_name,location,crop,soil,area_acres,moisture,temperature,humidity,rainfall,water_depth_mm,water_litres,advice,user_id,account_key,growth_stage)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                record + (session["user_id"], session["account_key"], growth_stage))
            record_id = cur.lastrowid
        return jsonify({
            "id": record_id, "crop": crop, "soil": soil, "water_depth_mm": round(depth, 2),
            "water_litres": round(litres, 1),
            "growth_stage": growth_stage, "advice": advice,
            "today_rain_mm": forecast_rain, "today_guidance": today_guidance,
            "model_wetness_source": wetness_source,
            "note": "Educational prototype estimate from a model trained on synthetic demonstration data. NASA POWER GWETROOT is used as a normalized wetness proxy when available; this relationship is not field-validated and GWETROOT is not volumetric soil moisture. Verify with local agricultural guidance before field use."
        })
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except FileNotFoundError:
        return jsonify({"error": "ML model not found. Run train_model.py first."}), 500
    except Exception as exc:
        return jsonify({"error": f"Prediction failed: {exc}"}), 500

@app.route("/api/advisor", methods=["POST"])
@login_required
def advisor():
    data = request.get_json(silent=True) or {}
    question = str(data.get("question", "")).strip()
    if not question or len(question) > 300:
        return jsonify({"error": "Enter a question of 1 to 300 characters."}), 400
    try:
        record_id = int(data.get("record_id", 0))
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid recommendation."}), 400
    forecast_rain_value = data.get("today_rain_mm")
    try:
        forecast_rain = (
            None if forecast_rain_value is None
            else float(forecast_rain_value)
        )
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid forecast rainfall."}), 400
    if forecast_rain is not None and not (0 <= forecast_rain <= 500):
        return jsonify({"error": "Forecast rainfall must be between 0 and 500 mm."}), 400
    with db() as con:
        if record_id:
            row = con.execute(
                "SELECT * FROM recommendations WHERE id = ? AND account_key = ?",
                (record_id, session["account_key"]),
            ).fetchone()
        else:
            row = con.execute(
                "SELECT * FROM recommendations WHERE account_key = ? ORDER BY id DESC LIMIT 1",
                (session["account_key"],),
            ).fetchone()
    if row is None:
        return jsonify({"error": "Create a recommendation first to ask about it."}), 404
    if row["water_depth_mm"] < 1:
        status = "postponed"
        rationale = "The model estimated a low irrigation depth, so the prototype advises checking soil moisture again instead of watering now."
        rationale_kn = "ಮಾದರಿಯು ನೀರಾವರಿ ಆಳವನ್ನು ಕಡಿಮೆ ಎಂದು ಅಂದಾಜಿಸಿದೆ. ಆದ್ದರಿಂದ ಈಗಲೇ ನೀರುಣಿಸುವ ಬದಲು ಮಣ್ಣಿನ ತೇವಾಂಶವನ್ನು ಮತ್ತೆ ಪರೀಕ್ಷಿಸಲು ಮಾದರಿ ಸಲಹೆ ನೀಡುತ್ತದೆ."
    elif row["water_depth_mm"] < 4:
        status = "light"
        rationale = "The model estimated a modest irrigation depth. The prototype suggests checking the soil before applying a light irrigation."
        rationale_kn = "ಮಾದರಿಯು ಮಧ್ಯಮ ನೀರಾವರಿ ಆಳವನ್ನು ಅಂದಾಜಿಸಿದೆ. ಸ್ವಲ್ಪ ನೀರುಣಿಸುವ ಮೊದಲು ಮಣ್ಣನ್ನು ಪರಿಶೀಲಿಸಲು ಮಾದರಿ ಸಲಹೆ ನೀಡುತ್ತದೆ."
    else:
        status = "recommended"
        rationale = "The model estimated an irrigation depth at or above the prototype's recommendation threshold."
        rationale_kn = "ಮಾದರಿಯು ನೀರಾವರಿ ಆಳವನ್ನು ಮಾದರಿಯ ಶಿಫಾರಸು ಮಿತಿಗೆ ಸಮ ಅಥವಾ ಅದಕ್ಕಿಂತ ಹೆಚ್ಚು ಎಂದು ಅಂದಾಜಿಸಿದೆ."
    explanation = (
        f"For {row['crop']} at the {row['growth_stage'].lower()} stage, the saved estimate is "
        f"{row['water_depth_mm']:.2f} mm ({row['water_litres']:,.0f} L for "
        f"{row['area_acres']:g} acres). {rationale} "
        f"The recorded conditions were {row['moisture']:g}% soil moisture, "
        f"{row['rainfall']:g} mm recent rainfall and {row['temperature']:g} °C. "
        "These conditions are context, not a feature-by-feature explanation of the ML model. "
        "Check field moisture and local agricultural guidance before irrigating."
    )
    today_guidance = build_today_guidance(
        row["water_depth_mm"], row["water_litres"], forecast_rain
    )
    if forecast_rain is not None:
        explanation = f"{today_guidance['message']} {explanation}"
    explanation_kn = (
        f"{CROP_NAMES_KN.get(row['crop'], row['crop'])} ಬೆಳೆಯ "
        f"{GROWTH_STAGES_KN.get(row['growth_stage'], row['growth_stage'])} ಹಂತಕ್ಕೆ ಉಳಿಸಿದ ಅಂದಾಜು "
        f"{row['water_depth_mm']:.2f} mm ({row['water_litres']:,.0f} L, "
        f"{row['area_acres']:g} ಎಕರೆ). ದಾಖಲಿಸಿದ ಸ್ಥಿತಿಗಳು: ಮಣ್ಣಿನ ತೇವಾಂಶ "
        f"{row['moisture']:g}%, ಇತ್ತೀಚಿನ ಮಳೆ {row['rainfall']:g} mm ಮತ್ತು "
        f"ತಾಪಮಾನ {row['temperature']:g} °C. {rationale_kn} "
        "ಈ ಮಾಹಿತಿಯು ಸಂದರ್ಭ ಮಾತ್ರ; ML ಮಾದರಿಯ ಒಳಗಿನ ನಿರ್ಧಾರಗಳ ವಿವರವಾದ ವಿವರಣೆಯಲ್ಲ. "
        "ನೀರಾವರಿಗೂ ಮೊದಲು ಹೊಲದ ತೇವಾಂಶ ಮತ್ತು ಸ್ಥಳೀಯ ಕೃಷಿ ಮಾರ್ಗದರ್ಶನವನ್ನು ಪರಿಶೀಲಿಸಿ."
    )
    if forecast_rain is not None:
        guidance_kn = (
            f"ಇಂದು {forecast_rain:g} mm ಮಳೆ ನಿರೀಕ್ಷಿಸಲಾಗಿದೆ. ಇಂದು ನೀರಾವರಿ ಮಾಡಬೇಡಿ; "
            "ನಾಳೆ ಮಣ್ಣಿನ ತೇವಾಂಶವನ್ನು ಮತ್ತೆ ಪರಿಶೀಲಿಸಿ."
            if forecast_rain > 0 else
            (
                f"ಇಂದು ಮಳೆ ನಿರೀಕ್ಷೆಯಿಲ್ಲ. ಹೊಲ ಒಣಗಿದ್ದರೆ ಇಂದು ಸುಮಾರು "
                f"{row['water_litres']:,.0f} L ನೀರುಣಿಸಿ."
                if row["water_depth_mm"] >= 1 else
                "ಇಂದು ಮಳೆ ನಿರೀಕ್ಷೆಯಿಲ್ಲ; ಆದರೂ ಮಾದರಿಯು ತಕ್ಷಣದ ನೀರಿನ ಅಗತ್ಯ ಕಡಿಮೆ ಎಂದು ಸೂಚಿಸುತ್ತದೆ. "
                "ಈಗ ನೀರುಣಿಸದೆ ಮಣ್ಣಿನ ತೇವಾಂಶವನ್ನು ಮತ್ತೆ ಪರಿಶೀಲಿಸಿ."
            )
        )
        explanation_kn = f"{guidance_kn} {explanation_kn}"
    return jsonify({
        "status": status, "answer": explanation, "answer_kn": explanation_kn,
        "today_guidance": today_guidance,
    })

@app.route("/api/history/<int:record_id>", methods=["DELETE"])
@login_required
def delete_history(record_id):
    with db() as con:
        cur = con.execute(
            "DELETE FROM recommendations WHERE id = ? AND account_key = ?",
            (record_id, session["account_key"]),
        )
    if cur.rowcount == 0:
        return jsonify({"error": "Record not found."}), 404
    return jsonify({"message": "Record deleted."})

@app.route("/api/health")
def health():
    return jsonify({"status": "ok", "application": "AgroWise AI"})

if __name__ == "__main__":
    app.run(debug=True)
