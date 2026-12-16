# StormRoute

StormRoute is a full-stack weather-aware truck route planning and safety
intelligence demo. It accepts a trip plan, retrieves alternative driving
routes, estimates checkpoint arrival times, evaluates weather risks, and
compares eligible routes.

## Features

- Trip form with origin, destination, departure time, load weight, and
  configurable 10-, 25-, or 50-mile checkpoint spacing.
- Up to three alternative route paths requested from GraphHopper.
- Checkpoint coordinates interpolated along returned route geometry and ETAs
  estimated from route instruction timings.
- Hourly weather matched to checkpoint ETAs, plus a 49-slot forecast indexed
  from hour 0 through hour 48.
- Wind, rain, and snowfall risk calculations adjusted for truck load.
- Route risk summaries and deterministic route ranking.
- Leaflet route map with route polylines, endpoint markers, and
  risk-colored checkpoint markers.

## Technology and architecture

- **Frontend:** React 19, Vite 8, React Router, Axios, React-Leaflet, Leaflet.
- **Backend:** Django 6.1, Django REST Framework, SQLite.
- **Providers:** GraphHopper geocoding and routing, and
  Open-Meteo hourly weather.

The React app sends trip analysis requests to the Django REST API. The
`trips` view coordinates geocoding, routing, checkpoint/ETA generation,
weather retrieval, risk scoring, recommendations, and the final response.
Provider calls are isolated in the `routing` and `weather` service modules.

## Project structure

```text
StormRoute/
├── backend/
│   ├── config/                 Django settings and URL configuration
│   ├── recommendations/        Route risk summaries and ranking
│   ├── risk_engine/            Weather and load risk thresholds
│   ├── routing/                Geocoding, routing, checkpoints, and ETAs
│   ├── trips/                  Trip API, serializer, and orchestration tests
│   ├── weather/                Current ETA weather and 48-hour forecasts
│   ├── .env.example            Placeholder backend configuration
│   └── requirements.txt        Pinned backend runtime dependencies
└── frontend/
    ├── src/
    │   ├── components/         Interactive route map
    │   ├── services/           Axios API client
    │   └── App.jsx             Planner and analysis screens
    ├── .env.example            Placeholder frontend configuration
    ├── package.json
    └── package-lock.json
```

## API endpoints

- `GET /api/health/` — backend health response.
- `POST /api/trips/analyze/` — validate and analyze a trip.
- `GET /api/routing/geocode/?q=<location>` — geocode a location.
- `POST /api/routing/routes/` — request alternative routes.

The trip analysis request accepts `origin`, `destination`,
`departure_datetime`, `load_weight`, and `checkpoint_interval`. The frontend
uses the existing JSON response fields for route data, weather status,
forecast status, and recommendations.

## Weather, risk, and recommendation rules

Weather measurements are requested in mph and inches. The provider returns
snowfall in inches when `precipitation_unit=inch`; StormRoute preserves that
unit rather than converting it a second time. ETA weather is selected from
the nearest hourly entry, provided it is within 30 minutes of the estimated
arrival time. Missing or invalid measurements make weather unavailable; they
are not treated as safe conditions.

Risk thresholds (rain and snow boundary values are assigned to the higher
category when the next category begins):

| Measure | Low | Moderate | High | Severe | No Travel |
| --- | --- | --- | --- | --- | --- |
| Wind | `<25 mph` | `25–<35 mph` | `35–<45 mph` | `45–<55 mph` | `>=55 mph` |
| Rain | `<0.10 in/hr` | `0.10–<0.25` | `0.25–<0.50` | `0.50–1.00` | `>1.00` |
| Snow | `<0.5 in/hr` | `0.5–<1.0` | `1.0–<2.0` | `2.0–3.0` | `>3.0` |

Load adjustments:

- Wind at or above 55 mph is No Travel for every load.
- Wind from 45 mph to below 55 mph is No Travel when load exceeds 30,000 lb.
- Wind from 35 mph to below 45 mph is Severe when load exceeds 40,000 lb.

Checkpoint risk miles are weighted across the full route using neighboring
checkpoint midpoints. Routes with any No Travel miles are ineligible. Safe
routes are ranked by:

1. Fewest Severe miles.
2. Fewest High miles.
3. Lowest average risk.
4. Shortest travel time.

Stable sorting preserves the provider order when all four criteria tie. If no
route is eligible, the API reports that no safe route is available.

## Setup

Tested with Python 3.13 and the versions pinned in
[`backend/requirements.txt`](backend/requirements.txt). Install Python and
Node.js/npm before starting.

### Backend (PowerShell)

```powershell
cd backend
py -3.13 -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `backend/.env` and replace the provider-key placeholders with your own
credentials. Do not commit `.env`. The current geocoding and routing
integrations require their configured API keys; Open-Meteo does not require
one for this project.

Run database setup and start the API:

```powershell
python manage.py migrate
python manage.py check
python manage.py runserver
```

The API listens at `http://127.0.0.1:8000/` by default.

### Frontend (second terminal)

```powershell
cd frontend
npm ci
Copy-Item .env.example .env.local
npm run dev
```

The Vite app uses `VITE_API_BASE_URL` from `frontend/.env.local`; the default
is `http://127.0.0.1:8000/api/`.

## Environment variables

Backend variables are loaded from `backend/.env`:

| Variable | Purpose |
| --- | --- |
| `DJANGO_SECRET_KEY` | Django signing key; required when `DJANGO_DEBUG=False`. |
| `DJANGO_DEBUG` | Local development defaults to `True`; set to `False` outside local development. |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated allowed host names. |
| `DJANGO_CORS_ALLOWED_ORIGINS` | Comma-separated trusted frontend origins. |
| `GRAPHHOPPER_API_KEY` | GraphHopper geocoding and route-service credential. |
| `DJANGO_SECURE_SSL_REDIRECT` | Set appropriately when serving behind HTTPS. |
| `DJANGO_SESSION_COOKIE_SECURE` | Enable secure-only session cookies on HTTPS. |
| `DJANGO_CSRF_COOKIE_SECURE` | Enable secure-only CSRF cookies on HTTPS. |
| `DJANGO_SECURE_HSTS_SECONDS` | Opt into HSTS only after confirming HTTPS works. |
| `DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS` | Enable only if every subdomain supports HTTPS. |
| `DJANGO_SECURE_HSTS_PRELOAD` | Enable only after reviewing HSTS preload requirements. |

The example file contains placeholder values only. Generate a unique secret
for any non-debug environment; never copy a provider key into frontend
variables or source files. `VITE_API_BASE_URL` is a public API base URL, not a
secret. In local debug mode only, Django generates an ephemeral key if
`DJANGO_SECRET_KEY` is not set; local sessions may be invalidated when the
backend restarts. The existing `MAPBOX_ACCESS_TOKEN` setting is not used by
the current source code.

For a production deployment, also configure the actual host names, HTTPS
termination/proxy behavior, trusted origins, and HSTS policy for the hosting
environment. `DJANGO_DEBUG=False` requires `DJANGO_SECRET_KEY`; do not deploy
without a unique production secret.

## Testing and quality checks

Run backend tests and checks:

```powershell
cd backend
python manage.py test
python manage.py check
```

Provider interactions in the automated tests are mocked; tests do not spend
provider quota or require API keys. Run frontend checks:

```powershell
cd frontend
npm run lint
npm run build
```

Live provider verification is separate from the mocked suite. Geocoding and
GraphHopper requests require personal credentials and should be tested only
by the developer with their own keys.

## Known limitations

- **Routing is not truck-specific.** The current GraphHopper request uses the
  `car` profile and does not apply truck height, weight, axle, or hazardous
  material restrictions. Route safety scoring does not change the routing
  profile.
- The 48-hour panel currently colors checkpoint markers according to the
  selected forecast hour. It does **not** render a continuous weather/risk
  heatmap surface. A small future enhancement could overlay an interpolated
  Leaflet heat layer while retaining the current markers, slider, and route
  behavior.
- GraphHopper is asked for up to three alternatives; provider availability
  and route diversity determine how many are actually returned.
- API endpoints are unauthenticated and have no application-level throttling.
  Add authentication/rate limiting before exposing the service publicly.
- Forecast availability is limited by the provider's forecast horizon and
  data coverage.
- The SQLite database is for local development; production deployment should
  use a managed database and deployment-specific settings.
