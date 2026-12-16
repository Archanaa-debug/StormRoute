
import requests
from django.conf import settings


GRAPHHOPPER_GEOCODE_URL = "https://graphhopper.com/api/1/geocode"
GRAPHHOPPER_ROUTE_URL = "https://graphhopper.com/api/1/route"


def geocode_location(location):
    api_key = settings.GRAPHHOPPER_API_KEY

    if not api_key:
        raise ValueError("GraphHopper API key is missing.")

    search_text = location.strip()
    if "india" not in search_text.casefold():
        search_text = f"{search_text}, India"

    params = {
        "q": search_text,
        "locale": "en",
        "limit": 1,
        "key": api_key
    }

    response = requests.get(
        GRAPHHOPPER_GEOCODE_URL,
        params=params,
        timeout=20
    )

    response.raise_for_status()

    data = response.json()
    hits = data.get("hits", [])

    if not hits:
        raise ValueError(f"No location found for: {location}")

    hit = hits[0]
    point = hit["point"]

    return {
        "longitude": point["lng"],
        "latitude": point["lat"],
        "label": hit.get("name") or location
    }


def get_routes(origin, destination):
    api_key = settings.GRAPHHOPPER_API_KEY

    if not api_key:
        raise ValueError("GraphHopper API key is missing.")

    payload = {
        "profile": "car",
        "points": [
            [origin["longitude"], origin["latitude"]],
            [destination["longitude"], destination["latitude"]]
        ],
        "algorithm": "alternative_route",
        "points_encoded": False,
        "instructions": True,
        "alternative_route.max_paths": 3,
        "alternative_route.max_weight_factor": 1.8,
        "alternative_route.max_share_factor": 0.8
    }

    response = requests.post(
        GRAPHHOPPER_ROUTE_URL,
        params={"key": api_key},
        json=payload,
        timeout=60
    )

    response.raise_for_status()

    data = response.json()
    paths = data.get("paths", [])

    if not paths:
        raise ValueError("GraphHopper did not return any routes.")

    routes = []

    for index, path in enumerate(paths):

        geometry = path["points"]["coordinates"]

        distance_meters = path["distance"]
        duration_ms = path["time"]

        routes.append({
            "route_id": index + 1,
            "route_name": f"Route {index + 1}",
            "distance_km": round(distance_meters / 1000, 2),
            "distance_miles": round(distance_meters / 1609.344, 2),
            "duration_seconds": round(duration_ms / 1000),
            "duration_minutes": round(duration_ms / 60000, 2),
            "geometry": geometry,
            "instructions": path.get("instructions", [])
        })

    return routes
