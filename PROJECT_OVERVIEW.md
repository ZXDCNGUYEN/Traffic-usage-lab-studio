# Tài Liệu Chi Tiết Dự Án: TRAFFIC USAGE LAB STUDIO

> **Phiên bản phát hành:** `3.3.0` (bao gồm **Analytics & Experience Plus**). Các thay đổi đang chuẩn bị cho V4 được ghi trong [changelog](CHANGELOG.md).
>
> **Tính chất:** Nguyên mẫu nghiên cứu và thử nghiệm giáo dục về quan sát, mô phỏng, dự báo và phân tích dữ liệu giao thông. **Không** phải hệ thống điều khiển tín hiệu giao thông thời gian thực hay hệ thống xử phạt chính thức.

---

## Mục lục

1. [Tổng quan dự án](#1-tổng-quan-dự-án)
2. [Kiến trúc hệ thống & Công nghệ](#2-kiến-trúc-hệ-thống--công-nghệ)
3. [Cấu trúc thư mục & Chi tiết mã nguồn](#3-cấu-trúc-thư-mục--chi-tiết-mã-nguồn)
4. [Cơ sở dữ liệu & Mô hình dữ liệu](#4-cơ-sở-dữ-liệu--mô-hình-dữ-liệu)
5. [Phân hệ chức năng chi tiết](#5-phân-hệ-chức-năng-chi-tiết)
6. [Đặc tả API Backend](#6-đặc-tả-api-backend)
7. [Cấu hình, Biến môi trường & Triển khai](#7-cấu-hình-biến-môi-trường--triển-khai)
8. [Kiểm thử & Giới hạn hiện tại](#8-kiểm-thử--giới-hạn-hiện-tại)

---

## 1. Tổng quan dự án

**TRAFFIC USAGE LAB STUDIO** là một nền tảng web tích hợp phục vụ nghiên cứu và học tập trong lĩnh vực phân tích giao thông. Dự án kết hợp dữ liệu tham chiếu lịch sử, dữ liệu tự thu thập từ webcam/cảm biến IoT, mô phỏng hàng đợi giao lộ 2D (Digital Twin), bài toán đồ thị, định tuyến trên mạng đường thực, học máy dự báo, thống kê so sánh và trợ lý AI.

### Mục tiêu chính
- **Tách bạch nguồn dữ liệu rõ ràng:** Phân biệt dữ liệu tham chiếu công khai (`owner_id IS NULL`), dữ liệu quan sát cá nhân từ Camera/IoT (`owner_id`), dữ liệu lịch sử công bố (`published-traffic.json`), và dữ liệu giả lập (synthetic).
- **Trải nghiệm linh hoạt (Guest & Authenticated):** Người dùng khách (Guest) có thể trải nghiệm mô phỏng, bản đồ, tìm đường (khi bật dịch vụ), tra cứu tham chiếu, trợ lý cục bộ và webcam phân tích trên thiết bị mà không cần đăng nhập. Người dùng đăng nhập mở khóa lưu trữ số đo riêng, mã QR camera, token IoT, lưu dự án mô phỏng, cộng đồng ẩn danh theo tùy chọn (opt-in) và trợ lý AI (GLM/Gemini).
- **Chạy được cả Online lẫn Offline:** Hỗ trợ triển khai lên Render (HTTPS, Cloudflare Turnstile thật, Owner Admin tự động) hoặc chạy cục bộ hoàn toàn offline (`--offline`, kèm bộ tải tài nguyên AI client-side `prepare_offline.py`).
- **Tối ưu cho hạ tầng nhỏ:** Kiểm soát số luồng HTTP đồng thời, giới hạn băm mật khẩu đồng thời, ngân sách gọi AI theo phút, và không dùng build tool phức tạp ở frontend.

---

## 2. Kiến trúc hệ thống & Công nghệ

```mermaid
flowchart TD
    Browser["Trình duyệt (20 trang HTML + Vanilla JS/CSS + PWA)"]
    LocalML["AI trên thiết bị: TensorFlow.js, COCO-SSD, Teachable Machine, Web Audio"]
    MapUI["Bản đồ & Biểu đồ: Leaflet 1.9.4 + SVG Charts + OOXML XLSX"]

    Browser --> LocalML
    Browser --> MapUI

    subgraph Server["Python HTTP Server (server.py / server_online.py)"]
        Cap["web_capacity.py: BoundedHTTPServer & AUTH_SLOTS"]
        Router["Handler / OnlineHandler"]
        Core["accounts.py | lab_data.py | turnstile.py | owner_admin.py"]
        Ext["traffic_extensions.py | ultimate.py | community.py | analytics_plus.py"]
        Engine["forecast.py (scikit-learn) | route_service.py | ai_runtime.py"]
        Cap --> Router
        Router --> Core
        Router --> Ext
        Router --> Engine
    end

    Browser -- "HTTP/HTTPS JSON + Cookie Session + Origin Check" --> Cap
    IoT["Thiết bị IoT bên ngoài"] -- "POST /api/iot (Bearer Token)" --> Cap

    subgraph Storage["Lưu trữ dữ liệu"]
        SQLite["SQLite (WAL mode) - data/accounts.sqlite3"]
        PG["PostgreSQL tùy chọn (postgres_store.py / TRAFFIC_DATABASE_URL)"]
        Files["Tệp tĩnh & cấu hình: locations.json, simulation.json, published-traffic.json, observations.csv"]
    end

    Core --> SQLite
    Core -.-> PG
    Engine --> Files

    subgraph External["Dịch vụ bên ngoài (Tùy chọn / Có kiểm soát)"]
        CF["Cloudflare Turnstile"]
        ZAI["Z.ai GLM (glm-4.7-flash / glm-4.5-flash)"]
        GEM["Google Gemini (gemini-flash-latest)"]
        OSRM["OSRM Demo / OpenRouteService (ORS)"]
        METEO["Open-Meteo (gọi từ client)"]
    end

    Core --> CF
    Engine --> ZAI
    Engine --> GEM
    Engine --> OSRM
    Browser --> METEO
```

### Ngăn xếp công nghệ (Tech Stack)
- **Backend:** Python 3.12+ (dùng thư viện chuẩn `http.server.ThreadingHTTPServer`, `sqlite3`, `urllib.request`, `hashlib.scrypt`, `hmac`, `secrets`, `csv`, `json`, `threading`).
- **Thư viện Python (`requirements.txt`):**
  - `scikit-learn>=1.5,<2`: Huấn luyện `RandomForestClassifier` và tính `balanced_accuracy_score` trong `forecast.py`.
  - `qrcode[pil]>=8,<9`: Sinh mã QR PNG dạng Base64 cho mã camera trong `traffic_extensions.py`.
  - `psycopg[binary]>=3.2,<4`: Adapter tùy chọn kết nối PostgreSQL qua `postgres_store.py`.
- **Frontend:** HTML5, CSS3 (hỗ trợ Dark/Light mode, responsive 390px+, `prefers-reduced-motion`), JavaScript thuần (ES6+, không cần bundler/Node build ở production).
- **Thư viện Frontend nạp qua CDN (hoặc tải offline vào `web/vendor/` và `web/models/`):**
  - `Leaflet 1.9.4` + OpenStreetMap tiles (trang Bản đồ & Chỉ đường).
  - `@tensorflow/tfjs@4.22.0`, `@tensorflow-models/coco-ssd@2.2.2`, `@teachablemachine/image@0.8.5` (trang Camera AI).
- **Triển khai & PWA:** `render.yaml` cho Render Web Service, `web/manifest.webmanifest` và `web/sw-v3.js` (chỉ cache trang/tài nguyên demo công khai, không cache API, tài khoản hay camera).

---

## 3. Cấu trúc thư mục & Chi tiết mã nguồn

### 3.1. Các module Python ở thư mục gốc

| Tệp | Vai trò & Chức năng chính |
|---|---|
| `server.py` | Máy chủ HTTP cục bộ (`Handler`), phục vụ static file từ `web/` và toàn bộ REST API; tích hợp Gemini (`ask_gemini`), trợ lý cục bộ (`local_assistant`), kiểm tra `Host`/`Origin`, quản lý cookie session & visitor. Hỗ trợ cờ `--port`, `--offline`, `--gemini-key`, `--glm-key`. |
| `server_online.py` | Adapter triển khai HTTPS trên Render (`OnlineHandler`). Kiểm tra `Host` khớp `RENDER_EXTERNAL_HOSTNAME`/`TRAFFIC_PUBLIC_HOST`, ép `Origin` HTTPS, chặn test key Turnstile trên online, bổ sung header bảo mật (`Secure` cookie, `X-Content-Type-Options: nosniff`, `Referrer-Policy`, `Strict-Transport-Security`), vô hiệu hóa directory listing, cung cấp `/healthz`, giới hạn `AUTH_SLOTS` và tự động gọi `provision_owner()`. |
| `web_capacity.py` | `BoundedHTTPServer` kế thừa `ThreadingHTTPServer` với `request_queue_size = 64`, socket timeout `20s`, giới hạn kết nối xử lý đồng thời qua `TRAFFIC_HTTP_CONCURRENT` (trả HTTP `503` kèm `Retry-After: 3` khi quá tải) và `AUTH_SLOTS` (`TRAFFIC_AUTH_CONCURRENT`) cho login/register. |
| `accounts.py` | Quản lý tài khoản, phiên đăng nhập và quyền sở hữu camera (`Accounts`). Băm mật khẩu bằng `hashlib.scrypt` (`n=2^15, r=8, p=3, dklen=32`) với salt 16 byte, so sánh `hmac.compare_digest`, phiên `SESSION_SECONDS = 8 * 60 * 60` giây, cookie `traffic_lab_session` (`HttpOnly; SameSite=Strict`), sinh mã camera `TL-<16 hex>`. |
| `lab_data.py` | Lưu trữ dữ liệu thư viện, phân quyền admin, lượt truy cập, chặn truy cập, đánh giá và token thiết bị IoT (`LabData`). Định nghĩa `METRICS` chuẩn, chuẩn hóa `place_key`, lọc theo ngày múi giờ `+07:00`, cô lập dữ liệu theo `owner_id`. |
| `owner_admin.py` | Hàm `provision_owner()` chạy trước khi mở HTTP server online để cấp quyền Owner Admin từ `TRAFFIC_OWNER_EMAIL` và `TRAFFIC_OWNER_PASSWORD`. Nếu email đã tồn tại nhưng sai mật khẩu sẽ dừng server thay vì ghi đè; tự động hủy session cũ khi nâng quyền và gỡ access block cho owner. |
| `turnstile.py` | Xác thực Cloudflare Turnstile phía server qua endpoint `siteverify`. Hỗ trợ chế độ test local (`TRAFFIC_TURNSTILE_TEST=1`, đối chiếu `hostname == example.com`) và chế độ thật (đối chiếu cả `hostname` và `action`). |
| `ai_runtime.py` | Điều phối AI phía server (`ask_glm`, `route`, `RequestBudget`). Hỗ trợ `glm-4.7-flash` (tắt `thinking`) và `glm-4.5-flash` qua `api.z.ai`, giới hạn độ dài phản hồi 1 MB, xử lý HTTP 429 cooldown (120–3600s), không fallback sang model khác khi bị từ chối nội dung (`ProviderDeclined`), giới hạn lượt gọi per-user/global theo cửa sổ trượt 60s và semaphore đồng thời. |
| `forecast.py` | Dịch vụ học máy `ForecastService` đọc `data/observations.csv` và `data/forecast-config.json`, kiểm tra dữ liệu liên tiếp theo phút trong cùng ngày, tách train/test theo ngày (80% đầu làm train, phần còn lại làm test), huấn luyện `RandomForestClassifier(n_estimators=80, min_samples_leaf=5, random_state=73)` và tính `balanced_accuracy_score` cùng mốc baseline. |
| `route_service.py` | Dịch vụ định tuyến đường bộ thực qua OpenRouteService (`ORS_API_KEY`, hỗ trợ ô tô/đi bộ/xe đạp, `fastest`/`shortest`, tìm địa chỉ tại VN) hoặc OSRM Demo (chỉ ô tô, bật mặc định ở localhost). Yêu cầu `consent=True`, giới hạn 1 request/1.1s và tối đa 2 request đồng thời, kiểm tra tọa độ và giới hạn phản hồi 2 MB. |
| `traffic_extensions.py` | Tổng hợp thống kê nhóm theo `(place_key, metric)`, quy đổi mốc lịch sử `xe/giờ` sang `xe/phút` từ `published-traffic.json`, hàm trả lời xác định `published_answer()`, sinh QR PNG cho camera (`qr_data`), quản lý chia sẻ tự nguyện `traffic_share` và tổng hợp 24h cho admin (`overview`). |
| `ultimate.py` | Control plane V3 (`VERSION = '3.3.0'`): trạng thái hệ thống & bảo trì, API tham chiếu mở `/api/v3/open`, tổng hợp cho vai trò `traffic` (yêu cầu ≥ 3 camera tại vị trí chuẩn trong 24h), heatmap 24h cá nhân, replay 7 ngày theo giờ, góp ý có rate limit 60s, phân vai (`citizen`, `research`, `traffic`), audit log (tối đa 1000 dòng) và hàm `backup()` dùng SQLite Online Backup API. |
| `community.py` | Quản lý hồ sơ cộng đồng ẩn danh (`Explorer-<12 hex>`), 5 mốc tự khai (`map`, `route`, `simulation`, `library`, `tutorial`), đổi tên hiển thị và đổi mật khẩu (xác minh mật khẩu cũ, thu hồi toàn bộ session; khóa đổi mật khẩu qua UI đối với Owner Admin online). |
| `analytics_plus.py` | Bổ sung 5 chỉ số đếm phương tiện theo khung (`frame_car`, `frame_motorcycle`, `frame_bus`, `frame_truck`, `frame_bicycle`), API truy vấn chuỗi tối đa 1000 mẫu & cơ cấu phương tiện, quản lý dự án mô phỏng cá nhân (`research_projects`, tối đa 50 dự án/tài khoản), chia sẻ báo cáo giả lập lên cộng đồng và bộ đếm telemetry RAM (ring buffer 2000 request tính `p95ms`, 100 lỗi 5xx). |
| `postgres_store.py` | Adapter tùy chọn cho PostgreSQL (`TRAFFIC_DATABASE_URL`). Tự động dịch một số cú pháp SQLite (`INTEGER PRIMARY KEY`, `BLOB`, `REAL`, `INSERT OR IGNORE`, `MAX(s.since,?)`, `RETURNING id`, alias camelCase) sang PostgreSQL và tuần tự hóa transaction bằng `pg_advisory_xact_lock(137631851)`. |
| `manage.py` | CLI quản trị DB cục bộ: `set-admin <email>` và `create-account <email> --name "..." [--admin]`. |
| `backup_v3.py` | CLI sao lưu nhanh snapshot SQLite ra tệp mới ngoài `web/` với quyền `0o600`. |
| `storage_tools.py` | CLI `backup` và `restore` an toàn hơn: kiểm tra `PRAGMA integrity_check`, `PRAGMA foreign_key_check`, xác minh schema bảng cốt lõi, ép `--server-stopped` và `--previous`, tự động thu hồi toàn bộ `sessions` sau khi restore. |
| `prepare_offline.py` | Công cụ chạy lúc có mạng để tải sẵn `tf.min.js`, `coco-ssd.min.js`, `teachablemachine-image.min.js` vào `web/vendor/`, model `ssdlite_mobilenet_v2` vào `web/models/coco-ssd/` và các model Teachable Machine (`--teachable URL`) vào `web/models/teachable/<ID>/`. |

### 3.2. Tệp dữ liệu & cấu hình

| Tệp | Nội dung |
|---|---|
| `web/locations.json` | Gồm 5 khu vực (`dn`, `hcm`, `hn`, `hp`, `ct`) với `bounds` và 10 điểm tham chiếu (`dn-rong`, `dn-songhan`, `hcm-saigon`, `hcm-hangtanh`, `hn-nhattan`, `hn-thanglong`, `hp-bachdang`, `hp-rao`, `ct-vvk`, `ct-mauthan`). Tọa độ là minh họa gần đúng. |
| `web/published-traffic.json` | 3 mốc tham chiếu lịch sử có URL nguồn công bố: Cầu Nhật Tân (`100 xe/giờ`, 00:00–04:00, 2/2023), Cầu Bạch Đằng (`11000 lượt/ngày`, 10/2018), nút Võ Văn Kiệt – Vành Đai Phi Trường nhánh B (`1165 xe/giờ`). |
| `web/simulation.json` | Khung dữ liệu phát lại mô phỏng & VSL (`{"source": "", "scenarios": {}, "days": []}` — để trống sẵn cho người dùng điền). |
| `data/forecast-config.json` | Khung cấu hình ML (`{"source": "", "features": [], "target": null}` — để trống sẵn). |
| `data/observations.csv` | Khung dữ liệu quan sát theo phút (`location_id,timestamp` — để trống phần dòng dữ liệu). |
| `render.yaml` | Cấu hình Blueprint triển khai Render Web Service (`plan: free`, Python `3.12.10`, `python server_online.py`, `healthCheckPath: /healthz`). |

### 3.3. Các trang HTML & Script Frontend (`web/`)

Dự án gồm **20 trang HTML** chia theo 5 nhóm chức năng:

- **Trang chủ & Định vị / Chỉ đường:**
  - `index.html` (`home-v31.js`, `reviews.js`): Trang chủ V3.3 với hero, trạng thái hệ thống 4 KPI, 13 ô truy cập công cụ, bảng đánh giá/số lượt truy cập công khai và panel chào mừng/hướng dẫn.
  - `map.html` (`map.js`, `map-extra.js`): Bản đồ trọng điểm 5 thành phố dùng Leaflet + OpenStreetMap (offline fallback hiển thị danh sách và tọa độ), nút chuyển nhanh sang Chỉ đường, Dự báo, Camera, Trợ lý.
  - `route.html` (`route.js`, `route-insights.js`): Chỉ đường thông minh (chọn điểm trên bản đồ/danh sách/tọa độ, tìm địa chỉ qua ORS, sắp xếp tuyến, chi tiết từng đoạn, ước tính nhiên liệu lít và CO₂ kg).
- **Mô phỏng & Thuật toán:**
  - `simulation.html` (`app.js`): Trình phát lại kịch bản từ `simulation.json` theo ngày, khung giờ, kịch bản; biểu đồ cột lưu lượng, thanh tua, tốc độ giới hạn VSL, hàng đợi và trạng thái biển cảnh báo.
  - `twin.html` (`twin-engine.js`, `twin-ui.js`, `report-v3.js`, `xlsx-v3.js`): Digital Twin 2D giao lộ 2 luồng Bắc–Nam và Đông–Tây, lưu phương án đối chiếu Baseline vs Hiện tại, xuất CSV/XLSX/In.
  - `graph.html` (`graph.js`): Phòng nghiên cứu thuật toán mạng giao thông trên đồ thị có hướng 6 đỉnh (`A`–`F`), 10 cạnh (có thể chỉnh trọng số `w`, năng lực `c`, đóng 1 cạnh) với 5 thuật toán: BFS, DFS, Dijkstra, Tarjan SCC, Edmonds–Karp Max Flow.
- **Thống kê, Dự báo & Workspace:**
  - `analytics.html` (`insights-engine.js`, `insights-charts.js`, `insights-ui.js`): Thống kê nâng cao với biểu đồ tròn/Donut cơ cấu phương tiện, biểu đồ cột/đường/vùng chuỗi thời gian, đối chiếu tham chiếu vs quan sát, dự báo nền 15–60 phút, kiểm tra dấu hiệu tốc độ thấp, tính sai số cặp (`MAE`, `RMSE`, `Bias`, `MAPE`), dữ liệu giả lập trải nghiệm và xuất CSV/In.
  - `workspace.html` (`workspace.js`, `twin-engine.js`, `insights-engine.js`, `insights-charts.js`): Workspace cá nhân chạy mô phỏng 10 phút, so sánh tác động thời tiết mưa/mưa lớn so với khô, tối ưu 117 phương án chu kỳ & tỷ lệ xanh, lưu tới 50 dự án (localStorage cho khách / server cho tài khoản), chia sẻ báo cáo giả lập lên cộng đồng, quản lý địa điểm yêu thích.
  - `ultimate.html` (`ultimate-center.js`, `report-v3.js`, `xlsx-v3.js`): Trung tâm phân tích tổng hợp: tra cứu mốc tham chiếu & xuất CSV/XLSX/In, tải thời tiết hiện tại từ Open-Meteo, replay trung bình theo giờ 7 ngày, heatmap cá nhân 24h theo 10 điểm chuẩn, tổng hợp theo vai trò `traffic`, gửi góp ý riêng cho admin.
  - `statistics.html` (`statistics.js`): Thư viện số liệu đối chiếu theo đoạn đường, hiển thị mốc công bố lịch sử (`published-traffic.json`) và bảng quy đổi `xe/giờ → xe/phút`.
  - `library.html` (`library.js`): Thư viện dữ liệu gốc, lọc theo vị trí/ngày, biểu mẫu dành cho admin thêm nguồn nền hoặc nhập JSON từ URL HTTPS công khai hỗ trợ CORS.
  - `forecast.html` (`forecast.js`): Dự báo ML bằng `RandomForestClassifier` từ `observations.csv` & `forecast-config.json`.
- **Camera AI & Trợ lý:**
  - `camera.html` (`camera.js`, `flow-counter.js`, `camera-extra.js`, `camera-insights.js`): Phân tích webcam & micro trên trình duyệt, ước tính lưu lượng qua vạch, tạo token IoT, hiển thị/quét QR mã camera, bật/tắt chia sẻ 24h, biểu đồ phiên tạm (tối đa 60 mẫu) & xuất CSV phiên.
  - `assistant.html` (`assistant.js`): Traffic Copilot hỗ trợ hỏi đáp GLM/Gemini/cục bộ, đính kèm ngữ cảnh vị trí và bảng đối chiếu thư viện, nhập giọng nói & đọc kết quả (`vi-VN`), cùng các lệnh điều hướng cục bộ cố định.
- **Tài khoản, Quản trị & Trợ giúp:**
  - `account.html` (`account.js`, `community-account.js`): Đăng nhập/Đăng ký (Cloudflare Turnstile), tạo và xem danh sách mã camera `TL-...`, đổi tên hiển thị, đổi mật khẩu, cài đặt giao diện/ngôn ngữ, bật/tắt cộng đồng ẩn danh & 5 mốc tự khai.
  - `admin.html` (`admin.js`): Quản trị tài khoản và trình duyệt khách (chặn/bỏ chặn, đăng xuất cưỡng bức).
  - `system-admin.html` (`ultimate-admin.js`, `admin-insights.js`): Quản trị V3 (bật/tắt chế độ bảo trì + thông báo banner, gán vai trò `citizen`/`research`/`traffic`, xem góp ý và audit log) + KPI hiệu năng HTTP (`p95ms`, HTTP 5xx, uptime, storage backend).
  - `traffic-control.html` (`traffic-control.js`): Bảng tổng hợp 24h dành cho admin từ các camera tự nguyện bật chia sẻ (`vehicle_count`, `flow_vehicles_per_min`).
  - `guide.html`: Hướng dẫn sử dụng tổng quan và nguyên tắc dữ liệu.
  - `help.html` (`experience-plus.js`): Trung tâm trợ giúp với thẻ hướng dẫn 3 bước cho các công cụ, minh họa SVG động và phím tắt `Ctrl+K` / `Alt+H`.

**Các script dùng chung (Shell & UX):**
- `common.js`: Hàm helper `byId`, `getJson`, `sendJson`, `fillLocations`, `showFacts`, `tableCell`, `dateTime`, định dạng số Việt Nam.
- `shell.js`: Quản lý Dark/Light theme (`traffic-usage-lab-theme` trong `localStorage`) và ẩn/hiện menu Quản trị.
- `traffic-nav.js`: Chuyển các mục điều hướng chính thành menu xổ xuống (`library.html`, `simulation.html`, `map.html`, `camera.html`) và chèn liên kết `Hướng dẫn`.
- `i18n-v31.js` + `ultimate-shell.js`: Từ điển dịch tĩnh VI/EN (924 dòng trong `i18n-v31.js`), `MutationObserver` dịch phần tử động trong selector cho phép, thanh chọn ngôn ngữ `Tiếng Việt (VI) / English (EN)`, hiển thị banner bảo trì/thông báo từ `/api/v3/status`, nút cài đặt PWA và đăng ký `sw-v3.js`.
- `community-shell.js`: Menu tên tài khoản/khách ở góc trên (`#top-account`), panel chào mừng ở trang chủ và trình hướng dẫn tương tác 6 bước (`TrafficTour`).
- `experience-plus.js`: Chèn banner hướng dẫn nhanh 3 bước + hình minh họa SVG động (`route`, `signal`, `chart`, `scan`, `voice`, `book`, `user`, `shield`) theo từng trang, thêm nút tìm kiếm công cụ (`Ctrl+K`) và phím tắt `Alt+H`.

---

## 4. Cơ sở dữ liệu & Mô hình dữ liệu

Mặc định dự án dùng **SQLite** tại `data/accounts.sqlite3` (hoặc `$TRAFFIC_DATA_DIR/accounts.sqlite3`), kích hoạt `PRAGMA journal_mode = WAL`, `PRAGMA foreign_keys = ON`, `PRAGMA busy_timeout = 10000`. Nếu đặt `TRAFFIC_DATABASE_URL`, `Accounts` chuyển sang dùng `postgres_store.py` (PostgreSQL qua `psycopg`).

### 4.1. Sơ đồ các bảng trong cơ sở dữ liệu

| Bảng | Module khởi tạo | Mục đích & Trường chính |
|---|---|---|
| `users` | `accounts.py` | Tài khoản người dùng (`id`, `full_name`, `email` UNIQUE, `password_hash`, `salt`). |
| `sessions` | `accounts.py` | Phiên đăng nhập (`token_hash` SHA-256 làm PK, `user_id`, `expires` 8 giờ). |
| `cameras` | `accounts.py` | Mã camera (`code` dạng `TL-...`, `title`, `owner_id`, `created_at`). |
| `admins` | `lab_data.py` | Danh sách `user_id` có quyền quản trị. |
| `visitors` | `lab_data.py` | Theo dõi lượt mở trang theo cookie trình duyệt (`id` là SHA-256 token, `user_id`, `first_seen`, `last_seen`, `page_views`, `last_page`). |
| `access_blocks` | `lab_data.py` | Danh sách chặn (`kind` = `'visitor'` \| `'user'`, `target`). |
| `library` | `lab_data.py` | Kho dữ liệu trung tâm (`id`, `owner_id` NULL nếu là tham chiếu công khai, `camera_code`, `kind` = `'background'` \| `'internet'` \| `'camera'` \| `'iot'`, `location`, `place_key`, `title`, `note`, `url`, `metric`, `value`, `observed_at`). |
| `reviews` | `lab_data.py` | Đánh giá trang web (1 bản ghi/user: `user_id`, `stars` 1–5, `comment`, `updated_at`). |
| `device_tokens` | `lab_data.py` | Token Bearer cho thiết bị IoT (`camera_code` PK, `token_hash` SHA-256 UNIQUE). |
| `traffic_share` | `traffic_extensions.py` | Camera tự nguyện chia sẻ cho tổng hợp 24h (`camera_code` PK, `since`). |
| `v3_settings` | `ultimate.py` | Cấu hình hệ thống (`maintenance`, `notice`). |
| `v3_feedback` | `ultimate.py` | Góp ý riêng của người dùng gửi admin (tối đa giữ 1000 bản ghi gần nhất). |
| `v3_audit` | `ultimate.py` | Nhật ký thao tác quản trị (bật/tắt bảo trì, phân vai; giữ 1000 bản ghi gần nhất). |
| `v3_roles` | `ultimate.py` | Vai trò mở rộng (`user_id` PK, `role` = `'research'` \| `'traffic'`; mặc định không có bản ghi là `'citizen'`). |
| `community_profiles` | `community.py` | Hồ sơ cộng đồng ẩn danh (`user_id` PK, `alias` dạng `Explorer-<12 hex>` UNIQUE). |
| `community_milestones` | `community.py` | Các mốc tự khai đã bật (`user_id`, `milestone` trong 5 mốc cố định). |
| `research_projects` | `analytics_plus.py` | Dự án mô phỏng lưu từ Workspace (`id` 32 hex PK, `owner_id`, `title`, `snapshot` JSON 5 tham số, `created`, `shared` 0/1). |

### 4.2. Danh sách chỉ số (`METRICS`) được hỗ trợ

| Mã chỉ số (`metric`) | Nhãn | Đơn vị | Phạm vi & Kiểu |
|---|---|---|---|
| `vehicle_count` | Phương tiện thấy trong ảnh | `xe/khung` | Số nguyên, `0 – 500` |
| `traffic_light_count` | Đèn giao thông thấy trong ảnh | `đèn/khung` | Số nguyên, `0 – 500` |
| `audio_rms` | Mức tín hiệu micro RMS | `RMS (0–1)` | Số thực, `0 – 1` |
| `ultrasonic_distance_cm` | Khoảng cách đo bằng siêu âm | `cm` | Số thực, `0 – 100000` |
| `avg_speed_kmh` | Tốc độ trung bình | `km/h` | Số thực, `0 – 500` |
| `queue_length_m` | Chiều dài hàng chờ | `m` | Số thực, `0 – 100000` |
| `flow_vehicles_per_min` | Lưu lượng qua vạch | `xe/phút` | Số thực, `0 – 10000` |
| `frame_car` | Ô tô trong ảnh | `xe/khung` | Số nguyên, `0 – 500` |
| `frame_motorcycle` | Xe máy trong ảnh | `xe/khung` | Số nguyên, `0 – 500` |
| `frame_bus` | Xe buýt trong ảnh | `xe/khung` | Số nguyên, `0 – 500` |
| `frame_truck` | Xe tải trong ảnh | `xe/khung` | Số nguyên, `0 – 500` |
| `frame_bicycle` | Xe đạp trong ảnh | `xe/khung` | Số nguyên, `0 – 500` |

---

## 5. Phân hệ chức năng chi tiết

### 5.1. Bản đồ & Chỉ đường thông minh (`map.html`, `route.html`)
- **Bản đồ trọng điểm (`map.js`):** Hiển thị 5 khu vực thành phố và 10 điểm khảo sát đề xuất từ `web/locations.json`. Khi online, tải Leaflet + tile OpenStreetMap và vẽ bounding box khu vực + marker điểm (cam khi được chọn, xanh khi chưa chọn), có chế độ tự động phát lần lượt các điểm (`5.5s`/điểm). Khi offline, vẫn duyệt được danh sách, tọa độ và hồ sơ chi tiết.
- **Chỉ đường thông minh (`route_service.py`, `route.js`, `route-insights.js`):**
  - Người dùng chọn điểm A/B bằng click bản đồ, chọn từ `locations.json`, nhập `lat, lon`, hoặc tìm địa chỉ tiếng Việt (chỉ khả dụng khi có `ORS_API_KEY`).
  - Bắt buộc tích xác nhận (`consent: true`) trước khi gửi tọa độ tới nhà cung cấp bên ngoài.
  - **OpenRouteService (ORS):** Hỗ trợ `driving-car`, `foot-walking`, `cycling-regular`, tối ưu `fastest` hoặc `shortest`, tìm địa chỉ (`boundary.country=VN`). API key giữ kín ở backend.
  - **OSRM Demo:** Chỉ hỗ trợ `driving-car`, trả về tối đa 3 tuyến ứng viên để sắp xếp theo thời gian hoặc quãng đường. Backend giới hạn tần suất tối thiểu `1.1s`/yêu cầu và `2` luồng đồng thời để tuân thủ chính sách demo server.
  - **Ước tính nhiên liệu & CO₂ (`route-insights.js`):** Tính `liters = km * (L/100km) / 100` và `co2 = liters * factor_kg` trên các tuyến trả về, cho phép xếp hạng lại theo thời gian, quãng đường hoặc nhiên liệu.

### 5.2. Mô phỏng, Digital Twin & Đồ thị (`simulation.html`, `twin.html`, `workspace.html`, `graph.html`)
- **Mô phỏng & VSL (`app.js`):** Phát lại dữ liệu từ `web/simulation.json` theo ngày → khung giờ → kịch bản với nhịp `750ms`/mốc, thanh tua, tốc độ trung bình gia trọng theo lượng xe, hàng đợi cực đại, giới hạn tốc độ VSL và trạng thái biển cảnh báo.
- **Digital Twin 2D (`twin-engine.js`, `twin-ui.js`):**
  - Mô hình hàng đợi chất lưu tất định (deterministic fluid queue) bước `1 giây` trong tổng thời lượng `600 giây` (10 phút) cho ngã tư 2 luồng Bắc–Nam (`demand`, 0–2400) và Đông–Tây (`cross`, 0–2400).
  - Chu kỳ đèn `30–150s`, tỷ lệ xanh `10–90%` (trừ 2s khoảng trễ chuyển pha mỗi pha). Năng lực thông hành cơ sở `1800 xe/giờ` (`0.5 xe/s`), nhân với hệ số thời tiết giả định (`dry: 1.0`, `rain: 0.78`, `heavy: 0.58`) và hệ số đóng làn (`closed: 0.5`).
  - Hỗ trợ lưu phương án Baseline để so sánh A/B, preset giờ cao điểm (`1500/1200`) & thấp điểm (`350/250`), xuất CSV, XLSX (OOXML sinh thuần JS không cần thư viện ngoài trong `xlsx-v3.js`) và In.
- **Tối ưu 117 phương án trong Workspace (`insights-engine.js`, `workspace.js`):** Duyệt lưới `cycle` từ `40` đến `120` (bước 10: 9 mức) × `green` từ `20` đến `80` (bước 5: 13 mức) = `117` phương án để tìm cặp có thời gian chờ tích lũy/lượt đến nhỏ nhất.
- **Phòng nghiên cứu thuật toán đồ thị (`graph.js`):** Đồ thị 6 đỉnh (`A`–`F`), 10 cạnh có hướng với trọng số thời gian `w` và năng lực `c`. Triển khai **BFS** (ít cạnh nhất), **DFS** (khảo sát khả năng đi tới), **Dijkstra** (tổng thời gian nhỏ nhất), **Tarjan SCC** (tìm thành phần liên thông mạnh) và **Edmonds–Karp** (luồng cực đại & lát cắt nhỏ nhất).

### 5.3. Dự báo ML & Phân tích thống kê (`forecast.html`, `analytics.html`, `statistics.html`)
- **Dự báo ML (`forecast.py`):**
  - Đọc `data/observations.csv` (bắt buộc timestamp ISO 8601 có múi giờ, các cột số hữu hạn) và `data/forecast-config.json` (`features`, `target` gồm `column`, `operator` `>=`/`>`/`<=`/`<`, `threshold`, `horizonMinutes`).
  - Tạo nhãn nhị phân `1` nếu có ít nhất 1 phút trong `horizonMinutes` kế tiếp (liên tiếp từng phút trong cùng ngày) thỏa điều kiện mục tiêu.
  - Cần tối thiểu **3 ngày** có dữ liệu hợp lệ; tách 80% số ngày đầu làm tập học, phần còn lại làm tập kiểm tra; cả hai tập phải chứa đủ 2 lớp `0` và `1`.
  - Huấn luyện `RandomForestClassifier(n_estimators=80, min_samples_leaf=5, random_state=73)` và báo cáo `balancedAccuracy` so với `baseline` (trạng thái hiện tại).
- **Phân tích nâng cao (`insights-engine.js`, `insights-ui.js`, `insights-charts.js`):**
  - Truy vấn chuỗi tối đa `1000` mẫu gần nhất của 1 đoạn đường/chỉ số (hiển thị 80 mẫu cuối trên biểu đồ SVG và 100 dòng cuối trên bảng), cùng cơ cấu 5 nhóm phương tiện (`pie`/`donut`).
  - **Dự báo nền persistence:** Yêu cầu tối thiểu `8` khoảng 15 phút liên tiếp (trong 12 khoảng gần nhất, mỗi khoảng ≥ 2 mẫu `flow_vehicles_per_min`), đưa ra 4 mốc `+15/+30/+45/+60 phút` và tính `MAE` hồi kiểm một bước.
  - **Kiểm tra dấu hiệu tốc độ thấp:** Cần ≥ 5 mẫu `avg_speed_kmh` trong 30 phút gần nhất trải dài tối thiểu 5 phút; so sánh trung bình với ngưỡng `1–100 km/h` do người dùng chọn.
  - **Đánh giá sai số cặp (`pairedErrors`):** Tính `MAE`, `RMSE`, `Bias` và `MAPE` trên tối đa 1000 cặp `(tham chiếu, quan sát)` sau khi người dùng xác nhận tính tương đương.
  - Chống CSV injection khi xuất CSV (thêm dấu `'` trước giá trị bắt đầu bằng `=`, `+`, `-`, `@`).

### 5.4. Camera AI & Tích hợp IoT (`camera.html`)
- **Xử lý hình ảnh & âm thanh trên trình duyệt (`camera.js`, `flow-counter.js`):**
  - Thu khung hình từ webcam (scale cạnh lớn nhất tối đa `640px`), chạy `COCO-SSD` (`maxNumBoxes=50`, `minScore=0.5`) mỗi `650ms` để đếm 5 nhóm xe (`bicycle`, `car`, `motorcycle`, `bus`, `truck`) và `traffic light` (vẽ khung vàng trên canvas preview).
  - Nếu người dùng dán tối đa 3 link model **Teachable Machine** (`vehicles`, `weather`, `obstacles`):
    - Model `vehicles` nhận ảnh cắt (crop tối đa `320px`) của tối đa `8` xe đầu tiên; nếu độ tin cậy ≥ `65%` sẽ thay nhãn bằng nhãn của Teachable Machine.
    - Model `weather` và `obstacles` phân loại toàn khung hình, lấy Top 3 nhãn.
  - **FlowCounter (`flow-counter.js`):** Ước tính lưu lượng hai chiều qua vạch dọc giữa khung (`0.45`–`0.55` theo trục X chuẩn hóa) bằng cách ghép tâm bounding box cùng loại xe giữa các khung (khoảng cách `< 0.13`, timeout `2s`); chỉ tính `xe/phút` khi phiên chạy đủ `≥ 60 giây`. Không lưu ID theo dõi hay ảnh/video lên server.
  - **Micro RMS:** Dùng `Web Audio API` (`AnalyserNode`, `fftSize = 2048`, tắt echo/noise/AGC) tính biên độ RMS `[0, 1]`, không lưu âm thanh thô.
- **Biểu đồ phiên & Chia sẻ (`camera-insights.js`, `camera-extra.js`):**
  - Lưu tối đa 60 mẫu trong RAM trình duyệt (cách nhau ≥ 2s), vẽ Donut cơ cấu + Line chuỗi, cho phép xuất CSV phiên.
  - Sinh/hiển thị QR chứa mã `TL-...` từ backend và quét QR từ ảnh qua `BarcodeDetector` (nếu trình duyệt hỗ trợ).
  - Cho phép bật/tắt chia sẻ tự nguyện (`traffic_share`) và gửi số đo từ phần cứng bên ngoài (ví dụ cảm biến siêu âm `ultrasonic_distance_cm`) qua `POST /api/iot` với header `Authorization: Bearer <token>`.

### 5.5. Trợ lý Traffic Copilot (`assistant.html`, `ai_runtime.py`, `server.py`)
Luồng xử lý câu hỏi tại `POST /api/assistant`:
1. **Lệnh điều hướng cục bộ trên trình duyệt (`assistant.js`):** Khớp chính xác danh sách lệnh cố định (ví dụ: `mở bản đồ`, `mở thống kê`, `mở workspace`, `mở trợ giúp`, `chỉ đường`, `chạy thuật toán dijkstra`, `mở mô phỏng`, `tạo báo cáo giao thông`, `đọc kết quả cho tôi` bằng `speechSynthesis`). Không bao giờ suy diễn lệnh từ output của LLM.
2. **Trả lời xác định từ Thư viện (`published_answer`):** Nếu xác định được địa điểm đối chiếu và câu hỏi chứa từ khóa (`số liệu`, `lưu lượng`, `chênh lệch`, `đối chiếu`, `so sánh`), backend trả thẳng kết quả tính toán từ `library` và `published-traffic.json` mà không cần gọi LLM.
3. **Định tuyến AI có giới hạn (`ai_runtime.py`):**
   - Khách (Guest) hoặc chế độ `--offline`: dùng `local_assistant()` (diễn giải trung bình/số mẫu theo quy tắc).
   - Người dùng đăng nhập (online): ưu tiên **GLM** (`GLM_API_KEY` / `ZAI_API_KEY`, mặc định `glm-4.7-flash`). Chỉ gọi **Gemini** dự phòng nếu `TRAFFIC_GEMINI_FALLBACK=1` (hoặc khi không có GLM key mà có `GEMINI_API_KEY`).
   - Giới hạn mặc định: `6` lượt/người/phút, `12` lượt toàn tiến trình/phút, `2` tác vụ AI đồng thời; giữ tối đa `4` cặp lịch sử gần nhất (mỗi tin cắt tối đa `700` ký tự); khi gặp HTTP 429 thì cooldown `120–3600s` và rơi về diễn giải cục bộ; khi bị từ chối vì chính sách nội dung (`ProviderDeclined`) thì **không** chuyển sang model khác.

### 5.6. Bảo mật tài khoản, Cộng đồng & Quản trị
- **Xác thực & Chống lạm dụng:**
  - Mật khẩu `12–128` ký tự, băm `scrypt` (`n=32768`), token session/device lưu dạng hash SHA-256 trong DB.
  - Tất cả request `POST` (trừ `/api/iot` dùng Bearer token) đều kiểm tra `Origin` khớp giao thức và `Host` của server.
  - Đăng nhập/đăng ký qua web bắt buộc vượt qua **Cloudflare Turnstile** (trừ chế độ `--offline`, khi đó chặn đăng ký web và chỉ dùng `manage.py`).
  - Bảo vệ chống brute-force CPU/RAM trên instance nhỏ bằng `AUTH_SLOTS` (mặc định 1 thao tác scrypt đồng thời ở server online).
- **Cộng đồng ẩn danh opt-in (`community.py`):**
  - Mặc định tắt. Khi bật sẽ cấp bí danh ngẫu nhiên `Explorer-<12 hex>`. Chỉ cho phép công khai 5 mốc tự khai và cấu hình mô phỏng giả lập (không chứa tên dự án, vị trí, camera hay timestamp). Khi tắt chia sẻ, toàn bộ bí danh, mốc và trạng thái chia sẻ dự án đều bị xóa/gỡ.
- **Quản trị (`admin.html`, `system-admin.html`, `traffic-control.html`):**
  - Quản lý người dùng & visitor (chặn/bỏ chặn, chặn user tự động xóa mọi session).
  - Bật/tắt chế độ bảo trì (`maintenance`): chặn các thao tác `POST` ghi/AI của user thường (trả `503` + `Retry-After: 60`), vẫn cho phép `login`, `logout`, `GET` và thao tác của admin.
  - Gán vai trò `citizen`, `research`, `traffic` (vai trò `traffic` được xem `/api/v3/traffic` chỉ tổng hợp các điểm chuẩn có ≥ 3 camera tự nguyện chia sẻ trong 24h).
  - Giám sát hiệu năng thời gian thực từ ring buffer bộ nhớ (`p95ms`, `errors5xx`, `uptimeSeconds`, `pageViews`, `browsers`).

---

## 6. Đặc tả API Backend

### 6.1. API Công khai / Khách & Phiên

| Phương thức & Đường dẫn | Quyền hạn | Mô tả |
|---|---|---|
| `GET /healthz` | Công khai (Online) | Health check trả `{"ok": true}` (chỉ trong `server_online.py`). |
| `GET /api/account` | Công khai | Trả thông tin `user` hiện tại (hoặc `null`), cấu hình công khai Turnstile và cờ `offline`. |
| `GET /api/status` | Công khai | Trả trạng thái AI đã cấu hình (`geminiConfigured`, `glmConfigured`, `providers`, `model`, `glmModel`, `offline`). |
| `GET /api/public-summary` | Công khai | Trả tổng lượt mở trang (`pageViews`), số trình duyệt (`browsers`), điểm và 20 đánh giá mới nhất. |
| `GET /api/observations` | Công khai | Trả tối đa 36 mốc thời gian quan sát gần nhất của `location` từ `observations.csv`. |
| `GET /api/forecast` | Công khai | Chạy dự báo xác suất `RandomForestClassifier` cho `location` & `time`. |
| `GET /api/library` | Công khai / User | Trả bản ghi thư viện công khai (`owner_id IS NULL`) cộng bản ghi của user đang đăng nhập, kèm bảng `averages`. |
| `GET /api/traffic/statistics` | Công khai / User | Tổng hợp nhóm theo vị trí/chỉ số và đối chiếu mốc lịch sử `published-traffic.json`. |
| `GET /api/plus/analytics` | Công khai / User | Trả tối đa 1000 mẫu chuỗi thời gian và cơ cấu 5 nhóm xe (chỉ dữ liệu tham chiếu + của chính user). |
| `GET /api/routes/config` | Công khai | Cho biết provider định tuyến (`openrouteservice` / `OSRM demo`), hỗ trợ tìm địa chỉ và trạng thái bật/tắt. |
| `POST /api/routes/plan` | Công khai (Online) | Tính tối đa 3 tuyến đường giữa `start` và `end` (yêu cầu `consent: true`). |
| `POST /api/routes/search` | Công khai (Khi có ORS) | Tìm tối đa 5 địa chỉ tại Việt Nam qua ORS Geocoding. |
| `GET /api/v3/status` | Công khai | Trả `version` (`3.3.0`), `maintenance`, `notice`, `storage`, `role` của người gọi. |
| `GET /api/v3/open` | Công khai | Trả dữ liệu tham chiếu lịch sử trong `web/published-traffic.json`. |
| `POST /api/assistant` | Công khai / User | Hỏi đáp Copilot (Khách dùng cục bộ; User dùng GLM/Gemini/cục bộ). |

### 6.2. API Tài khoản, Camera, Dự án & Cộng đồng (Yêu cầu đăng nhập / Xác thực)

| Phương thức & Đường dẫn | Quyền hạn | Mô tả |
|---|---|---|
| `POST /api/account/register` | Công khai (cần Turnstile) | Tạo tài khoản mới (tắt ở chế độ `--offline`). |
| `POST /api/account/login` | Công khai (cần Turnstile online) | Đăng nhập và cấp cookie session 8 giờ. |
| `POST /api/account/logout` | Đã/chưa đăng nhập | Xóa session hiện tại và xóa cookie. |
| `GET /api/cameras` | User | Liệt kê danh sách camera thuộc sở hữu của user. |
| `POST /api/cameras` | User | Tạo mã camera mới dạng `TL-<16 hex>`. |
| `POST /api/camera/observations` | User (Chủ camera) | Lưu các số đo của camera hiện tại vào `library`. |
| `POST /api/camera/device-token` | User (Chủ camera) | Sinh mới (và hủy cũ) Bearer token cho thiết bị IoT gắn với camera. |
| `POST /api/iot` | Bearer Token thiết bị | Tiếp nhận JSON `{"location": "...", "readings": [...]}` từ phần cứng IoT. |
| `GET /api/traffic/qr` | User (Chủ camera) | Trả ảnh QR PNG Base64 cho mã camera. |
| `GET /api/traffic/share` / `POST /api/traffic/share` | User (Chủ camera) | Xem hoặc bật/tắt chia sẻ số đo mới của camera vào tổng hợp 24h. |
| `POST /api/reviews` | User | Tạo hoặc cập nhật đánh giá 1–5 sao kèm nhận xét. |
| `GET /api/v3/heatmap` | User | Trung bình `flow_vehicles_per_min` 24h của user tại 10 điểm chuẩn. |
| `GET /api/v3/replay` | User | Chuỗi trung bình theo giờ trong 7 ngày (tối đa 168 giờ) của user tại 1 đoạn đường. |
| `POST /api/v3/feedback` | User | Gửi góp ý riêng cho admin (tối đa 1 lần/60s). |
| `GET /api/plus/projects` / `POST /api/plus/projects` | User | Liệt kê, lưu (`save`), xóa (`delete`) hoặc bật/tắt chia sẻ (`share`) dự án mô phỏng (tối đa 50). |
| `GET /api/plus/community` | User | Xem tối đa 100 cấu hình mô phỏng giả lập được chia sẻ dưới bí danh. |
| `GET /api/community/profile` / `POST /api/community/profile` | User | Xem hoặc bật/tắt hồ sơ cộng đồng (`Explorer-...`). |
| `POST /api/community/milestone` | User | Bật/tắt 1 trong 5 mốc tự khai trên bảng cộng đồng. |
| `GET /api/community/feed` | User | Xem tối đa 200 mốc cộng đồng (ẩn danh, không timestamp). |
| `POST /api/community/name` | User | Đổi tên hiển thị của tài khoản. |
| `POST /api/community/password` | User (trừ Owner online) | Đổi mật khẩu (kiểm tra mật khẩu cũ, thu hồi mọi session). |

### 6.3. API Quản trị & Vai trò chuyên biệt

| Phương thức & Đường dẫn | Quyền hạn | Mô tả |
|---|---|---|
| `GET /api/v3/traffic` | Admin hoặc vai trò `traffic` | Tổng hợp 24h tự nguyện tại các điểm chuẩn có `>= 3` camera chia sẻ. |
| `GET /api/admin/visitors` | Admin | Danh sách tối đa 200 user và 200 browser visitor gần nhất. |
| `POST /api/admin/moderate` | Admin | Chặn hoặc bỏ chặn `user` (kèm xóa session) hoặc `visitor`. |
| `POST /api/library` | Admin | Thêm nguồn tham chiếu `background` hoặc `internet` vào `library`. |
| `GET /api/traffic/overview` | Admin | Thống kê toàn bộ camera tự nguyện chia sẻ trong 24h. |
| `GET /api/v3/admin` | Admin | Lấy cấu hình bảo trì, 100 góp ý mới nhất và 100 audit log gần nhất. |
| `POST /api/v3/admin/settings` | Admin | Bật/tắt chế độ `maintenance` và thông báo `notice`. |
| `POST /api/v3/admin/role` | Admin | Cấp vai trò `citizen`, `research` hoặc `traffic` theo email. |
| `GET /api/plus/health` | Admin | Trả chỉ số `pageViews`, `browsers`, `requestsSample`, `p95ms`, `errors5xx`, `uptimeSeconds`, `alerts`, `storage`. |

---

## 7. Cấu hình, Biến môi trường & Triển khai

### 7.1. Chạy cục bộ (Localhost)

```bash
# Cài đặt thư viện
pip install -r requirements.txt

# 1. Chạy với GLM key (nhập ẩn trong terminal) + Turnstile test local
TRAFFIC_TURNSTILE_TEST=1 python3 server.py --glm-key --port 8000

# 2. Chạy với Gemini key
TRAFFIC_TURNSTILE_TEST=1 python3 server.py --gemini-key --port 8000

# 3. Chạy hoàn toàn offline (tắt Turnstile & AI ngoài)
python3 server.py --offline --port 8000

# Tải sẵn tài nguyên nhận diện camera cho chế độ offline (chạy khi có mạng)
python3 prepare_offline.py
# Tùy chọn kèm model Teachable Machine:
python3 prepare_offline.py --teachable "https://teachablemachine.withgoogle.com/models/MODEL_ID/"
```

**Quản trị cục bộ & Sao lưu CLI:**
```bash
# Tạo tài khoản admin trực tiếp (hữu ích khi chạy offline)
python3 manage.py create-account "admin@example.com" --name "Quản trị viên" --admin
# Hoặc cấp quyền admin cho tài khoản đã đăng ký
python3 manage.py set-admin "user@example.com"

# Sao lưu và khôi phục SQLite (dừng server trước khi restore)
python3 storage_tools.py backup /path/to/backup.sqlite3
python3 storage_tools.py restore /path/to/backup.sqlite3 --previous /path/to/before.sqlite3 --server-stopped
```

### 7.2. Biến môi trường hệ thống

| Biến môi trường | Mặc định | Ý nghĩa |
|---|---|---|
| `TRAFFIC_TURNSTILE_TEST` | `0` | Đặt `1` để dùng khóa test Cloudflare trên localhost (bị cấm trên `server_online.py`). |
| `TURNSTILE_SITE_KEY` / `TURNSTILE_SECRET_KEY` | — | Cặp khóa widget Cloudflare Turnstile thật. |
| `GLM_API_KEY` (hoặc `ZAI_API_KEY`) | — | API key cho Z.ai GLM. |
| `GLM_MODEL` | `glm-4.7-flash` | Chỉ chấp nhận `glm-4.7-flash` hoặc `glm-4.5-flash`. |
| `GEMINI_API_KEY` | — | API key cho Google Gemini. |
| `GEMINI_MODEL` | `gemini-flash-latest` | Tên model Gemini sử dụng. |
| `TRAFFIC_GEMINI_FALLBACK` | `0` | Đặt `1` nếu muốn tự động dự phòng sang Gemini khi GLM bận/lỗi. |
| `ORS_API_KEY` | — | API key OpenRouteService (bật tìm địa chỉ, đi bộ, xe đạp). |
| `TRAFFIC_ROUTE_DEMO` | `1` (local) / `0` (online) | Bật/tắt OSRM demo khi không có `ORS_API_KEY`. |
| `TRAFFIC_PUBLIC_HOST` / `RENDER_EXTERNAL_HOSTNAME` | — | Tên miền public cho `server_online.py`. |
| `PORT` | `10000` | Cổng lắng nghe của `server_online.py`. |
| `TRAFFIC_DATA_DIR` | `./data` | Thư mục lưu `accounts.sqlite3` (phải nằm ngoài `web/`). |
| `TRAFFIC_DATABASE_URL` | — | DSN PostgreSQL (kích hoạt `postgres_store.py`, không tự migrate từ SQLite). |
| `TRAFFIC_OWNER_EMAIL` / `TRAFFIC_OWNER_PASSWORD` / `TRAFFIC_OWNER_NAME` | — | Tự động cấp tài khoản Owner Admin khi khởi động `server_online.py`. |
| `TRAFFIC_HTTP_CONCURRENT` | `24` (giới hạn `8–64`) | Số kết nối HTTP xử lý đồng thời của `BoundedHTTPServer`. |
| `TRAFFIC_AI_CONCURRENT` | `2` (giới hạn `1–4`) | Số tác vụ gọi AI đồng thời. |
| `TRAFFIC_AI_PER_USER_MIN` | `6` (giới hạn `1–60`) | Giới hạn số lượt gọi AI/tài khoản/60s. |
| `TRAFFIC_AI_GLOBAL_MIN` | `12` (giới hạn `1–120`) | Giới hạn tổng số lượt gọi AI/tiến trình/60s. |
| `TRAFFIC_AUTH_CONCURRENT` | `1` (giới hạn `1–2`) | Giới hạn tác vụ băm `scrypt` đăng nhập/đăng ký đồng thời ở `server_online.py`. |

---

## 8. Kiểm thử & Giới hạn hiện tại

### 8.1. Hệ thống kiểm thử (`tests/`)
Các test chức năng tự động dùng dịch vụ mô phỏng hoặc dữ liệu giả lập. Audit đo tài nguyên mà trang tải theo cấu hình chạy hiện tại.
- **Python `unittest` (`python3 -m unittest discover -s tests -v`):**
  - `tests/test_ai_capacity.py`: Kiểm tra payload GLM, fallback/cooldown 429, không fallback khi bị từ chối nội dung (`ProviderDeclined`), `RequestBudget`, `OnlineHandler` xử lý 32 request đồng thời và trả `503` khi cạn slot.
  - `tests/test_routes.py`: Kiểm tra sắp xếp tuyến `fastest`/`shortest`, tích hợp ORS/OSRM, validate tọa độ/`consent`, chặn demo online khi tắt.
  - `tests/test_ultimate.py`: Kiểm tra API V3 (`/api/v3/open`, `status`, `replay`, `heatmap`, `traffic`, `admin`, bảo trì `503`, phân quyền, kiểm tra `Origin`) và `backup()`.
  - `tests/test_community.py`: Kiểm tra chế độ khách, cô lập số đo thư viện giữa các user, bật/tắt hồ sơ cộng đồng, mốc tự khai, đổi tên, đổi mật khẩu và thu hồi session.
  - `tests/test_insights.py`: Kiểm tra phân quyền `/api/plus/*`, chia sẻ dự án mô phỏng, `/api/plus/health`, `storage_tools.restore()` và bộ dịch SQL `postgres_store.translate()`.
- **Node.js assertions:**
  - `tests/test_twin.js`: 12 kịch bản bảo toàn lượng xe (`arrived - served - remaining ≈ 0`), trường hợp `demand = 0`, ảnh hưởng thời tiết và tính lặp lại tất định.
  - `tests/test_insights.js`: Kiểm tra `compare()`, `predict()` (thiếu dữ liệu/quá hạn), `fuel()`, `optimize()`, `congestion()` và `pairedErrors()`.
- **Playwright:** `tests/browser_v4.py` mở 20 trang trên SQLite tạm, kiểm tra các tích hợp mô phỏng và so ảnh sáu trang ở 1280px và 390px. `tests/browser_insights.py` kiểm tra thao tác trên Analytics và Workspace.
- **Audit giao diện:** `tests/audit_v4.py` ghi kết quả Lighthouse và axe theo trang. `tests/browser_i18n.py` lập danh sách chuỗi cần xem lại khi chuyển sang tiếng Anh. [Lệnh chạy local](README.md#rà-soát-khả-năng-truy-cập-và-ngôn-ngữ)

### 8.2. Các giới hạn và lưu ý quan trọng
1. **Không phải hệ thống vận hành thực tế:** Không kết nối trực tiếp vào đèn tín hiệu thật, không theo dõi biển số/khuôn mặt, không định tuyến theo ùn tắc thời gian thực, và `FlowCounter` trên webcam chỉ là ước tính đếm qua vạch giữa khung ở trình duyệt.
2. **Dữ liệu mặc định để trống phần quan sát:** `web/simulation.json`, `data/forecast-config.json` và `data/observations.csv` đang ở dạng khung trống để người triển khai tự nạp dữ liệu thực tế phù hợp.
3. **Độ bền vững lưu trữ trên Render Free:** Gói Render Free dùng filesystem tạm thời nên SQLite có thể mất khi restart/redeploy trừ khi gắn persistent disk (`TRAFFIC_DATA_DIR`) hoặc chuyển sang PostgreSQL (`TRAFFIC_DATABASE_URL`, adapter hiện mới kiểm thử chuyển đổi câu lệnh SQL chứ chưa chứng nhận tương thích toàn diện trên PostgreSQL production).
4. **Hạn chế của `http.server`:** Server gốc dùng `ThreadingHTTPServer` kèm `BoundedHTTPServer`, phù hợp làm nguyên mẫu nghiên cứu/demo quy mô nhỏ; cần bổ sung kiểm thử tải, giám sát và hạ tầng production nếu mở rộng công khai diện rộng.
5. **Dịch thuật VI/EN:** Giao diện V4 đang chuyển dần từ `i18n-v31.js` sang `data-i18n` và bộ khoá trong `web/i18n/`. Câu trả lời AI và dữ liệu nguồn hiển thị bằng ngôn ngữ của nội dung.
