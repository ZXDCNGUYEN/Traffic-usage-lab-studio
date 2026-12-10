import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
from urllib.parse import parse_qs, urlsplit

from PIL import Image, ImageChops
from playwright.sync_api import expect
import pytest

import server
from turnstile import Turnstile


pytestmark = pytest.mark.browser
ADMIN_PAGES = {"admin.html", "system-admin.html", "traffic-control.html"}
VISUAL_PAGES = ["index.html", "analytics.html", "route.html", "camera.html", "account.html", "twin.html"]
LEAFLET_PATH = "/leaflet@1.9.4/dist/"
LEAFLET_DIR = Path(sys.prefix) / "node_modules" / "leaflet" / "dist"
EXPECTED_HTTP_ERRORS = {
    "/camera.html": {"/api/cameras": 401, "/api/traffic/share": 401},
    "/forecast.html": {"/api/observations": 422},
}
TURNSTILE_JS = """
window.turnstile = {
    render(selector, options) {
        const frame = document.createElement("iframe");
        frame.src = "https://challenges.cloudflare.com/test-widget";
        frame.title = "Turnstile test widget";
        frame.onload = () => options.callback("test-token");
        document.querySelector(selector).append(frame);
        return "test-widget";
    },
    remove() { document.querySelector("#turnstile-widget iframe")?.remove(); }
};
"""
CAMERA_MODELS = {
    "@tensorflow/tfjs@4.22.0/dist/tf.min.js": "window.tf = {};",
    "@tensorflow-models/coco-ssd@2.2.2/dist/coco-ssd.min.js": """
        window.cocoSsd = {
            async load() {
                await (await fetch("https://storage.googleapis.com/tfjs-models/savedmodel/ssdlite_mobilenet_v2/model.json")).json();
                return {detect: async () => [], dispose() {}};
            }
        };
    """,
    "@teachablemachine/image@0.8.5/dist/teachablemachine-image.min.js": """
        window.tmImage = {
            async load(model, metadata) {
                await Promise.all([model, metadata].map(async url => (await fetch(url)).json()));
                return {predict: async () => [{className: "Mưa", probability: 1}], dispose() {}};
            }
        };
    """,
}


@pytest.fixture(scope="session")
def browser_assets():
    if not (LEAFLET_DIR / "leaflet.js").is_file():
        pytest.fail("Install leaflet@1.9.4 into the Python venv npm prefix, as shown in README.md.")
    tile = io.BytesIO()
    Image.new("RGB", (256, 256), "#e8eddf").save(tile, format="PNG")
    return tile.getvalue()


@pytest.fixture
def browser_context(chromium, browser_assets):
    contexts = []

    def create(httpd, *, theme="light", width=1280, visual=False, media=False):
        base = f"http://127.0.0.1:{httpd.server_port}"
        context = chromium.new_context(
            viewport={"width": width, "height": 844 if width == 390 else 900},
            is_mobile=width == 390,
            has_touch=width == 390,
            color_scheme=theme,
            locale="vi-VN",
            timezone_id="Asia/Ho_Chi_Minh",
            reduced_motion="reduce",
            service_workers="block",
            permissions=["camera", "microphone"] if media else [],
            extra_http_headers={"X-Traffic-Demo-Precache": "1"} if visual else {},
        )
        contexts.append(context)
        storage = {
            "traffic-usage-lab-theme": theme, "traffic-language": "vi",
            "traffic-tour-dismissed": "1", "traffic-guest-choice": "1",
        }
        context.add_init_script(
            f"if (location.origin === {json.dumps(base)}) "
            f"for (const [key, value] of Object.entries({json.dumps(storage)})) localStorage.setItem(key, value);"
        )
        failures = []
        requests = []

        def serve(route):
            url = urlsplit(route.request.url)
            if route.request.url.startswith(base + "/"):
                route.continue_()
                return
            requests.append(route.request.url)
            cors = {"Access-Control-Allow-Origin": "*"}
            if url.hostname == "unpkg.com" and url.path.startswith(LEAFLET_PATH):
                asset = LEAFLET_DIR / url.path.removeprefix(LEAFLET_PATH)
                route.fulfill(path=asset, headers=cors)
            elif url.hostname == "tile.openstreetmap.org":
                route.fulfill(body=browser_assets, content_type="image/png")
            elif url.hostname == "cdn.jsdelivr.net" and url.path.removeprefix("/npm/") in CAMERA_MODELS:
                route.fulfill(
                    body=CAMERA_MODELS[url.path.removeprefix("/npm/")],
                    content_type="application/javascript", headers=cors,
                )
            elif url.hostname in {"storage.googleapis.com", "teachablemachine.withgoogle.com"}:
                route.fulfill(json={}, headers=cors)
            elif url.hostname == "challenges.cloudflare.com" and url.path == "/turnstile/v0/api.js":
                route.fulfill(body=TURNSTILE_JS, content_type="application/javascript")
            elif url.hostname == "challenges.cloudflare.com" and url.path == "/test-widget":
                route.fulfill(body="<title>Turnstile test</title>", content_type="text/html")
            elif url.hostname == "api.open-meteo.com":
                route.fulfill(json={
                    "current": {"time": "2026-01-01T12:00", "temperature_2m": 25, "precipitation": 0, "wind_speed_10m": 5},
                    "current_units": {"temperature_2m": "°C", "precipitation": "mm", "wind_speed_10m": "km/h"},
                }, headers=cors)
            elif url.hostname == "reference.example.invalid":
                route.fulfill(json={"location": "Đà Nẵng", "title": "Nguồn kiểm thử"}, headers=cors)
            else:
                failures.append(f"Unexpected external request: {route.request.url}")
                route.abort()

        context.route("**/*", serve)
        page = context.new_page()
        page.set_default_timeout(8000)
        page.on("pageerror", lambda error: failures.append(str(error)))

        def check_console(message):
            if message.type != "error":
                return
            source = urlsplit(message.location["url"])
            expected = EXPECTED_HTTP_ERRORS.get(urlsplit(page.url).path, {}).get(source.path)
            if expected and message.location["url"].startswith(base + "/") and message.text.startswith(
                f"Failed to load resource: the server responded with a status of {expected}"
            ):
                return
            failures.append(f"{source.path}: {message.text}")

        page.on("console", check_console)
        return base, context, page, requests, failures

    yield create
    for context in contexts:
        context.close()


def open_page(page, base, name):
    response = page.goto(f"{base}/{name}", wait_until="networkidle", timeout=20000)
    assert response is not None and response.ok, f"{name}: HTTP {response.status if response else 'unknown'}"
    expect(page.locator("main")).to_be_visible()


def add_admin_session(base, context, accounts, lab):
    email = "browser-admin@example.invalid"
    account = accounts.register("Browser Admin", email, "test-browser-password")
    lab.grant_admin(email)
    token = accounts.create_session(account["id"])
    context.add_cookies([{"name": "traffic_lab_session", "value": token, "url": base, "httpOnly": True}])


@pytest.mark.parametrize("name", sorted(path.name for path in server.WEB.glob("*.html")))
def test_page_loads_without_console_errors(run_server, browser_context, name):
    with run_server() as (httpd, accounts, lab):
        base, context, page, _, failures = browser_context(httpd)
        if name in ADMIN_PAGES:
            add_admin_session(base, context, accounts, lab)
        open_page(page, base, "" if name == "index.html" else name)
        if name == "camera.html":
            expect(page.locator("#camera-record")).to_have_value("LOCAL-DEMO")
        if name == "forecast.html":
            expect(page.locator("#forecast-status")).to_contain_text("Chưa cấu hình")
            expect(page.locator("#forecast-submit")).to_be_disabled()
        assert not failures, failures


def test_map_and_weather_under_csp(run_server, browser_context):
    with run_server(offline=False) as (httpd, _, _):
        base, _, page, requests, failures = browser_context(httpd)
        open_page(page, base, "map.html")
        expect(page.locator("#geo-map .leaflet-tile-loaded").first).to_be_visible()
        expect(page.locator("#location-list button").first).to_be_visible()
        assert any(url.startswith("https://tile.openstreetmap.org/") for url in requests)
        open_page(page, base, "ultimate.html")
        page.locator("#weather-load").click()
        expect(page.locator("#weather-result")).to_contain_text("25 °C")
        assert not failures, failures


def test_camera_and_microphone_under_csp(run_server, browser_context):
    with run_server(offline=False) as (httpd, _, _):
        base, _, page, requests, failures = browser_context(httpd, media=True)
        open_page(page, base, "camera.html")
        page.locator("#camera-location").select_option("dn-rong")
        page.locator("#model-weather").fill("https://teachablemachine.withgoogle.com/models/TestModel/")
        page.locator("#measure-audio").check()
        page.locator("#camera-start").click()
        expect(page.locator("#camera-status")).to_contain_text("Đang quan sát")
        expect(page.locator("#camera-weather")).to_contain_text("Mưa")
        assert page.locator("#camera-video").evaluate(
            "(video) => video.srcObject.getTracks().map(track => track.kind).sort()"
        ) == ["audio", "video"]
        assert any(url.startswith("https://storage.googleapis.com/tfjs-models/") for url in requests)
        page.locator("#camera-stop").click()
        assert page.locator("#camera-video").evaluate("(video) => video.srcObject === null")
        assert not failures, failures


def test_turnstile_under_csp(run_server, browser_context, monkeypatch):
    def siteverify(request, *, timeout):
        assert request.full_url == "https://challenges.cloudflare.com/turnstile/v0/siteverify"
        assert parse_qs(request.data.decode())["response"] == ["test-token"]
        return io.BytesIO(b'{"success":true,"hostname":"127.0.0.1","action":"login"}')

    monkeypatch.setattr("turnstile.urlopen", siteverify)
    challenge = Turnstile(False, "test-site-key", "test-secret-key")
    with run_server(offline=False, turnstile=challenge) as (httpd, accounts, _):
        accounts.register("Browser User", "browser@example.invalid", "test-browser-password")
        base, _, page, requests, failures = browser_context(httpd)
        open_page(page, base, "account.html")
        expect(page.locator("#turnstile-widget iframe")).to_be_visible()
        page.locator("#email").fill("browser@example.invalid")
        page.locator("#password").fill("test-browser-password")
        page.locator("#auth-submit").click()
        expect(page.locator("#signed-in")).to_be_visible()
        assert "https://challenges.cloudflare.com/test-widget" in requests
        assert not failures, failures


def test_library_https_import_under_csp(run_server, browser_context):
    with run_server() as (httpd, accounts, lab):
        base, context, page, _, failures = browser_context(httpd)
        add_admin_session(base, context, accounts, lab)
        open_page(page, base, "library.html")
        page.locator("#ref-url").fill("https://reference.example.invalid/data.json")
        page.locator("#ref-import").click()
        expect(page.locator("#ref-title")).to_have_value("Nguồn kiểm thử")
        assert not failures, failures


@pytest.mark.parametrize("theme,width", [("light", 1280), ("dark", 390)])
def test_insight_charts_contrast_and_keyboard(run_server, browser_context, theme, width):
    with run_server() as (httpd, _, _):
        base, _, page, _, failures = browser_context(httpd, theme=theme, width=width)
        open_page(page, base, "analytics.html")
        expect(page.locator("#insight-composition .insight-empty")).to_be_visible()
        page.locator("#insight-demo").click()
        host = page.locator("#insight-composition")
        svg = host.locator("svg.insight-chart")
        expect(svg).to_be_visible()
        expect(host.locator(".insight-legend")).to_contain_text("%")
        first = svg.locator("[tabindex='0']")
        first.focus()
        tooltip = host.get_by_role("tooltip")
        expect(tooltip).to_have_text(first.get_attribute("aria-label"))
        original = tooltip.inner_text()
        page.keyboard.press("ArrowRight")
        expect(tooltip).not_to_have_text(original)
        page.keyboard.press("Escape")
        expect(tooltip).to_be_hidden()
        page.locator("#insight-type").select_option("area")
        expect(page.locator("#insight-series polygon")).to_be_visible()
        page.emulate_media(media="print")
        assert svg.evaluate("""chart => {
            const canvas = document.createElement("canvas");
            canvas.width = canvas.height = 1;
            const ctx = canvas.getContext("2d");
            const luminance = color => {
                ctx.clearRect(0, 0, 1, 1);
                ctx.fillStyle = color;
                ctx.fillRect(0, 0, 1, 1);
                const [r, g, b] = [...ctx.getImageData(0, 0, 1, 1).data].slice(0, 3).map(byte => {
                    const value = byte / 255;
                    return value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
                });
                return 0.2126 * r + 0.7152 * g + 0.0722 * b;
            };
            const background = luminance(getComputedStyle(chart).backgroundColor);
            return [...chart.querySelectorAll("circle")].every(mark => {
                const fill = luminance(getComputedStyle(mark).stroke);
                return (Math.max(fill, background) + 0.05) / (Math.min(fill, background) + 0.05) >= 3;
            });
        }"""), "Composition marks should have 3:1 contrast in print"
        assert not failures, failures


def test_keyed_language_switch(run_server, browser_context):
    with run_server() as (httpd, _, _):
        base, _, page, _, failures = browser_context(httpd)
        open_page(page, base, "analytics.html")
        select = page.locator("#language-select")
        expect(select).to_have_accessible_name("Ngôn ngữ")
        expect(page.locator("#insight-series .insight-empty")).to_contain_text("Chưa đủ dữ liệu")
        select.select_option("en")
        expect(page.locator("html")).to_have_attribute("lang", "en")
        expect(select).to_have_accessible_name("Language")
        expect(page.locator("#insight-series .insight-empty")).to_contain_text("not enough data")
        select.select_option("vi")
        expect(select).to_have_accessible_name("Ngôn ngữ")
        expect(page.locator("#insight-series .insight-empty")).to_contain_text("Chưa đủ dữ liệu")
        assert not failures, failures


def test_public_demo_service_worker_runs_offline(run_server, chromium):
    with run_server() as (httpd, _, _):
        base = f"http://127.0.0.1:{httpd.server_port}"
        context = chromium.new_context()
        try:
            page = context.new_page()
            open_page(page, base, "twin.html")
            page.wait_for_function(
                "async () => Boolean((await navigator.serviceWorker.getRegistration())?.active)", timeout=8000,
            )
            page.reload(wait_until="load")
            assert page.evaluate("navigator.serviceWorker.controller !== null")
            context.set_offline(True)
            response = page.reload(wait_until="load")
            assert response.from_service_worker
            expect(page.locator("main")).to_be_visible()
        finally:
            context.close()


def take_snapshots(run_server, browser_context, web, output):
    output.mkdir(parents=True, exist_ok=True)
    with run_server(web=web) as (httpd, _, _):
        for name in VISUAL_PAGES:
            for theme in ("light", "dark"):
                for width in (1280, 390):
                    base, context, page, _, failures = browser_context(httpd, theme=theme, width=width, visual=True)
                    try:
                        open_page(page, base, name)
                        screenshot = output / f"{Path(name).stem}-{theme}-{width}.png"
                        page.screenshot(path=screenshot, animations="disabled", full_page=True)
                        assert not failures, failures
                    finally:
                        context.close()


def compare_snapshots(reference, current, output):
    changes = []
    for png in sorted(reference.glob("*.png")):
        with Image.open(png) as expected, Image.open(current / png.name) as actual:
            if actual.size != expected.size:
                changes.append(f"{png.name}: {expected.size} → {actual.size}")
                continue
            diff = ImageChops.difference(expected.convert("RGB"), actual.convert("RGB"))
            red, green, blue = diff.split()
            max_channel = ImageChops.lighter(ImageChops.lighter(red, green), blue)
            changed = sum(max_channel.histogram()[17:])
            if changed > actual.width * actual.height * 0.001:
                output.mkdir(parents=True, exist_ok=True)
                diff.save(output / png.name)
                changes.append(f"{png.name}: {changed / (actual.width * actual.height):.2%} pixels changed")
    return changes


@pytest.mark.visual
def test_visual_regression(run_server, browser_context, tmp_path):
    output = Path(os.environ.get("TRAFFIC_ARTIFACTS", tmp_path / "snapshots"))
    ref_file = Path(__file__).with_name("visual-reference.txt")
    ref = os.environ.get("TRAFFIC_VISUAL_REF", ref_file.read_text(encoding="utf-8").strip())
    archive = subprocess.run(
        ["git", "archive", "--format=tar", ref, "web"],
        cwd=server.ROOT, check=True, capture_output=True,
    ).stdout
    source = tmp_path / "reference-source"
    with tarfile.open(fileobj=io.BytesIO(archive)) as files:
        files.extractall(source, filter="data")
    current_web = tmp_path / "current-web"
    shutil.copytree(server.WEB, current_web)
    take_snapshots(run_server, browser_context, source / "web", output / "reference")
    take_snapshots(run_server, browser_context, current_web, output / "current")
    changes = compare_snapshots(output / "reference", output / "current", output / "diff")
    assert not changes, f"Visual differences in {output}:\n" + "\n".join(changes)
