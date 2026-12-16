import math
from decimal import Decimal


RISK_LEVELS = {
    "Low": 1,
    "Moderate": 2,
    "High": 3,
    "Severe": 4,
    "No Travel": 5
}


def calculate_wind_risk(wind_speed, load_weight):

    if wind_speed >= 55:
        return "No Travel"

    if wind_speed >= 45:
        if load_weight > 30000:
            return "No Travel"
        return "Severe"

    if wind_speed >= 35:
        if load_weight > 40000:
            return "Severe"
        return "High"

    if wind_speed >= 25:
        return "Moderate"

    return "Low"


def calculate_rain_risk(rain):

    if rain > 1.00:
        return "No Travel"

    if rain >= 0.50:
        return "Severe"

    if rain >= 0.25:
        return "High"

    if rain >= 0.10:
        return "Moderate"

    return "Low"


def calculate_snow_risk(snow):

    if snow > 3.0:
        return "No Travel"

    if snow >= 2.0:
        return "Severe"

    if snow >= 1.0:
        return "High"

    if snow >= 0.5:
        return "Moderate"

    return "Low"


def calculate_checkpoint_risk(weather, load_weight):

    if (
        isinstance(load_weight, bool)
        or not isinstance(load_weight, (int, float, Decimal))
        or not math.isfinite(load_weight)
        or load_weight <= 0
    ):
        raise ValueError("Load weight must be greater than zero.")

    if not isinstance(weather, dict):
        raise ValueError("Weather measurements must be an object.")

    required_measurements = (
        "wind_speed_mph",
        "rain_inches",
        "snow_inches"
    )

    if any(field not in weather for field in required_measurements):
        raise ValueError("Weather measurements cannot be missing.")

    measurements = [
        weather[field]
        for field in required_measurements
    ]

    if any(
        isinstance(value, bool)
        or not isinstance(value, (int, float, Decimal))
        or not math.isfinite(value)
        or value < 0
        for value in measurements
    ):
        raise ValueError(
            "Weather measurements must be finite and nonnegative."
        )

    wind_speed, rain, snow = measurements

    wind_risk = calculate_wind_risk(wind_speed, load_weight)
    rain_risk = calculate_rain_risk(rain)
    snow_risk = calculate_snow_risk(snow)

    risks = {
        "wind": wind_risk,
        "rain": rain_risk,
        "snow": snow_risk
    }

    overall_risk = max(
        risks.values(),
        key=lambda risk: RISK_LEVELS[risk]
    )

    return {
        "wind_risk": wind_risk,
        "rain_risk": rain_risk,
        "snow_risk": snow_risk,
        "overall_risk": overall_risk
    }