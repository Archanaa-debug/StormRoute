from datetime import date, datetime, timedelta
from unittest.mock import Mock, patch
from zoneinfo import ZoneInfo

from django.core.cache import cache
from django.test import SimpleTestCase
from requests.exceptions import HTTPError

from .services import (
    _required_forecast_days,
    fetch_48_hour_forecast,
    fetch_weather_data,
    fetch_weather_for_checkpoints
)


class WeatherServiceTests(SimpleTestCase):

    def setUp(self):
        cache.clear()
        self.checkpoint = {
            "checkpoint_number": 1,
            "latitude": 12.97,
            "longitude": 77.59,
            "estimated_arrival": "2026-12-16T10:20:00+05:30"
        }

    @staticmethod
    def response(payload):
        response = Mock()
        response.json.return_value = payload
        response.raise_for_status.return_value = None
        return response

    @staticmethod
    def make_hourly(times, snowfall=None):
        size = len(times)
        return {
            "time": times,
            "temperature_2m": [18.0 + index for index in range(size)],
            "rain": [0.1 + index for index in range(size)],
            "snowfall": snowfall or [0.5] * size,
            "wind_speed_10m": [10.0 + index for index in range(size)],
            "weather_code": [1] * size
        }

    @patch("weather.services.requests.get")
    def test_selects_nearest_arrival_hour_and_preserves_inches(
        self,
        mock_get
    ):
        times = [
            "2026-12-16T10:00",
            "2026-12-16T10:30",
            "2026-12-16T11:00"
        ]
        hourly = self.make_hourly(
            times,
            snowfall=[0.1, 0.5, 1.1]
        )
        mock_get.return_value = self.response({"hourly": hourly})

        updated = fetch_weather_for_checkpoints([self.checkpoint])

        self.assertEqual(len(updated), 1)
        self.assertEqual(
            updated[0]["weather"]["forecast_time"],
            "2026-12-16T10:30"
        )
        self.assertEqual(updated[0]["weather"]["temperature_c"], 19.0)
        self.assertEqual(updated[0]["weather"]["wind_speed_mph"], 11.0)
        self.assertEqual(updated[0]["weather"]["rain_inches"], 1.1)
        self.assertEqual(updated[0]["weather"]["snow_inches"], 0.5)
        mock_get.assert_called_once()
        self.assertEqual(
            mock_get.call_args.kwargs["params"]["precipitation_unit"],
            "inch"
        )

    @patch("weather.services.requests.get")
    def test_successful_weather_response_is_cached(self, mock_get):
        hourly = self.make_hourly(["2026-12-16T10:30"])
        mock_get.return_value = self.response({"hourly": hourly})

        first_result = fetch_weather_for_checkpoints([self.checkpoint])
        second_result = fetch_weather_for_checkpoints([self.checkpoint])

        self.assertEqual(first_result, second_result)
        mock_get.assert_called_once()

    @patch("weather.services.requests.get")
    def test_weather_functions_share_cached_response(self, mock_get):
        timezone = ZoneInfo("Asia/Kolkata")
        start = datetime(2026, 12, 16, 10, tzinfo=timezone)
        times = [
            (start.replace(tzinfo=None) + timedelta(hours=hour)).isoformat()
            for hour in range(49)
        ]
        mock_get.return_value = self.response({
            "hourly": self.make_hourly(times)
        })

        weather_result = fetch_weather_for_checkpoints(
            [self.checkpoint],
            start_datetime=start
        )
        forecast_result = fetch_48_hour_forecast(
            [self.checkpoint],
            start,
            35000
        )

        self.assertEqual(len(forecast_result[0]["hourly_forecast"]), 49)
        self.assertIn("weather", weather_result[0])
        mock_get.assert_called_once()

    @patch("weather.services.requests.get")
    def test_failed_weather_response_is_not_cached(self, mock_get):
        response = self.response({})
        response.status_code = 500
        response.headers = {}
        response.text = "provider failure"
        response.raise_for_status.side_effect = HTTPError("provider failure")
        mock_get.return_value = response

        for _ in range(2):
            with self.assertRaises(HTTPError):
                fetch_weather_for_checkpoints([self.checkpoint])

        self.assertEqual(mock_get.call_count, 2)

    @patch("weather.services.requests.get")
    def test_http_429_is_logged_and_original_error_is_raised(self, mock_get):
        response = self.response({})
        response.status_code = 429
        response.headers = {"Retry-After": "60"}
        response.text = "x" * 501
        error = HTTPError("429 Too Many Requests")
        response.raise_for_status.side_effect = error
        mock_get.return_value = response

        with self.assertLogs("weather.services", level="ERROR") as captured:
            with self.assertRaises(HTTPError) as raised:
                fetch_weather_for_checkpoints([self.checkpoint])

        self.assertIs(raised.exception, error)
        log_message = captured.output[0]
        self.assertIn("status=429", log_message)
        self.assertIn("retry_after=60", log_message)
        self.assertIn("checkpoint_locations=1", log_message)
        self.assertIn("x" * 500, log_message)
        self.assertNotIn("x" * 501, log_message)
        self.assertNotIn("api.open-meteo.com", log_message)

    @patch("weather.services.requests.get")
    def test_different_coordinates_use_different_cache_entries(self, mock_get):
        hourly = self.make_hourly(["2026-12-16T10:30"])
        mock_get.return_value = self.response({"hourly": hourly})

        fetch_weather_for_checkpoints([self.checkpoint])
        fetch_weather_for_checkpoints([
            {**self.checkpoint, "latitude": 13.0}
        ])

        self.assertEqual(mock_get.call_count, 2)

    @patch("weather.services.requests.get")
    def test_duplicate_coordinates_are_requested_once_and_keep_checkpoint_order(
        self,
        mock_get
    ):
        checkpoints = [
            self.checkpoint,
            {
                **self.checkpoint,
                "checkpoint_number": 2,
                "estimated_arrival": "2026-12-16T11:00:00+05:30"
            },
            {
                **self.checkpoint,
                "checkpoint_number": 3,
                "latitude": 13.0,
                "longitude": 78.0
            }
        ]
        times = ["2026-12-16T10:00", "2026-12-16T11:00"]
        first_location = self.make_hourly(times)
        second_location = self.make_hourly(times)
        second_location["temperature_2m"] = [28.0, 29.0]
        mock_get.return_value = self.response([
            {"hourly": first_location},
            {"hourly": second_location}
        ])

        updated = fetch_weather_for_checkpoints(checkpoints)

        self.assertEqual(
            [
                checkpoint["weather"]["temperature_c"]
                for checkpoint in updated
            ],
            [18.0, 19.0, 28.0]
        )
        mock_get.assert_called_once()
        self.assertEqual(
            mock_get.call_args.kwargs["params"]["latitude"],
            "12.97,13.0"
        )
        self.assertEqual(
            mock_get.call_args.kwargs["params"]["longitude"],
            "77.59,78.0"
        )

    def test_forecast_days_cover_departure_window_and_latest_eta(self):
        timezone = ZoneInfo("Asia/Kolkata")
        checkpoints = [{
            **self.checkpoint,
            "estimated_arrival": "2026-12-23T09:00:00+05:30"
        }]
        start = datetime(2026, 12, 20, 10, tzinfo=timezone)

        forecast_days = _required_forecast_days(
            checkpoints,
            start,
            date(2026, 12, 17)
        )

        self.assertEqual(forecast_days, 7)

    def test_forecast_horizon_accepts_provider_maximum(self):
        timezone = ZoneInfo("Asia/Kolkata")
        start = datetime(2026, 12, 30, 10, tzinfo=timezone)

        forecast_days = _required_forecast_days(
            [self.checkpoint],
            start,
            date(2026, 12, 17)
        )

        self.assertEqual(forecast_days, 16)

    def test_forecast_horizon_rejects_dates_beyond_provider_limit(self):
        timezone = ZoneInfo("Asia/Kolkata")
        start = datetime(2026, 12, 31, 10, tzinfo=timezone)

        with self.assertRaisesRegex(ValueError, "16-day forecast limit"):
            _required_forecast_days(
                [self.checkpoint],
                start,
                date(2026, 12, 17)
            )

    @patch("weather.services._required_forecast_days", return_value=7)
    @patch("weather.services.requests.get")
    def test_calculated_forecast_days_are_sent_to_provider(
        self,
        mock_get,
        mock_required_forecast_days
    ):
        timezone = ZoneInfo("Asia/Kolkata")
        start = datetime(2026, 12, 20, 10, tzinfo=timezone)
        mock_get.return_value = self.response({"hourly": {}})

        fetch_weather_data([self.checkpoint], start)

        self.assertEqual(
            mock_get.call_args.kwargs["params"]["forecast_days"],
            7
        )
        mock_required_forecast_days.assert_called_once()

    @patch("weather.services.requests.get")
    def test_matches_each_location_to_its_checkpoint(self, mock_get):
        checkpoints = [
            self.checkpoint,
            {**self.checkpoint, "checkpoint_number": 2, "latitude": 13.0}
        ]
        times = ["2026-12-16T10:30"]
        first = self.make_hourly(times)
        second = self.make_hourly(times)
        second["wind_speed_10m"] = [42.0]
        mock_get.return_value = self.response([
            {"hourly": first},
            {"hourly": second}
        ])

        updated = fetch_weather_for_checkpoints(checkpoints)

        self.assertEqual(
            [checkpoint["weather"]["wind_speed_mph"] for checkpoint in updated],
            [10.0, 42.0]
        )

    @patch("weather.services.requests.get")
    def test_missing_hourly_fields_raise_value_error(self, mock_get):
        hourly = self.make_hourly(["2026-12-16T10:30"])
        del hourly["temperature_2m"]
        mock_get.return_value = self.response({"hourly": hourly})

        with self.assertRaisesRegex(ValueError, "temperature_2m"):
            fetch_weather_for_checkpoints([self.checkpoint])

    @patch("weather.services.requests.get")
    def test_null_hourly_measurements_raise_value_error(self, mock_get):
        hourly = self.make_hourly(["2026-12-16T10:30"])
        hourly["snowfall"] = [None]
        mock_get.return_value = self.response({"hourly": hourly})

        with self.assertRaisesRegex(ValueError, "snowfall"):
            fetch_weather_for_checkpoints([self.checkpoint])

    @patch("weather.services.requests.get")
    def test_hourly_time_outside_tolerance_raises_value_error(self, mock_get):
        hourly = self.make_hourly(["2026-12-16T09:00"])
        mock_get.return_value = self.response({"hourly": hourly})

        with self.assertRaisesRegex(ValueError, "No suitable hourly forecast"):
            fetch_weather_for_checkpoints([self.checkpoint])

    @patch("weather.services.requests.get")
    def test_returns_exactly_hours_zero_through_48(self, mock_get):
        timezone = ZoneInfo("Asia/Kolkata")
        requested_start = datetime(
            2026, 12, 16, 10, 42, tzinfo=timezone
        )
        api_start = requested_start.replace(
            minute=0,
            second=0,
            microsecond=0,
            tzinfo=None
        )
        times = [
            (api_start + timedelta(hours=hour)).isoformat()
            for hour in range(49)
        ]
        hourly = self.make_hourly(times)
        hourly["snowfall"] = [0.5] * 49
        mock_get.return_value = self.response({"hourly": hourly})

        updated = fetch_48_hour_forecast(
            [self.checkpoint],
            requested_start,
            35000
        )
        forecasts = updated[0]["hourly_forecast"]

        self.assertEqual(len(forecasts), 49)
        self.assertEqual(forecasts[0]["forecast_hour"], 0)
        self.assertEqual(forecasts[-1]["forecast_hour"], 48)
        self.assertEqual(
            forecasts[0]["forecast_time"],
            "2026-12-16T10:00:00+05:30"
        )
        self.assertEqual(forecasts[48]["snow_inches"], 0.5)
        self.assertEqual(forecasts[48]["risk"]["snow_risk"], "Moderate")

    @patch("weather.services.requests.get")
    def test_incomplete_48_hour_series_raises_value_error(self, mock_get):
        timezone = ZoneInfo("Asia/Kolkata")
        start = datetime(2026, 12, 16, 10, tzinfo=timezone)
        times = [
            (start.replace(tzinfo=None) + timedelta(hours=hour)).isoformat()
            for hour in range(49)
        ]
        hourly = self.make_hourly(times)
        hourly["wind_speed_10m"] = [10.0] * 48
        mock_get.return_value = self.response({"hourly": hourly})

        with self.assertRaisesRegex(ValueError, "wind_speed_10m"):
            fetch_48_hour_forecast([self.checkpoint], start, 35000)

    @patch("weather.services.requests.get")
    def test_large_checkpoint_batch_is_processed_in_single_request(
        self,
        mock_get
    ):
        timezone = ZoneInfo("Asia/Kolkata")
        start = datetime(2026, 12, 16, 10, tzinfo=timezone)
        api_start = start.replace(tzinfo=None)
        times = [
            (api_start + timedelta(hours=hour)).isoformat()
            for hour in range(49)
        ]
        location_data = {"hourly": self.make_hourly(times)}
        checkpoints = [
            {
                **self.checkpoint,
                "checkpoint_number": number,
                "latitude": 12.0 + number / 1000
            }
            for number in range(100)
        ]
        mock_get.return_value = self.response(
            [location_data] * len(checkpoints)
        )

        updated = fetch_48_hour_forecast(checkpoints, start, 35000)

        self.assertEqual(len(updated), 100)
        self.assertEqual(
            sum(len(item["hourly_forecast"]) for item in updated),
            4900
        )
        mock_get.assert_called_once()

    @patch("weather.services.requests.get")
    def test_empty_checkpoint_input_does_not_call_provider(self, mock_get):
        self.assertEqual(fetch_weather_for_checkpoints([]), [])
        self.assertEqual(fetch_48_hour_forecast(
            [],
            datetime.now(ZoneInfo("Asia/Kolkata")),
            35000
        ), [])
        mock_get.assert_not_called()
