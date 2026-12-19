"""Download real historical weather and soil-wetness data from NASA POWER.

Default location: Tumakuru, Karnataka, India.
The downloaded data is observationally independent of the synthetic demo CSV,
but NASA POWER values are gridded/reanalysis estimates, not farm-sensor readings.

Run:
    python download_real_datasets.py
    python download_real_datasets.py --location Solapur --latitude 17.6599 --longitude 75.9064
"""
import argparse
import json
import os
from datetime import datetime
import requests
import pandas as pd

API_URL = "https://power.larc.nasa.gov/api/temporal/daily/point"
PARAMETERS = [
    "T2M", "T2M_MAX", "T2M_MIN", "RH2M", "PRECTOTCORR",
    "WS2M", "ALLSKY_SFC_SW_DWN", "GWETTOP", "GWETROOT", "GWETPROF",
]
COLUMN_NAMES = {
    "T2M": "temperature_mean_c",
    "T2M_MAX": "temperature_max_c",
    "T2M_MIN": "temperature_min_c",
    "RH2M": "relative_humidity_pct",
    "PRECTOTCORR": "rainfall_mm_day",
    "WS2M": "wind_speed_m_s",
    "ALLSKY_SFC_SW_DWN": "solar_radiation_kwh_m2_day",
    "GWETTOP": "surface_soil_wetness_fraction",
    "GWETROOT": "root_zone_soil_wetness_fraction",
    "GWETPROF": "profile_soil_wetness_fraction",
}

def fetch_power_data(latitude, longitude, start, end):
    params = {
        "parameters": ",".join(PARAMETERS),
        "community": "AG",
        "longitude": longitude,
        "latitude": latitude,
        "start": start,
        "end": end,
        "format": "JSON",
    }
    response = requests.get(API_URL, params=params, timeout=120)
    response.raise_for_status()
    payload = response.json()

    if payload.get("messages"):
        raise RuntimeError("NASA POWER returned: " + "; ".join(payload["messages"]))

    parameter_data = payload.get("properties", {}).get("parameter", {})
    if not parameter_data:
        raise RuntimeError("NASA POWER response did not contain daily parameter data.")

    frames = []
    for parameter in PARAMETERS:
        series = parameter_data.get(parameter)
        if series is None:
            continue
        frame = pd.Series(series, name=COLUMN_NAMES[parameter]).rename_axis("date").reset_index()
        frames.append(frame)

    if not frames:
        raise RuntimeError("No requested parameters were returned by NASA POWER.")

    result = frames[0]
    for frame in frames[1:]:
        result = result.merge(frame, on="date", how="outer")

    result["date"] = pd.to_datetime(result["date"], format="%Y%m%d", errors="coerce")
    value_columns = [c for c in result.columns if c != "date"]
    result[value_columns] = result[value_columns].apply(pd.to_numeric, errors="coerce")
    result[value_columns] = result[value_columns].replace(-999, pd.NA)
    result = result.dropna(subset=value_columns, how="all").sort_values("date")
    return result

def main():
    parser = argparse.ArgumentParser(description="Download NASA POWER daily climate and soil-wetness data.")
    parser.add_argument("--location", default="Tumakuru, Karnataka, India")
    parser.add_argument("--latitude", type=float, default=13.34)
    parser.add_argument("--longitude", type=float, default=77.10)
    parser.add_argument("--start", default="20190101", help="Start date in YYYYMMDD format")
    parser.add_argument("--end", default="20251231", help="End date in YYYYMMDD format")
    args = parser.parse_args()

    for label, value in (("start", args.start), ("end", args.end)):
        try:
            datetime.strptime(value, "%Y%m%d")
        except ValueError:
            parser.error(f"--{label} must use YYYYMMDD format")
    if args.start > args.end:
        parser.error("--start must be earlier than or equal to --end")
    if not (-90 <= args.latitude <= 90 and -180 <= args.longitude <= 180):
        parser.error("Latitude/longitude are outside valid ranges.")

    root = os.path.dirname(os.path.abspath(__file__))
    dataset_dir = os.path.join(root, "dataset")
    os.makedirs(dataset_dir, exist_ok=True)

    print(f"Requesting NASA POWER daily data for {args.location}...")
    df = fetch_power_data(args.latitude, args.longitude, args.start, args.end)
    df.insert(1, "location", args.location)
    df.insert(2, "latitude", args.latitude)
    df.insert(3, "longitude", args.longitude)

    csv_path = os.path.join(dataset_dir, "nasa_power_real_world_daily.csv")
    df.to_csv(csv_path, index=False, date_format="%Y-%m-%d")

    metadata = {
        "dataset_name": "NASA POWER Daily Agroclimatology and Soil Wetness",
        "source": "NASA POWER Daily Point API",
        "api_url": API_URL,
        "documentation": "https://power.larc.nasa.gov/docs/services/api/temporal/daily/",
        "location": args.location,
        "latitude": args.latitude,
        "longitude": args.longitude,
        "start_date": args.start,
        "end_date": args.end,
        "rows_downloaded": int(len(df)),
        "parameters": PARAMETERS,
        "important_note": (
            "NASA POWER is gridded/reanalysis data. Soil wetness values are "
            "model-derived indicators, not direct measurements from this farm. "
            "This dataset does not contain measured irrigation-depth labels."
        ),
    }
    metadata_path = os.path.join(dataset_dir, "nasa_power_metadata.json")
    with open(metadata_path, "w", encoding="utf-8") as file:
        json.dump(metadata, file, indent=2)

    print(f"Saved {len(df):,} daily records to: {csv_path}")
    print(f"Metadata saved to: {metadata_path}")
    print("This is real-world gridded environmental data, not farm-sensor observations.")
    print("It has no measured irrigation-depth target, so it is NOT automatically used to train the current model.")

if __name__ == "__main__":
    main()
