import math
from decimal import Decimal

from django.test import SimpleTestCase

from .services import (
    calculate_checkpoint_risk,
    calculate_rain_risk,
    calculate_snow_risk,
    calculate_wind_risk
)


class RiskThresholdTests(SimpleTestCase):

    def test_wind_threshold_boundaries(self):
        cases = [
            (24.99, "Low"),
            (25, "Moderate"),
            (34.99, "Moderate"),
            (35, "High"),
            (44.99, "High"),
            (45, "Severe"),
            (54.99, "Severe"),
            (55, "No Travel")
        ]

        for wind_speed, expected in cases:
            with self.subTest(wind_speed=wind_speed):
                self.assertEqual(
                    calculate_wind_risk(wind_speed, 30000),
                    expected
                )

    def test_load_adjustments_use_strict_weight_boundaries(self):
        self.assertEqual(calculate_wind_risk(45, 30000), "Severe")
        self.assertEqual(calculate_wind_risk(45, 30000.01), "No Travel")
        self.assertEqual(calculate_wind_risk(35, 40000), "High")
        self.assertEqual(calculate_wind_risk(35, 40000.01), "Severe")
        self.assertEqual(calculate_wind_risk(55, 1), "No Travel")

    def test_rain_threshold_boundaries(self):
        cases = [
            (0.0999, "Low"),
            (0.10, "Moderate"),
            (0.2499, "Moderate"),
            (0.25, "High"),
            (0.4999, "High"),
            (0.50, "Severe"),
            (1.00, "Severe"),
            (1.0001, "No Travel")
        ]

        for rainfall, expected in cases:
            with self.subTest(rainfall=rainfall):
                self.assertEqual(calculate_rain_risk(rainfall), expected)

    def test_snow_threshold_boundaries(self):
        cases = [
            (0.4999, "Low"),
            (0.5, "Moderate"),
            (0.9999, "Moderate"),
            (1.0, "High"),
            (1.9999, "High"),
            (2.0, "Severe"),
            (3.0, "Severe"),
            (3.0001, "No Travel")
        ]

        for snowfall, expected in cases:
            with self.subTest(snowfall=snowfall):
                self.assertEqual(calculate_snow_risk(snowfall), expected)

    def test_missing_nonfinite_and_negative_weather_is_rejected(self):
        for value in (None, float("nan"), float("inf"), -0.01):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    calculate_checkpoint_risk({
                        "wind_speed_mph": value,
                        "rain_inches": 0,
                        "snow_inches": 0
                    }, Decimal("35000"))

        with self.assertRaises(ValueError):
            calculate_checkpoint_risk({
                "wind_speed_mph": 0,
                "rain_inches": 0
            }, Decimal("35000"))

    def test_invalid_load_weight_is_rejected(self):
        weather = {
            "wind_speed_mph": 0,
            "rain_inches": 0,
            "snow_inches": 0
        }

        for load_weight in (0, -1, float("nan"), math.inf, True):
            with self.subTest(load_weight=load_weight):
                with self.assertRaises(ValueError):
                    calculate_checkpoint_risk(weather, load_weight)
