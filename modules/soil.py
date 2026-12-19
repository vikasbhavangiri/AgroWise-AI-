"""Best-effort mapped soil lookup with a manual-selection fallback.

SoilGrids REST is beta and may be paused. This module never invents a soil class.
"""
import requests

SOILGRIDS_URL = "https://rest.isric.org/soilgrids/v2.0/properties/query"
HEADERS = {"User-Agent": "AgroWiseAI/1.0 (educational irrigation-planning project)"}


def lookup_soil(latitude, longitude):
    try:
        response = requests.get(SOILGRIDS_URL, params={
            "lon": longitude, "lat": latitude,
            "property": ["clay", "sand", "silt"],
            "value": "mean", "depth": "0-5cm"
        }, headers=HEADERS, timeout=12)
        response.raise_for_status()
        payload = response.json()
        layers = payload.get("properties", {}).get("layers", [])
        values = {}
        for layer in layers:
            name = layer.get("name", "").lower()
            depths = layer.get("depths", [])
            if depths:
                vals = depths[0].get("values", {})
                value = vals.get("mean")
                if value is not None:
                    # SoilGrids texture fractions are stored as g/kg.
                    values[name] = float(value) / 10.0
        if not all(k in values for k in ("clay", "sand", "silt")):
            return {"available": False, "message": "Mapped soil properties were not returned. Please select the soil type manually."}
        return {"available": True, "soil": None, "properties": values,
                "message": "Mapped topsoil texture fractions were retrieved. These percentages cannot reliably distinguish local Black/Red soil categories; review the values and select the field soil category manually."}
    except Exception:
        return {"available": False, "message": "Automatic soil mapping is currently unavailable. Select the soil type manually."}
