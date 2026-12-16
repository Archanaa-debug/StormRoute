
import math
from datetime import timedelta


EARTH_RADIUS_MILES = 3958.8


def calculate_distance(point1, point2):
    """
    Calculate the distance between two geographical points
    using the Haversine formula.

    Coordinates are provided as [longitude, latitude].
    """

    lon1, lat1 = point1
    lon2, lat2 = point2

    lat1 = math.radians(lat1)
    lat2 = math.radians(lat2)

    delta_lat = lat2 - lat1
    delta_lon = math.radians(lon2 - lon1)

    a = (
        math.sin(delta_lat / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(delta_lon / 2) ** 2
    )

    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    return EARTH_RADIUS_MILES * c


def interpolate_point(point1, point2, fraction):
    """
    Find a geographical point between two coordinates.
    """

    lon1, lat1 = point1
    lon2, lat2 = point2

    longitude = lon1 + (lon2 - lon1) * fraction
    latitude = lat1 + (lat2 - lat1) * fraction

    return [longitude, latitude]


def generate_checkpoints(route_geometry, interval_miles):
    """
    Generate checkpoints at fixed distance intervals
    along the actual road geometry.

    Supported intervals: 10, 25 and 50 miles.
    """

    if interval_miles not in [10, 25, 50]:
        raise ValueError(
            "Checkpoint interval must be 10, 25 or 50 miles."
        )

    if not route_geometry or len(route_geometry) < 2:
        raise ValueError("Valid route geometry is required.")

    checkpoints = []

    cumulative_distance = 0.0
    next_checkpoint_distance = float(interval_miles)

    for index in range(1, len(route_geometry)):

        previous_point = route_geometry[index - 1]
        current_point = route_geometry[index]

        segment_distance = calculate_distance(
            previous_point,
            current_point
        )

        if segment_distance == 0:
            continue

        segment_start_distance = cumulative_distance

        segment_end_distance = (
            cumulative_distance + segment_distance
        )

        while next_checkpoint_distance <= segment_end_distance:

            distance_into_segment = (
                next_checkpoint_distance - segment_start_distance
            )

            fraction = (
                distance_into_segment / segment_distance
            )

            coordinate = interpolate_point(
                previous_point,
                current_point,
                fraction
            )

            checkpoints.append({
                "checkpoint_number": len(checkpoints) + 1,
                "distance_from_origin_miles": round(
                    next_checkpoint_distance, 2
                ),
                "longitude": round(coordinate[0], 6),
                "latitude": round(coordinate[1], 6)
            })

            next_checkpoint_distance += interval_miles

        cumulative_distance = segment_end_distance

    return {
        "total_geometry_distance_miles": round(
            cumulative_distance, 2
        ),
        "checkpoint_interval_miles": interval_miles,
        "checkpoint_count": len(checkpoints),
        "checkpoints": checkpoints
    }


def calculate_checkpoint_etas(
    route_geometry,
    checkpoints,
    instructions,
    departure_datetime
):
    """
    Calculate estimated arrival times for route checkpoints
    using GraphHopper instruction timing information.

    Instruction times are distributed across their corresponding
    geometry segments in proportion to segment distance.
    """

    if not route_geometry or len(route_geometry) < 2:
        raise ValueError("Valid route geometry is required.")

    if not instructions:
        raise ValueError("Route instructions are required.")

    if departure_datetime.tzinfo is None:
        raise ValueError("Departure datetime must include a timezone.")

    segment_distances = []

    for index in range(len(route_geometry) - 1):

        distance = calculate_distance(
            route_geometry[index],
            route_geometry[index + 1]
        )

        segment_distances.append(distance)

    segment_times = [0.0] * len(segment_distances)

    for instruction in instructions:

        start_index, end_index = instruction["interval"]

        if start_index == end_index:
            continue

        if (
            start_index < 0
            or end_index >= len(route_geometry)
            or end_index <= start_index
        ):
            raise ValueError("Invalid instruction geometry interval.")

        instruction_time = instruction["time"] / 1000

        instruction_distance = sum(
            segment_distances[index]
            for index in range(start_index, end_index)
        )

        if instruction_distance == 0:
            continue

        for index in range(start_index, end_index):

            segment_fraction = (
                segment_distances[index] / instruction_distance
            )

            segment_times[index] += (
                instruction_time * segment_fraction
            )

    updated_checkpoints = []

    for checkpoint in checkpoints:

        target_distance = checkpoint[
            "distance_from_origin_miles"
        ]

        cumulative_distance = 0.0
        cumulative_time = 0.0

        for index, segment_distance in enumerate(segment_distances):

            if (
                cumulative_distance + segment_distance
                >= target_distance
            ):

                remaining_distance = (
                    target_distance - cumulative_distance
                )

                fraction = (
                    remaining_distance / segment_distance
                    if segment_distance > 0
                    else 0
                )

                elapsed_seconds = (
                    cumulative_time
                    + segment_times[index] * fraction
                )

                arrival_datetime = (
                    departure_datetime
                    + timedelta(seconds=elapsed_seconds)
                )

                updated_checkpoint = checkpoint.copy()

                updated_checkpoint["elapsed_minutes"] = round(
                    elapsed_seconds / 60, 2
                )

                updated_checkpoint["estimated_arrival"] = (
                    arrival_datetime.isoformat()
                )

                updated_checkpoints.append(updated_checkpoint)

                break

            cumulative_distance += segment_distance
            cumulative_time += segment_times[index]

    return updated_checkpoints
