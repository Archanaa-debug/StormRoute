from django.test import SimpleTestCase

from .services import (
    calculate_route_risk_summary,
    recommend_best_route
)


def make_route(route_id, risks, duration_minutes=60):
    return {
        "route_id": route_id,
        "route_name": f"Route {route_id}",
        "distance_miles": 100,
        "duration_minutes": duration_minutes,
        "checkpoints": [
            {
                "distance_from_origin_miles": distance,
                "risk": {"overall_risk": risk}
            }
            for distance, risk in zip(
                (10, 30, 50, 70, 90),
                risks
            )
        ]
    }


class RouteRecommendationTests(SimpleTestCase):

    def test_risk_summary_weights_checkpoint_segments_to_route_length(self):
        route = make_route(
            "summary",
            ["Severe", "High", "Low", "No Travel", "Moderate"]
        )

        summary = calculate_route_risk_summary(route)

        self.assertEqual(summary["severe_miles"], 20)
        self.assertEqual(summary["high_miles"], 20)
        self.assertEqual(summary["no_travel_miles"], 20)
        self.assertEqual(summary["average_risk"], 3)
        self.assertFalse(summary["is_safe"])

    def test_fewest_severe_miles_has_highest_priority(self):
        fewer_severe = make_route(
            "no-severe",
            ["High", "Low", "Low", "Low", "Low"]
        )
        more_severe = make_route(
            "some-severe",
            ["Severe", "Low", "Low", "Low", "Low"]
        )

        result = recommend_best_route([more_severe, fewer_severe])

        self.assertEqual(result["recommended_route"], "no-severe")

    def test_fewest_high_miles_precedes_average_risk(self):
        fewer_high = make_route(
            "fewer-high",
            ["High", "Moderate", "Moderate", "Moderate", "Moderate"]
        )
        lower_average = make_route(
            "lower-average",
            ["High", "High", "Low", "Low", "Low"]
        )

        result = recommend_best_route([lower_average, fewer_high])

        self.assertGreater(
            result["routes"][0]["risk_summary"]["average_risk"],
            result["routes"][1]["risk_summary"]["average_risk"]
        )
        self.assertEqual(result["recommended_route"], "fewer-high")

    def test_lowest_average_risk_precedes_travel_time(self):
        lower_average_but_slower = make_route(
            "lower-average",
            ["Moderate", "Low", "Low", "Low", "Low"],
            duration_minutes=120
        )
        faster_but_higher_average = make_route(
            "faster",
            ["Moderate", "Moderate", "Moderate", "Low", "Low"],
            duration_minutes=30
        )

        result = recommend_best_route([
            faster_but_higher_average,
            lower_average_but_slower
        ])

        self.assertEqual(
            result["recommended_route"],
            "lower-average"
        )

    def test_shorter_travel_time_breaks_risk_ties(self):
        slower = make_route(
            "slower",
            ["High", "Low", "Low", "Low", "Low"],
            duration_minutes=90
        )
        faster = make_route(
            "faster",
            ["High", "Low", "Low", "Low", "Low"],
            duration_minutes=60
        )

        result = recommend_best_route([slower, faster])

        self.assertEqual(result["recommended_route"], "faster")

    def test_exact_ties_keep_provider_order(self):
        first = make_route(
            "first",
            ["Low", "Low", "Low", "Low", "Low"],
            duration_minutes=60
        )
        second = make_route(
            "second",
            ["Low", "Low", "Low", "Low", "Low"],
            duration_minutes=60
        )

        result = recommend_best_route([first, second])

        self.assertEqual(result["recommended_route"], "first")

    def test_safe_route_is_preferred_and_unsafe_routes_follow(self):
        unsafe = make_route(
            "unsafe",
            ["No Travel", "Low", "Low", "Low", "Low"]
        )
        safe = make_route(
            "safe",
            ["Severe", "Low", "Low", "Low", "Low"]
        )

        result = recommend_best_route([unsafe, safe])

        self.assertEqual(result["recommended_route"], "safe")
        self.assertEqual(
            [route["route_id"] for route in result["routes"]],
            ["safe", "unsafe"]
        )
        self.assertFalse(result["routes"][0]["risk_summary"]["no_travel_miles"])
        self.assertGreater(result["routes"][1]["risk_summary"]["no_travel_miles"], 0)

    def test_all_unsafe_routes_return_no_safe_route(self):
        result = recommend_best_route([
            make_route("unsafe-1", ["No Travel", "Low", "Low", "Low", "Low"]),
            make_route("unsafe-2", ["Low", "No Travel", "Low", "Low", "Low"])
        ])

        self.assertEqual(result["status"], "no_safe_route")
        self.assertIsNone(result["recommended_route"])
        self.assertEqual(result["message"], "No safe route is available.")
