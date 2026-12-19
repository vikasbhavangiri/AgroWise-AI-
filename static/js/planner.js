const form = document.getElementById("plannerForm");
const message = document.getElementById("message");
const result = document.getElementById("result");
const weatherBox = document.getElementById("weatherInfo");
let weatherResult = null;
let weatherError = null;
let weatherLoading = false;
let weatherRetryUntil = 0;
let statusKey = null;
let statusFallback = null;
let lastPrediction = null;
let nasaPowerSummary = null;
let latestRootWetness = null;

const translations = {
  en: {
    missingLocation: "Enter a location first.",
    loadingWeather: "Loading weather...",
    weatherUnavailable: "Weather service unavailable.",
    weatherRetry: "The weather provider is busy. Try again in {seconds} seconds.",
    manualWeather: "You can enter weather values manually.",
    weatherFilled: "Values filled into the planner form.",
    weatherNotFound: "Location not found. Try a nearby city name.",
    loginRequired: "Please log in to continue.",
    farmRequired: "Farm name and location are required.",
    cropInvalid: "Select a supported crop.",
    soilInvalid: "Select a supported soil type.",
    areaInvalid: "Farm area must be between 0.01 and 10,000 acres.",
    moistureInvalid: "Moisture and humidity must be between 0 and 100.",
    weatherValuesInvalid: "Enter valid temperature and rainfall values.",
    modelMissing: "ML model not found. Run train_model.py first.",
    temperature: "Temperature",
    humidity: "Humidity",
    precipitation: "Current precipitation",
    forecastRain: "Forecast rain today",
    rainAction: "{rain} mm of rain is forecast today. Do not irrigate today; recheck soil moisture tomorrow.",
    noRainLow: "No rain is forecast today, but the model estimates little immediate water demand. Do not irrigate yet; recheck soil moisture.",
    noRainLight: "No rain is forecast today. Check soil moisture; if the field is dry, apply about {litres} L today.",
    noRainIrrigate: "No rain is forecast today. Irrigate about {litres} L today, after checking field conditions.",
    analyze: "Analyzing your farm details...",
    saved: "Recommendation generated and saved to history.",
    advice: [
      "Soil moisture and recent rainfall indicate that irrigation may not be needed immediately. Recheck soil moisture.",
      "A light irrigation may be sufficient. Monitor the soil before watering.",
      "Irrigation is recommended based on the supplied conditions. Apply water carefully and avoid runoff."
    ],
    note: "Educational prototype estimate based on demonstration training data. Verify with local agricultural guidance before field use."
  },
  kn: {
    missingLocation: "ಮೊದಲು ಸ್ಥಳವನ್ನು ನಮೂದಿಸಿ.",
    loadingWeather: "ಹವಾಮಾನ ಮಾಹಿತಿ ಪಡೆಯಲಾಗುತ್ತಿದೆ...",
    weatherUnavailable: "ಹವಾಮಾನ ಸೇವೆ ಲಭ್ಯವಿಲ್ಲ.",
    weatherRetry: "ಹವಾಮಾನ ಸೇವೆ ಕಾರ್ಯನಿರತವಾಗಿದೆ. {seconds} ಸೆಕೆಂಡುಗಳ ನಂತರ ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.",
    manualWeather: "ಹವಾಮಾನ ಮೌಲ್ಯಗಳನ್ನು ಕೈಯಾರೆ ನಮೂದಿಸಬಹುದು.",
    weatherFilled: "ಮೌಲ್ಯಗಳನ್ನು ಯೋಜನಾ ಫಾರ್ಮ್‌ಗೆ ತುಂಬಲಾಗಿದೆ.",
    weatherNotFound: "ಸ್ಥಳ ಕಂಡುಬಂದಿಲ್ಲ. ಹತ್ತಿರದ ನಗರದ ಹೆಸರನ್ನು ಪ್ರಯತ್ನಿಸಿ.",
    loginRequired: "ಮುಂದುವರಿಯಲು ದಯವಿಟ್ಟು ಲಾಗಿನ್ ಮಾಡಿ.",
    farmRequired: "ಜಮೀನಿನ ಹೆಸರು ಮತ್ತು ಸ್ಥಳ ಅಗತ್ಯವಿದೆ.",
    cropInvalid: "ಬೆಂಬಲಿತ ಬೆಳೆಯನ್ನು ಆಯ್ಕೆಮಾಡಿ.",
    soilInvalid: "ಬೆಂಬಲಿತ ಮಣ್ಣಿನ ವಿಧವನ್ನು ಆಯ್ಕೆಮಾಡಿ.",
    areaInvalid: "ಜಮೀನಿನ ವಿಸ್ತೀರ್ಣವು 0.01 ರಿಂದ 10,000 ಎಕರೆಗಳ ನಡುವೆ ಇರಬೇಕು.",
    moistureInvalid: "ತೇವಾಂಶ ಮತ್ತು ಆರ್ದ್ರತೆಯು 0 ರಿಂದ 100ರ ನಡುವೆ ಇರಬೇಕು.",
    weatherValuesInvalid: "ಮಾನ್ಯವಾದ ತಾಪಮಾನ ಮತ್ತು ಮಳೆಯ ಮೌಲ್ಯಗಳನ್ನು ನಮೂದಿಸಿ.",
    modelMissing: "ML ಮಾದರಿ ಕಂಡುಬಂದಿಲ್ಲ. ಮೊದಲು train_model.py ಚಲಾಯಿಸಿ.",
    temperature: "ತಾಪಮಾನ",
    humidity: "ಆರ್ದ್ರತೆ",
    precipitation: "ಪ್ರಸ್ತುತ ಮಳೆ",
    forecastRain: "ಇಂದಿನ ಮುನ್ಸೂಚಿತ ಮಳೆ",
    rainAction: "ಇಂದು {rain} mm ಮಳೆ ನಿರೀಕ್ಷಿಸಲಾಗಿದೆ. ಇಂದು ನೀರಾವರಿ ಮಾಡಬೇಡಿ; ನಾಳೆ ಮಣ್ಣಿನ ತೇವಾಂಶವನ್ನು ಮತ್ತೆ ಪರಿಶೀಲಿಸಿ.",
    noRainLow: "ಇಂದು ಮಳೆ ನಿರೀಕ್ಷೆಯಿಲ್ಲ; ಆದರೂ ಮಾದರಿಯು ತಕ್ಷಣದ ನೀರಿನ ಅಗತ್ಯ ಕಡಿಮೆ ಎಂದು ಸೂಚಿಸುತ್ತದೆ. ಈಗ ನೀರುಣಿಸದೆ ಮಣ್ಣಿನ ತೇವಾಂಶವನ್ನು ಮತ್ತೆ ಪರಿಶೀಲಿಸಿ.",
    noRainLight: "ಇಂದು ಮಳೆ ನಿರೀಕ್ಷೆಯಿಲ್ಲ. ಮಣ್ಣಿನ ತೇವಾಂಶ ಪರಿಶೀಲಿಸಿ; ಹೊಲ ಒಣಗಿದ್ದರೆ ಇಂದು ಸುಮಾರು {litres} L ನೀರುಣಿಸಿ.",
    noRainIrrigate: "ಇಂದು ಮಳೆ ನಿರೀಕ್ಷೆಯಿಲ್ಲ. ಹೊಲದ ಸ್ಥಿತಿಯನ್ನು ಪರಿಶೀಲಿಸಿದ ನಂತರ ಇಂದು ಸುಮಾರು {litres} L ನೀರುಣಿಸಿ.",
    analyze: "ನಿಮ್ಮ ಕೃಷಿ ವಿವರಗಳನ್ನು ವಿಶ್ಲೇಷಿಸಲಾಗುತ್ತಿದೆ...",
    saved: "ಶಿಫಾರಸು ರಚಿಸಿ ಇತಿಹಾಸದಲ್ಲಿ ಉಳಿಸಲಾಗಿದೆ.",
    advice: [
      "ಮಣ್ಣಿನ ತೇವಾಂಶ ಮತ್ತು ಇತ್ತೀಚಿನ ಮಳೆಯ ಪ್ರಕಾರ ಈಗಲೇ ನೀರಾವರಿ ಅಗತ್ಯವಿಲ್ಲದಿರಬಹುದು. ಮಣ್ಣಿನ ತೇವಾಂಶವನ್ನು ಮತ್ತೆ ಪರಿಶೀಲಿಸಿ.",
      "ಸ್ವಲ್ಪ ನೀರಾವರಿ ಸಾಕಾಗಬಹುದು. ನೀರುಣಿಸುವ ಮೊದಲು ಮಣ್ಣನ್ನು ಗಮನಿಸಿ.",
      "ನೀಡಿದ ಸ್ಥಿತಿಗಳ ಆಧಾರದ ಮೇಲೆ ನೀರಾವರಿ ಶಿಫಾರಸು ಮಾಡಲಾಗಿದೆ. ನೀರನ್ನು ಎಚ್ಚರಿಕೆಯಿಂದ ಬಳಸಿ ಮತ್ತು ಹರಿದುಹೋಗದಂತೆ ತಡೆಯಿರಿ."
    ],
    note: "ಪ್ರದರ್ಶನ ತರಬೇತಿ ಮಾಹಿತಿಯ ಆಧಾರದ ಮೇಲಿನ ಶೈಕ್ಷಣಿಕ ಮಾದರಿ ಅಂದಾಜು. ಹೊಲದಲ್ಲಿ ಬಳಸುವ ಮೊದಲು ಸ್ಥಳೀಯ ಕೃಷಿ ಮಾರ್ಗದರ್ಶನದೊಂದಿಗೆ ಪರಿಶೀಲಿಸಿ."
  }
};

const errorKeys = {
  "Please log in to continue.": "loginRequired",
  "Enter a city or village name.": "missingLocation",
  "Location not found. Try a nearby city name.": "weatherNotFound",
  "Farm name and location are required.": "farmRequired",
  "Select a supported crop.": "cropInvalid",
  "Select a supported soil type.": "soilInvalid",
  "Farm area must be between 0.01 and 10,000 acres.": "areaInvalid",
  "Moisture and humidity must be between 0 and 100.": "moistureInvalid",
  "Enter valid temperature and rainfall values.": "weatherValuesInvalid",
  "ML model not found. Run train_model.py first.": "modelMissing"
};

function language() {
  return document.documentElement.lang === "kn" ? "kn" : "en";
}

function renderPredictionAdvice(data) {
  const t = translations[language()];
  const adviceIndex = data.water_depth_mm < 1 ? 0 : (data.water_depth_mm < 4 ? 1 : 2);
  let todayAction = t.advice[adviceIndex];
  if (hasForecastRain(data.today_rain_mm)) {
    if (Number(data.today_rain_mm) > 0) {
      todayAction = t.rainAction.replace("{rain}", Number(data.today_rain_mm).toLocaleString());
    } else if (data.water_depth_mm < 1) {
      todayAction = t.noRainLow;
    } else if (data.water_depth_mm < 4) {
      todayAction = t.noRainLight.replace("{litres}", Number(data.water_litres).toLocaleString());
    } else {
      todayAction = t.noRainIrrigate.replace("{litres}", Number(data.water_litres).toLocaleString());
    }
  }
  document.getElementById("advice").textContent = todayAction;
}

function hasForecastRain(value) {
  return value !== null && value !== undefined && Number.isFinite(Number(value));
}

function translatedError(messageText) {
  const key = errorKeys[messageText];
  return key ? translations[language()][key] : messageText;
}

function setStatus(key, fallback) {
  statusKey = key;
  statusFallback = fallback || null;
  message.textContent = key ? translations[language()][key] : translatedError(statusFallback || "");
}

function renderWeather() {
  if (weatherError) {
    weatherBox.textContent = `${translatedError(weatherError)} ${translations[language()].manualWeather}`;
    return;
  }
  if (weatherLoading) {
    weatherBox.textContent = translations[language()].loadingWeather;
    return;
  }
  if (!weatherResult) {
    weatherBox.textContent = weatherBox.dataset[language()];
    return;
  }
  const t = translations[language()];
  const todayRain = weatherResult.daily?.precipitation_sum?.[0];
  const forecastLine = hasForecastRain(todayRain) ? `\n${t.forecastRain}: ${todayRain} mm` : "";
  const nasaLine = nasaPowerSummary ? `\nNASA POWER: ${nasaPowerSummary.count} daily records (${nasaPowerSummary.start} to ${nasaPowerSummary.end})` : "";
  weatherBox.textContent = `${weatherResult.place}\n${t.temperature}: ${weatherResult.temperature} °C\n${t.humidity}: ${weatherResult.humidity}%\n${t.precipitation}: ${weatherResult.precipitation} mm${forecastLine}${nasaLine}\n${t.weatherFilled}`;
}

document.addEventListener("languagechange", () => {
  if (statusKey || statusFallback) setStatus(statusKey, statusFallback);
  renderWeather();
  if (lastPrediction) {
    renderPredictionAdvice(lastPrediction);
    document.getElementById("note").textContent = lastPrediction.note || translations[language()].note;
  }
});

const placeQuery = document.getElementById("placeQuery");
const locationField = document.getElementById("location");
const latitudeField = document.getElementById("latitude");
const longitudeField = document.getElementById("longitude");

placeQuery.addEventListener("input", () => {
  locationField.value = "";
  latitudeField.value = "";
  longitudeField.value = "";
  weatherResult = null;
  weatherError = null;
  nasaPowerSummary = null;
  latestRootWetness = null;
  renderWeather();
});

document.getElementById("weatherBtn").addEventListener("click", async () => {
  const placeName = placeQuery.value.trim();
  if (placeName.length < 2) {
    weatherError = language() === "kn" ? "ಮೊದಲು ಗ್ರಾಮ ಅಥವಾ ನಗರದ ಹೆಸರನ್ನು ನಮೂದಿಸಿ." : "Enter a village or city name first.";
    renderWeather();
    return;
  }
  const retrySeconds = Math.ceil((weatherRetryUntil - Date.now()) / 1000);
  if (retrySeconds > 0) {
    weatherError = translations[language()].weatherRetry.replace("{seconds}", retrySeconds);
    renderWeather();
    return;
  }
  const button = document.getElementById("weatherBtn");
  if (weatherLoading) return;
  button.disabled = true;
  const originalText = button.textContent;
  button.textContent = language() === "kn" ? "ಹುಡುಕಲಾಗುತ್ತಿದೆ..." : "Getting weather...";
  weatherResult = null;
  weatherError = null;
  nasaPowerSummary = null;
  latestRootWetness = null;
  weatherLoading = true;
  renderWeather();
  try {
    const response = await fetch(`/api/weather?${new URLSearchParams({location: placeName})}`);
    const data = await response.json();
    if (response.status === 503) {
      const retryAfter = Number(response.headers.get("Retry-After"));
      weatherRetryUntil = Date.now() + (retryAfter > 0 ? retryAfter : 60) * 1000;
    }
    if (!response.ok) throw new Error(data.error || translations[language()].weatherUnavailable);
    const selectedPlace = {label: data.place || placeName, latitude: data.latitude, longitude: data.longitude};
    locationField.value = selectedPlace.label;
    latitudeField.value = selectedPlace.latitude;
    longitudeField.value = selectedPlace.longitude;
    document.getElementById("temperature").value = data.temperature ?? 30;
    document.getElementById("humidity").value = data.humidity ?? 55;
    document.getElementById("rainfall").value = data.precipitation ?? 0;
    weatherLoading = false;
    weatherResult = data;
    renderWeather();
    try {
      const powerResponse = await fetch(`/api/nasa-power/recent?latitude=${encodeURIComponent(data.latitude)}&longitude=${encodeURIComponent(data.longitude)}&days=30`);
      const powerData = await powerResponse.json();
      if (powerResponse.ok && Array.isArray(powerData.records)) {
        const validRootRows = powerData.records.filter(row => {
          const value = Number(row.root_zone_soil_wetness_fraction);
          return row.root_zone_soil_wetness_fraction !== null && Number.isFinite(value) && value >= 0 && value <= 1;
        });
        const latest = validRootRows.length ? validRootRows[validRootRows.length - 1] : null;
        nasaPowerSummary = {count: powerData.records.length, start: powerData.start_date, end: powerData.end_date};
        latestRootWetness = latest ? {
          fraction: Number(latest.root_zone_soil_wetness_fraction),
          date: latest.date,
          source: powerData.source || "NASA POWER Daily Point API"
        } : null;
        renderWeather();
      }
    } catch (_) { /* Weather remains available if NASA POWER cannot be reached. */ }
  } catch (error) {
    weatherLoading = false;
    weatherError = error.message;
    renderWeather();
  } finally {
    button.disabled = false;
    button.textContent = originalText;
  }
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const enteredPlace = placeQuery.value.trim();
  if (!enteredPlace) {
    setStatus("missingLocation");
    return;
  }
  if (!locationField.value) locationField.value = enteredPlace;
  setStatus("analyze");
  result.classList.add("d-none");
  const payload = Object.fromEntries(new FormData(form).entries());
  // Pass the latest NASA POWER root-zone wetness fraction into the ML model.
  // The backend uses a clearly disclosed synthetic median fallback if unavailable.
  if (latestRootWetness && Number.isFinite(latestRootWetness.fraction)) {
    payload.root_zone_wetness_fraction = latestRootWetness.fraction;
  }
  const forecastRain = weatherResult?.daily?.precipitation_sum?.[0];
  if (hasForecastRain(forecastRain)) payload.today_rain_mm = Number(forecastRain);
  try {
    const response = await fetch("/api/predict", {
      method: "POST", headers: {"Content-Type":"application/json"}, body: JSON.stringify(payload)
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Unable to generate recommendation.");
    document.getElementById("depth").textContent = `${data.water_depth_mm} mm`;
    document.getElementById("litres").textContent = `${Number(data.water_litres).toLocaleString()} L`;
    const wetnessValue = document.getElementById("rootWetness");
    const wetnessDate = document.getElementById("rootWetnessDate");
    if (latestRootWetness) {
      wetnessValue.textContent = `${(latestRootWetness.fraction * 100).toFixed(1)}%`;
      wetnessDate.textContent = `Latest available date: ${latestRootWetness.date} · Source: ${latestRootWetness.source}`;
    } else {
      wetnessValue.textContent = "Unavailable";
      wetnessDate.textContent = "NASA POWER did not return a valid root-zone wetness value for this location. The irrigation estimate is still based on the planner inputs.";
    }
    lastPrediction = data;
    renderPredictionAdvice(data);
    const wetnessModelSource = data.model_wetness_source || "Unknown";
    data.note = `${data.note || translations[language()].note} Model wetness input: ${wetnessModelSource}.`;
    lastPrediction.note = data.note;
    document.getElementById("note").textContent = data.note;
    result.classList.remove("d-none");
    document.body.classList.add("result-modal-open");
    document.getElementById("closeResult").focus();
    setStatus("saved");
  } catch (error) {
    setStatus(null, error.message);
  }
});


function closeResultModal() {
  result.classList.add("d-none");
  document.body.classList.remove("result-modal-open");
  document.getElementById("plannerForm").querySelector('button[type="submit"]').focus();
}

document.getElementById("closeResult").addEventListener("click", closeResultModal);
document.getElementById("resultBack").addEventListener("click", closeResultModal);
document.getElementById("resultDone").addEventListener("click", closeResultModal);
result.querySelectorAll("[data-close-result]").forEach(el => el.addEventListener("click", closeResultModal));
document.addEventListener("keydown", event => {
  if (event.key === "Escape" && !result.classList.contains("d-none")) closeResultModal();
});
