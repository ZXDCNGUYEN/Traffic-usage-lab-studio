from contextlib import contextmanager
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

import pytest

import server
from accounts import Accounts
from forecast import ForecastService
from lab_data import LabData
from turnstile import Turnstile
from web_capacity import BoundedHTTPServer


@pytest.fixture(autouse=True)
def sqlite_only(monkeypatch):
    monkeypatch.delenv("TRAFFIC_DATABASE_URL", raising=False)


@pytest.fixture
def run_server(tmp_path, monkeypatch):
    @contextmanager
    def start(*, offline=True, web=server.WEB, turnstile=None):
        with TemporaryDirectory(dir=tmp_path) as directory, monkeypatch.context() as patch:
            root = Path(directory)
            accounts = Accounts(root / "traffic.sqlite3")
            lab = LabData(accounts)
            accounts.initialize()
            lab.initialize()
            server.v3.initialize(accounts)
            server.community.initialize(accounts)
            server.plus.initialize(accounts)
            patch.setattr(server, "ACCOUNTS", accounts)
            patch.setattr(server, "LAB", lab)
            patch.setattr(server, "OFFLINE", offline)
            patch.setattr(server, "WEB", web)
            patch.setattr(server, "TURNSTILE", turnstile or Turnstile(False, "", ""))
            observations = root / "observations.csv"
            config = root / "forecast-config.json"
            observations.write_text("location_id,timestamp\n", encoding="utf-8")
            config.write_text("{}", encoding="utf-8")
            patch.setattr(server, "FORECAST", ForecastService(observations, config))
            with BoundedHTTPServer(("127.0.0.1", 0), server.Handler) as httpd:
                worker = Thread(target=httpd.serve_forever, daemon=True)
                worker.start()
                try:
                    yield httpd, accounts, lab
                finally:
                    httpd.shutdown()
                    worker.join()

    return start


@pytest.fixture(scope="session")
def chromium():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            channel="chromium",
            executable_path=os.environ.get("CHROMIUM_EXECUTABLE"),
            args=["--use-fake-device-for-media-stream"],
        )
        try:
            yield browser
        finally:
            browser.close()
