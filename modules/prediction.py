import os
import joblib
import pandas as pd

CROPS = ["Rice", "Wheat", "Maize", "Sugarcane", "Cotton", "Tomato", "Potato", "Groundnut", "Soybean", "Onion"]

def crop_list():
    return CROPS

def load_model(path):
    if not os.path.exists(path):
        raise FileNotFoundError(path)
    return joblib.load(path)

def predict_water_depth(model, crop, soil, root_zone_wetness_fraction, temperature, humidity, rainfall):
    """Predict using the same normalized root-zone wetness feature used in training.

    The current training data is synthetic; NASA GWETROOT is a modelled proxy,
    not field-measured volumetric soil moisture.
    """
    row = pd.DataFrame([{
        "crop": crop, "soil": soil,
        "root_zone_wetness_fraction": root_zone_wetness_fraction,
        "temperature": temperature, "humidity": humidity, "rainfall": rainfall
    }])
    return float(max(0, model.predict(row)[0]))
