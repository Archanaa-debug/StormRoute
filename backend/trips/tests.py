from datetime import datetime, timedelta, timezone
from unittest.mock import Mock, patch

import requests
from django.test import SimpleTestCase
from rest_framework.test import APIClient


def make_route(route_id, duration_minutes):
    return {
        "route_id": route_id,
        "route_name": f"Route {route_id}",
        "distance_miles": 69.1,
        "duration_minutes": duration_minutes,
        "duration_seconds": duration_minutes * 60,
        "distance_km": 111.2,
        "geometry": [[77.5, 12.9], [78.5, 12.9]],
        "instructions": [{
            "interval": [0, 1],
            "time": duration_minutes * 60 * 1000
        }]
    }


class TripAnalysisEndpointTests(SimpleTestCase):

    def setUp(self):
        self.client = APIClient()
        self.payload = {
            "origin": "Bengaluru",
            "destination": "Mysuru",
            "departure_datetime": "2026-12-16T10:00:00+05:30",
            "load_weight": "35000",
            "checkpoint_interval": 10
        }

    @patch("trips.views.geocode_location")
    @patch("trips.views.get_routes")
    @patch("trips.views.fetch_weather_data")
    @patch("trips.views.fetch_weather_for_checkpoints")
    @patch("trips.views.fetch_48_hour_forecast")
    def test_analysis_preserves_three_routes_and_associates_forecasts(
        self,
        mock_fetch_forecast,
        mock_fetch_weather,
        mock_fetch_data,
        mock_get_routes,
        mock_geocode
    ):
        mock_geocode.side_effect = [
            {"longitude": 77.5, "latitude": 12.9, "label": "Bengaluru"},
            {"longitude": 78.5, "latitude": 12.3, "label": "Mysuru"}
        ]
        mock_get_routes.return_value = [
            make_route(1, 60),
            make_route(2, 120),
            make_route(3, 180)
        ]

        def weather_for_all(checkpoints, weather_data=None):
            return [
                {
                    **checkpoint,
                    "weather": {
                        "temperature_c": 20,
                        "wind_speed_mph": 10,
                        "rain_inches": 0,
                        "snow_inches": 0,
                        "weather_code": 1
                    }
                }
                for checkpoint in checkpoints
            ]

        mock_fetch_weather.side_effect = weather_for_all

        def forecast_for_all(
            checkpoints,
            start_datetime,
            load_weight,
            weather_data=None
        ):
            forecast_start = datetime(
                2026, 12, 16, 10, tzinfo=timezone(timedelta(hours=5, minutes=30))
            )
            return [
                {
                    **checkpoint,
                    "hourly_forecast": [
                        {
                            "forecast_hour": hour,
                            "forecast_time": (
                                forecast_start + timedelta(hours=hour)
                            ).isoformat(),
                            "temperature_c": index,
                            "wind_speed_mph": 10,
                            "rain_inches": 0,
                            "snow_inches": 0,
                            "risk": {
                                "wind_risk": "Low",
                                "rain_risk": "Low",
                                "snow_risk": "Low",
                                "overall_risk": "Low"
                            }
                        }
                        for hour in range(49)
                    ]
                }
                for index, checkpoint in enumerate(checkpoints)
            ]

        mock_fetch_forecast.side_effect = forecast_for_all
        mock_fetch_data.return_value = object()

        response = self.client.post(
            "/api/trips/analyze/",
            self.payload,
            format="json"
        )

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["status"], "success")
        self.assertEqual(body["route_count"], 3)
        self.assertEqual(
            [route["route_id"] for route in body["routes"]],
            [1, 2, 3]
        )
        self.assertEqual(body["weather_status"], "available")
        self.assertEqual(body["heatmap_status"], "available")
        self.assertEqual(body["recommendation"]["recommended_route"], 1)

        checkpoints_per_route = body["routes"][0]["checkpoint_count"]
        self.assertGreater(checkpoints_per_route, 0)
        self.assertEqual(
            body["routes"][0]["checkpoints"][0]
            ["hourly_forecast"][48]["temperature_c"],
            0
        )
        self.assertEqual(
            body["routes"][1]["checkpoints"][0]
            ["hourly_forecast"][48]["temperature_c"],
            checkpoints_per_route
        )
        self.assertEqual(
            len(body["routes"][2]["checkpoints"][0]["hourly_forecast"]),
            49
        )
        mock_get_routes.assert_called_once()
        mock_fetch_data.assert_called_once()
        mock_fetch_weather.assert_called_once()
        mock_fetch_forecast.assert_called_once()
        self.assertIs(
            mock_fetch_weather.call_args.kwargs["weather_data"],
            mock_fetch_data.return_value
        )
        self.assertIs(
            mock_fetch_forecast.call_args.kwargs["weather_data"],
            mock_fetch_data.return_value
        )

    @patch("trips.views.geocode_location")
    def test_invalid_trip_input_is_rejected_before_provider_calls(
        self,
        mock_geocode
    ):
        response = self.client.post(
            "/api/trips/analyze/",
            {"origin": "Bengaluru"},
            format="json"
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["status"], "error")
        mock_geocode.assert_not_called()

    @patch("trips.views.geocode_location")
    def test_geocoding_timeout_returns_gateway_error(self, mock_geocode):
        mock_geocode.side_effect = requests.Timeout("provider timeout")

        response = self.client.post(
            "/api/trips/analyze/",
            self.payload,
            format="json"
        )

        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.json()["status"], "error")
        self.assertIn("unavailable", response.json()["message"])

    @patch("trips.views.geocode_location")
    def test_provider_failure_logs_stage_and_status_without_details(
        self,
        mock_geocode
    ):
        error = requests.HTTPError("sensitive provider details")
        error.response = Mock(
            status_code=401,
            url="https://provider.example/search?key=redacted"
        )
        mock_geocode.side_effect = error

        with self.assertLogs("trips.views", level="ERROR") as captured:
            response = self.client.post(
                "/api/trips/analyze/",
                self.payload,
                format="json"
            )

        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.json(), {
            "status": "error",
            "message": "Origin geocoding service is unavailable (HTTP 401)."
        })
        self.assertEqual(
            captured.output,
            ["ERROR:trips.views:origin geocoding failed with HTTP 401"]
        )
        self.assertNotIn("sensitive provider details", captured.output[0])
        self.assertNotIn("key=redacted", captured.output[0])

    @patch("trips.views.geocode_location")
    @patch("trips.views.get_routes")
    @patch("trips.views.fetch_weather_data")
    @patch("trips.views.fetch_weather_for_checkpoints")
    @patch("trips.views.fetch_48_hour_forecast")
    def test_weather_failure_keeps_routes_but_withholds_recommendation(
        self,
        mock_fetch_forecast,
        mock_fetch_weather,
        mock_fetch_data,
        mock_get_routes,
        mock_geocode
    ):
        mock_geocode.side_effect = [
            {"longitude": 77.5, "latitude": 12.9, "label": "Bengaluru"},
            {"longitude": 78.5, "latitude": 12.3, "label": "Mysuru"}
        ]
        mock_get_routes.return_value = [make_route(1, 60)]
        error = requests.HTTPError("429 Too Many Requests")
        error.response = Mock(status_code=429)
        mock_fetch_data.side_effect = error

        response = self.client.post(
            "/api/trips/analyze/",
            self.payload,
            format="json"
        )

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["weather_status"], "unavailable")
        self.assertEqual(body["heatmap_status"], "unavailable")
        self.assertIsNone(body["recommendation"]["recommended_route"])
        self.assertNotIn("risk", body["routes"][0]["checkpoints"][0])
        self.assertEqual(
            body["weather_error"],
            "Weather data is temporarily unavailable due to high demand. "
            "Please try again later."
        )
        self.assertEqual(body["heatmap_error"], body["weather_error"])
        mock_fetch_data.assert_called_once()
        mock_fetch_weather.assert_not_called()
        mock_fetch_forecast.assert_not_called()
