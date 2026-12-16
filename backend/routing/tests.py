from datetime import datetime, timezone
from unittest.mock import Mock, patch

import requests
from django.test import SimpleTestCase, override_settings

from .checkpoint_service import (
    calculate_checkpoint_etas,
    generate_checkpoints
)
from .services import (
    GRAPHHOPPER_GEOCODE_URL,
    GRAPHHOPPER_ROUTE_URL,
    geocode_location,
    get_routes
)


class CheckpointServiceTests(SimpleTestCase):

    def test_supported_intervals_place_checkpoints_by_distance(self):
        geometry = [[0, 0], [2, 0]]

        for interval in (10, 25, 50):
            with self.subTest(interval=interval):
                result = generate_checkpoints(geometry, interval)
                distances = [
                    checkpoint["distance_from_origin_miles"]
                    for checkpoint in result["checkpoints"]
                ]

                self.assertGreater(result["checkpoint_count"], 0)
                self.assertTrue(
                    all(distance % interval == 0 for distance in distances)
                )
                self.assertTrue(
                    all(
                        first < second
                        for first, second in zip(distances, distances[1:])
                    )
                )
                self.assertLessEqual(
                    distances[-1],
                    result["total_geometry_distance_miles"]
                )

    def test_invalid_interval_or_geometry_is_rejected(self):
        with self.assertRaises(ValueError):
            generate_checkpoints([[0, 0], [1, 0]], 15)

        with self.assertRaises(ValueError):
            generate_checkpoints([[0, 0]], 10)

    def test_checkpoint_eta_uses_instruction_time_proportionally(self):
        geometry = [[0, 0], [1, 0]]
        generated = generate_checkpoints(geometry, 10)
        departure = datetime(2026, 12, 16, 0, 0, tzinfo=timezone.utc)

        checkpoints = calculate_checkpoint_etas(
            geometry,
            generated["checkpoints"],
            [{"interval": [0, 1], "time": 3600000}],
            departure
        )

        first_checkpoint = checkpoints[0]
        expected_minutes = (
            10 / generated["total_geometry_distance_miles"] * 60
        )
        self.assertAlmostEqual(
            first_checkpoint["elapsed_minutes"],
            expected_minutes,
            places=2
        )
        self.assertIn("+00:00", first_checkpoint["estimated_arrival"])

    def test_eta_requires_timezone_and_valid_instructions(self):
        geometry = [[0, 0], [1, 0]]
        checkpoints = generate_checkpoints(geometry, 10)["checkpoints"]

        with self.assertRaises(ValueError):
            calculate_checkpoint_etas(
                geometry,
                checkpoints,
                [{"interval": [0, 1], "time": 3600000}],
                datetime(2026, 12, 16)
            )

        with self.assertRaises(ValueError):
            calculate_checkpoint_etas(
                geometry,
                checkpoints,
                [],
                datetime(2026, 12, 16, tzinfo=timezone.utc)
            )


class RoutingProviderTests(SimpleTestCase):

    @override_settings(GRAPHHOPPER_API_KEY="test-geocoding-key")
    @patch("routing.services.requests.get")
    def test_geocodes_location_with_expected_provider_request(self, mock_get):
        response = Mock()
        response.json.return_value = {
            "hits": [{
                "point": {"lng": 77.59, "lat": 12.97},
                "name": "Bengaluru"
            }]
        }
        mock_get.return_value = response

        result = geocode_location("Bengaluru")

        self.assertEqual(result["longitude"], 77.59)
        self.assertEqual(result["latitude"], 12.97)
        self.assertEqual(result["label"], "Bengaluru")
        mock_get.assert_called_once()
        self.assertEqual(
            mock_get.call_args.args[0],
            GRAPHHOPPER_GEOCODE_URL
        )
        self.assertEqual(
            mock_get.call_args.kwargs["params"],
            {
                "q": "Bengaluru, India",
                "locale": "en",
                "limit": 1,
                "key": "test-geocoding-key"
            }
        )
        self.assertEqual(mock_get.call_args.kwargs["timeout"], 20)

    @override_settings(GRAPHHOPPER_API_KEY=None)
    def test_geocoding_requires_configured_key(self):
        with self.assertRaisesRegex(ValueError, "GraphHopper API key is missing"):
            geocode_location("Bengaluru")

    @override_settings(GRAPHHOPPER_API_KEY="test-routing-key")
    @patch("routing.services.requests.post")
    def test_requests_and_returns_up_to_three_alternative_routes(
        self,
        mock_post
    ):
        paths = [
            {
                "points": {"coordinates": [[77.5, 12.9], [77.6, 13.0]]},
                "distance": 100000 + index * 1000,
                "time": 3600000 + index * 60000,
                "instructions": []
            }
            for index in range(3)
        ]
        response = Mock()
        response.json.return_value = {"paths": paths}
        mock_post.return_value = response

        routes = get_routes(
            {"longitude": 77.5, "latitude": 12.9},
            {"longitude": 77.6, "latitude": 13.0}
        )

        self.assertEqual(len(routes), 3)
        self.assertEqual(
            [route["route_id"] for route in routes],
            [1, 2, 3]
        )
        self.assertEqual(routes[0]["distance_miles"], 62.14)
        self.assertEqual(
            mock_post.call_args.args[0],
            GRAPHHOPPER_ROUTE_URL
        )
        payload = mock_post.call_args.kwargs["json"]
        self.assertEqual(payload["profile"], "car")
        self.assertEqual(payload["alternative_route.max_paths"], 3)
        self.assertEqual(mock_post.call_args.kwargs["timeout"], 60)

    @override_settings(GRAPHHOPPER_API_KEY=None)
    def test_routing_requires_configured_key(self):
        with self.assertRaisesRegex(ValueError, "API key is missing"):
            get_routes(
                {"longitude": 0, "latitude": 0},
                {"longitude": 1, "latitude": 1}
            )

    @override_settings(GRAPHHOPPER_API_KEY="test-routing-key")
    @patch("routing.services.requests.post")
    def test_empty_provider_route_result_is_rejected(self, mock_post):
        response = Mock()
        response.json.return_value = {"paths": []}
        mock_post.return_value = response

        with self.assertRaisesRegex(ValueError, "did not return any routes"):
            get_routes(
                {"longitude": 0, "latitude": 0},
                {"longitude": 1, "latitude": 1}
            )

    @override_settings(GRAPHHOPPER_API_KEY="test-routing-key")
    @patch("routing.services.requests.post")
    def test_http_errors_are_not_silently_swallowed(self, mock_post):
        response = Mock()
        response.raise_for_status.side_effect = requests.HTTPError("rate limited")
        mock_post.return_value = response

        with self.assertRaises(requests.HTTPError):
            get_routes(
                {"longitude": 0, "latitude": 0},
                {"longitude": 1, "latitude": 1}
            )
