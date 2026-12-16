# 🌩️ StormRoute – Weather-Aware Truck Routing & Safety Intelligence Platform

**Smarter Routes. Safer Deliveries.**

StormRoute is a weather-aware route planning and safety intelligence platform designed to help truck drivers identify safer routes by considering weather conditions, truck load weight and estimated travel time.

The application generates three alternative routes between a selected origin and destination, evaluates weather conditions along each route, calculates checkpoint-level risk, and recommends the most suitable route.

It also provides a 48-hour weather forecast and an interactive weather risk heatmap to help users understand changing conditions throughout their journey.

---

## 📌 Table of Contents

- [Project Overview](#-project-overview)
- [Key Features](#-key-features)
- [How It Works](#-how-it-works)
- [Technology Stack](#-technology-stack)
- [System Architecture](#-system-architecture)
- [Project Structure](#-project-structure)
- [Getting Started](#-getting-started)
- [Environment Configuration](#-environment-configuration)
- [Weather Risk Calculation](#-weather-risk-calculation)
- [Truck Load-Based Risk Rules](#-truck-load-based-risk-rules)
- [Route Recommendation Algorithm](#-route-recommendation-algorithm)
- [API Endpoints](#-api-endpoints)
- [Testing](#-testing)
- [Limitations](#-limitations)
- [Future Enhancements](#-future-enhancements)

---

## 🚀 Project Overview

Choosing a route based only on distance or travel time may expose truck drivers to hazardous weather conditions.

StormRoute addresses this problem by combining route information with weather forecasts and load-based risk evaluation.

Users can enter:

- Origin
- Destination
- Departure date and time
- Truck load weight
- Checkpoint interval

The application then:

1. Generates three alternative routes.
2. Creates checkpoints along each route.
3. Estimates arrival time at each checkpoint.
4. Retrieves weather information corresponding to checkpoint arrival times.
5. Calculates weather-related risk levels.
6. Evaluates route safety using truck load weight.
7. Compares route risk and travel time.
8. Recommends the safest eligible route.

---

## ✨ Key Features

### 1. Multiple Route Alternatives

- Generates up to three alternative routes.
- Displays route distance and estimated travel duration.
- Visualizes routes using an interactive map.
- Highlights the recommended route.

### 2. Weather-Aware Checkpoint Analysis

- Generates checkpoints at configurable intervals.
- Supports 10-mile, 25-mile and 50-mile checkpoint intervals.
- Estimates arrival time at each checkpoint.
- Retrieves weather conditions based on estimated arrival time.
- Evaluates wind speed, rainfall and snowfall.

### 3. Weather Risk Classification

Each checkpoint receives a risk classification:

- Low
- Moderate
- High
- Severe
- No Travel

Risk levels are calculated using defined weather thresholds and truck load conditions.

### 4. Truck Load-Based Risk Assessment

Truck load weight is considered when evaluating wind-related risks.

The application applies additional restrictions for heavily loaded trucks under specified wind conditions.

### 5. Route Recommendation

Routes are compared using the following priority order:

1. Lowest Severe-risk miles.
2. Lowest High-risk miles.
3. Lowest average risk score.
4. Shortest estimated travel time.

Routes containing No Travel conditions are excluded from recommendation.

### 6. Interactive Weather Risk Heatmap

- Displays a continuous heatmap along the route corridor.
- Uses checkpoint weather risk data for the selected forecast hour.
- Represents different risk levels using a colour gradient.
- Provides a Show/Hide Heatmap control.
- Updates when the forecast hour changes.

The heatmap visualizes risk using checkpoint data and spatial interpolation.

### 7. 48-Hour Weather Forecast

- Retrieves weather forecasts for the next 48 hours.
- Provides an interactive forecast slider.
- Updates checkpoint risk information based on the selected forecast hour.
- Helps users understand how weather conditions may change during the journey.

### 8. Interactive Map

- Displays alternative routes.
- Highlights the recommended route.
- Shows checkpoint locations.
- Provides checkpoint information through map markers and popups.
- Displays the weather risk heatmap.

---

## ⚙️ How It Works

StormRoute follows a sequential processing workflow.

**Step 1 – User Input**

The user enters the origin, destination, departure date and time, and truck load weight.

**Step 2 – Geocoding**

OpenRouteService converts the entered locations into geographical coordinates.

**Step 3 – Route Generation**

GraphHopper generates up to three alternative routes.

**Step 4 – Checkpoint Generation**

The backend generates checkpoints along each route according to the selected distance interval.

**Step 5 – Arrival Time Estimation**

Estimated arrival times are calculated for individual checkpoints using route distance and available route instruction timing information.

**Step 6 – Weather Retrieval**

Open-Meteo provides weather forecasts corresponding to checkpoint locations and estimated arrival times.

**Step 7 – Risk Calculation**

The backend evaluates weather conditions and truck load weight to determine checkpoint risk levels.

**Step 8 – Route Evaluation**

Each route is evaluated using its risk distribution, average risk score and estimated travel time.

**Step 9 – Route Recommendation**

The recommendation engine selects the safest eligible route using the defined priority order.

**Step 10 – Visualization**

The React frontend displays route alternatives, checkpoint information, risk summaries, forecast information and the interactive heatmap.

---

## 🛠️ Technology Stack

### Frontend

- React.js
- Vite
- JavaScript
- HTML5
- CSS3
- Axios
- React Leaflet
- Leaflet
- leaflet.heat

### Backend

- Python
- Django
- Django REST Framework
- Requests
- python-dotenv

### External APIs

| Service | Purpose |
|---|---|
| OpenRouteService | Location geocoding |
| GraphHopper | Alternative route generation |
| Open-Meteo | Weather forecast data |
| OpenStreetMap | Map tiles and geographical visualization |

### Development Tools

- Visual Studio Code
- Git
- GitHub
- npm
- Python Virtual Environment

---

## 🏗️ System Architecture

StormRoute uses a React frontend and Django REST API backend.

```text
                 USER
                  |
                  v
          REACT FRONTEND
             (Vite)
                  |
                  v
           DJANGO REST API
                  |
       +----------+----------+
       |          |          |
       v          v          v
   Geocoding   Routing    Weather
       |          |          |
       v          v          v
 OpenRouteService GraphHopper Open-Meteo
       |          |          |
       +----------+----------+
                  |
                  v
           CHECKPOINT ENGINE
                  |
                  v
             RISK ENGINE
                  |
                  v
        RECOMMENDATION ENGINE
                  |
                  v
          JSON API RESPONSE
                  |
                  v
          REACT FRONTEND
                  |
                  v
       INTERACTIVE MAP AND
         WEATHER HEATMAP
```

---

## 📁 Project Structure

```text
StormRoute/
│
├── backend/
│   ├── config/
│   │   ├── settings.py
│   │   ├── urls.py
│   │   └── ...
│   │
│   ├── routing/
│   │   ├── services.py
│   │   ├── checkpoint_service.py
│   │   └── ...
│   │
│   ├── weather/
│   │   ├── services.py
│   │   └── ...
│   │
│   ├── risk_engine/
│   │   └── services.py
│   │
│   ├── recommendations/
│   │   └── services.py
│   │
│   ├── trips/
│   │   ├── views.py
│   │   ├── serializers.py
│   │   └── ...
│   │
│   ├── manage.py
│   ├── requirements.txt
│   └── .env.example
│
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   └── RouteMap.jsx
│   │   │
│   │   ├── services/
│   │   │   └── api.js
│   │   │
│   │   ├── App.jsx
│   │   ├── App.css
│   │   └── index.css
│   │
│   ├── package.json
│   ├── package-lock.json
│   └── .env.example
│
├── .gitignore
└── README.md
```

---

## 💻 Getting Started

Follow these instructions to run StormRoute locally.

### Prerequisites

Install the following:

- Python 3.10 or later
- Node.js and npm
- Git
- Visual Studio Code (recommended)

### 1. Clone the Repository

```bash
git clone <YOUR_GITHUB_REPOSITORY_URL>
```

Navigate into the project:

```bash
cd StormRoute
```

### 2. Backend Setup

Navigate to the backend directory:

```bash
cd backend
```

Create a virtual environment:

```bash
python -m venv venv
```

Activate the virtual environment on Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Create a `.env` file using `.env.example` as a reference.

Configure the required environment variables.

Apply database migrations:

```bash
python manage.py migrate
```

Start the Django development server:

```bash
python manage.py runserver
```

The backend will be available at:

```text
http://127.0.0.1:8000/
```

Backend health check:

```text
http://127.0.0.1:8000/api/health/
```

### 3. Frontend Setup

Open another terminal and navigate to the frontend directory:

```bash
cd StormRoute/frontend
```

Install the locked dependencies:

```bash
npm ci
```

Create a `.env.local` file if the backend API is not running at its default local address.

Configure the frontend API base URL according to the frontend environment configuration.

Start the development server:

```bash
npm run dev
```

The frontend will be available at:

```text
http://localhost:5173/
```

### 4. Run the Application

Ensure both servers are running:

| Component | Local URL |
|---|---|
| React Frontend | http://localhost:5173/ |
| Django Backend | http://127.0.0.1:8000/ |
| Backend Health Check | http://127.0.0.1:8000/api/health/ |

Open the frontend in your browser and start analyzing a trip.

---

## 🔐 Environment Configuration

StormRoute uses environment variables to configure API credentials and application settings.

Never commit actual API keys, passwords or secret values to GitHub.

### Backend

Create `backend/.env` using `backend/.env.example`.

Configure the variables required by your backend implementation, including:

```env
# OpenRouteService is not used by the current source.
GRAPHHOPPER_API_KEY=replace-with-your-graphhopper-key

DJANGO_SECRET_KEY=replace-with-a-long-random-secret-key
DJANGO_DEBUG=True
```

Configure any additional database, allowed-host and CORS variables required by the backend settings.

### Frontend

Create `frontend/.env.local` if a custom backend address is required.

```env
VITE_API_BASE_URL=http://127.0.0.1:8000/api/
```

Use the correct variable names and values specified in the corresponding `.env.example` files and application configuration.

**Security Note:** Frontend environment variables prefixed with `VITE_` are exposed to the browser. Never place secret API credentials in frontend environment files.

---

## 🌦️ Weather Risk Calculation

StormRoute classifies weather conditions using the following thresholds.

### Wind Risk

| Wind Speed | Risk Level |
|---|---|
| Below 25 mph | Low |
| 25–34 mph | Moderate |
| 35–44 mph | High |
| 45–54 mph | Severe |
| 55 mph or above | No Travel |

### Rainfall Risk

| Rainfall Rate | Risk Level |
|---|---|
| Below 0.10 in/hr | Low |
| 0.10–0.25 in/hr | Moderate |
| 0.25–0.50 in/hr | High |
| 0.50–1.00 in/hr | Severe |
| Above 1.00 in/hr | No Travel |

### Snowfall Risk

| Snowfall Rate | Risk Level |
|---|---|
| Below 0.5 in/hr | Low |
| 0.5–1.0 in/hr | Moderate |
| 1.0–2.0 in/hr | High |
| 2.0–3.0 in/hr | Severe |
| Above 3.0 in/hr | No Travel |

The backend evaluates the applicable weather risk conditions at each checkpoint.

---

## 🚚 Truck Load-Based Risk Rules

Truck load weight is considered when evaluating wind-related risks.

The following additional rules apply:

| Wind Speed | Truck Load | Risk Rule |
|---|---|---|
| 55 mph or above | Any load | No Travel |
| 45–54 mph | Above 30,000 lbs | No Travel |
| 35–44 mph | Above 40,000 lbs | Severe |

These rules provide additional safety considerations for heavier truck loads.

---

## 🧠 Route Recommendation Algorithm

StormRoute does not recommend a route based only on the shortest distance or travel time.

Instead, it uses a safety-first comparison strategy.

### Recommendation Priority

Routes are evaluated in the following order:

**1. Severe-Risk Miles**

The route with fewer Severe-risk miles receives higher priority.

**2. High-Risk Miles**

If routes have equal Severe-risk miles, the route with fewer High-risk miles is preferred.

**3. Average Risk Score**

If the previous values are equal, the route with the lowest average risk score is preferred.

Risk scores:

| Risk Level | Score |
|---|---:|
| Low | 1 |
| Moderate | 2 |
| High | 3 |
| Severe | 4 |
| No Travel | 5 |

**4. Travel Time**

If all risk metrics are equal, the route with the shortest estimated travel time is selected.

### No Travel Handling

- Routes containing No Travel conditions are considered ineligible.
- Ineligible routes are excluded from the recommendation.
- If every available route is unsafe, the application reports that no safe route is available.

This ensures that travel time does not override critical safety conditions.

---

## 🔌 API Endpoints

The Django backend exposes REST API endpoints for health monitoring and trip analysis.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health/` | Check backend availability |
| POST | `/api/trips/analyze/` | Analyze a trip and retrieve route results |

The trip analysis endpoint processes the submitted trip information and returns route alternatives, checkpoint weather, risk assessments, forecast information and recommendation results.

---

## 🧪 Testing

StormRoute includes backend and frontend validation.

### Backend Testing

Run backend tests:

```bash
python manage.py test
```

Check Django configuration:

```bash
python manage.py check
```

Check Python syntax where required:

```bash
python -m py_compile routing/services.py
```

### Frontend Testing

Run lint checks:

```bash
npm run lint
```

Create a production build:

```bash
npm run build
```

Check installed dependencies:

```bash
npm ls --depth=0
```

### Live Integration Testing

The application was tested with a Coimbatore-to-Chennai trip.

The test successfully demonstrated:

- Three alternative routes.
- Checkpoint weather retrieval.
- 48-hour weather forecast retrieval.
- Checkpoint risk classification.
- Route risk summaries.
- Safety-based route recommendation.
- Interactive route visualization.

The recommended route was selected correctly when the available routes tied on the risk metrics and one route had a shorter travel time.

---

## ⚠️ Limitations

- GraphHopper's configured `car` routing profile is used for route generation. It is not a truck-specific routing profile.
- Therefore, truck-specific restrictions such as vehicle height, weight, bridge clearance and road restrictions are not independently validated.
- Weather information is retrieved at generated checkpoints rather than measured continuously at every geographical point.
- The heatmap interpolates checkpoint risk values to visualize the route corridor. It should be interpreted as a visualization of checkpoint-based risk, not independent weather measurements at every map location.
- Weather forecasts depend on the availability and accuracy of the external weather service.
- API availability, rate limits and network connectivity can affect trip analysis.

StormRoute is a decision-support prototype and should not replace official road restrictions, professional driver judgment or real-time safety advisories.

---

## 🔮 Future Enhancements

- Integration with truck-specific routing services.
- Real-time traffic and road incident integration.
- Advanced weather prediction and risk modeling.
- Historical weather-based route analysis.
- User accounts and saved trip history.
- Improved weather visualization.
- Mobile-friendly driver interface.
- Real-time route monitoring and alerts.

---

## 👩‍💻 Author

**M. Archanaa**

Third-Year B.E. Computer Science and Engineering Student

KPR Institute of Engineering and Technology

---

## 📄 License

This project was developed as part of a full-stack development assessment.

Add a suitable open-source license if you intend to distribute the project under specific reuse terms.