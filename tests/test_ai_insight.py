import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ai_insight as insight  # noqa: E402


def signal(**inputs):
    base = {"demand": 950, "cross": 700, "cycle": 80, "green": 50, "weather": "dry"}
    base.update(inputs)
    return {"task": "signal", "inputs": base, "results": {"served": 251.5, "remaining": 23.5, "delay": 33}}


class Validation(unittest.TestCase):
    def test_rejects_unknown_task_and_bad_numbers(self):
        for payload in [{}, {"task": "x"}, signal(demand="950"), signal(cycle=10), signal(green=float("nan")),
                        {"task": "route", "routes": []}, {"task": "route", "routes": [{"distance": 1}] * 6},
                        {"task": "graph", "algorithm": "bfs", "result": ""},
                        {"task": "graph", "algorithm": "rm -rf", "result": "A"}]:
            with self.subTest(payload=payload), self.assertRaises(insight.InsightError):
                insight.validate(payload)

    def test_signal_requires_served_and_remaining(self):
        payload = signal()
        payload["results"] = {"served": 10}
        with self.assertRaises(insight.InsightError):
            insight.validate(payload)

    def test_unknown_weather_falls_back_to_dry(self):
        _, data = insight.validate(signal(weather="snow"))
        self.assertEqual(data["inputs"]["weather"], "dry")


class Checks(unittest.TestCase):
    def test_green_split_follows_demand_share(self):
        _, data = insight.validate(signal(demand=600, cross=300))
        text = " ".join(insight.checks("signal", data))
        self.assertIn("67%", text)
        _, data = insight.validate(signal(demand=400, cross=350, green=55))
        self.assertIn("đã gần", insight.checks("signal", data)[0])

    def test_webster_reports_saturation_instead_of_clamping(self):
        _, data = insight.validate(signal())
        self.assertIn("vượt mức tối đa 150", insight.checks("signal", data)[1])
        _, data = insight.validate(signal(demand=1100, cross=900))
        self.assertIn("gần hoặc vượt năng lực", insight.checks("signal", data)[1])

    def test_baseline_comparison_marks_direction(self):
        payload = signal()
        payload["baseline"] = {"served": 240, "remaining": 30, "delay": 40}
        _, data = insight.validate(payload)
        last = insight.checks("signal", data)[-1]
        self.assertIn("Xe còn chờ -6.5", last)
        self.assertIn("tốt hơn", last)

    def test_route_tradeoff(self):
        _, data = insight.validate({"task": "route", "routes": [
            {"distance": 5300, "duration": 720}, {"distance": 4800, "duration": 900}]})
        text = "\n".join(insight.checks("route", data))
        self.assertIn("Tuyến 1 nhanh hơn 3 phút nhưng dài hơn 0.5 km", text)

    def test_local_answer_and_question_context(self):
        task, data = insight.validate({"task": "graph", "algorithm": "dijkstra", "result": "Không có đường tới đích."})
        answer = insight.local(task, data)
        self.assertIn("Dijkstra", answer["answer"])
        self.assertIn("cạnh đang đóng", answer["answer"])
        ask, context = insight.question(task, data, "en")
        self.assertTrue(ask.endswith("Answer in English."))
        self.assertEqual(context["checks"], answer["checks"])


if __name__ == "__main__":
    unittest.main()
