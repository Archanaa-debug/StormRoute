import hashlib
import json
import logging
import requests

from datetime import date, datetime, timedelta
from django.core.cache import cache
import math
from zoneinfo import ZoneInfo

from risk_engine.services import calculate_checkpoint_risk


OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
logger = logging.getLogger(__name__)
_WEATHER_CACHE_TIMEOUT = 900
_WEATHER_API_PARAMS = {
    "hourly": (
        "temperature_2m,"
        "rain,"
        "snowfall,"
        "wind_speed_10m,"
        "weather_code"
    ),
    "wind_speed_unit": "mph",
    "precipitation_unit": "inch",
    "timezone": "Asia/Kolkata"
}

_MAX_FORECAST_DAYS = 16
INDIA_TIMEZONE = ZoneInfo("Asia/Kolkata")


def _weather_cache_key(params):
    cache_data = json.dumps(
        {"url": OPEN_METEO_URL, "params": params},
        sort_keys=True,
        separators=(",", ":")
    ).encode("utf-8")
    return "stormroute:open-meteo:" + hashlib.sha256(cache_data).hexdigest()


def _required_forecast_days(
    checkpoints,
    start_datetime=None,
    current_date=None
):
    if start_datetime is not None and start_datetime.tzinfo is None:
        raise ValueError("Start datetime must include timezone.")

    forecast_ends = []

    for checkpoint in checkpoints:
        estimated_arrival = checkpoint.get("estimated_arrival")

        if estimated_arrival is None:
            continue

        arrival = datetime.fromisoformat(estimated_arrival)
        if arrival.tzinfo is None:
            raise ValueError("Checkpoint arrival time must include timezone.")
        forecast_ends.append(arrival)

    if start_datetime is not None:
        forecast_ends.append(start_datetime + timedelta(hours=48))

    if not forecast_ends:
        return 1

    if current_date is None:
        current_date = datetime.now(INDIA_TIMEZONE).date()

    forecast_end_date = max(forecast_ends).astimezone(INDIA_TIMEZONE).date()
    forecast_days = max(1, (forecast_end_date - current_date).days + 1)

    if forecast_days > _MAX_FORECAST_DAYS:
        raise ValueError(
            "Weather forecasts are unavailable because the requested trip "
            "extends beyond Open-Meteo's 16-day forecast limit."
        )

    return forecast_days


def _deduplicate_checkpoint_locations(checkpoints):
    unique_checkpoints = []
    checkpoint_indexes = []
    indexes_by_coordinate = {}

    for checkpoint in checkpoints:
        coordinate = (
            float(checkpoint["latitude"]),
            float(checkpoint["longitude"])
        )

        if coordinate not in indexes_by_coordinate:
            indexes_by_coordinate[coordinate] = len(unique_checkpoints)
            unique_checkpoints.append(checkpoint)

        checkpoint_indexes.append(indexes_by_coordinate[coordinate])

    return unique_checkpoints, checkpoint_indexes


def _fetch_weather_data(checkpoints, start_datetime=None):
    unique_checkpoints, checkpoint_indexes = (
        _deduplicate_checkpoint_locations(checkpoints)
    )
    forecast_days = _required_forecast_days(
        checkpoints,
        start_datetime
    )
    params = {
        "latitude": ",".join(
            str(checkpoint["latitude"])
            for checkpoint in unique_checkpoints
        ),
        "longitude": ",".join(
            str(checkpoint["longitude"])
            for checkpoint in unique_checkpoints
        ),
        "forecast_days": forecast_days,
        **_WEATHER_API_PARAMS
    }
    cache_key = _weather_cache_key(params)
    cached_weather_data = cache.get(cache_key)

    if cached_weather_data is None:
        response = requests.get(
            OPEN_METEO_URL,
            params=params,
            timeout=60
        )
        try:
            response.raise_for_status()
        except requests.HTTPError:
            logger.error(
                "Open-Meteo request failed: status=%s retry_after=%s "
                "checkpoint_locations=%s response_body=%r",
                response.status_code,
                response.headers.get("Retry-After"),
                len(unique_checkpoints),
                response.text[:500],
            )
            raise

        cached_weather_data = _normalize_weather_locations(
            response.json(),
            len(unique_checkpoints)
        )
        cache.set(
            cache_key,
            cached_weather_data,
            timeout=_WEATHER_CACHE_TIMEOUT
        )

    return [
        cached_weather_data[index]
        for index in checkpoint_indexes
    ]


def fetch_weather_data(checkpoints, start_datetime=None):
    if not checkpoints:
        return []

    return _fetch_weather_data(checkpoints, start_datetime)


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


def fetch_weather_for_checkpoints(
    checkpoints,
    start_datetime=None,
    weather_data=None
):

    """
    Fetch hourly weather forecasts for multiple route checkpoints.

    Selects weather according to each checkpoint's
    estimated arrival time.
    """

    if not checkpoints:
        return []

    if weather_data is None:
        weather_data = fetch_weather_data(checkpoints, start_datetime)
    else:
        weather_data = _normalize_weather_locations(
            weather_data,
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


def fetch_48_hour_forecast(
    checkpoints,
    start_datetime,
    load_weight,
    weather_data=None
):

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

    if weather_data is None:
        weather_data = fetch_weather_data(checkpoints, start_datetime)
    else:
        weather_data = _normalize_weather_locations(
            weather_data,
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