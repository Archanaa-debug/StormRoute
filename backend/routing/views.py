import requests
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status

from .services import geocode_location, get_routes


@api_view(["GET"])
def geocode(request):
    location = request.query_params.get("q", "").strip()

    if not location:
        return Response(
            {"status": "error", "message": "Location is required."},
            status=status.HTTP_400_BAD_REQUEST
        )

    try:
        result = geocode_location(location)

        return Response({
            "status": "success",
            "location": result
        })

    except requests.RequestException:
        return Response(
            {"status": "error", "message": "Geocoding service is unavailable."},
            status=status.HTTP_502_BAD_GATEWAY
        )

    except ValueError as error:
        return Response(
            {"status": "error", "message": str(error)},
            status=status.HTTP_400_BAD_REQUEST
        )


@api_view(["POST"])
def generate_routes(request):
    origin_name = request.data.get("origin", "").strip()
    destination_name = request.data.get("destination", "").strip()

    if not origin_name or not destination_name:
        return Response(
            {
                "status": "error",
                "message": "Origin and destination are required."
            },
            status=status.HTTP_400_BAD_REQUEST
        )

    try:
        origin = geocode_location(origin_name)
        destination = geocode_location(destination_name)

        routes = get_routes(origin, destination)

        return Response({
            "status": "success",
            "origin": origin,
            "destination": destination,
            "route_count": len(routes),
            "routes": routes
        })

    except requests.RequestException:
        return Response(
            {
                "status": "error",
                "message": "Routing or geocoding service is unavailable."
            },
            status=status.HTTP_502_BAD_GATEWAY
        )

    except ValueError as error:
        return Response(
            {"status": "error", "message": str(error)},
            status=status.HTTP_400_BAD_REQUEST
        )