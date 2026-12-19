"""Train a demonstration irrigation-depth regression model.
The generated data is synthetic and is only for learning/prototyping.
Replace it with quality local field data before making agricultural decisions.
"""
import os
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder
from sklearn.pipeline import Pipeline
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
import joblib

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(ROOT, "dataset")
MODEL_DIR = os.path.join(ROOT, "models")
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(MODEL_DIR, exist_ok=True)

rng = np.random.default_rng(42)
crops = ["Rice", "Wheat", "Maize", "Sugarcane", "Cotton", "Tomato", "Potato", "Groundnut", "Soybean", "Onion"]
soils = ["Sandy", "Clay", "Loamy", "Silty", "Black soil", "Red soil"]
crop_factor = {"Rice": 1.25, "Wheat": 0.90, "Maize": 1.00, "Sugarcane": 1.20,
               "Cotton": 1.00, "Tomato": 1.05, "Potato": 0.95, "Groundnut": 0.90,
               "Soybean": 0.95, "Onion": 0.90}
soil_factor = {"Sandy": 1.15, "Clay": 0.85, "Loamy": 1.00, "Silty": 0.95,
               "Black soil": 0.90, "Red soil": 1.10}

rows = []
for _ in range(4000):
    crop = rng.choice(crops)
    soil = rng.choice(soils)
    # Synthetic normalized wetness proxy in the same 0–1 scale as NASA GWETROOT.
    # This is a modelling assumption for a demo dataset, not measured NASA training labels.
    root_wetness = rng.uniform(0.08, 0.75)
    moisture_pct_proxy = root_wetness * 100.0
    temp = rng.uniform(15, 42)
    humidity = rng.uniform(20, 95)
    rainfall = rng.uniform(0, 25)
    base = (7.0 + max(0, temp - 20) * 0.20
            + max(0, 45 - moisture_pct_proxy) * 0.11
            - max(0, humidity - 60) * 0.025
            - rainfall * 0.18)
    depth = np.clip(base * crop_factor[crop] * soil_factor[soil] + rng.normal(0, 0.7), 0, 15)
    rows.append([crop, soil, root_wetness, temp, humidity, rainfall, depth])

df = pd.DataFrame(rows, columns=["crop", "soil", "root_zone_wetness_fraction", "temperature", "humidity", "rainfall", "irrigation_depth_mm"])
csv_path = os.path.join(DATA_DIR, "irrigation_demo_dataset.csv")
df.to_csv(csv_path, index=False)

X = df[["crop", "soil", "root_zone_wetness_fraction", "temperature", "humidity", "rainfall"]]
y = df["irrigation_depth_mm"]
categorical = ["crop", "soil"]
numeric = ["root_zone_wetness_fraction", "temperature", "humidity", "rainfall"]
preprocess = ColumnTransformer([
    ("categorical", OneHotEncoder(handle_unknown="ignore"), categorical),
    ("numeric", "passthrough", numeric)
])
pipeline = Pipeline([
    ("preprocess", preprocess),
    ("model", RandomForestRegressor(n_estimators=180, random_state=42, min_samples_leaf=2))
])
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
pipeline.fit(X_train, y_train)
pred = pipeline.predict(X_test)
mae = mean_absolute_error(y_test, pred)
rmse = mean_squared_error(y_test, pred) ** 0.5
r2 = r2_score(y_test, pred)
joblib.dump(pipeline, os.path.join(MODEL_DIR, "irrigation_model.joblib"))
with open(os.path.join(MODEL_DIR, "training_metrics.txt"), "w", encoding="utf-8") as f:
    f.write("SYNTHETIC DEMONSTRATION DATA ONLY - NOT FIELD VALIDATION\n")
    f.write("Wetness feature: synthetic normalized proxy on 0-1 scale; NASA GWETROOT is not a field measurement.\n")
    f.write(f"Rows: {len(df)}\nTest MAE: {mae:.3f} mm\nTest RMSE: {rmse:.3f} mm\nTest R2: {r2:.3f}\n")
print(f"Dataset saved: {csv_path}")
print(f"Model saved: {os.path.join(MODEL_DIR, 'irrigation_model.joblib')}")
print(f"Test MAE: {mae:.3f} mm | RMSE: {rmse:.3f} mm | R2: {r2:.3f}")
print("Reminder: metrics measure fit to synthetic demo data, not real farm accuracy.")
