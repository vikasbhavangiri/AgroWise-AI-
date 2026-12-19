"""India state/district catalogue and village/city geocoding helpers."""
from functools import lru_cache
import requests

ADMIN_DATA_URL = "https://raw.githubusercontent.com/open-admin-data/india-administrative-divisions/master/data/hierarchy.json"
GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
HEADERS = {"User-Agent": "AgroWiseAI/1.0 (educational irrigation-planning project)"}

@lru_cache(maxsize=1)
def _administrative_data():
    response = requests.get(ADMIN_DATA_URL, headers=HEADERS, timeout=15)
    response.raise_for_status()
    payload = response.json()
    records = payload.get("data", [])
    if not records:
        raise RuntimeError("The India state/district catalogue is empty.")
    return records

def get_states():
    return [{"id": item.get("id"), "name": item.get("name", {}).get("en", ""),
             "local_name": item.get("name", {}).get("local", "")}
            for item in _administrative_data()]

def get_districts(state_name):
    for state in _administrative_data():
        if state.get("name", {}).get("en", "").casefold() == state_name.casefold():
            return [{"id": item.get("id"), "name": item.get("name", {}).get("en", ""),
                     "local_name": item.get("name", {}).get("local", "")}
                    for item in state.get("district", [])]
    return []

def find_places(name, state, district):
    name = (name or "").strip()
    if len(name) < 2:
        raise ValueError("Enter at least two letters of your village or city name.")
    query = name
    response = requests.get(GEOCODING_URL, params={
        "name": query, "count": 100, "language": "en", "format": "json", "countryCode": "IN"
    }, headers=HEADERS, timeout=15)
    response.raise_for_status()
    results = response.json().get("results", [])
    output = []
    for place in results:
        if place.get("country_code", "").upper() != "IN":
            continue
        admin1 = (place.get("admin1") or "").casefold()
        admin2 = (place.get("admin2") or "").casefold()
        # Keep close state/district matches where the geocoder supplies those fields.
        if state and admin1 and state.casefold() not in admin1 and admin1 not in state.casefold():
            continue
        if district and admin2 and district.casefold() not in admin2 and admin2 not in district.casefold():
            continue
        label_parts = [place.get("name"), place.get("admin2") or district, place.get("admin1") or state, "India"]
        output.append({
            "name": place.get("name", name),
            "label": ", ".join(dict.fromkeys(x for x in label_parts if x)),
            "latitude": place.get("latitude"),
            "longitude": place.get("longitude"),
            "feature_type": place.get("feature_code", "")
        })
    return output
