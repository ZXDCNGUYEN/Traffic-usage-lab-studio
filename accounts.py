"""Local account, session and camera ownership storage."""
from contextlib import closing, contextmanager
import hashlib
import os
import hmac
from http.cookies import CookieError, SimpleCookie
import re
import secrets
import sqlite3
import time

COOKIE_NAME = "traffic_lab_session"
SESSION_SECONDS = 8 * 60 * 60


class AccountError(ValueError):
    pass


def password_digest(password, salt):
    return hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**15, r=8, p=3, maxmem=64 * 1024**2, dklen=32)


def session_hash(token):
    return hashlib.sha256(token.encode("ascii")).digest()


def cookie_token(value, name=COOKIE_NAME):
    cookie = SimpleCookie()
    try:
        cookie.load(value or "")
    except CookieError:
        return None
    item = cookie.get(name)
    return item.value if item and re.fullmatch(r"[A-Za-z0-9_-]{43}", item.value) else None


def session_cookie(token=None):
    value = token or ""
    age = SESSION_SECONDS if token else 0
    return f"{COOKIE_NAME}={value}; Path=/; Max-Age={age}; HttpOnly; SameSite=Strict"


def clean_name(value, label, limit):
    if not isinstance(value, str):
        raise AccountError(f"Nhập {label}.")
    name = " ".join(value.split())
    if not 2 <= len(name) <= limit or not name.isprintable():
        raise AccountError(f"{label.capitalize()} cần từ 2 đến {limit} ký tự.")
    return name


def credentials(payload):
    email = payload.get("email")
    password = payload.get("password")
    if not isinstance(email, str) or not isinstance(password, str):
        raise AccountError("Nhập email và mật khẩu.")
    email = email.strip().casefold()
    if len(email) > 254 or not email.isprintable() or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        raise AccountError("Nhập email hợp lệ.")
    if not 12 <= len(password) <= 128:
        raise AccountError("Mật khẩu cần từ 12 đến 128 ký tự.")
    try:
        password.encode("utf-8")
    except UnicodeEncodeError:
        raise AccountError("Mật khẩu có ký tự không hợp lệ.") from None
    return email, password


class Accounts:
    def __init__(self, path):
        self.path = path
        self.dsn = os.environ.get("TRAFFIC_DATABASE_URL", "").strip()
        self.backend = "postgresql" if self.dsn else "sqlite"

    @contextmanager
    def database(self):
        if self.dsn:
            from postgres_store import database
            with database(self.dsn) as connection:
                yield connection
            return
        with closing(sqlite3.connect(self.path, timeout=10)) as connection, connection:
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA foreign_keys = ON")
            connection.execute("PRAGMA busy_timeout = 10000")
            yield connection

    def initialize(self):
        with self.database() as db:
            db.execute("PRAGMA journal_mode = WAL")
            db.executescript("""
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY,
                    full_name TEXT NOT NULL,
                    email TEXT NOT NULL UNIQUE,
                    password_hash BLOB NOT NULL,
                    salt BLOB NOT NULL
                );
                CREATE TABLE IF NOT EXISTS sessions (
                    token_hash BLOB PRIMARY KEY,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    expires INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS cameras (
                    code TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    created_at INTEGER NOT NULL
                );
                CREATE INDEX IF NOT EXISTS cameras_owner ON cameras(owner_id);
            """)

    def register(self, name, email, password):
        salt = secrets.token_bytes(16)
        digest = password_digest(password, salt)
        with self.database() as db:
            try:
                row = db.execute(
                    "INSERT INTO users (full_name,email,password_hash,salt) VALUES (?,?,?,?)",
                    (name, email, digest, salt),
                )
            except sqlite3.IntegrityError:
                raise AccountError("Email này đã có tài khoản.") from None
            return {"id": row.lastrowid, "fullName": name, "email": email}

    def authenticate(self, email, password):
        with self.database() as db:
            user = db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        salt = user["salt"] if user else bytes(16)
        digest = user["password_hash"] if user else bytes(32)
        matches = hmac.compare_digest(password_digest(password, salt), digest)
        if not user or not matches:
            raise AccountError("Email hoặc mật khẩu chưa đúng.")
        return {"id": user["id"], "fullName": user["full_name"], "email": user["email"]}

    def create_session(self, user_id, old_token=None):
        token = secrets.token_urlsafe(32)
        now = int(time.time())
        with self.database() as db:
            db.execute("DELETE FROM sessions WHERE expires <= ?", (now,))
            if old_token:
                db.execute("DELETE FROM sessions WHERE token_hash = ?", (session_hash(old_token),))
            db.execute("INSERT INTO sessions VALUES (?,?,?)", (session_hash(token), user_id, now + SESSION_SECONDS))
        return token

    def current_user(self, token):
        if not token:
            return None
        with self.database() as db:
            row = db.execute(
                """SELECT u.id, u.full_name AS fullName, u.email FROM users u
                   JOIN sessions s ON u.id = s.user_id
                   WHERE s.token_hash = ? AND s.expires > ?""",
                (session_hash(token), int(time.time())),
            ).fetchone()
        return dict(row) if row else None

    def logout(self, token):
        if token:
            with self.database() as db:
                db.execute("DELETE FROM sessions WHERE token_hash = ?", (session_hash(token),))

    def cameras(self, user_id):
        with self.database() as db:
            rows = db.execute(
                """SELECT c.code, c.title, u.full_name AS ownerName FROM cameras c
                   JOIN users u ON c.owner_id = u.id WHERE c.owner_id = ?
                   ORDER BY c.created_at DESC, c.code""",
                (user_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def add_camera(self, user, title):
        with self.database() as db:
            while True:
                code = "TL-" + secrets.token_hex(8).upper()
                result = db.execute(
                    """INSERT INTO cameras (code, title, owner_id, created_at)
                       VALUES (?,?,?,?) ON CONFLICT (code) DO NOTHING""",
                    (code, title, user["id"], int(time.time())),
                )
                if result.rowcount:
                    return {"code": code, "title": title, "ownerName": user["fullName"]}
