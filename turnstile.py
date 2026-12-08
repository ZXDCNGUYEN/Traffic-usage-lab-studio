"""Verify Cloudflare Turnstile tokens on the server."""
import json
import os
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

TEST_SITE_KEY = "1x00000000000000000000AA"
TEST_SECRET_KEY = "1x0000000000000000000000000000000AA"
VERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"


class ChallengeError(ValueError):
    def __init__(self, message, status=403):
        super().__init__(message)
        self.status = status


class Turnstile:
    def __init__(self, local_test, site_key, secret_key):
        self.local_test = local_test
        self.site_key = TEST_SITE_KEY if local_test else site_key
        self.secret_key = TEST_SECRET_KEY if local_test else secret_key

    @classmethod
    def from_environment(cls):
        return cls(
            os.environ.get("TRAFFIC_TURNSTILE_TEST") == "1",
            os.environ.get("TURNSTILE_SITE_KEY", "").strip(),
            os.environ.get("TURNSTILE_SECRET_KEY", "").strip(),
        )

    def public_config(self):
        return {
            "siteKey": self.site_key if self.secret_key else "",
            "testing": self.local_test,
        }

    def verify(self, token, action, hostname):
        if not self.site_key or not self.secret_key:
            raise ChallengeError("Cloudflare Turnstile chưa được cấu hình.", 503)
        if not isinstance(token, str) or not 1 <= len(token) <= 2048:
            raise ChallengeError("Hãy hoàn tất kiểm tra Cloudflare.")
        request = Request(VERIFY_URL, data=urlencode({
            "secret": self.secret_key, "response": token,
        }).encode("ascii"))
        try:
            with urlopen(request, timeout=10) as response:
                verdict = json.load(response)
        except (URLError, TimeoutError, ValueError):
            raise ChallengeError("Chưa kết nối được với Cloudflare. Hãy thử lại.", 503) from None
        if not verdict.get("success"):
            raise ChallengeError("Cloudflare chưa xác minh được. Hãy thực hiện lại kiểm tra.")
        if self.local_test:
            valid = hostname in {"localhost", "127.0.0.1"} and verdict.get("hostname") == "example.com"
        else:
            valid = verdict.get("hostname") == hostname and verdict.get("action") == action
        if not valid:
            raise ChallengeError("Kết quả kiểm tra Cloudflare không khớp với trang hoặc thao tác.")
