
import logging

import requests

from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status

from .serializers import TripRequestSerializer

from routing.services import geocode_location, get_routes

from routing.checkpoint_service import (
    generate_checkpoints,
    calculate_checkpoint_etas
)

from weather.services import (
    fetch_weather_data,
    fetch_weather_for_checkpoints,
    fetch_48_hour_forecast
)

from risk_engine.services import calculate_checkpoint_risk

from recommendations.services import recommend_best_route


logger = logging.getLogger(__name__)


def _weather_unavailable_message(error):
    status_code = getattr(
        getattr(error, "response", None),
        "status_code",
        None
    )

    if status_code == 429:
        return (
            "Weather data is temporarily unavailable due to high demand. "
            "Please try again later."
        )

    return (
        "Weather data is temporarily unavailable. "
        "Please try again later."
    )


@api_view(['GET'])
def health_check(request):

    return Response({
        "status": "success",
        "message": "StormRoute backend is running!",
        "project": "StormRoute",
        "version": "1.0"
    })


@api_view(['POST'])
def analyze_trip(request):

    serializer = TripRequestSerializer(data=request.data)

    if not serializer.is_valid():

        return Response({
            "status": "error",
            "errors": serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)

    trip_data = serializer.validated_data

    provider_stage = "origin geocoding"

    try:

        # Step 1: Geocode origin and destination.

        origin = geocode_location(
            trip_data["origin"]
        )

        provider_stage = "destination geocoding"

        destination = geocode_location(
            trip_data["destination"]
        )

        # Step 2: Generate alternative routes.

        provider_stage = "GraphHopper routing"

        routes = get_routes(
            origin,
            destination
        )

        all_checkpoints = []
        route_checkpoints = []

        # Step 3: Generate checkpoints and calculate ETAs.

        for route in routes:

            checkpoint_result = generate_checkpoints(
                route["geometry"],
                trip_data["checkpoint_interval"]
            )

            checkpoints = calculate_checkpoint_etas(
                route["geometry"],
                checkpoint_result["checkpoints"],
                route["instructions"],
                trip_data["departure_datetime"]
            )

            route["checkpoint_count"] = len(checkpoints)
            route["checkpoints"] = checkpoints

            route_checkpoints.append(checkpoints)
            all_checkpoints.extend(checkpoints)

        # Step 4: Initialize weather and recommendation statuses.

        weather_status = "unavailable"
        weather_error = None

        heatmap_status = "unavailable"
        heatmap_error = None

        recommendation = {
            "status": "unavailable",
            "message": "Route recommendations require weather data.",
            "recommended_route": None
        }

        # Step 5: Fetch weather only once for all checkpoints.

        weather_data = None
        weather_checkpoints = None

        if all_checkpoints:

            try:

                weather_data = fetch_weather_data(
                    all_checkpoints,
                    trip_data["departure_datetime"]
                )

            except requests.RequestException as error:

                weather_error = _weather_unavailable_message(error)
                heatmap_error = weather_error

            except ValueError as error:

                weather_error = str(error)
                heatmap_error = weather_error

            else:

                try:

                    weather_checkpoints = fetch_weather_for_checkpoints(
                        all_checkpoints,
                        weather_data=weather_data
                    )

                    weather_status = "available"

                except ValueError as error:

                    weather_error = str(error)
                    heatmap_error = weather_error

        else:

            weather_error = (
                "No checkpoints were generated for the available routes."
            )

            heatmap_error = weather_error

        # Step 6: Calculate checkpoint risks only when weather is available.

        if weather_status == "available":

            current_index = 0

            for route_index, checkpoints in enumerate(route_checkpoints):

                updated_checkpoints = []

                for checkpoint in checkpoints:

                    weather_checkpoint = weather_checkpoints[
                        current_index
                    ]

                    weather = weather_checkpoint["weather"]

                    risk = calculate_checkpoint_risk(
                        weather,
                        trip_data["load_weight"]
                    )

                    updated_checkpoint = checkpoint.copy()

                    updated_checkpoint["weather"] = weather
                    updated_checkpoint["risk"] = risk

                    updated_checkpoints.append(updated_checkpoint)

                    current_index += 1

                routes[route_index]["checkpoints"] = (
                    updated_checkpoints
                )

            # Step 7: Recommend the safest route.

            if all(
                route["checkpoints"]
                and all(
                    "risk" in checkpoint
                    for checkpoint in route["checkpoints"]
                )
                for route in routes
            ):

                recommendation = recommend_best_route(routes)

                routes = recommendation["routes"]

            else:

                recommendation = {
                    "status": "unavailable",
                    "message": (
                        "Recommendations cannot be generated because "
                        "one or more routes have incomplete checkpoint data."
                    ),
                    "recommended_route": None
                }

        # Step 8: Generate the 48-hour heatmap using the same weather response.

        if all_checkpoints and weather_data is not None:

            try:

                forecast_checkpoints = fetch_48_hour_forecast(
                    all_checkpoints,
                    trip_data["departure_datetime"],
                    trip_data["load_weight"],
                    weather_data=weather_data
                )

                heatmap_status = "available"
                heatmap_error = None

                # Attach hourly forecasts to their respective routes.

                current_index = 0

                for route_index, checkpoints in enumerate(route_checkpoints):

                    updated_checkpoints = []

                    for checkpoint in checkpoints:

                        forecast_checkpoint = forecast_checkpoints[
                            current_index
                        ]

                        updated_checkpoint = checkpoint.copy()

                        updated_checkpoint["hourly_forecast"] = (
                            forecast_checkpoint["hourly_forecast"]
                        )

                        updated_checkpoints.append(updated_checkpoint)

                        current_index += 1

                    routes[route_index]["checkpoints"] = (
                        updated_checkpoints
                    )

            except ValueError as error:

                heatmap_error = str(error)

        elif not all_checkpoints:

            heatmap_error = (
                "No checkpoints are available for the weather heatmap."
            )

        # Step 9: Return complete trip analysis.

        return Response({

            "status": "success",

            "message": "Trip analysis completed.",

            "weather_status": weather_status,

            "weather_error": weather_error,

            "heatmap_status": heatmap_status,

            "heatmap_error": heatmap_error,

            "recommendation": recommendation,

            "origin": origin,

            "destination": destination,

            "route_count": len(routes),

            "load_weight": str(trip_data["load_weight"]),

            "checkpoint_interval": (
                trip_data["checkpoint_interval"]
            ),

            "routes": routes

        }, status=status.HTTP_200_OK)

    except requests.RequestException as error:

        status_code = getattr(
            getattr(error, "response", None),
            "status_code",
            None
        )

        if status_code is None:

            error_detail = type(error).__name__

            logger.error(
                "%s failed with %s",
                provider_stage,
                error_detail
            )

        else:

            error_detail = f"HTTP {status_code}"

            logger.error(
                "%s failed with HTTP %s",
                provider_stage,
                status_code
            )

        return Response({

            "status": "error",

            "message": (
                f"{provider_stage.capitalize()} service is unavailable "
                f"({error_detail})."
            )

        }, status=status.HTTP_502_BAD_GATEWAY)

    except ValueError as error:

        return Response({

            "status": "error",

            "message": str(error)

        }, status=status.HTTP_400_BAD_REQUEST)
