import requests

from datetime import datetime, timedelta
import math
from zoneinfo import ZoneInfo

from risk_engine.services import calculate_checkpoint_risk


OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"

INDIA_TIMEZONE = ZoneInfo("Asia/Kolkata")

def _normalize_weather_locations(weather_data, checkpoint_count):
    if isinstance(weather_data, dict):
        weather_data = [weather_data]

    if (
        not isinstance(weather_data, list)
        or len(weather_data) != checkpoint_count
        or any(not isinstance(location, dict) for location in weather_data)
    ):
        raise ValueError(
            "Weather response does not match checkpoint count."
        )

    return weather_data


def _hourly_value(hourly, field, index, checkpoint_number):
    values = hourly.get(field)

    if not isinstance(values, list) or index >= len(values):
        raise ValueError(
            f"Hourly {field} data is unavailable for checkpoint "
            f"{checkpoint_number}."
        )

    value = values[index]

    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
    ):
        raise ValueError(
            f"Hourly {field} data is invalid for checkpoint "
            f"{checkpoint_number}."
        )

    return value


def fetch_weather_for_checkpoints(checkpoints):

    """
    Fetch hourly weather forecasts for multiple route checkpoints.

    Selects weather according to each checkpoint's
    estimated arrival time.
    """

    if not checkpoints:
        return []

    latitudes = []
    longitudes = []

    for checkpoint in checkpoints:

        latitudes.append(str(checkpoint["latitude"]))
        longitudes.append(str(checkpoint["longitude"]))

    params = {
        "latitude": ",".join(latitudes),
        "longitude": ",".join(longitudes),

        "hourly": (
            "temperature_2m,"
            "rain,"
            "snowfall,"
            "wind_speed_10m,"
            "weather_code"
        ),

        "wind_speed_unit": "mph",
        "precipitation_unit": "inch",
        "timezone": "Asia/Kolkata",
        "forecast_days": 16
    }

    response = requests.get(
        OPEN_METEO_URL,
        params=params,
        timeout=60
    )

    response.raise_for_status()

    weather_data = _normalize_weather_locations(
        response.json(),
        len(checkpoints)
    )

    updated_checkpoints = []

    for index, checkpoint in enumerate(checkpoints):

        location_weather = weather_data[index]

        hourly = location_weather.get("hourly")

        if not isinstance(hourly, dict):
            raise ValueError(
                "Hourly weather data is unavailable."
            )

        weather_times = hourly.get("time")

        if not isinstance(weather_times, list) or not weather_times:
            raise ValueError(
                "Hourly weather data is unavailable."
            )

        arrival_time = datetime.fromisoformat(
            checkpoint["estimated_arrival"]
        )

        if arrival_time.tzinfo is None:
            raise ValueError(
                "Checkpoint arrival time must include timezone."
            )

        arrival_time = arrival_time.astimezone(
            INDIA_TIMEZONE
        )

        local_arrival_time = arrival_time.replace(
            tzinfo=None
        )

        forecast_times = [
            datetime.fromisoformat(value)
            for value in weather_times
        ]

        forecast_index = min(
            range(len(forecast_times)),
            key=lambda i: abs(
                (forecast_times[i] - local_arrival_time)
                .total_seconds()
            )
        )

        selected_forecast_time = forecast_times[forecast_index]

        time_difference = abs(
            (
                selected_forecast_time - local_arrival_time
            ).total_seconds()
        )

        if time_difference > 1800:
            raise ValueError(
                "No suitable hourly forecast for checkpoint "
                f"{checkpoint['checkpoint_number']}."
            )

        checkpoint_number = checkpoint["checkpoint_number"]
        wind_speed = _hourly_value(
            hourly, "wind_speed_10m", forecast_index, checkpoint_number
        )
        rain = _hourly_value(
            hourly, "rain", forecast_index, checkpoint_number
        )
        snowfall_inches = _hourly_value(
            hourly, "snowfall", forecast_index, checkpoint_number
        )
        temperature = _hourly_value(
            hourly, "temperature_2m", forecast_index, checkpoint_number
        )
        weather_code = _hourly_value(
            hourly, "weather_code", forecast_index, checkpoint_number
        )

        updated_checkpoint = checkpoint.copy()

        updated_checkpoint["weather"] = {

            "forecast_time": weather_times[forecast_index],

            "temperature_c": temperature,

            "wind_speed_mph": wind_speed,

            "rain_inches": rain,

            "snow_inches": round(
                snowfall_inches, 4
            ),

            "weather_code": weather_code
        }

        updated_checkpoints.append(updated_checkpoint)

    return updated_checkpoints


def fetch_48_hour_forecast(checkpoints, start_datetime, load_weight):

    """
    Fetch hourly weather forecasts for the next 48 hours
    at every route checkpoint.

    Hour 0 represents the starting forecast time.
    Hour 48 represents 48 hours after that time.

    Calculates wind, rain, snow and overall risk
    for every checkpoint and forecast hour.
    """

    if not checkpoints:
        return []

    if start_datetime.tzinfo is None:
        raise ValueError(
            "Start datetime must include timezone."
        )

    if load_weight <= 0:
        raise ValueError(
            "Load weight must be greater than zero."
        )

    start_datetime = start_datetime.astimezone(
        INDIA_TIMEZONE
    )

    start_datetime = start_datetime.replace(
        minute=0,
        second=0,
        microsecond=0
    )

    latitudes = []
    longitudes = []

    for checkpoint in checkpoints:

        latitudes.append(str(checkpoint["latitude"]))
        longitudes.append(str(checkpoint["longitude"]))

    params = {

        "latitude": ",".join(latitudes),

        "longitude": ",".join(longitudes),

        "hourly": (
            "temperature_2m,"
            "rain,"
            "snowfall,"
            "wind_speed_10m,"
            "weather_code"
        ),

        "wind_speed_unit": "mph",

        "precipitation_unit": "inch",

        "timezone": "Asia/Kolkata",

        "forecast_days": 16
    }

    response = requests.get(
        OPEN_METEO_URL,
        params=params,
        timeout=60
    )

    response.raise_for_status()

    weather_data = _normalize_weather_locations(
        response.json(),
        len(checkpoints)
    )

    updated_checkpoints = []

    for index, checkpoint in enumerate(checkpoints):

        location_weather = weather_data[index]

        hourly = location_weather.get("hourly")

        if not isinstance(hourly, dict):
            raise ValueError(
                "Hourly forecast data is unavailable."
            )

        weather_times = hourly.get("time")

        if not isinstance(weather_times, list) or not weather_times:
            raise ValueError(
                "Hourly forecast data is unavailable."
            )

        forecast_times = [
            datetime.fromisoformat(value).replace(
                tzinfo=INDIA_TIMEZONE
            )
            for value in weather_times
        ]

        checkpoint_forecasts = []

        for hour in range(49):

            target_time = start_datetime + timedelta(
                hours=hour
            )

            matching_indices = [
                i
                for i, forecast_time in enumerate(forecast_times)
                if forecast_time == target_time
            ]

            if not matching_indices:
                raise ValueError(
                    f"Forecast unavailable for hour {hour} "
                    f"at checkpoint {checkpoint['checkpoint_number']}."
                )

            forecast_index = matching_indices[0]

            checkpoint_number = checkpoint["checkpoint_number"]
            wind_speed = _hourly_value(
                hourly, "wind_speed_10m", forecast_index, checkpoint_number
            )
            rain = _hourly_value(
                hourly, "rain", forecast_index, checkpoint_number
            )
            snowfall_inches = _hourly_value(
                hourly, "snowfall", forecast_index, checkpoint_number
            )
            temperature = _hourly_value(
                hourly, "temperature_2m", forecast_index, checkpoint_number
            )
            weather_code = _hourly_value(
                hourly, "weather_code", forecast_index, checkpoint_number
            )

            weather = {

                "temperature_c": temperature,

                "wind_speed_mph": wind_speed,

                "rain_inches": rain,

                "snow_inches": round(
                    snowfall_inches, 4
                ),

                "weather_code": weather_code

            }

            risk = calculate_checkpoint_risk(
                weather,
                load_weight
            )

            checkpoint_forecasts.append({

                "forecast_hour": hour,

                "forecast_time": target_time.isoformat(),

                **weather,

                "risk": risk

            })

        updated_checkpoint = checkpoint.copy()

        updated_checkpoint["hourly_forecast"] = (
            checkpoint_forecasts
        )

        updated_checkpoints.append(updated_checkpoint)

    return updated_checkpoints