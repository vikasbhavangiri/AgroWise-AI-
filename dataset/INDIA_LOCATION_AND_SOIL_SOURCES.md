# India-wide location and soil data integration

## Administrative dropdowns

The state/union-territory and district list is loaded from the Open Admin Data India administrative-divisions hierarchy:

- Repository: https://github.com/open-admin-data/india-administrative-divisions
- Data file: https://raw.githubusercontent.com/open-admin-data/india-administrative-divisions/master/data/hierarchy.json
- Dataset licence stated by the repository: CC BY 4.0
- Attribution: India Administrative Divisions Dataset, Open Admin Data.

The repository currently advertises 37 state/UT entries and 635 district entries. Administrative boundaries and district names can change, so refresh the source periodically and verify names against current government records before production use. This dataset does not contain a complete dropdown of every Indian village.

## Village/city lookup

The village/city selector searches the Open-Meteo Geocoding API and returns a dropdown of matching Indian place results. The selected result supplies latitude and longitude. The list is limited to places indexed by that geocoder; it is not a complete census village directory.

- API: https://geocoding-api.open-meteo.com/v1/search
- Documentation: https://open-meteo.com/en/docs/geocoding-api
- Location-name source attribution: GeoNames (as documented by Open-Meteo).

## Weather

Current weather and short-range forecast values are fetched from Open-Meteo using the selected coordinates. When the user requests weather, the planner also calls a new `/api/nasa-power/recent` endpoint to fetch the recent daily agroclimatology series for those exact coordinates. NASA POWER remains the project's historical agroclimatology source; its Daily Point API can be queried for any selected latitude/longitude for historical daily parameters.

- Open-Meteo: https://open-meteo.com/en/docs
- NASA POWER Daily API: https://power.larc.nasa.gov/docs/services/api/temporal/daily/

NASA POWER values are gridded/reanalysis estimates, not farm sensor readings. The existing bundled NASA POWER CSV remains the Tumakuru example dataset. For other locations, use `download_real_datasets.py` with the selected coordinates to save a separate location dataset.

## Automatic soil lookup and fallback

The application attempts a SoilGrids REST query for topsoil clay, sand and silt fractions. ISRIC currently reports that its SoilGrids REST API is temporarily paused. If the API is unavailable, the application tells the user to select the soil type manually.

Even when mapped texture fractions are returned, the application does not automatically force a broad soil label. Texture fractions alone cannot reliably distinguish local soil groups such as Black soil and Red soil. Confirm the field soil category using a field soil test or local agricultural soil map.

- SoilGrids status and alternatives: https://docs.isric.org/globaldata/soilgrids/

## Important model limitation

This location and data integration does not convert the existing synthetic demonstration model into a field-validated irrigation model. The current `/api/predict` endpoint still uses the existing demonstration ML model. NASA POWER weather data has no measured irrigation-depth labels. Scientific irrigation calculations (including FAO-56 ET0/ETc and separate paddy water-balance terms) must be implemented and validated before the result is described as a calibrated farm recommendation.
