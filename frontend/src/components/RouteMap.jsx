import {
    useEffect,
    useMemo,
    useRef,
    useState,
    Fragment
} from "react";

import {
    MapContainer,
    TileLayer,
    Polyline,
    CircleMarker,
    Popup,
    useMap
} from "react-leaflet";

import "leaflet/dist/leaflet.css";
import { HeatLayer } from "leaflet.heat";


const ROUTE_COLORS = [
    "#2563eb",
    "#dc2626",
    "#9333ea"
];

const HEATMAP_INTENSITIES = {
    Low: 0.2,
    Moderate: 0.4,
    High: 0.65,
    Severe: 0.85,
    "No Travel": 1
};

const HEATMAP_RADIUS = 18;
const HEATMAP_BLUR = 12;
const HEATMAP_PANE = "weatherRiskPane";

const HEATMAP_GRADIENT = {
    0.2: "#16a34a",
    0.4: "#eab308",
    0.65: "#f97316",
    0.85: "#dc2626",
    1: "#7f1d1d"
};


const getRiskColor = (risk) => {

    switch (risk) {

        case "Low":
            return "#16a34a";

        case "Moderate":
            return "#eab308";

        case "High":
            return "#f97316";

        case "Severe":
            return "#dc2626";

        case "No Travel":
            return "#7f1d1d";

        default:
            return "#64748b";
    }
};


function MapBounds({ routes, origin, destination }) {

    const map = useMap();

    useEffect(() => {

        const allPositions = [];

        routes.forEach((route) => {

            route.geometry?.forEach((coordinate) => {

                const longitude = Number(coordinate[0]);
                const latitude = Number(coordinate[1]);

                if (
                    Number.isFinite(latitude) &&
                    Number.isFinite(longitude)
                ) {

                    allPositions.push([
                        latitude,
                        longitude
                    ]);

                }

            });

        });

        allPositions.push([
            Number(origin.latitude),
            Number(origin.longitude)
        ]);

        allPositions.push([
            Number(destination.latitude),
            Number(destination.longitude)
        ]);

        if (allPositions.length > 0) {

            map.fitBounds(allPositions, {
                padding: [35, 35]
            });

        }

    }, [routes, origin, destination, map]);

    return null;
}

function WeatherHeatLayer({ points, visible }) {

    const map = useMap();
    const layerRef = useRef(null);
    const [zoom, setZoom] = useState(map.getZoom());

    const nonOverlappingPoints = useMemo(() => {

        const cellSize = (HEATMAP_RADIUS + HEATMAP_BLUR) / 2;
        const cells = new Map();

        points.forEach(([latitude, longitude, intensity]) => {

            const projected = map.project(
                [latitude, longitude],
                zoom
            );
            const cellKey = [
                Math.floor(projected.x / cellSize),
                Math.floor(projected.y / cellSize)
            ].join(":");
            const currentPoint = cells.get(cellKey);

            if (!currentPoint || intensity > currentPoint[2]) {
                cells.set(cellKey, [
                    latitude,
                    longitude,
                    intensity
                ]);
            }

        });

        return Array.from(cells.values());

    }, [map, points, zoom]);

    useEffect(() => {

        const updateZoom = () => setZoom(map.getZoom());

        map.on("zoomend", updateZoom);

        return () => {
            map.off("zoomend", updateZoom);
        };

    }, [map]);

    useEffect(() => {

        const pane =
            map.getPane(HEATMAP_PANE) ||
            map.createPane(HEATMAP_PANE);

        pane.style.zIndex = "350";
        pane.style.pointerEvents = "none";

        const layer = new HeatLayer([], {
            pane: HEATMAP_PANE,
            radius: HEATMAP_RADIUS,
            blur: HEATMAP_BLUR,
            minOpacity: 0.18,
            max: 1,
            // Risk weights represent fixed categories, independent of zoom.
            maxZoom: 0,
            gradient: HEATMAP_GRADIENT
        });

        layerRef.current = layer;

        return () => {

            if (map.hasLayer(layer)) {
                map.removeLayer(layer);
            }

            layerRef.current = null;

        };

    }, [map]);

    useEffect(() => {

        const layer = layerRef.current;

        if (!layer) {
            return;
        }

        layer.setLatLngs(nonOverlappingPoints);

        if (visible && nonOverlappingPoints.length > 0) {

            if (!map.hasLayer(layer)) {
                layer.addTo(map);
            }

        } else if (map.hasLayer(layer)) {

            map.removeLayer(layer);

        }

    }, [map, nonOverlappingPoints, visible]);

    return null;

}


function RouteMap({
    routes,
    origin,
    destination,
    recommendedRoute,
    selectedForecastHour = 0,
    forecastAvailable = false
}) {

    const [heatmapVisible, setHeatmapVisible] = useState(true);

    const forecastRiskPoints = useMemo(() => {

        if (!forecastAvailable || !Array.isArray(routes)) {
            return [];
        }

        return routes.flatMap((route) =>

            (route.checkpoints || []).flatMap((checkpoint) => {

                const latitude = Number(checkpoint.latitude);
                const longitude = Number(checkpoint.longitude);
                const selectedForecast = Array.isArray(
                    checkpoint.hourly_forecast
                )
                    ? checkpoint.hourly_forecast.find(
                        (forecast) =>
                            Number(forecast.forecast_hour) ===
                            Number(selectedForecastHour)
                    )
                    : undefined;
                const intensity = HEATMAP_INTENSITIES[
                    selectedForecast?.risk?.overall_risk
                ];

                if (
                    !Number.isFinite(latitude) ||
                    !Number.isFinite(longitude) ||
                    !Number.isFinite(intensity)
                ) {
                    return [];
                }

                return [[latitude, longitude, intensity]];

            })

        );

    }, [routes, forecastAvailable, selectedForecastHour]);

    const canDisplayHeatmap = forecastRiskPoints.length > 0;

    if (
        !routes ||
        routes.length === 0 ||
        !origin ||
        !destination
    ) {

        return <p>No route information is available.</p>;

    }

    const originLatitude = Number(origin.latitude);
    const originLongitude = Number(origin.longitude);

    const destinationLatitude = Number(destination.latitude);
    const destinationLongitude = Number(destination.longitude);

    if (
        !Number.isFinite(originLatitude) ||
        !Number.isFinite(originLongitude) ||
        !Number.isFinite(destinationLatitude) ||
        !Number.isFinite(destinationLongitude)
    ) {

        return <p>Invalid origin or destination coordinates.</p>;

    }

    return (

        <div className="route-map-container" id="map">

            <h2>Interactive Route Map</h2>

            <div className="map-legend">

                {routes.map((route, index) => (

                    <div
                        className="legend-item"
                        key={route.route_id}
                    >

                        <span
                            className="legend-color"
                            style={{
                                backgroundColor:
                                    ROUTE_COLORS[index % ROUTE_COLORS.length]
                            }}
                        />

                        {route.route_name}

                        {route.route_id === recommendedRoute && (
                            <strong> (Recommended)</strong>
                        )}

                    </div>

                ))}

            </div>

            <div className="heatmap-controls">

                <div>

                    <h3>Weather Risk Heatmap</h3>

                    <p>
                        Hour {selectedForecastHour}; unavailable checkpoint
                        forecasts are omitted. Overlapping cells use the
                        highest actual risk; markers retain individual risks.
                    </p>

                </div>

                <button
                    type="button"
                    className="heatmap-toggle"
                    disabled={!canDisplayHeatmap}
                    aria-pressed={canDisplayHeatmap && heatmapVisible}
                    onClick={() =>
                        setHeatmapVisible((visible) => !visible)
                    }
                >
                    {!canDisplayHeatmap
                        ? "Heatmap unavailable"
                        : heatmapVisible
                            ? "Hide heatmap"
                            : "Show heatmap"
                    }
                </button>

            </div>

            <MapContainer
                center={[
                    originLatitude,
                    originLongitude
                ]}
                zoom={7}
                scrollWheelZoom={true}
                style={{
                    height: "520px",
                    width: "100%",
                    borderRadius: "12px"
                }}
            >

                <TileLayer
                    attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
                    url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
                />

                <MapBounds
                    routes={routes}
                    origin={{
                        latitude: originLatitude,
                        longitude: originLongitude
                    }}
                    destination={{
                        latitude: destinationLatitude,
                        longitude: destinationLongitude
                    }}
                />

                <WeatherHeatLayer
                    points={forecastRiskPoints}
                    visible={forecastAvailable && heatmapVisible}
                />

                {routes.map((route, index) => {

                    const positions = route.geometry?.map(
                        (coordinate) => {

                            const longitude = Number(coordinate[0]);
                            const latitude = Number(coordinate[1]);

                            if (
                                !Number.isFinite(latitude) ||
                                !Number.isFinite(longitude)
                            ) {
                                return null;
                            }

                            return [
                                latitude,
                                longitude
                            ];

                        }
                    ).filter(Boolean) || [];

                    const isRecommended =
                        route.route_id === recommendedRoute;

                    return (

                        <Fragment key={route.route_id}>

                            {positions.length > 1 && (

                                <Polyline
                                    positions={positions}
                                    pathOptions={{
                                        color: ROUTE_COLORS[
                                            index % ROUTE_COLORS.length
                                        ],
                                        weight: isRecommended ? 7 : 4,
                                        opacity: isRecommended ? 1 : 0.65
                                    }}
                                >

                                    <Popup>

                                        <strong>{route.route_name}</strong>

                                        <br />

                                        Distance: {route.distance_miles} miles

                                        <br />

                                        Travel Time: {
                                            Math.floor(route.duration_minutes / 60)
                                        } hr {
                                            Math.round(route.duration_minutes % 60)
                                        } min

                                        {isRecommended && (
                                            <p>Recommended Route</p>
                                        )}

                                    </Popup>

                                </Polyline>

                            )}

                            {route.checkpoints?.map((checkpoint) => {

                                const latitude = Number(checkpoint.latitude);
                                const longitude = Number(checkpoint.longitude);

                                if (
                                    !Number.isFinite(latitude) ||
                                    !Number.isFinite(longitude)
                                ) {
                                    return null;
                                }

                                // Find the forecast for the selected hour.
                                const selectedForecast = Array.isArray(
                                    checkpoint.hourly_forecast
                                )
                                    ? checkpoint.hourly_forecast.find(
                                        (forecast) =>
                                            Number(forecast.forecast_hour) ===
                                            Number(selectedForecastHour)
                                    )
                                    : undefined;

                                // Get the appropriate checkpoint risk.
                                const checkpointRisk = forecastAvailable
                                    ? selectedForecast?.risk?.overall_risk
                                    : checkpoint.risk?.overall_risk;

                                const markerColor = getRiskColor(
                                    checkpointRisk
                                );

                                return (

                                    <CircleMarker
                                        key={`${route.route_id}-${checkpoint.checkpoint_number}`}
                                        center={[
                                            latitude,
                                            longitude
                                        ]}
                                        radius={forecastAvailable ? 8 : 6}
                                        pathOptions={{
                                            color: "#ffffff",
                                            fillColor: markerColor,
                                            fillOpacity: 0.95,
                                            weight: 2
                                        }}
                                    >

                                        <Popup>

                                            <strong>{route.route_name}</strong>

                                            <br />

                                            Checkpoint: {
                                                checkpoint.checkpoint_number
                                            }

                                            <br />

                                            Distance: {
                                                checkpoint.distance_from_origin_miles
                                            } miles

                                            <br />

                                            {forecastAvailable && (
                                                <>
                                                    Forecast Hour: {
                                                        selectedForecastHour
                                                    }

                                                    <br />
                                                </>
                                            )}

                                            Risk: {
                                                checkpointRisk || "Unavailable"
                                            }

                                            {forecastAvailable && !selectedForecast && (
                                                <>
                                                    <br />
                                                    Forecast data unavailable
                                                </>
                                            )}

                                            {selectedForecast && (

                                                <>
                                                    <br />

                                                    Temperature: {
                                                        selectedForecast.temperature_c ?? "N/A"
                                                    } °C

                                                    <br />

                                                    Wind: {
                                                        selectedForecast.wind_speed_mph ?? "N/A"
                                                    } mph

                                                    <br />

                                                    Rain: {
                                                        selectedForecast.rain_inches ?? "N/A"
                                                    } inches

                                                    <br />

                                                    Snow: {
                                                        selectedForecast.snow_inches ?? "N/A"
                                                    } inches
                                                </>

                                            )}

                                        </Popup>

                                    </CircleMarker>

                                );

                            })}

                        </Fragment>

                    );

                })}

                <CircleMarker
                    center={[
                        originLatitude,
                        originLongitude
                    ]}
                    radius={10}
                    pathOptions={{
                        color: "#ffffff",
                        fillColor: "#16a34a",
                        fillOpacity: 1,
                        weight: 3
                    }}
                >

                    <Popup>

                        <strong>Origin</strong>

                        <br />

                        {origin.label}

                    </Popup>

                </CircleMarker>

                <CircleMarker
                    center={[
                        destinationLatitude,
                        destinationLongitude
                    ]}
                    radius={10}
                    pathOptions={{
                        color: "#ffffff",
                        fillColor: "#dc2626",
                        fillOpacity: 1,
                        weight: 3
                    }}
                >

                    <Popup>

                        <strong>Destination</strong>

                        <br />

                        {destination.label}

                    </Popup>

                </CircleMarker>

            </MapContainer>

            <div className="risk-legend">

                <h3>
                    {forecastAvailable
                        ? `Weather Risk Heatmap - Hour ${selectedForecastHour}`
                        : "Checkpoint Risk Levels"
                    }
                </h3>

                {forecastAvailable && (

                    <div className="heatmap-scale">

                        <span
                            className="heatmap-gradient"
                            aria-hidden="true"
                        />

                        <div className="heatmap-scale-labels">
                            <span>Low · 0.20</span>
                            <span>Moderate · 0.40</span>
                            <span>High · 0.65</span>
                            <span>Severe · 0.85</span>
                            <span>No Travel · 1.00</span>
                        </div>

                    </div>

                )}

                {[
                    "Low",
                    "Moderate",
                    "High",
                    "Severe",
                    "No Travel"
                ].map((risk) => (

                    <span
                        className="risk-legend-item"
                        key={risk}
                    >

                        <span
                            className="risk-dot"
                            style={{
                                backgroundColor: getRiskColor(risk)
                            }}
                        />

                        {risk}

                    </span>

                ))}

            </div>

        </div>

    );

}

export default RouteMap;