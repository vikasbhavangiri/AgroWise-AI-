(() => {
  'use strict';

  const geocodingUrl = 'https://geocoding-api.open-meteo.com/v1/search';
  const forecastUrl = 'https://api.open-meteo.com/v1/forecast';
  const cacheTtlMs = 10 * 60 * 1000;
  const cooldownStorageKey = 'agrowise-open-meteo-retry-until';
  const cache = new Map();
  const pendingRequests = new Map();
  let cooldownUntil = 0;
  let warnedStorageUnavailable = false;

  const aliases = {
    tumakuru: ['Tumkur'],
    tumkur: ['Tumakuru'],
    bengaluru: ['Bangalore'],
    bangalore: ['Bengaluru'],
    mysuru: ['Mysore'],
    mysore: ['Mysuru']
  };

  function getCooldownUntil() {
    try {
      const stored = Number(sessionStorage.getItem(cooldownStorageKey));
      if (Number.isFinite(stored)) cooldownUntil = Math.max(cooldownUntil, stored);
    } catch (error) {
      if (!warnedStorageUnavailable) {
        console.warn('AgroWise AI could not persist the weather retry timer.', error);
        warnedStorageUnavailable = true;
      }
    }
    return cooldownUntil;
  }

  function retryAfterSeconds() {
    return Math.max(0, Math.ceil((getCooldownUntil() - Date.now()) / 1000));
  }

  function startCooldown(seconds) {
    const boundedSeconds = Math.min(Math.max(Math.ceil(seconds), 1), 900);
    cooldownUntil = Math.max(cooldownUntil, Date.now() + boundedSeconds * 1000);
    try {
      sessionStorage.setItem(cooldownStorageKey, String(cooldownUntil));
    } catch (error) {
      if (!warnedStorageUnavailable) {
        console.warn('AgroWise AI could not persist the weather retry timer.', error);
        warnedStorageUnavailable = true;
      }
    }
    return retryAfterSeconds();
  }

  async function requestJson(url) {
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 15000);
    let response;
    try {
      response = await fetch(url, {
        headers: { Accept: 'application/json' },
        signal: controller.signal
      });
    } catch (error) {
      if (error.name === 'AbortError') {
        throw new Error('The weather request timed out.');
      }
      throw error;
    } finally {
      clearTimeout(timeoutId);
    }

    const data = await response.json().catch(() => ({}));
    if (response.status === 429 || response.status === 503) {
      const retryHeader = Number(response.headers.get('Retry-After'));
      const retry = startCooldown(retryHeader > 0 ? retryHeader : 60);
      throw new Error(`The weather provider is busy. Please try again in ${retry} seconds.`);
    }
    if (!response.ok) {
      throw new Error(data.reason || data.message || `Weather request failed (${response.status}).`);
    }
    return data;
  }

  function normalize(value) {
    return String(value || '')
      .normalize('NFKD')
      .replace(/[\u0300-\u036f]/g, '')
      .trim()
      .toLocaleLowerCase('en-IN');
  }

  function rankPlace(place, query) {
    const name = normalize(place.name);
    const wanted = normalize(query);
    const feature = String(place.feature_code || '').toUpperCase();
    let score = 0;
    if (name === wanted) score += 100;
    else if (name.startsWith(wanted)) score += 40;
    else if (name.includes(wanted)) score += 20;
    if (feature.startsWith('PPL') || feature.startsWith('PPLA')) score += 10;
    return score;
  }

  async function findPlace(location) {
    const query = String(location || '').trim().replace(/\s+/g, ' ');
    const candidates = [query, ...(aliases[query.toLocaleLowerCase('en-IN')] || [])];

    for (const candidate of candidates) {
      const params = new URLSearchParams({
        name: candidate,
        count: '100',
        language: 'en',
        format: 'json',
        countryCode: 'IN'
      });
      const data = await requestJson(`${geocodingUrl}?${params}`);
      const places = (data.results || [])
        .filter(place => String(place.country_code || '').toUpperCase() === 'IN')
        .sort((left, right) => rankPlace(right, candidate) - rankPlace(left, candidate));
      if (places.length) return places[0];
    }

    throw new Error(`We couldn't find "${query}" in India. Try the nearest town or check the spelling.`);
  }

  async function loadWeather(location) {
    const place = await findPlace(location);
    const params = new URLSearchParams({
      latitude: String(place.latitude),
      longitude: String(place.longitude),
      current: 'temperature_2m,relative_humidity_2m,precipitation,weather_code,wind_speed_10m',
      daily: 'weather_code,precipitation_sum,temperature_2m_max,temperature_2m_min',
      timezone: 'auto',
      forecast_days: '3'
    });
    const forecast = await requestJson(`${forecastUrl}?${params}`);
    const current = forecast.current || {};

    return {
      place: [place.name, place.admin1, 'India'].filter(Boolean).join(', '),
      latitude: place.latitude,
      longitude: place.longitude,
      temperature: current.temperature_2m,
      humidity: current.relative_humidity_2m,
      precipitation: current.precipitation,
      weather_code: current.weather_code,
      wind_speed: current.wind_speed_10m,
      daily: forecast.daily || {}
    };
  }

  async function getWeather(location) {
    const query = String(location || '').trim().replace(/\s+/g, ' ');
    if (query.length < 2) throw new Error('Enter at least two letters of your village or city name.');

    const key = normalize(query);
    const cached = cache.get(key);
    if (cached && cached.expiresAt > Date.now()) return cached.data;
    if (cached) cache.delete(key);

    const retry = retryAfterSeconds();
    if (retry > 0) {
      throw new Error(`The weather provider is busy. Please try again in ${retry} seconds.`);
    }

    if (pendingRequests.has(key)) return pendingRequests.get(key);

    const request = loadWeather(query);
    pendingRequests.set(key, request);
    try {
      const data = await request;
      cache.set(key, { data, expiresAt: Date.now() + cacheTtlMs });
      if (cache.size > 100) cache.delete(cache.keys().next().value);
      return data;
    } finally {
      pendingRequests.delete(key);
    }
  }

  window.AgroWiseWeather = {
    getWeather,
    retryAfterSeconds
  };
})();
