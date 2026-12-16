import { useState } from "react";
import { BrowserRouter, Navigate, NavLink, useLocation, useNavigate } from "react-router-dom";
import { analyzeTrip } from "./services/api";
import RouteMap from "./components/RouteMap";
import "./App.css";

const RISK_COLORS = {
    Low: "#16a34a",
    Moderate: "#eab308",
    High: "#f97316",
    Severe: "#dc2626",
    "No Travel": "#7f1d1d"
};

// Find the forecast matching the selected hour.
const getForecastForHour = (checkpoint, selectedHour) => {

    if (!Array.isArray(checkpoint.hourly_forecast)) {
        return undefined;
    }

    return checkpoint.hourly_forecast.find(
        (forecast) =>
            Number(forecast.forecast_hour) === Number(selectedHour)
    );
};

function App() {

    const location = useLocation();
    const navigate = useNavigate();
    const isAnalysisPage = location.pathname === "/analysis";

    const [formData, setFormData] = useState({
        origin: "",
        destination: "",
        departure_datetime: "",
        load_weight: "",
        checkpoint_interval: "25"
    });

    const [result, setResult] = useState(null);
    const [error, setError] = useState("");
    const [loading, setLoading] = useState(false);

    const [selectedForecastHour, setSelectedForecastHour] = useState(0);

    const handleChange = (event) => {

        const { name, value } = event.target;

        setFormData({
            ...formData,
            [name]: value
        });

    };

    const formatDuration = (minutes) => {

        if (minutes === undefined || minutes === null) {
            return "Not available";
        }

        const hours = Math.floor(minutes / 60);
        const remainingMinutes = Math.round(minutes % 60);

        return `${hours} hr ${remainingMinutes} min`;

    };

    const handleSubmit = async (event) => {

        event.preventDefault();

        setLoading(true);
        setError("");
        setResult(null);
        setSelectedForecastHour(0);

        try {

            const departureDate = new Date(
                formData.departure_datetime
            );

            if (Number.isNaN(departureDate.getTime())) {

                throw new Error(
                    "Please enter a valid departure date and time."
                );

            }

            const tripData = {
                ...formData,
                departure_datetime: departureDate.toISOString()
            };

            const response = await analyzeTrip(tripData);

            if (response.status !== "success") {

                throw new Error(
                    response.message || "Trip analysis failed."
                );

            }

            setResult(response);
            navigate("/analysis");

        } catch (err) {

            console.error("Trip Analysis Error:", err);

            const responseData = err.response?.data;

            setError(
                responseData?.message ||
                (
                    responseData?.errors
                        ? JSON.stringify(responseData.errors)
                        : err.message || "Unable to connect to the backend."
                )
            );

        } finally {

            setLoading(false);

        }

    };

    // Collect forecasts for the selected hour.
    const selectedForecasts = result?.routes?.flatMap((route) =>

        (route.checkpoints || []).map((checkpoint) => {

            const forecast = getForecastForHour(
                checkpoint,
                selectedForecastHour
            );

            if (!forecast) {
                return null;
            }

            return {
                ...forecast,
                checkpoint_number: checkpoint.checkpoint_number,
                route_name: route.route_name
            };

        }).filter(Boolean)

    ) || [];

    // Calculate risk distribution.
    const riskCounts = {
        Low: 0,
        Moderate: 0,
        High: 0,
        Severe: 0,
        "No Travel": 0
    };

    let totalTemperature = 0;
    let totalWind = 0;
    let totalRain = 0;

    selectedForecasts.forEach((forecast) => {

        const risk = forecast.risk?.overall_risk;

        if (riskCounts[risk] !== undefined) {
            riskCounts[risk]++;
        }

        totalTemperature += Number(forecast.temperature_c) || 0;
        totalWind += Number(forecast.wind_speed_mph) || 0;
        totalRain += Number(forecast.rain_inches) || 0;

    });

    const forecastCount = selectedForecasts.length;

    const averageTemperature = forecastCount
        ? (totalTemperature / forecastCount).toFixed(1)
        : "N/A";

    const averageWind = forecastCount
        ? (totalWind / forecastCount).toFixed(1)
        : "N/A";

    const averageRain = forecastCount
        ? (totalRain / forecastCount).toFixed(3)
        : "N/A";

    const selectedForecastTime =
        selectedForecasts[0]?.forecast_time;

    const formatForecastTime = (value) => {

        if (!value) {
            return "Forecast time unavailable";
        }

        return new Date(value).toLocaleString("en-IN", {
            dateStyle: "medium",
            timeStyle: "short"
        });

    };

    if (isAnalysisPage && !result) {
        return <Navigate to="/" replace />;
    }

    return (

        <div className="app">

            <header className="header">

                <div className="header-content">

                    <div className="brand">
                        <span className="brand-mark" aria-hidden="true">S</span>
                        <div>
                            <h1>StormRoute</h1>
                            <p>Weather-aware truck routing</p>
                        </div>
                    </div>

                    <nav className="top-nav" aria-label="Page navigation">
                        <NavLink to="/" end>Plan your trip</NavLink>
                        <NavLink to="/analysis">Trip analysis</NavLink>
                    </nav>

                    <span className="header-tagline">
                        Smarter routes. Safer deliveries.
                    </span>

                </div>

            </header>

            <main className={`main ${isAnalysisPage ? "analysis-page" : "planner-page"}`}>

                {!isAnalysisPage && (
                <section className="planner" id="planner">

                    <h2>Plan Your Trip</h2>

                    <p className="description">
                        Enter your journey details to begin
                        weather-aware route analysis.
                    </p>

                    <form onSubmit={handleSubmit}>

                        <div className="form-group">

                            <label>Origin</label>

                            <input
                                type="text"
                                name="origin"
                                placeholder="Enter starting location"
                                value={formData.origin}
                                onChange={handleChange}
                                required
                            />

                        </div>

                        <div className="form-group">

                            <label>Destination</label>

                            <input
                                type="text"
                                name="destination"
                                placeholder="Enter destination"
                                value={formData.destination}
                                onChange={handleChange}
                                required
                            />

                        </div>

                        <div className="form-group">

                            <label>Departure Date and Time</label>

                            <input
                                type="datetime-local"
                                name="departure_datetime"
                                value={formData.departure_datetime}
                                onChange={handleChange}
                                required
                            />

                        </div>

                        <div className="form-group">

                            <label>Truck Load Weight (lbs)</label>

                            <input
                                type="number"
                                name="load_weight"
                                placeholder="Example: 35000"
                                min="0.01"
                                step="0.01"
                                value={formData.load_weight}
                                onChange={handleChange}
                                required
                            />

                        </div>

                        <div className="form-group">

                            <label>Weather Checkpoint Interval</label>

                            <select
                                name="checkpoint_interval"
                                value={formData.checkpoint_interval}
                                onChange={handleChange}
                            >

                                <option value="10">10 Miles</option>
                                <option value="25">25 Miles</option>
                                <option value="50">50 Miles</option>

                            </select>

                        </div>

                        <button
                            type="submit"
                            disabled={loading}
                        >

                            {loading
                                ? "Analyzing Trip..."
                                : "Analyze Trip"
                            }

                        </button>

                    </form>

                    {error && (

                        <div className="error">

                            <h3>Trip Analysis Failed</h3>

                            <p>{error}</p>

                        </div>

                    )}

                </section>
                )}

                {isAnalysisPage && result && (

                    <section className="results" id="results">

                        <h2>Trip Analysis Results</h2>

                        <div className="success">

                            <h3>Trip Analysis Completed!</h3>

                            <p>{result.message}</p>

                        </div>

                        <div className="trip-summary">

                            <h3>Trip Summary</h3>

                            <p>
                                <strong>Origin:</strong>{" "}
                                {result.origin?.label || formData.origin}
                            </p>

                            <p>
                                <strong>Destination:</strong>{" "}
                                {result.destination?.label || formData.destination}
                            </p>

                            <p>
                                <strong>Load Weight:</strong>{" "}
                                {result.load_weight} lbs
                            </p>

                            <p>
                                <strong>Checkpoint Interval:</strong>{" "}
                                {result.checkpoint_interval} miles
                            </p>

                            <p>
                                <strong>Available Routes:</strong>{" "}
                                {result.route_count}
                            </p>

                        </div>

                        <div className="weather-status">

                            <h3>Weather Status</h3>

                            <p>
                                {result.weather_status === "available"
                                    ? "Weather data successfully retrieved."
                                    : "Weather data is currently unavailable."
                                }
                            </p>

                            {result.weather_error && (

                                <p className="error-text">
                                    {result.weather_error}
                                </p>

                            )}

                        </div>

                        <div className="heatmap-status">

                            <h3>48-Hour Forecast Status</h3>

                            <p className={
                                result.heatmap_status === "available"
                                    ? "status-available"
                                    : "status-unavailable"
                            }>
                                {result.heatmap_status === "available"
                                    ? "48-hour weather forecasts successfully retrieved."
                                    : "48-hour weather forecast is unavailable."
                                }
                            </p>

                            {result.heatmap_error && (

                                <p className="error-text">
                                    {result.heatmap_error}
                                </p>

                            )}

                        </div>

                        <div className="recommendation">

                            <h3>Route Recommendation</h3>

                            <p>
                                {result.recommendation?.message ||
                                    "Recommendation is not available."}
                            </p>

                            {result.recommendation?.recommended_route && (

                                <p>
                                    <strong>Recommended Route:</strong>{" "}
                                    Route {result.recommendation.recommended_route}
                                </p>

                            )}

                        </div>

                        {/* 48-hour checkpoint forecast */}

                        {result.heatmap_status === "available" && (

                            <div className="heatmap-panel">

                                <h2>48-Hour Checkpoint Forecast</h2>

                                <p className="heatmap-description">
                                    Explore weather conditions and
                                    checkpoint risks over the next
                                    48 hours.
                                </p>

                                <div className="slider-heading">

                                    <span>Departure</span>

                                    <strong>
                                        Hour {selectedForecastHour}
                                    </strong>

                                    <span>48 Hours</span>

                                </div>

                                <input
                                    type="range"
                                    min="0"
                                    max="48"
                                    step="1"
                                    value={selectedForecastHour}
                                    onChange={(event) =>
                                        setSelectedForecastHour(
                                            Number(event.target.value)
                                        )
                                    }
                                    className="forecast-slider"
                                />

                                <div className="selected-time">

                                    <strong>Selected Forecast:</strong>

                                    <p>
                                        {formatForecastTime(
                                            selectedForecastTime
                                        )}
                                    </p>

                                </div>

                                <div className="forecast-summary">

                                    <div className="forecast-stat">

                                        <span>Average Temperature</span>

                                        <strong>
                                            {averageTemperature} °C
                                        </strong>

                                    </div>

                                    <div className="forecast-stat">

                                        <span>Average Wind</span>

                                        <strong>
                                            {averageWind} mph
                                        </strong>

                                    </div>

                                    <div className="forecast-stat">

                                        <span>Average Rain</span>

                                        <strong>
                                            {averageRain} inches
                                        </strong>

                                    </div>

                                </div>

                                <h3>Checkpoint Risk Distribution</h3>

                                <div className="risk-distribution">

                                    {Object.entries(riskCounts).map(
                                        ([risk, count]) => (

                                            <div
                                                className="risk-stat"
                                                key={risk}
                                            >

                                                <span
                                                    className="risk-stat-dot"
                                                    style={{
                                                        backgroundColor:
                                                            RISK_COLORS[risk]
                                                    }}
                                                />

                                                <span>{risk}</span>

                                                <strong>{count}</strong>

                                            </div>

                                        )
                                    )}

                                </div>

                                <p className="heatmap-note">
                                    Checkpoint colours on the map
                                    update according to the selected
                                    forecast hour.
                                </p>

                                {selectedForecasts.length === 0 && (

                                    <p className="error-text">
                                        Forecast data is unavailable
                                        for the selected hour.
                                    </p>

                                )}

                            </div>

                        )}

                        {/* Interactive Route Map */}

                        {result.routes?.length > 0 &&
                            result.origin?.latitude !== undefined &&
                            result.origin?.longitude !== undefined &&
                            result.destination?.latitude !== undefined &&
                            result.destination?.longitude !== undefined && (

                                <RouteMap
                                    routes={result.routes}
                                    origin={result.origin}
                                    destination={result.destination}
                                    recommendedRoute={
                                        result.recommendation?.recommended_route
                                    }
                                    selectedForecastHour={
                                        selectedForecastHour
                                    }
                                    forecastAvailable={
                                        result.heatmap_status === "available"
                                    }
                                />

                            )}

                        <div className="route-list">

                            <h3>Available Routes</h3>

                            {result.routes?.map((route) => (

                                <div
                                    className={`route-card ${
                                        route.route_id === result.recommendation?.recommended_route
                                            ? "recommended-route"
                                            : ""
                                    }`}
                                    key={route.route_id}
                                >

                                    <h4>{route.route_name}</h4>

                                    {route.route_id === result.recommendation?.recommended_route && (

                                        <span className="recommended-badge">
                                            Recommended
                                        </span>

                                    )}

                                    <p>
                                        <strong>Distance:</strong>{" "}
                                        {route.distance_miles} miles
                                    </p>

                                    <p>
                                        <strong>Travel Time:</strong>{" "}
                                        {formatDuration(route.duration_minutes)}
                                    </p>

                                    <p>
                                        <strong>Checkpoints:</strong>{" "}
                                        {route.checkpoint_count}
                                    </p>

                                    {route.risk_summary && (

                                        <div>

                                            <p>
                                                <strong>Severe Risk Miles:</strong>{" "}
                                                {route.risk_summary.severe_miles}
                                            </p>

                                            <p>
                                                <strong>High Risk Miles:</strong>{" "}
                                                {route.risk_summary.high_miles}
                                            </p>

                                            <p>
                                                <strong>No Travel Miles:</strong>{" "}
                                                {route.risk_summary.no_travel_miles}
                                            </p>

                                            <p>
                                                <strong>Average Risk:</strong>{" "}
                                                {route.risk_summary.average_risk}
                                            </p>

                                            <p>
                                                <strong>Route Status:</strong>{" "}
                                                {route.risk_summary.is_safe
                                                    ? "Eligible"
                                                    : "Ineligible - No Travel conditions"
                                                }
                                            </p>

                                        </div>

                                    )}

                                    {route.checkpoints?.length > 0 && (

                                        <details>

                                            <summary>View Checkpoints</summary>

                                            {route.checkpoints.slice(0, 8).map((checkpoint) => {

                                                const hourlyWeather =
                                                    getForecastForHour(
                                                        checkpoint,
                                                        selectedForecastHour
                                                    );

                                                return (

                                                    <div
                                                        className="checkpoint"
                                                        key={checkpoint.checkpoint_number}
                                                    >

                                                        <p>
                                                            <strong>
                                                                Checkpoint {checkpoint.checkpoint_number}
                                                            </strong>
                                                        </p>

                                                        <p>
                                                            Distance:{" "}
                                                            {checkpoint.distance_from_origin_miles} miles
                                                        </p>

                                                        <p>
                                                            ETA:{" "}
                                                            {checkpoint.estimated_arrival}
                                                        </p>

                                                        {checkpoint.weather && (

                                                            <div>

                                                                <p>
                                                                    ETA Temperature:{" "}
                                                                    {checkpoint.weather.temperature_c} °C
                                                                </p>

                                                                <p>
                                                                    ETA Wind:{" "}
                                                                    {checkpoint.weather.wind_speed_mph} mph
                                                                </p>

                                                                <p>
                                                                    ETA Rain:{" "}
                                                                    {checkpoint.weather.rain_inches} inches
                                                                </p>

                                                            </div>

                                                        )}

                                                        {hourlyWeather && (

                                                            <div className="hourly-checkpoint">

                                                                <p>
                                                                    <strong>
                                                                        Hour {selectedForecastHour} Forecast
                                                                    </strong>
                                                                </p>

                                                                <p>
                                                                    Temperature: {hourlyWeather.temperature_c} °C
                                                                </p>

                                                                <p>
                                                                    Wind: {hourlyWeather.wind_speed_mph} mph
                                                                </p>

                                                                <p>
                                                                    Rain: {hourlyWeather.rain_inches} inches
                                                                </p>

                                                                <p>
                                                                    Overall Risk:{" "}
                                                                    <strong>
                                                                        {hourlyWeather.risk?.overall_risk || "Unavailable"}
                                                                    </strong>
                                                                </p>

                                                            </div>

                                                        )}

                                                    </div>

                                                );

                                            })}

                                            {route.checkpoints.length > 8 && (

                                                <p>
                                                    Showing the first 8 of{" "}
                                                    {route.checkpoints.length} checkpoints.
                                                </p>

                                            )}

                                        </details>

                                    )}

                                </div>

                            ))}

                        </div>

                    </section>

                )}

            </main>

            <footer className="footer">
                <div className="footer-content">
                    <span className="footer-brand">StormRoute</span>
                    <p>Weather-aware routing for safer, smarter journeys.</p>
                    <span className="footer-note">Plan carefully. Travel safely.</span>
                </div>
            </footer>

        </div>

    );

}

function AppWithRouter() {
    return (
        <BrowserRouter>
            <App />
        </BrowserRouter>
    );
}

export default AppWithRouter;
