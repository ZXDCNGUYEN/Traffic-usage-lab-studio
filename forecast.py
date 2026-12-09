"""Train a classifier for a configured condition in future traffic observations."""
from collections import defaultdict
import csv
from datetime import datetime, timedelta, timezone
import json
from math import isfinite
import operator
from pathlib import Path
from threading import Lock


LOCAL_TZ = timezone(timedelta(hours=7))
COMPARISONS = {">=": operator.ge, ">": operator.gt, "<=": operator.le, "<": operator.lt}


class ForecastService:
    def __init__(self, path: Path, config_path: Path):
        self.path = path
        self.config_path = config_path
        self.lock = Lock()
        self.version = None
        self.model = None
        self.groups = {}
        self.observations = {}
        self.metrics = {}
        self.target = None
        self.source = ""

    def refresh(self):
        stamps = [path.stat() for path in (self.config_path, self.path)]
        version = tuple((stamp.st_mtime_ns, stamp.st_size) for stamp in stamps)
        if version == self.version:
            return

        config = json.loads(self.config_path.read_text(encoding="utf-8"))
        features = config.get("features", [])
        target = config.get("target")
        if not features or not target:
            raise ValueError("Chưa cấu hình biến đầu vào và mục tiêu trong forecast-config.json.")
        column = target["column"]
        horizon = target["horizonMinutes"]
        threshold = float(target["threshold"])
        compare = COMPARISONS.get(target["operator"])
        if type(horizon) is not int or horizon < 1 or not isfinite(threshold) or compare is None:
            raise ValueError("Kiểm tra số phút, ngưỡng và toán tử so sánh của mục tiêu.")
        columns = list(dict.fromkeys([*features, column]))

        groups = defaultdict(list)
        with self.path.open(encoding="utf-8-sig", newline="") as file:
            for row in csv.DictReader(file):
                time = datetime.fromisoformat(row["timestamp"])
                if time.utcoffset() is None:
                    raise ValueError("Timestamp cần có múi giờ.")
                values = {key: float(row[key]) for key in columns}
                if any(not isfinite(value) for value in values.values()):
                    raise ValueError("Các chỉ số quan sát phải là số hữu hạn.")
                groups[row["location_id"]].append((time.astimezone(LOCAL_TZ), values))

        examples = []
        observations = {}
        for location, rows in groups.items():
            rows.sort(key=lambda row: row[0])
            for index, (time, values) in enumerate(rows):
                if index and rows[index - 1][0] == time:
                    raise ValueError("Có hai bản ghi cùng vị trí và thời điểm.")
                inputs = tuple(values[key] for key in features)
                observations[location, time.isoformat()] = (inputs, values)
                future = rows[index + 1:index + 1 + horizon]
                consecutive = len(future) == horizon and all(
                    observed - time == timedelta(minutes=offset)
                    for offset, (observed, _) in enumerate(future, 1)
                )
                if consecutive and future[-1][0].date() == time.date():
                    label = int(any(compare(row[column], threshold) for _, row in future))
                    examples.append((time.date(), inputs, label, int(compare(values[column], threshold))))

        days = sorted({day for day, *_ in examples})
        if len(days) < 3:
            raise ValueError("Cần ít nhất ba ngày có dữ liệu theo phút để đánh giá mô hình.")
        split = days[max(1, int(len(days) * 0.8))]
        train = [(inputs, label) for day, inputs, label, _ in examples if day < split]
        test = [(inputs, label, baseline) for day, inputs, label, baseline in examples if day >= split]
        train_x, train_y = zip(*train)
        test_x, test_y, baseline = zip(*test)
        if len(set(train_y)) < 2 or len(set(test_y)) < 2:
            raise ValueError("Tập học và tập đánh giá đều cần có hai trạng thái của mục tiêu.")
        from sklearn.ensemble import RandomForestClassifier
        from sklearn.metrics import balanced_accuracy_score
        model = RandomForestClassifier(n_estimators=80, min_samples_leaf=5, random_state=73)
        model.fit(train_x, train_y)
        self.metrics = {
            "algorithm": "Random Forest",
            "trainSamples": len(train), "testSamples": len(test),
            "testFrom": split.isoformat(),
            "balancedAccuracy": float(balanced_accuracy_score(test_y, model.predict(test_x))),
            "baseline": float(balanced_accuracy_score(test_y, baseline)),
        }
        self.groups = groups
        self.observations = observations
        self.model = model
        self.target = target
        self.source = config.get("source", "")
        self.version = version

    def times(self, location: str):
        with self.lock:
            self.refresh()
            if location not in self.groups:
                raise ValueError("Vị trí này chưa có dữ liệu theo phút.")
            return [time.isoformat() for time, _ in self.groups[location][-36:]][::-1]

    def predict(self, location: str, timestamp: str):
        with self.lock:
            self.refresh()
            record = self.observations.get((location, timestamp))
            if record is None:
                raise ValueError("Không tìm thấy mốc quan sát cho vị trí này.")
            features, values = record
            return {
                "probability": float(self.model.predict_proba([features])[0, 1]),
                "timestamp": timestamp, "source": self.source, "target": self.target,
                "observation": values, "evaluation": self.metrics,
            }
