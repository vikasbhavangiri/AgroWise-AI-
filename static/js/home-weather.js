
(() => {
  'use strict';

  // Keep all variables private to this file.
  // This prevents conflicts with other AgroWise AI JavaScript files.

  const form = document.getElementById('homeWeatherForm');
  const placeInput = document.getElementById('homePlace');
  const submitButton = document.getElementById('homeWeatherButton');
  const message = document.getElementById('homeWeatherMessage');
  const result = document.getElementById('homeWeatherResult');

  if (!form || !placeInput || !submitButton || !message || !result) {
    console.warn('AgroWise AI: Homepage weather elements were not found.');
    return;
  }

  let weatherRequestInProgress = false;
  let weatherRetryUntil = 0;

  function getHomeWeatherLanguage() {
    return document.documentElement.lang === 'kn' ? 'kn' : 'en';
  }

  const words = {
    en: {
      loading: 'Finding your location and loading live weather...',
      notFound: 'We could not find that place in India. Check the spelling or try a nearby town/city.',
      error: 'Weather service could not return data. Check your internet connection and try again.',
      retryWait: 'The weather provider is busy. Please try again in {seconds} seconds.',
      temperature: 'Temperature',
      humidity: 'Humidity',
      rain: 'Rainfall now',
      wind: 'Wind speed',
      forecast: 'Next 3 days',
      rainLabel: 'Rain',
      max: 'Max',
      min: 'Min',
      noForecast: 'Three-day forecast is currently unavailable.',
      live: 'LIVE WEATHER',
      source: 'Weather data: Open-Meteo',
      sunny: 'Clear sky',
      mainlyClear: 'Mainly clear',
      partlyCloudy: 'Partly cloudy',
      cloudy: 'Cloudy',
      fog: 'Foggy',
      drizzle: 'Drizzle',
      rainText: 'Rain',
      snow: 'Snow',
      showers: 'Rain showers',
      thunder: 'Thunderstorm',
      unknown: 'Current conditions',
      retry: 'Try another place'
    },
    kn: {
      loading: 'ಸ್ಥಳವನ್ನು ಹುಡುಕಿ ಹವಾಮಾನ ಪಡೆಯಲಾಗುತ್ತಿದೆ...',
      notFound: 'ಭಾರತದಲ್ಲಿ ಈ ಸ್ಥಳ ಕಂಡುಬಂದಿಲ್ಲ. ಹೆಸರನ್ನು ಪರಿಶೀಲಿಸಿ ಅಥವಾ ಹತ್ತಿರದ ಪಟ್ಟಣ/ನಗರವನ್ನು ಪ್ರಯತ್ನಿಸಿ.',
      error: 'ಹವಾಮಾನ ಸೇವೆಯಿಂದ ಮಾಹಿತಿ ಸಿಗಲಿಲ್ಲ. ಇಂಟರ್ನೆಟ್ ಪರಿಶೀಲಿಸಿ ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.',
      retryWait: 'ಹವಾಮಾನ ಸೇವೆ ಕಾರ್ಯನಿರತವಾಗಿದೆ. ದಯವಿಟ್ಟು {seconds} ಸೆಕೆಂಡುಗಳ ನಂತರ ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.',
      temperature: 'ತಾಪಮಾನ',
      humidity: 'ಆರ್ದ್ರತೆ',
      rain: 'ಪ್ರಸ್ತುತ ಮಳೆ',
      wind: 'ಗಾಳಿಯ ವೇಗ',
      forecast: 'ಮುಂದಿನ 3 ದಿನಗಳು',
      rainLabel: 'ಮಳೆ',
      max: 'ಗರಿಷ್ಠ',
      min: 'ಕನಿಷ್ಠ',
      noForecast: 'ಮುನ್ಸೂಚನೆ ಲಭ್ಯವಿಲ್ಲ.',
      live: 'ಪ್ರಸ್ತುತ ಹವಾಮಾನ',
      source: 'ಹವಾಮಾನ ಮಾಹಿತಿ: Open-Meteo',
      sunny: 'ಆಕಾಶ ಸ್ವಚ್ಛ',
      mainlyClear: 'ಬಹುತೇಕ ಸ್ವಚ್ಛ',
      partlyCloudy: 'ಭಾಗಶಃ ಮೋಡ',
      cloudy: 'ಮೋಡ ಕವಿದಿದೆ',
      fog: 'ಮಂಜು',
      drizzle: 'ತುಂತುರು ಮಳೆ',
      rainText: 'ಮಳೆ',
      snow: 'ಹಿಮ',
      showers: 'ಮಳೆಯ ಸುರಿಮಳೆ',
      thunder: 'ಗುಡುಗು ಸಹಿತ ಮಳೆ',
      unknown: 'ಪ್ರಸ್ತುತ ಪರಿಸ್ಥಿತಿ',
      retry: 'ಬೇರೆ ಸ್ಥಳ ಪ್ರಯತ್ನಿಸಿ'
    }
  };

  function conditionFor(code, lang) {
    const t = words[lang];

    if (code === 0) return [t.sunny, '☀️'];
    if (code === 1) return [t.mainlyClear, '🌤️'];
    if (code === 2) return [t.partlyCloudy, '⛅'];
    if (code === 3) return [t.cloudy, '☁️'];
    if ([45, 48].includes(code)) return [t.fog, '🌫️'];
    if ([51, 53, 55, 56, 57].includes(code)) return [t.drizzle, '🌦️'];
    if ([61, 63, 65, 66, 67].includes(code)) return [t.rainText, '🌧️'];
    if ([71, 73, 75, 77].includes(code)) return [t.snow, '❄️'];
    if ([80, 81, 82, 85, 86].includes(code)) return [t.showers, '🌧️'];
    if ([95, 96, 99].includes(code)) return [t.thunder, '⛈️'];

    return [t.unknown, '🌤️'];
  }

  function escapeHtml(value) {
    return String(value ?? '').replace(/[&<>"']/g, character => ({
      '&': '&amp;',
      '<': '&lt;',
      '>': '&gt;',
      '"': '&quot;',
      "'": '&#39;'
    })[character]);
  }

  function formatNumber(value, digits = 0) {
    if (value === null || value === undefined || !Number.isFinite(Number(value))) {
      return '—';
    }

    return Number(value).toFixed(digits);
  }

  function renderForecast(daily, lang) {
    const t = words[lang];
    const dates = Array.isArray(daily?.time) ? daily.time : [];

    if (dates.length === 0) {
      return `<div class="forecast-unavailable">${escapeHtml(t.noForecast)}</div>`;
    }

    const forecastCards = dates.slice(0, 3).map((date, index) => {
      const code = Number(daily.weather_code?.[index]);
      const [condition, icon] = conditionFor(
        Number.isFinite(code) ? code : -1,
        lang
      );

      const parsedDate = new Date(`${date}T00:00:00`);

      const dayName = Number.isNaN(parsedDate.getTime())
        ? date
        : parsedDate.toLocaleDateString(
            lang === 'kn' ? 'kn-IN' : 'en-IN',
            { weekday: 'short', day: 'numeric', month: 'short' }
          );

      return `
        <article class="forecast-day">
          <b>${escapeHtml(dayName)}</b>
          <span class="forecast-icon">${icon}</span>
          <small>${escapeHtml(condition)}</small>
          <strong>
            ${formatNumber(daily.temperature_2m_max?.[index])}° /
            ${formatNumber(daily.temperature_2m_min?.[index])}°
          </strong>
          <span>💧 ${formatNumber(daily.precipitation_sum?.[index], 1)} mm</span>
        </article>
      `;
    }).join('');

    return forecastCards;
  }

  function renderWeather(data) {
    const lang = getHomeWeatherLanguage();
    const t = words[lang];

    const weatherCode = Number(data.weather_code);
    const [condition, icon] = conditionFor(weatherCode, lang);

    const daily = data.daily || {};
    const forecast = renderForecast(daily, lang);

    const latitude = formatNumber(data.latitude, 3);
    const longitude = formatNumber(data.longitude, 3);

    result.innerHTML = `
      <div class="weather-result-head">
        <div>
          <span class="eyebrow">${t.live}</span>
          <h2>📍 ${escapeHtml(data.place || placeInput.value.trim())}</h2>
        </div>
        <span class="weather-live">● ${t.live}</span>
      </div>

      <div class="weather-current">
        <div class="weather-current-icon">${icon}</div>
        <div>
          <div class="weather-condition">${escapeHtml(condition)}</div>
          <div class="weather-temperature">
            ${formatNumber(data.temperature, 1)}<span>°C</span>
          </div>
        </div>
      </div>

      <div class="weather-metrics">
        <div class="weather-metric">
          <span>💧</span>
          <small>${t.humidity}</small>
          <strong>${formatNumber(data.humidity)}%</strong>
        </div>

        <div class="weather-metric">
          <span>🌧️</span>
          <small>${t.rain}</small>
          <strong>${formatNumber(data.precipitation, 1)} mm</strong>
        </div>

        <div class="weather-metric">
          <span>💨</span>
          <small>${t.wind}</small>
          <strong>${formatNumber(data.wind_speed, 1)} km/h</strong>
        </div>
      </div>

      <h3 class="forecast-title">${t.forecast}</h3>
      <div class="forecast-list">${forecast}</div>

      <p class="weather-source">
        ${t.source} · ${latitude}, ${longitude}
      </p>
    `;
  }

  form.addEventListener('submit', async event => {
    event.preventDefault();
    if (weatherRequestInProgress) return;

    const place = placeInput.value.trim();
    const lang = getHomeWeatherLanguage();
    const t = words[lang];

    const retrySeconds = Math.ceil((weatherRetryUntil - Date.now()) / 1000);
    if (retrySeconds > 0) {
      message.textContent = t.retryWait.replace('{seconds}', retrySeconds);
      return;
    }

    if (place.length < 2) {
      message.textContent = lang === 'kn'
        ? 'ಕನಿಷ್ಠ 2 ಅಕ್ಷರಗಳನ್ನು ನಮೂದಿಸಿ.'
        : 'Please enter at least 2 characters.';
      return;
    }

    weatherRequestInProgress = true;
    submitButton.disabled = true;
    submitButton.textContent = lang === 'kn'
      ? 'ಹುಡುಕಲಾಗುತ್ತಿದೆ...'
      : 'Loading weather...';

    message.textContent = t.loading;

    result.innerHTML = `
      <div class="weather-placeholder">
        <div class="weather-placeholder-icon weather-loading">⟳</div>
        <h3>${escapeHtml(t.loading)}</h3>
        <p>${escapeHtml(place)}</p>
      </div>
    `;

    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 30000);

    try {
      const response = await fetch(
        `/api/weather?location=${encodeURIComponent(place)}`,
        {
          headers: { Accept: 'application/json' },
          signal: controller.signal
        }
      );

      const data = await response.json().catch(() => ({}));

      if (!response.ok) {
        if (response.status === 503) {
          const retryAfter = Number(response.headers.get('Retry-After'));
          weatherRetryUntil = Date.now() + (retryAfter > 0 ? retryAfter : 60) * 1000;
        }
        const detail = data.error || `Weather request failed (${response.status}).`;

        if (/couldn't find|not found|no matching/i.test(detail)) {
          throw new Error('PLACE_NOT_FOUND');
        }

        throw new Error(detail);
      }

      if (data.temperature === null || data.temperature === undefined) {
        throw new Error('Weather API returned incomplete current conditions.');
      }

      // Display current weather even if the forecast is unavailable.
      message.textContent = '';
      renderWeather(data);

    } catch (error) {
      const notFound = error.message === 'PLACE_NOT_FOUND';

      const detail = error.name === 'AbortError'
        ? 'The weather request timed out after 30 seconds.'
        : (error.message || 'Network request failed.');

      const userMessage = notFound
        ? t.notFound
        : `${t.error} Details: ${detail}`;

      message.textContent = userMessage;

      result.innerHTML = `
        <div class="weather-error-card">
          <div class="weather-placeholder-icon">
            ${notFound ? '📍' : '🌦️'}
          </div>
          <h3>${notFound ? t.retry : 'Weather could not be loaded'}</h3>
          <p>${escapeHtml(userMessage)}</p>
          <small>
            Check internet access to Open-Meteo weather and geocoding services.
          </small>
        </div>
      `;

      console.error('AgroWise AI weather error:', error);

    } finally {
      clearTimeout(timeoutId);
      weatherRequestInProgress = false;

      submitButton.disabled = false;
      submitButton.textContent = lang === 'kn'
        ? 'ಹವಾಮಾನ ನೋಡಿ'
        : 'Get Weather';
    }
  });

  document.addEventListener('languagechange', () => {
    const lang = getHomeWeatherLanguage();

    if (lang === 'kn' && placeInput.dataset.placeholderKn) {
      placeInput.placeholder = placeInput.dataset.placeholderKn;
    } else if (placeInput.dataset.placeholderEn) {
      placeInput.placeholder = placeInput.dataset.placeholderEn;
    }
  });

})();
