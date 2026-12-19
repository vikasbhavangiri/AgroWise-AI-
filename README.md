# AgroWise AI – Intelligent Irrigation Planner

A beginner-friendly Flask + Machine Learning + SQLite prototype for irrigation decision support.

## Features
- Responsive green agriculture dashboard
- Farm dashboard with latest water status, next action, seven-day field-check schedule and crop profile
- Prominent same-day irrigation guidance and an explanation of why timely irrigation matters
- Three-day local forecast with basic heat and rainfall alerts
- Rain-aware daily guidance: postpone irrigation if any rain is forecast today; otherwise show the estimated amount and today's action
- Advisor explanations grounded in saved recommendation inputs and prototype thresholds
- Farmer-entered crop growth stage shown as context (not used by the current prediction model)
- 10 supported crop categories and 6 soil categories
- Random Forest regression model training workflow
- Approximate irrigation water depth and volume estimate
- Open-Meteo geocoding and weather API integration
- SQLite recommendation history with delete
- Email registration and login with password hashing
- Private, account-scoped irrigation recommendations
- Recommendation ownership uses a unique account key; legacy records without verified ownership are hidden rather than assigned to an account
- English/Kannada translations across the application
- Existing recommendations without an account remain unassigned and are not shown to new accounts

## Requirements
- Python 3.10 or newer
- Internet for installing packages and using weather lookup
- VS Code (recommended)

## Windows 11 setup (PowerShell)
Open this folder in VS Code, then Terminal > New Terminal:

```powershell
py -3 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python download_real_datasets.py   # optional: downloads NASA POWER historical data
python train_model.py              # trains the current demo model on synthetic data
python app.py
```

If script activation is blocked, run this once in the current PowerShell window:
```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.venv\Scripts\Activate.ps1
```

Open http://127.0.0.1:5000 in your browser. Keep the terminal running while using the website. Stop with Ctrl+C.

## Ubuntu / Kali setup
```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
python download_real_datasets.py   # optional: downloads NASA POWER historical data
python train_model.py              # trains the current demo model on synthetic data
python app.py
```
Open http://127.0.0.1:5000.

## VS Code run steps
1. File > Open Folder > choose `AgroWise-AI`.
2. Install the Microsoft Python extension.
3. Ctrl+Shift+P > Python: Select Interpreter > choose `.venv`.
4. Run the setup commands above once in the integrated terminal.
5. Open `app.py` and click Run Python File. Keep the server running.
6. Open the local URL in Chrome or Edge.

## Try it
Register an account or log in, then open Irrigation Planner and enter:
- Farm name: Demo Farm
- Location: Tumakuru
- Crop: Maize
- Soil: Loamy
- Area: 1 acre
- Soil moisture: 35%
- Temperature: 30 °C
- Humidity: 55%
- Rainfall: 0 mm

Click Generate irrigation recommendation. The record is saved in History.

## Tests
Run the authentication and database migration tests with:
```text
python -m unittest discover -s tests -v
```

## API checks
With the server running:
- http://127.0.0.1:5000/api/health
- http://127.0.0.1:5000/api/weather?location=Tumakuru


## Real-world datasets (added)

The project now includes `download_real_datasets.py` to download daily historical weather and soil-wetness data from the official NASA POWER API. By default it downloads data for Tumakuru, Karnataka (2019–2025) and saves:
- `dataset/nasa_power_real_world_daily.csv`
- `dataset/nasa_power_metadata.json`

Run `python download_real_datasets.py` after installing requirements. To use another location, pass its name and coordinates, for example:
`python download_real_datasets.py --location "Solapur, Maharashtra, India" --latitude 17.6599 --longitude 75.9064`

See `dataset/README_REAL_WORLD_DATA.md` for source details, variables, interpretation, and the optional India OGD soil-moisture catalog.

**Important:** NASA POWER provides gridded/reanalysis estimates, not readings from a sensor on a particular farm. Its soil-wetness variables are model-derived indicators, not direct farm moisture percentages. These environmental records do not contain measured irrigation-depth labels, so they are not automatically merged into the supervised training set. The existing Random Forest is still trained on the 4,000-row synthetic demonstration dataset. Do not describe its current accuracy metrics as real-farm validation.

## Important limitations
- The training dataset is generated synthetic demonstration data. The model learns a simulated relationship and is not validated for real farms.
- The prediction is a prototype estimate, not a guaranteed irrigation prescription.
- Follow the daily recommendation and field-check reminders, but verify soil moisture and current conditions before applying water. The weekly schedule is a reminder, not an automated irrigation command.
- Weather alerts are simple forecast thresholds, not official warnings. Check local forecasts and field conditions.
- Rain-aware guidance treats any positive forecast rainfall as a reason to postpone irrigation for the day. Forecasts can be wrong; if weather data is unavailable, the app asks the farmer to check the forecast instead of assuming it will stay dry.
- Advisor explanations describe the saved model output and recorded inputs; they do not explain the model feature-by-feature and are not an agronomic diagnosis.
- The volume calculation is: depth in mm × farm area in square metres. One mm over one square metre equals one litre.
- Actual crop water needs depend on crop variety, growth stage, local climate, soil properties, effective rainfall, irrigation method and field measurements.
- Weather lookup uses Open-Meteo and requires internet. Manual weather inputs remain available.
- The interface supports English and Kannada; crop and soil selections are translated while their submitted values remain compatible with the model.
- Set a strong `SECRET_KEY` environment variable before deployment. The default development key is not suitable for production.
- Do not connect this prototype to pumps or automated equipment.

## Project structure
```text
AgroWise-AI/
├── app.py
├── train_model.py
├── requirements.txt
├── README.md
├── dataset/
├── models/
├── database/
├── modules/
├── templates/
└── static/
```

## India-wide location and soil integration

The planner now provides:
- State/UT and district dropdowns loaded from the Open Admin Data India administrative-divisions dataset.
- Village/city search with a dropdown of matching Open-Meteo geocoding results.
- Coordinate-based weather lookup for the selected Indian place.
- A recent NASA POWER daily-data request for the selected coordinates (separate from the fixed Tumakuru sample CSV).
- Best-effort SoilGrids topsoil texture lookup, with manual soil selection as the fallback.

See `dataset/INDIA_LOCATION_AND_SOIL_SOURCES.md` for dataset attribution, coverage limitations, API details and soil-data caveats.

**Important:** The existing irrigation prediction still uses the original demonstration ML model trained on synthetic labels. This update adds India-wide location selection and data lookup; it does not claim a field-validated irrigation model. SoilGrids REST may be unavailable, and the village/city geocoder is not a complete list of every Indian village.

## NASA POWER root-zone wetness as the model feature

The planner passes the latest valid NASA POWER `GWETROOT` fraction (0–1) to the Random Forest model as `root_zone_wetness_fraction`. The training script was updated to use a synthetic normalized wetness proxy on the same numeric scale, and the bundled model was retrained with that feature. If NASA POWER does not return a valid value, the app uses the synthetic training-set median proxy (0.415) and reports that fallback in the result note.

**Scientific limitation:** matching the numeric scale does not prove that synthetic proxy values are physically equivalent to NASA POWER GWETROOT. The model is still trained on synthetic demonstration labels, not measured farm irrigation outcomes. This integration is a prototype connection, not field validation. Do not use its estimates as an agronomic prescription without calibration and validation using local field measurements and expert guidance.
