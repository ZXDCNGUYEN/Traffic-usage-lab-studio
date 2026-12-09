"""Local administration, source library and sensor observations."""
from collections import defaultdict
from datetime import datetime, timedelta, timezone
import hashlib
import math
import re
import secrets
import time
from urllib.parse import urlsplit

from accounts import AccountError, clean_name

VISITOR_COOKIE = "traffic_lab_visitor"
METRICS = {
    "vehicle_count": ("Phương tiện thấy trong ảnh", "xe/khung", 0, 500),
    "traffic_light_count": ("Đèn giao thông thấy trong ảnh", "đèn/khung", 0, 500),
    "audio_rms": ("Mức tín hiệu micro RMS", "RMS (0–1)", 0, 1),
    "ultrasonic_distance_cm": ("Khoảng cách đo bằng siêu âm", "cm", 0, 100000),
    "avg_speed_kmh": ("Tốc độ trung bình", "km/h", 0, 500),
    "queue_length_m": ("Chiều dài hàng chờ", "m", 0, 100000),
    "flow_vehicles_per_min": ("Lưu lượng qua vạch", "xe/phút", 0, 10000),
}


def identifier(token):
    return hashlib.sha256(token.encode("ascii")).hexdigest()


def place_key(location):
    return clean_name(location, "tên hoặc mã vị trí", 100).casefold()


def date_bounds(start, end):
    try:
        first = datetime.strptime(start, "%Y-%m-%d").replace(tzinfo=timezone(timedelta(hours=7))) if start else None
        last = datetime.strptime(end, "%Y-%m-%d").replace(tzinfo=timezone(timedelta(hours=7))) if end else None
        if first and last and first > last:
            raise ValueError
    except (ValueError, TypeError):
        raise AccountError("Chọn ngày bắt đầu và ngày kết thúc hợp lệ.") from None
    return (int(first.timestamp()) if first else 0, int((last + timedelta(days=1)).timestamp()) if last else None)


def measurement(metric, value):
    if not isinstance(metric, str) or metric not in METRICS:
        raise AccountError("Chọn chỉ số được hỗ trợ.")
    _, _, minimum, maximum = METRICS[metric]
    if type(value) not in {int, float} or not minimum <= value <= maximum or not math.isfinite(value):
        raise AccountError("Giá trị quan sát nằm ngoài phạm vi của chỉ số.")
    if (metric in {"vehicle_count", "traffic_light_count"} or metric.startswith("frame_")) and value != int(value):
        raise AccountError("Số đếm cần là số nguyên.")
    return float(value)


def optional_text(value, label, limit):
    if not isinstance(value, str) or len(value) > limit:
        raise AccountError(f"{label} cần là văn bản tối đa {limit} ký tự.")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        raise AccountError(f"{label} có ký tự không hợp lệ.") from None
    return value.strip()


class LabData:
    def __init__(self, accounts):
        self.accounts = accounts

    def initialize(self):
        with self.accounts.database() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS admins (
                    user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS visitors (
                    id TEXT PRIMARY KEY,
                    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
                    first_seen INTEGER NOT NULL, last_seen INTEGER NOT NULL,
                    page_views INTEGER NOT NULL, last_page TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS access_blocks (
                    kind TEXT NOT NULL, target TEXT NOT NULL, PRIMARY KEY(kind,target)
                );
                CREATE TABLE IF NOT EXISTS library (
                    id INTEGER PRIMARY KEY,
                    owner_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
                    camera_code TEXT REFERENCES cameras(code) ON DELETE SET NULL,
                    kind TEXT NOT NULL, location TEXT NOT NULL, place_key TEXT NOT NULL,
                    title TEXT NOT NULL, note TEXT NOT NULL, url TEXT NOT NULL,
                    metric TEXT, value REAL, observed_at INTEGER NOT NULL
                );
                CREATE INDEX IF NOT EXISTS library_place ON library(place_key, observed_at);
                CREATE TABLE IF NOT EXISTS reviews (
                    user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
                    stars INTEGER NOT NULL CHECK(stars BETWEEN 1 AND 5),
                    comment TEXT NOT NULL, updated_at INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS device_tokens (
                    camera_code TEXT PRIMARY KEY REFERENCES cameras(code) ON DELETE CASCADE,
                    token_hash TEXT NOT NULL UNIQUE
                );
            """)

    def is_admin(self, user_id):
        if user_id is None:
            return False
        with self.accounts.database() as db:
            return db.execute("SELECT 1 FROM admins WHERE user_id=?", (user_id,)).fetchone() is not None

    def grant_admin(self, email):
        with self.accounts.database() as db:
            row = db.execute("SELECT id FROM users WHERE email=?", (email.strip().casefold(),)).fetchone()
            if row is None:
                raise AccountError("Chưa có tài khoản cho email này. Hãy đăng ký trước.")
            db.execute("INSERT OR IGNORE INTO admins(user_id) VALUES(?)", (row["id"],))
            db.execute("DELETE FROM access_blocks WHERE kind='user' AND target=?", (str(row["id"]),))
            db.execute("""
                DELETE FROM access_blocks WHERE kind='visitor' AND target IN (
                    SELECT id FROM visitors WHERE user_id=?
                )
            """, (row["id"],))

    def record_visit(self, visitor_id, user_id, page):
        now = int(time.time())
        with self.accounts.database() as db:
            db.execute("""
                INSERT INTO visitors VALUES (?,?,?,?,1,?)
                ON CONFLICT(id) DO UPDATE SET
                  user_id=COALESCE(excluded.user_id,visitors.user_id),
                  last_seen=excluded.last_seen, last_page=excluded.last_page, page_views=visitors.page_views+1
            """, (visitor_id, user_id, now, now, page))

    def link_visit(self, visitor_id, user_id):
        if visitor_id:
            with self.accounts.database() as db:
                db.execute("UPDATE visitors SET user_id=? WHERE id=?", (user_id, visitor_id))

    def blocked(self, visitor_id, user_id):
        if not visitor_id and not user_id:
            return False
        if self.is_admin(user_id):
            return False
        with self.accounts.database() as db:
            return db.execute("""
                SELECT 1 FROM access_blocks b
                WHERE (b.kind='visitor' AND b.target=?)
                   OR (b.kind='user' AND (b.target=?
                       OR b.target=(SELECT CAST(user_id AS TEXT) FROM visitors WHERE id=?)))
                LIMIT 1
            """, (visitor_id, str(user_id), visitor_id)).fetchone() is not None

    def visitors(self):
        with self.accounts.database() as db:
            sessions = db.execute("""
                SELECT v.id, v.user_id AS userId, u.full_name AS fullName, v.first_seen AS firstSeen,
                       v.last_seen AS lastSeen, v.page_views AS pageViews, v.last_page AS lastPage,
                       EXISTS(SELECT 1 FROM admins a WHERE a.user_id=v.user_id) AS admin,
                       EXISTS(SELECT 1 FROM access_blocks b WHERE b.kind='visitor' AND b.target=v.id) AS blocked
                FROM visitors v LEFT JOIN users u ON u.id=v.user_id
                ORDER BY v.last_seen DESC LIMIT 200
            """).fetchall()
            users = db.execute("""
                SELECT u.id, u.full_name AS fullName, u.email,
                       EXISTS(SELECT 1 FROM admins a WHERE a.user_id=u.id) AS admin,
                       EXISTS(SELECT 1 FROM access_blocks b WHERE b.kind='user' AND b.target=CAST(u.id AS TEXT)) AS blocked
                FROM users u ORDER BY u.id DESC LIMIT 200
            """).fetchall()
        return {"visitors": [dict(row) for row in sessions], "users": [dict(row) for row in users]}

    def moderate(self, kind, target, blocked, current_visitor):
        if kind not in ("visitor", "user") or type(blocked) is not bool:
            raise AccountError("Thao tác quản trị không hợp lệ.")
        if not isinstance(target, str) or not re.fullmatch(r"[0-9a-f]{64}" if kind == "visitor" else r"[1-9][0-9]{0,18}", target):
            raise AccountError("Không tìm thấy lượt truy cập hoặc tài khoản.")
        with self.accounts.database() as db:
            db.execute("BEGIN IMMEDIATE")
            if kind == "visitor":
                row = db.execute("SELECT user_id AS id FROM visitors WHERE id=?", (target,)).fetchone()
            else:
                row = db.execute("SELECT id FROM users WHERE id=?", (target,)).fetchone()
            if row is None:
                raise AccountError("Không tìm thấy lượt truy cập hoặc tài khoản.")
            if blocked and (target == current_visitor or db.execute(
                "SELECT 1 FROM admins WHERE user_id=?", (row["id"],)
            ).fetchone()):
                raise AccountError("Không thể chặn tài khoản quản trị hoặc trình duyệt đang quản trị.")
            if blocked:
                db.execute("INSERT OR IGNORE INTO access_blocks VALUES (?,?)", (kind,target))
                if kind == "user":
                    db.execute("DELETE FROM sessions WHERE user_id=?", (row["id"],))
            else:
                db.execute("DELETE FROM access_blocks WHERE kind=? AND target=?", (kind,target))

    def add_reference(self, payload):
        kind = payload.get("kind")
        if kind not in ("background", "internet"):
            raise AccountError("Chọn dữ liệu nền hoặc nguồn Internet.")
        location = clean_name(payload.get("location"), "vị trí", 100)
        title = clean_name(payload.get("title"), "tên tài liệu", 150)
        url = optional_text(payload.get("url", ""), "Đường dẫn", 500)
        note = optional_text(payload.get("note", ""), "Ghi chú", 1500)
        if kind == "internet" or url:
            try:
                parsed = urlsplit(url)
                if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password:
                    raise ValueError
            except ValueError:
                raise AccountError("Nhập URL nguồn Internet hợp lệ.") from None
        metric = payload.get("metric") or None
        value = measurement(metric, payload.get("value")) if metric else None
        date = payload.get("date", "")
        observed_at = date_bounds(date, date)[0] if date else int(time.time())
        with self.accounts.database() as db:
            row = db.execute("""
                INSERT INTO library (kind,location,place_key,title,note,url,metric,value,observed_at)
                VALUES (?,?,?,?,?,?,?,?,?)
            """, (kind,location,place_key(location),title,note,url,metric,value,observed_at))
            return row.lastrowid

    def add_observations(self, user_id, camera, kind, location, readings):
        location = clean_name(location, "vị trí", 100)
        if not isinstance(readings, list) or not 1 <= len(readings) <= len(METRICS):
            raise AccountError("Cần có danh sách số đo.")
        values = {}
        for reading in readings:
            if not isinstance(reading, dict):
                raise AccountError("Số đo không hợp lệ.")
            metric = reading.get("metric")
            value = measurement(metric, reading.get("value"))
            if metric in values:
                raise AccountError("Mỗi chỉ số chỉ gửi một lần trong cùng lượt đo.")
            values[metric] = value
        with self.accounts.database() as db:
            owner = db.execute("""
                SELECT 1 FROM cameras WHERE code=? AND owner_id=? AND NOT EXISTS (
                    SELECT 1 FROM access_blocks WHERE kind='user' AND target=CAST(? AS TEXT)
                )
            """, (camera,user_id,user_id)).fetchone()
            if owner is None:
                raise AccountError("Camera không còn được phép gửi số liệu.")
            now = int(time.time())
            db.executemany("""
                INSERT INTO library (owner_id,camera_code,kind,location,place_key,title,note,url,metric,value,observed_at)
                VALUES (?,?,?,?,?,?,'','',?,?,?)
            """, [(user_id,camera,kind,location,place_key(location),METRICS[metric][0],metric,value,now)
                  for metric,value in values.items()])
        return len(values)

    def view(self, user_id, location="", start="", end=""):
        key = place_key(location) if location else None
        earliest, latest = date_bounds(start,end)
        where = "WHERE (owner_id IS NULL OR owner_id=?) AND (? IS NULL OR place_key=?) AND observed_at>=? AND (? IS NULL OR observed_at<?)"
        filters = (user_id,key,key,earliest,latest,latest)
        with self.accounts.database() as db:
            rows = db.execute(
                "SELECT id,kind,location,title,note,url,metric,value,observed_at AS observedAt FROM library " +
                where + " ORDER BY observed_at DESC,id DESC LIMIT 100", filters
            ).fetchall()
            summary = db.execute("""
                SELECT metric, CASE WHEN owner_id IS NULL THEN 'reference' ELSE 'observed' END AS series,
                       COUNT(*) AS samples, AVG(value) AS mean
                FROM library """ + where + """
                  AND metric IS NOT NULL AND place_key=?
                GROUP BY metric,series
            """, (*filters,key)).fetchall() if key else []
        averages = defaultdict(dict)
        for row in summary:
            label, unit, *_ = METRICS[row["metric"]]
            item = averages[row["metric"]]
            item.update(label=label, unit=unit)
            item[row["series"]] = {"samples":row["samples"],"mean":round(row["mean"], 5)}
        for item in averages.values():
            if "reference" in item and "observed" in item:
                item["difference"] = round(item["observed"]["mean"] - item["reference"]["mean"], 5)
        return {
            "entries":[dict(row) for row in rows],
            "averages":dict(averages),
            "metrics":{key:{"label":data[0],"unit":data[1]} for key,data in METRICS.items()}
        }

    def public_summary(self):
        with self.accounts.database() as db:
            counts = db.execute("SELECT COALESCE(SUM(page_views),0), COUNT(*) FROM visitors").fetchone()
            marks = db.execute("SELECT COUNT(*),AVG(stars) FROM reviews").fetchone()
            reviews = db.execute("""
                SELECT u.full_name AS author,r.stars,r.comment,r.updated_at AS updatedAt
                FROM reviews r JOIN users u ON u.id=r.user_id
                ORDER BY r.updated_at DESC,r.user_id DESC LIMIT 20
            """).fetchall()
        return {"pageViews":counts[0],"browsers":counts[1],"reviewCount":marks[0],
                "rating":round(marks[1],2) if marks[0] else None,"reviews":[dict(row) for row in reviews]}

    def review(self, user_id, stars, comment):
        if type(stars) is not int or not 1 <= stars <= 5:
            raise AccountError("Chọn từ 1 đến 5 sao.")
        comment = optional_text(comment, "Nhận xét", 1000)
        if not comment:
            raise AccountError("Hãy nhập nhận xét.")
        with self.accounts.database() as db:
            db.execute("""
                INSERT INTO reviews VALUES (?,?,?,?) ON CONFLICT(user_id) DO UPDATE
                SET stars=excluded.stars, comment=excluded.comment, updated_at=excluded.updated_at
            """, (user_id,stars,comment,int(time.time())))

    def device_token(self, camera, user_id):
        token = secrets.token_urlsafe(32)
        with self.accounts.database() as db:
            if db.execute("SELECT 1 FROM cameras WHERE code=? AND owner_id=?", (camera,user_id)).fetchone() is None:
                raise AccountError("Camera không thuộc tài khoản này.")
            db.execute("""
                INSERT INTO device_tokens VALUES (?,?) ON CONFLICT(camera_code)
                DO UPDATE SET token_hash=excluded.token_hash
            """, (camera,identifier(token)))
        return token

    def device(self, token):
        if not isinstance(token, str) or not re.fullmatch(r"[A-Za-z0-9_-]{43}", token):
            return None
        with self.accounts.database() as db:
            row = db.execute("""
                SELECT c.code,c.owner_id FROM device_tokens t JOIN cameras c ON c.code=t.camera_code
                WHERE t.token_hash=? AND NOT EXISTS (
                    SELECT 1 FROM access_blocks WHERE kind='user' AND target=CAST(c.owner_id AS TEXT)
                )
            """, (identifier(token),)).fetchone()
        return dict(row) if row else None
