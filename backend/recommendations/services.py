RISK_SCORES = {
    "Low": 1,
    "Moderate": 2,
    "High": 3,
    "Severe": 4,
    "No Travel": 5
}


def calculate_route_risk_summary(route):
    """
    Calculate risk miles and average risk for a route.

    Each checkpoint represents the portion of the route
    closest to that checkpoint.
    """

    checkpoints = route.get("checkpoints", [])

    total_distance = route["distance_miles"]

    if total_distance <= 0:
        raise ValueError("Route distance must be greater than zero.")

    if not checkpoints:
        raise ValueError("Route has no weather checkpoints.")

    checkpoint_data = []

    for checkpoint in checkpoints:

        if "risk" not in checkpoint:
            raise ValueError("Checkpoint risk information is missing.")

        risk_level = checkpoint["risk"]["overall_risk"]

        if risk_level not in RISK_SCORES:
            raise ValueError(f"Invalid risk level: {risk_level}")

        distance = checkpoint["distance_from_origin_miles"]

        if distance < 0 or distance > total_distance:
            raise ValueError("Invalid checkpoint distance.")

        checkpoint_data.append({
            "distance": distance,
            "risk": risk_level
        })

    checkpoint_data.sort(key=lambda item: item["distance"])

    # Calculate the distance represented by each checkpoint.

    severe_miles = 0.0
    high_miles = 0.0
    no_travel_miles = 0.0

    weighted_risk = 0.0

    previous_boundary = 0.0

    for index, checkpoint in enumerate(checkpoint_data):

        current_distance = checkpoint["distance"]

        if index < len(checkpoint_data) - 1:

            next_distance = checkpoint_data[index + 1]["distance"]

            next_boundary = (
                current_distance + next_distance
            ) / 2

        else:

            next_boundary = total_distance

        if index == 0:
            previous_boundary = 0.0
        else:
            previous_boundary = (
                checkpoint_data[index - 1]["distance"]
                + current_distance
            ) / 2

        represented_miles = (
            next_boundary - previous_boundary
        )

        risk_level = checkpoint["risk"]

        weighted_risk += (
            RISK_SCORES[risk_level] * represented_miles
        )

        if risk_level == "Severe":
            severe_miles += represented_miles

        elif risk_level == "High":
            high_miles += represented_miles

        elif risk_level == "No Travel":
            no_travel_miles += represented_miles

    average_risk = weighted_risk / total_distance

    return {
        "severe_miles": round(severe_miles, 2),
        "high_miles": round(high_miles, 2),
        "no_travel_miles": round(no_travel_miles, 2),
        "average_risk": round(average_risk, 2),
        "is_safe": no_travel_miles == 0
    }


def recommend_best_route(routes):

    """
    Rank routes using the assessment's exact priority order:

    1. Fewest Severe-risk miles.
    2. Fewest High-risk miles.
    3. Lowest average risk.
    4. Shortest travel time.

    Routes containing No Travel conditions are ineligible.
    """

    if not routes:
        raise ValueError("No routes are available for comparison.")

    analyzed_routes = []

    for route in routes:

        summary = calculate_route_risk_summary(route)

        analyzed_route = route.copy()

        analyzed_route["risk_summary"] = summary

        analyzed_routes.append(analyzed_route)

    safe_routes = [
        route
        for route in analyzed_routes
        if route["risk_summary"]["is_safe"]
    ]

    if not safe_routes:

        return {
            "status": "no_safe_route",
            "message": "No safe route is available.",
            "recommended_route": None,
            "routes": analyzed_routes
        }

    safe_routes.sort(
        key=lambda route: (
            route["risk_summary"]["severe_miles"],
            route["risk_summary"]["high_miles"],
            route["risk_summary"]["average_risk"],
            route["duration_minutes"]
        )
    )

    return {
        "status": "success",
        "message": "Best route recommended successfully.",
        "recommended_route": safe_routes[0]["route_id"],
        "routes": safe_routes + [
            route
            for route in analyzed_routes
            if not route["risk_summary"]["is_safe"]
        ]
    }
