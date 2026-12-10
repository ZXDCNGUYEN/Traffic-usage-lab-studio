"""Run the V4 accessibility and performance audit on a local copy of web/."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

import server
from browser_v4 import ADMIN_PAGES, add_admin_session


NODE_MODULES = Path(sys.prefix) / "node_modules"
AXE_SCRIPT = NODE_MODULES / "axe-core" / "axe.min.js"
LIGHTHOUSE_CLI = NODE_MODULES / "lighthouse" / "cli" / "index.js"
IMPACTS = {"critical": 0, "serious": 1, "moderate": 2, "minor": 3}
FIXES = {
    "color-contrast": "Đo lại trên nền thực tại các selector được báo. Đưa chữ thường lên tối thiểu 4,5:1.",
    "label-content-name-mismatch": "Dùng tên đang hiển thị trong accessible name của menu tài khoản ở cả chế độ khách và quản trị.",
    "scrollable-region-focusable": "Cho vùng cuộn của bảng nhận focus từ bàn phím và đặt tên vùng theo tiêu đề bảng.",
}


def run_lighthouse(url, output, chrome, cookie):
    options = [
        "node", str(LIGHTHOUSE_CLI), url, "--quiet",
        "--output=json", f"--output-path={output}",
        "--only-categories=performance,accessibility",
        "--chrome-flags=--headless --disable-dev-shm-usage",
    ]
    if cookie:
        options.append("--extra-headers=" + json.dumps({"Cookie": cookie}))
    result = subprocess.run(
        options, capture_output=True, text=True, timeout=90,
        env={**os.environ, "CHROME_PATH": chrome},
    )
    if result.returncode or not output.is_file():
        pytest.fail(f"Lighthouse không đo được {url}\n{result.stderr[-3000:]}")
    data = json.loads(output.read_text(encoding="utf-8"))
    data["configSettings"].pop("extraHeaders", None)
    output.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    if data.get("runtimeError"):
        pytest.fail(f"Lighthouse báo lỗi cho {url}: {data['runtimeError']['message']}")
    return data


def axe_scan(page, url):
    response = page.goto(url, wait_until="networkidle", timeout=20000)
    assert response is not None and response.ok, url
    return page.evaluate("""async () => {
        const result = await axe.run({
            runOnly: {type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]}
        });
        return {violations: result.violations, incomplete: result.incomplete};
    }""")


def summarize(output, results):
    lines = [
        "# Audit khả năng truy cập và hiệu năng V4",
        "",
        "Lighthouse đo cấu hình mobile mặc định. Axe quét WCAG 2.0 và 2.1 mức A/AA ở 1280px sáng và 390px tối.",
        "Máy chủ localhost chạy ở chế độ offline với SQLite tạm. Các trang quản trị dùng một phiên thử nghiệm.",
        "Điểm hiệu năng là số đo trong phòng thử nghiệm, cần đo lại trên bản triển khai.",
        "",
        "| Trang | Hiệu năng | Truy cập | CLS | Axe sáng | Axe tối |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    rules = {}
    for row in results:
        lines.append(
            f"| {row['name']} | {row['performance']} | {row['accessibility']} | {row['cls']:.3f} "
            f"| {len(row['light']['violations'])} | {len(row['dark']['violations'])} |"
        )
        for theme in ["light", "dark"]:
            for problem in row[theme]["violations"]:
                key = (problem["impact"], problem["id"], problem["help"], problem["helpUrl"])
                matching = rules.setdefault(key, {"pages": set(), "nodes": 0, "example": ""})
                matching["pages"].add(row["name"])
                matching["nodes"] += len(problem["nodes"])
                matching["example"] = ", ".join(map(str, problem["nodes"][0]["target"]))
    lines.extend(["", "## Phát hiện theo mức độ", ""])
    for (impact, rule, name, url), matching in sorted(rules.items(), key=lambda item: (IMPACTS.get(item[0][0], 4), item[0][1])):
        pages = ", ".join(sorted(matching["pages"]))
        lines.append(
            f"- **{impact} · {rule}** · {name}. {matching['nodes']} lượt phát hiện trên {pages}. "
            f"Ví dụ `{matching['example']}`. {FIXES.get(rule, '')} [Hướng dẫn sửa]({url})"
        )
    low_scores = [row for row in results if row["performance"] < 90]
    unstable = sorted((row for row in results if row["cls"] >= 0.05), key=lambda row: row["cls"], reverse=True)
    lines.extend([
        "",
        "## Hiệu năng",
        "",
        f"- {len(low_scores)}/{len(results)} trang có điểm dưới 90. "
        + ", ".join(f"{row['name']} ({row['performance']})" for row in low_scores) + ".",
        f"- {len(unstable)}/{len(results)} trang có CLS từ 0,05 trở lên. "
        + ", ".join(f"{row['name']} ({row['cls']:.3f})" for row in unstable[:5]) + ".",
        "- Dành sẵn chiều cao cho header và nội dung chèn khi tải. Đo lại CLS sau khi hợp nhất khung trang.",
        "- Giảm stylesheet chặn hiển thị. Dành sẵn kích thước vùng bản đồ trước khi nạp Leaflet.",
        "",
        "Xem chi tiết và các mục cần xác minh thủ công trong [axe-results.json](axe-results.json). "
        "Lighthouse lưu các audit, đề xuất tối ưu và metric từng trang trong thư mục `lighthouse/`.",
        "",
    ])
    (output / "report.md").write_text("\n".join(lines), encoding="utf-8")


def test_audit_v4(run_server, chromium, tmp_path):
    if not AXE_SCRIPT.is_file() or not LIGHTHOUSE_CLI.is_file():
        pytest.fail("Cài axe-core và lighthouse vào cùng npm prefix với môi trường Python.")
    output = Path(os.environ.get("TRAFFIC_AUDIT_OUTPUT", ".screenshots/v4-audit")).resolve()
    lighthouse_output = output / "lighthouse"
    lighthouse_output.mkdir(parents=True, exist_ok=True)
    web = tmp_path / "web"
    shutil.copytree(server.WEB, web)
    pages = sorted(path.name for path in web.glob("*.html"))
    chrome = os.environ.get("CHROMIUM_EXECUTABLE") or chromium.browser_type.executable_path

    results = []
    with run_server(web=web) as (httpd, accounts, lab):
        base = f"http://127.0.0.1:{httpd.server_port}"
        desktop = chromium.new_context(viewport={"width": 1280, "height": 900}, service_workers="block")
        mobile = chromium.new_context(
            viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True,
            color_scheme="dark", service_workers="block",
        )
        try:
            for context, theme in [(desktop, "light"), (mobile, "dark")]:
                context.add_init_script(path=AXE_SCRIPT)
                context.add_init_script(
                    f"localStorage.setItem('traffic-usage-lab-theme', '{theme}');"
                    "localStorage.setItem('traffic-tour-dismissed', '1');"
                )
            add_admin_session(base, desktop, accounts, lab)
            session = next(cookie for cookie in desktop.cookies() if cookie["name"] == "traffic_lab_session")
            desktop_page, mobile_page = desktop.new_page(), mobile.new_page()
            for name in pages:
                for context in [desktop, mobile]:
                    context.clear_cookies(name="traffic_lab_session")
                    if name in ADMIN_PAGES:
                        context.add_cookies([session])
                print(f"Audit {name}", flush=True)
                url = f"{base}/{name}"
                report = run_lighthouse(
                    url + ("?guest=1" if name == "index.html" else ""),
                    lighthouse_output / f"{Path(name).stem}.json",
                    chrome, f"traffic_lab_session={session['value']}" if name in ADMIN_PAGES else "",
                )
                results.append({
                    "name": name,
                    "performance": round(100 * report["categories"]["performance"]["score"]),
                    "accessibility": round(100 * report["categories"]["accessibility"]["score"]),
                    "cls": report["audits"]["cumulative-layout-shift"]["numericValue"],
                    "light": axe_scan(desktop_page, url), "dark": axe_scan(mobile_page, url),
                })
        finally:
            desktop.close()
            mobile.close()
    (output / "axe-results.json").write_text(json.dumps(results, ensure_ascii=False), encoding="utf-8")
    summarize(output, results)
