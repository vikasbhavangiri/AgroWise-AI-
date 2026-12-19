"""Fetch a short recent NASA POWER daily series for any selected coordinate."""
from datetime import date, timedelta
import requests

API_URL = "https://power.larc.nasa.gov/api/temporal/daily/point"
PARAMETERS = [
    "T2M", "T2M_MAX", "T2M_MIN", "RH2M", "PRECTOTCORR",
    "WS2M", "ALLSKY_SFC_SW_DWN", "GWETTOP", "GWETROOT"
]
NAMES = {
    "T2M": "temperature_mean_c", "T2M_MAX": "temperature_max_c",
    "T2M_MIN": "temperature_min_c", "RH2M": "relative_humidity_pct",
    "PRECTOTCORR": "rainfall_mm_day", "WS2M": "wind_speed_m_s",
    "ALLSKY_SFC_SW_DWN": "solar_radiation_kwh_m2_day",
    "GWETTOP": "surface_soil_wetness_fraction",
    "GWETROOT": "root_zone_soil_wetness_fraction"
}


def _fetch_parameter_series(latitude, longitude, start_date, end_date, parameters, community):
    """Fetch one NASA POWER community's parameters for a coordinate."""
    response = requests.get(API_URL, params={
        "parameters": ",".join(parameters), "community": community,
        "longitude": longitude, "latitude": latitude,
        "start": start_date.strftime("%Y%m%d"),
        "end": end_date.strftime("%Y%m%d"), "format": "JSON",
        "time-standard": "UTC"
    }, timeout=45)
    response.raise_for_status()
    payload = response.json()
    return payload.get("properties", {}).get("parameter", {})


def get_recent_power_data(latitude, longitude, days=30):
    # NASA POWER daily data can lag the current date. End two days before today.
    end_date = date.today() - timedelta(days=2)
    start_date = end_date - timedelta(days=max(7, min(int(days), 90)) - 1)

    # Meteorological/agricultural parameters and hydrology parameters belong
    # to different NASA POWER communities. Request them separately so that
    # an unsupported community/parameter combination cannot hide GWETROOT.
    ag_parameters = [p for p in PARAMETERS if p not in ("GWETTOP", "GWETROOT")]
    ag_data = _fetch_parameter_series(
        latitude, longitude, start_date, end_date, ag_parameters, "AG"
    )

    try:
        hy_data = _fetch_parameter_series(
            latitude, longitude, start_date, end_date, ["GWETTOP", "GWETROOT"], "HY"
        )
    except requests.RequestException:
        # Weather results remain useful even if the separate hydrology request fails.
        hy_data = {}

    parameter_data = {**ag_data, **hy_data}
    if not parameter_data:
        raise RuntimeError("NASA POWER did not return daily data for this location.")

    dates = sorted(set().union(*(set(v.keys()) for v in parameter_data.values())))
    rows = []
    for day in dates:
        row = {"date": f"{day[:4]}-{day[4:6]}-{day[6:8]}"}
        for key in PARAMETERS:
            values = parameter_data.get(key, {})
            value = values.get(day)
            if value in (-999, "-999", None):
                value = None
            else:
                value = float(value)
            row[NAMES.get(key, key)] = value
        rows.append(row)

    if not rows:
        raise RuntimeError("NASA POWER returned no usable daily records.")
    return {
        "source": "NASA POWER Daily Point API",
        "latitude": float(latitude), "longitude": float(longitude),
        "start_date": rows[0]["date"], "end_date": rows[-1]["date"],
        "records": rows,
        "note": "Weather parameters are requested from the AG community; soil wetness parameters are requested separately from the HY community. NASA POWER values are gridded/reanalysis estimates, not direct farm-sensor measurements. Soil wetness is model-derived."
    }
