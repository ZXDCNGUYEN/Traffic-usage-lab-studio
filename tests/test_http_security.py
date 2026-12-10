from contextlib import contextmanager
from http.client import HTTPConnection
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import BoundedSemaphore, Thread
import unittest
from unittest.mock import patch

import server
import server_online
from accounts import Accounts
from lab_data import LabData
from web_capacity import BoundedHTTPServer


class SecurityHeadersTests(unittest.TestCase):
    @contextmanager
    def application(self, handler):
        with TemporaryDirectory() as directory, patch.dict(os.environ, {"TRAFFIC_DATABASE_URL": ""}):
            accounts = Accounts(Path(directory) / "accounts.sqlite3")
            lab = LabData(accounts)
            accounts.initialize()
            lab.initialize()
            with patch.multiple(server, ACCOUNTS=accounts, LAB=lab):
                with BoundedHTTPServer(("127.0.0.1", 0), handler) as httpd:
                    if handler is server_online.OnlineHandler:
                        httpd.public_host = "example.invalid"
                    thread = Thread(target=httpd.serve_forever, daemon=True)
                    thread.start()
                    try:
                        yield httpd
                    finally:
                        httpd.shutdown()
                        thread.join()

    def request(self, httpd, path, method="GET", **headers):
        connection = HTTPConnection("127.0.0.1", httpd.server_port, timeout=5)
        try:
            host = getattr(httpd, "public_host", f"127.0.0.1:{httpd.server_port}")
            connection.request(method, path, headers={"Host": host, **headers})
            response = connection.getresponse()
            return response.status, response.headers, response.read()
        finally:
            connection.close()

    def test_headers_on_both_handlers(self):
        for handler in [server.Handler, server_online.OnlineHandler]:
            with self.subTest(handler=handler.__name__), self.application(handler) as httpd:
                status, headers, _ = self.request(httpd, "/")
                self.assertEqual(status, 200)
                self.assertEqual(headers.get_all("Cache-Control"), ["no-cache"])
                self.assertEqual(headers.get_all("Referrer-Policy"), ["strict-origin-when-cross-origin"])
                self.assertEqual(headers.get_all("X-Content-Type-Options"), ["nosniff"])
                self.assertIn("camera=(self), microphone=(self)", headers["Permissions-Policy"])
                self.assertEqual(len(headers.get_all("Content-Security-Policy")), 1)
                csp = headers["Content-Security-Policy"]
                self.assertIn("frame-ancestors 'none'", csp)
                self.assertIn("frame-src https://challenges.cloudflare.com", csp)
                self.assertNotIn("'unsafe-inline'", next(p for p in csp.split("; ") if p.startswith("script-src ")))
                self.assertNotIn("https:", csp.split("connect-src ", 1)[1].split())
                _, library, _ = self.request(httpd, "/library.html")
                self.assertIn("connect-src 'self' https:", library["Content-Security-Policy"])
                if handler is server_online.OnlineHandler:
                    self.assertIn("max-age=", headers["Strict-Transport-Security"])
                    self.assertIn("; Secure", headers["Set-Cookie"])
                    _, health, _ = self.request(httpd, "/healthz")
                    self.assertEqual(health.get_all("Cache-Control"), ["no-store"])
                else:
                    self.assertIsNone(headers["Strict-Transport-Security"])
                    self.assertNotIn("; Secure", headers["Set-Cookie"])

    def test_cache_policies_and_conditional_requests(self):
        cases = [
            ("/brand/logo-mark.svg", 200, "public, max-age=2592000"),
            ("/account.js?v=3.3", 200, "public, max-age=31536000, immutable"),
            ("/account.js", 200, "no-cache"),
            ("/account.js?v=", 200, "no-cache"),
            ("/sw-v3.js?v=4.0", 200, "no-cache"),
            ("/account.html?v=4.0", 200, "no-cache"),
            ("/api/status?v=4.0", 200, "no-store"),
            ("/brand/missing.svg?v=4.0", 404, "no-store"),
            ("/brand", 301, "no-store"),
        ]
        with self.application(server.Handler) as httpd:
            for path, expected_status, expected_cache in cases:
                with self.subTest(path=path):
                    status, headers, _ = self.request(httpd, path)
                    self.assertEqual(status, expected_status)
                    self.assertEqual(headers.get_all("Cache-Control"), [expected_cache])
                    self.assertIn("Content-Security-Policy", headers)
            path = "/account.js?v=3.3"
            status, headers, body = self.request(httpd, path, method="HEAD")
            self.assertEqual((status, body), (200, b""))
            self.assertIn("immutable", headers["Cache-Control"])
            modified = {"If-Modified-Since": headers["Last-Modified"]}
            status, headers, body = self.request(httpd, path, **modified)
            self.assertEqual((status, body), (304, b""))
            self.assertEqual(headers.get_all("Cache-Control"), ["public, max-age=31536000, immutable"])

    def test_capacity_responses_and_recovery(self):
        auth = BoundedSemaphore(1)
        with patch.object(server_online, "AUTH_SLOTS", auth), self.application(server_online.OnlineHandler) as httpd:
            auth.acquire()
            origin = {"Origin": "https://example.invalid"}
            try:
                status, headers, _ = self.request(httpd, "/api/account/login", method="POST", **origin)
                self.assertEqual(status, 503)
                self.assertEqual(headers["Retry-After"], "3")
                self.assertEqual(headers.get_all("Cache-Control"), ["no-store"])
            finally:
                auth.release()
            httpd.slots = BoundedSemaphore(1)
            httpd.slots.acquire()
            try:
                status, headers, body = self.request(httpd, "/healthz")
                self.assertEqual(status, 503)
                self.assertEqual(headers["Retry-After"], "3")
                self.assertEqual(headers.get_all("Cache-Control"), ["no-store"])
                self.assertEqual(headers["X-Content-Type-Options"], "nosniff")
                self.assertEqual(int(headers["Content-Length"]), len(body))
                self.assertEqual(json.loads(body), {"error": "Server busy"})
            finally:
                httpd.slots.release()
            self.assertEqual(self.request(httpd, "/healthz")[0], 200)
