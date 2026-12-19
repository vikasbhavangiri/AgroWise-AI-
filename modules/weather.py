"""Weather lookup for Indian cities and villages using public geocoding APIs."""
import unicodedata
import requests

OPEN_METEO_GEOCODING = "https://geocoding-api.open-meteo.com/v1/search"
NOMINATIM_GEOCODING = "https://nominatim.openstreetmap.org/search"
FORECAST = "https://api.open-meteo.com/v1/forecast"
HEADERS = {"User-Agent": "AgroWiseAI/1.0 (educational irrigation-planning project)"}

# Alternate spellings for a few frequently used Indian city names.
PLACE_ALIASES = {
    "tumakuru": ["Tumkur"], "tumkur": ["Tumakuru"],
    "bengaluru": ["Bangalore"], "bangalore": ["Bengaluru"],
    "mysuru": ["Mysore"], "mysore": ["Mysuru"],
}


def _rank_place(place, query):
    """Prefer exact name matches and populated places over broad-area matches."""
    name = _normalize_place_name(place.get("name") or "")
    wanted = _normalize_place_name(query)
    feature = (place.get("feature_code") or "").upper()
    score = 0
    if name == wanted:
        score += 100
    elif name.startswith(wanted):
        score += 40
    elif wanted in name:
        score += 20
    if feature.startswith(("PPL", "PPLA")):
        score += 10
    return score


def _normalize_place_name(value):
    decomposed = unicodedata.normalize("NFKD", value.casefold())
    return "".join(character for character in decomposed
                   if not unicodedata.combining(character))


def _open_meteo_search(query):
    params = {"name": query, "count": 100, "language": "en", "format": "json", "countryCode": "IN"}
    response = requests.get(OPEN_METEO_GEOCODING, params=params, headers=HEADERS, timeout=12)
    response.raise_for_status()
    results = [p for p in response.json().get("results", [])
               if (p.get("country_code") or "").upper() == "IN"]
    return sorted(results, key=lambda p: _rank_place(p, query), reverse=True)


def _nominatim_search(query):
    params = {"q": f"{query}, India", "format": "jsonv2", "addressdetails": 1, "limit": 10,
              "countrycodes": "in"}
    response = requests.get(NOMINATIM_GEOCODING, params=params, headers=HEADERS, timeout=15)
    response.raise_for_status()
    results = []
    for item in response.json():
        address = item.get("address", {})
        results.append({
            "name": (address.get("village") or address.get("town") or address.get("city")
                     or address.get("suburb") or item.get("name") or query),
            "admin1": (address.get("state") or ""),
            "admin2": (address.get("state_district") or address.get("county") or ""),
            "country": "India", "country_code": "IN",
            "latitude": float(item["lat"]), "longitude": float(item["lon"]),
        })
    return results


def _find_indian_place(location):
    query = " ".join(location.strip().strip(" ,").split())
    queries = [query] + PLACE_ALIASES.get(query.casefold(), [])
    for candidate in queries:
        try:
            results = _open_meteo_search(candidate)
        except requests.RequestException:
            results = []
        if results:
            return results[0]
    # Open-Meteo does not index every small village. Use OpenStreetMap as a fallback.
    for candidate in queries:
        try:
            results = _nominatim_search(candidate)
        except requests.RequestException:
            results = []
        if results:
            return results[0]
    return None


def get_weather(location=None, latitude=None, longitude=None):
    if latitude not in (None, "") and longitude not in (None, ""):
        place = {"name": location or "Selected location", "admin1": "", "country": "India",
                 "latitude": float(latitude), "longitude": float(longitude)}
    else:
        if not location or len(location.strip()) < 2:
            raise ValueError("Enter at least two letters of your village or city name.")
        place = _find_indian_place(location)
        if not place:
            raise ValueError(
                f"We couldn't find '{location}' in India. Try the nearest town or check the spelling."
            )

    forecast = requests.get(FORECAST, params={
        "latitude": place["latitude"], "longitude": place["longitude"],
        "current": "temperature_2m,relative_humidity_2m,precipitation,weather_code,wind_speed_10m",
        "daily": "weather_code,precipitation_sum,temperature_2m_max,temperature_2m_min",
        "timezone": "auto", "forecast_days": 3
    }, headers=HEADERS, timeout=12)
    forecast.raise_for_status()
    data = forecast.json()
    current = data.get("current", {})
    admin1 = place.get("admin1") or ""
    return {
        "place": ", ".join(part for part in [place.get("name", location), admin1, "India"] if part),
        "latitude": place["latitude"], "longitude": place["longitude"],
        "temperature": current.get("temperature_2m"),
        "humidity": current.get("relative_humidity_2m"),
        "precipitation": current.get("precipitation"),
        "weather_code": current.get("weather_code"),
        "wind_speed": current.get("wind_speed_10m"),
        "daily": data.get("daily", {})
    }
