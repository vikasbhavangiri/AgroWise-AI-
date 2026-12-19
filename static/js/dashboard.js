const waterStatusPanel = document.getElementById("waterStatusPanel");
const dashboardTranslations = {
  en: {
    loading: "Loading local forecast…",
    unavailable: "Forecast unavailable. Try again later.",
    temperature: "High",
    rain: "Rain",
    current: "Current",
    precipitation: "precipitation",
    heatWarning: "Heat warning: forecast high is at least 35 °C.",
    rainWarning: "Rain expected: consider checking the forecast before irrigation.",
    noWarnings: "No heat or heavy-rain alert in this short forecast.",
    rainTitle: "Rain forecast — don't irrigate today",
    noRainWaitTitle: "No rain forecast — check soil moisture",
    noRainCheckTitle: "No rain forecast — check soil before watering",
    noRainIrrigateTitle: "No rain forecast — irrigate today",
    rainAdvice: "{rain} mm of rain is forecast today. Do not irrigate today; recheck soil moisture tomorrow.",
    noRainWaitAdvice: "No rain is forecast today, but the model estimates little immediate water demand. Do not irrigate yet; recheck soil moisture.",
    noRainCheckAdvice: "No rain is forecast today. Check soil moisture; if the field is dry, apply about {litres} L today.",
    noRainIrrigateAdvice: "No rain is forecast today. Irrigate about {litres} L today, after checking field conditions.",
    scheduleRain: "Do not irrigate; recheck moisture tomorrow.",
    scheduleWait: "No irrigation; recheck soil moisture.",
    scheduleCheck: "Check soil; if dry, apply about {litres} L.",
    scheduleIrrigate: "Irrigate about {litres} L today.",
  },
  kn: {
    loading: "ಸ್ಥಳೀಯ ಮುನ್ಸೂಚನೆ ಲೋಡ್ ಆಗುತ್ತಿದೆ…",
    unavailable: "ಮುನ್ಸೂಚನೆ ಲಭ್ಯವಿಲ್ಲ. ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.",
    temperature: "ಗರಿಷ್ಠ",
    rain: "ಮಳೆ",
    current: "ಪ್ರಸ್ತುತ",
    precipitation: "ಮಳೆ",
    heatWarning: "ಬಿಸಿಲಿನ ಎಚ್ಚರಿಕೆ: ಮುನ್ಸೂಚಿತ ಗರಿಷ್ಠ ತಾಪಮಾನ ಕನಿಷ್ಠ 35 °C.",
    rainWarning: "ಮಳೆ ನಿರೀಕ್ಷೆ: ನೀರಾವರಿಗೂ ಮೊದಲು ಮುನ್ಸೂಚನೆ ಪರಿಶೀಲಿಸಿ.",
    noWarnings: "ಈ ಅಲ್ಪಾವಧಿ ಮುನ್ಸೂಚನೆಯಲ್ಲಿ ಬಿಸಿಲು ಅಥವಾ ಭಾರಿ ಮಳೆಯ ಎಚ್ಚರಿಕೆ ಇಲ್ಲ.",
    rainTitle: "ಮಳೆ ಮುನ್ಸೂಚನೆ — ಇಂದು ನೀರಾವರಿ ಮಾಡಬೇಡಿ",
    noRainWaitTitle: "ಮಳೆ ಇಲ್ಲ — ಮಣ್ಣಿನ ತೇವಾಂಶ ಪರಿಶೀಲಿಸಿ",
    noRainCheckTitle: "ಮಳೆ ಇಲ್ಲ — ನೀರುಣಿಸುವ ಮೊದಲು ಮಣ್ಣನ್ನು ಪರಿಶೀಲಿಸಿ",
    noRainIrrigateTitle: "ಮಳೆ ಇಲ್ಲ — ಇಂದು ನೀರಾವರಿ ಮಾಡಿ",
    rainAdvice: "ಇಂದು {rain} mm ಮಳೆ ನಿರೀಕ್ಷಿಸಲಾಗಿದೆ. ಇಂದು ನೀರಾವರಿ ಮಾಡಬೇಡಿ; ನಾಳೆ ಮಣ್ಣಿನ ತೇವಾಂಶವನ್ನು ಮತ್ತೆ ಪರಿಶೀಲಿಸಿ.",
    noRainWaitAdvice: "ಇಂದು ಮಳೆ ನಿರೀಕ್ಷೆಯಿಲ್ಲ; ಆದರೂ ಮಾದರಿಯು ತಕ್ಷಣದ ನೀರಿನ ಅಗತ್ಯ ಕಡಿಮೆ ಎಂದು ಸೂಚಿಸುತ್ತದೆ. ಈಗ ನೀರುಣಿಸದೆ ಮಣ್ಣಿನ ತೇವಾಂಶವನ್ನು ಮತ್ತೆ ಪರಿಶೀಲಿಸಿ.",
    noRainCheckAdvice: "ಇಂದು ಮಳೆ ನಿರೀಕ್ಷೆಯಿಲ್ಲ. ಮಣ್ಣಿನ ತೇವಾಂಶ ಪರಿಶೀಲಿಸಿ; ಹೊಲ ಒಣಗಿದ್ದರೆ ಇಂದು ಸುಮಾರು {litres} L ನೀರುಣಿಸಿ.",
    noRainIrrigateAdvice: "ಇಂದು ಮಳೆ ನಿರೀಕ್ಷೆಯಿಲ್ಲ. ಹೊಲದ ಸ್ಥಿತಿಯನ್ನು ಪರಿಶೀಲಿಸಿದ ನಂತರ ಇಂದು ಸುಮಾರು {litres} L ನೀರುಣಿಸಿ.",
    scheduleRain: "ನೀರಾವರಿ ಮಾಡಬೇಡಿ; ನಾಳೆ ತೇವಾಂಶ ಪರಿಶೀಲಿಸಿ.",
    scheduleWait: "ನೀರಾವರಿ ಬೇಡ; ಮಣ್ಣಿನ ತೇವಾಂಶ ಮತ್ತೆ ಪರಿಶೀಲಿಸಿ.",
    scheduleCheck: "ಮಣ್ಣು ಒಣಗಿದ್ದರೆ ಸುಮಾರು {litres} L ನೀರುಣಿಸಿ.",
    scheduleIrrigate: "ಇಂದು ಸುಮಾರು {litres} L ನೀರುಣಿಸಿ.",
  }
};

function dashboardLanguage() {
  return document.documentElement.lang === "kn" ? "kn" : "en";
}

let latestTodayRain = null;

function applyTodayGuidance(rainMm) {
  const panel = document.getElementById("waterStatusPanel");
  if (!panel) return;
  const copy = dashboardTranslations[dashboardLanguage()];
  const depth = Number(panel.dataset.depth);
  const litres = Number(panel.dataset.litres).toLocaleString(
    dashboardLanguage() === "kn" ? "kn-IN" : "en"
  );
  const title = document.getElementById("waterStatusTitle");
  const advice = document.getElementById("waterStatusAdvice");
  const schedule = document.getElementById("todayScheduleAction");
  let titleText;
  let adviceText;
  let scheduleText;
  if (rainMm > 0) {
    titleText = copy.rainTitle;
    adviceText = copy.rainAdvice.replace("{rain}", rainMm.toLocaleString(dashboardLanguage() === "kn" ? "kn-IN" : "en"));
    scheduleText = copy.scheduleRain;
    title.className = "status-title status-wait";
    latestTodayRain = rainMm;
  } else if (depth < 1) {
    titleText = copy.noRainWaitTitle;
    adviceText = copy.noRainWaitAdvice;
    scheduleText = copy.scheduleWait;
    title.className = "status-title status-wait";
    latestTodayRain = 0;
  } else if (depth < 4) {
    titleText = copy.noRainCheckTitle;
    adviceText = copy.noRainCheckAdvice.replace("{litres}", litres);
    scheduleText = copy.scheduleCheck.replace("{litres}", litres);
    title.className = "status-title status-light";
    latestTodayRain = 0;
  } else {
    titleText = copy.noRainIrrigateTitle;
    adviceText = copy.noRainIrrigateAdvice.replace("{litres}", litres);
    scheduleText = copy.scheduleIrrigate.replace("{litres}", litres);
    title.className = "status-title status-irrigate";
    latestTodayRain = 0;
  }
  title.textContent = titleText;
  advice.textContent = adviceText;
  if (schedule) schedule.textContent = scheduleText;
}
if (waterStatusPanel) {
  const location = waterStatusPanel.dataset.location;
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), 30000);
  fetch(`/api/weather?location=${encodeURIComponent(location)}`, {signal: controller.signal, headers: {"Accept": "application/json"}})
    .then(async (response) => {
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.error || `Weather request failed (${response.status}).`);
      const todayRain = data.daily?.precipitation_sum?.[0];
      if (todayRain !== null && todayRain !== undefined && Number.isFinite(Number(todayRain))) {
        applyTodayGuidance(Number(todayRain));
      }
    })
    .catch((error) => {
      console.error("AgroWise AI dashboard weather error:", error);
    })
    .finally(() => clearTimeout(timeoutId));
}

document.addEventListener("languagechange", () => {
  if (latestTodayRain !== null) applyTodayGuidance(latestTodayRain);
});
