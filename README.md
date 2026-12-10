# Traffic Usage Lab — bộ khung tổng quát

Các trang gồm Tổng quan, Bản đồ, Mô phỏng & VSL, Dự báo ML, Camera AI, Trợ lý, Tài khoản, Thư viện và Quản trị. Bản này mở với cấu hình trống để bạn điền khu vực, kịch bản và dữ liệu sau.

## Chạy trên Windows trong VS Code

1. Giải nén vào thư mục mới. Dùng **File → Open Folder** để mở thư mục chứa `server.py`.
2. Trong **Terminal → New Terminal**, chạy:

   ```powershell
   py -m pip install -r requirements.txt
   py server.py
   ```

3. Mở <http://127.0.0.1:8000/>. Giữ terminal chạy trong lúc dùng web. Nếu cổng đã có ứng dụng khác dùng, chọn cổng khác với `py server.py --port 8001`.

## Điền cấu hình khi có yêu cầu cụ thể

| Tệp | Nội dung |
|---|---|
| `web/locations.json` | Mỗi khu vực có `id`, `name`, `bounds` gồm hai góc dạng [vĩ độ, kinh độ] và `description` tùy chọn. Mỗi điểm có `id`, `area` trùng ID khu vực, `name`, `latitude`, `longitude`. Hồ sơ có thể thêm `kind`, `summary`, `directions`, `watch`, `environment`, `source`. Khởi động lại máy chủ sau khi sửa danh sách điểm để API dùng bảng vị trí mới. |
| `web/simulation.json` | `source` là tên nguồn. `scenarios` ánh xạ ID kịch bản tới tên hiển thị. `days` chứa các ngày `date` theo YYYY-MM-DD, với `windows` gồm `label` và `scenarios`. Trong một khung giờ, mỗi ID kịch bản trỏ tới một danh sách mốc. Một mốc có `time` và `vehicleCount`, có thể thêm `avgSpeedKmh`, `queueLengthM`, `speedLimitKmh`, `warning`, `warningText` và `reason`. Trình phát dùng thứ tự mốc trong tệp. |
| `data/forecast-config.json` | `source` là tên nguồn. `features` là tên các cột số đầu vào. `target` là điều kiện cần dự báo, gồm `column`, `operator` (>=, >, <= hoặc <), `threshold`, `horizonMinutes`, và có thể thêm `label`, `unit`. Mô hình dự báo khả năng điều kiện xảy ra ở ít nhất một mốc trong khoảng vừa cấu hình. |
| `data/observations.csv` | Mỗi dòng là quan sát tại một vị trí và một phút. Điền `location_id` và `timestamp` ở định dạng ISO 8601 có múi giờ, rồi thêm các cột số đã khai báo. Cần dữ liệu liên tiếp theo phút để tạo nhãn và ít nhất ba ngày có dữ liệu dùng được để tách tập học theo thời gian. |

Trang VSL phát lại trạng thái từ dữ liệu đã đưa vào. Phần kết nối tới bộ mô phỏng hoặc thiết bị có thể được triển khai theo yêu cầu sau.

## Camera và trợ lý

- **Camera AI** nhận tối đa ba link mô hình ảnh từ [Teachable Machine](https://teachablemachine.withgoogle.com/). Chọn mã camera của bạn và một địa điểm hoặc tự đặt tên cho phiên. Nếu có model, dán URL xuất ở mục tương ứng rồi bấm **Bật webcam** và cho phép trình duyệt truy cập.

| Mục | Dữ liệu phân tích |
|---|---|
| Phương tiện | COCO-SSD phát hiện xe đạp, ô tô, xe máy, xe buýt và xe tải. Model Teachable Machine ở ô phương tiện nhận ảnh cắt của tối đa 8 xe được phát hiện trong một lượt. Nếu độ tin cậy dưới 65%, hệ thống giữ nhãn từ bộ phát hiện. Nên huấn luyện model này bằng ảnh từng xe. |
| Thời tiết | Model ảnh phân loại toàn khung hình theo các nhãn bạn huấn luyện. |
| Chướng ngại | Model ảnh phân loại toàn khung hình theo các nhãn bạn huấn luyện. |
| Đèn giao thông | Đếm kết quả `traffic light` của COCO-SSD trong từng khung hình, với khung màu vàng đánh dấu vị trí nhận được. Tổng này phản ánh vật thể phát hiện được ở thời điểm quan sát. |

Phương tiện và đèn dùng bộ nhận diện COCO-SSD. Để phân loại thời tiết hoặc chướng ngại, thêm model đã huấn luyện cho từng mục. Mỗi ô nhận đường dẫn dạng `https://teachablemachine.withgoogle.com/models/MODEL_ID/` qua **Export Model → Upload my model**. Phần **Webcam offline** bên dưới hướng dẫn cài các tệp nhận diện trên máy.

- **Trợ lý** nhận câu hỏi chung hoặc câu hỏi kèm hồ sơ điểm và số liệu đối chiếu. Gemini dùng model mặc định `gemini-flash-latest`. Bạn có thể đổi model qua biến `GEMINI_MODEL`.

## Tài khoản, họ tên và mã camera

1. Bật Cloudflare Turnstile rồi mở trang **Tài khoản**.
2. Chọn **Tạo tài khoản**. Nhập họ tên, email và mật khẩu từ 12 ký tự, sau đó hoàn tất kiểm tra Cloudflare.
3. Gõ tên camera và bấm **Tạo mã camera**. Trang hiển thị mã, tên camera và họ tên chủ sở hữu. Máy chủ gắn mã với tài khoản đang đăng nhập.
4. Bấm **Mở camera** hoặc chọn mã từ trang **Camera AI**. Mở webcam, rồi dán các link Teachable Machine theo nhóm bạn muốn thử.

Máy chủ lưu tài khoản, phiên đăng nhập và danh sách camera trong `data/accounts.sqlite3`. Mã camera định danh bản ghi và quyền quản lý trên website. Thiết bị bên ngoài dùng token của camera để gửi số đo qua API IoT. Máy chủ này chạy bằng HTTP trên loopback để phát triển trên máy.

## Bật Cloudflare Turnstile

Để thử luồng trên máy bằng khóa thử do Cloudflare cung cấp, dừng máy chủ cũ bằng **Ctrl+C** rồi chạy trong PowerShell của VS Code:

```powershell
$env:TRAFFIC_TURNSTILE_TEST = "1"
py server.py
```

Mở <http://127.0.0.1:8000/account.html>. Chế độ này vẫn gọi Siteverify của Cloudflare, cần Internet và hiển thị rõ nhãn kiểm thử. Khóa thử phục vụ thao tác thử luồng, nên dùng khóa thật để kiểm tra hành vi chống bot.

Dùng widget thật bằng cách mở [Cloudflare Turnstile](https://developers.cloudflare.com/turnstile/get-started/) và thêm hostname được phép. Cấu hình hai khóa cho phiên terminal chạy máy chủ:

```powershell
$env:TRAFFIC_TURNSTILE_TEST = "0"
$env:TURNSTILE_SITE_KEY = Read-Host "Dan Cloudflare site key"
$env:TURNSTILE_SECRET_KEY = Read-Host "Dan Cloudflare secret key"
py server.py
```

Site key dùng để hiển thị widget. Secret key chỉ dùng ở máy chủ. Siteverify kiểm tra token cho cả đăng ký và đăng nhập. Với khóa thật, máy chủ đối chiếu hostname và thao tác Cloudflare trả về.

## Chế độ online, offline và Gemini

Cài thư viện Python một lần khi có mạng. Khi chạy online, dùng:

```powershell
$env:TRAFFIC_TURNSTILE_TEST = "1"
py server.py --gemini-key
```

Tạo khóa trong [Google AI Studio](https://aistudio.google.com/apikey). Dán khóa vào lời nhắc ẩn trong terminal. Máy chủ giữ khóa trong phiên chạy. Trên web, mục **Trợ lý** sẽ báo đã cấu hình Gemini. Một câu hỏi thực tế mới xác nhận được khóa và model có hoạt động. Cloudflare ở ví dụ trên dùng khóa thử. Dùng cấu hình Turnstile thật của bạn khi kiểm tra chống bot.

Khi mất Internet, chạy:

```powershell
py server.py --offline
```

Mở <http://127.0.0.1:8000/>. Trang web, SQLite, tài khoản đã tạo, đánh giá, thống kê, mô phỏng từ tệp, thư viện, dự báo ML và trợ lý theo quy tắc đều mở qua máy chủ local. Trợ lý offline đọc bảng trung bình và số mẫu. Bản đồ offline hiển thị danh sách điểm và tọa độ. Bản đồ nền, dữ liệu mới từ Internet, Gemini và xác minh qua Cloudflare cần kết nối đến dịch vụ của chúng. Nút mic chatbot dùng tính năng nhận giọng nói của trình duyệt. Khi chạy offline, nhận dạng giọng chỉ hoạt động nếu trình duyệt có xử lý tại chỗ và đã có gói tiếng Việt.

### Webcam offline

Webcam và mic quan sát sử dụng được khi không có mạng. Để chuẩn bị bộ nhận diện phương tiện và đèn cho máy này, chạy một lần khi còn mạng:

```powershell
py prepare_offline.py
```

Để lưu thêm model Teachable Machine do bạn huấn luyện, dùng `py prepare_offline.py --teachable "URL_XUẤT_MODEL"`. Dán đường dẫn `/models/teachable/ID/` mà lệnh in ra vào ô model trên Camera AI. Bạn có thể dùng `--teachable` nhiều lần trong cùng một lệnh cho các model khác nhau. Micro chỉ lưu RMS tương đối khi bấm **Lưu số đo**. Ứng dụng chuyển số lượng xe, số đèn và mức RMS thành số liệu, còn ảnh và bản ghi âm thô ở trình duyệt.

## Quyền quản trị và phản hồi

Sau khi đăng ký tài khoản, mở terminal trong thư mục dự án và cấp quyền bằng:

```powershell
py manage.py set-admin "email-da-dang-ky@example.com"
```

Nếu bắt đầu khi không có mạng, tạo tài khoản trực tiếp trên máy và đặt mật khẩu theo lời nhắc:

```powershell
py manage.py create-account "email-cua-ban@example.com" --name "Ho va ten" --admin
py server.py --offline
```

Đăng nhập để thấy **Quản trị**. Trang này hiển thị các lượt mở trang gần nhất và tài khoản đã đăng ký. Khách được nhận diện theo mã trình duyệt, số trình duyệt đã ghé có thể khác số người thực tế. **Đăng xuất & chặn** hủy phiên đăng nhập của tài khoản và từ chối lần truy cập sau. Chặn trình duyệt áp dụng với mã trình duyệt đó. Bộ đếm và nhận xét trên Trang chủ lấy từ dữ liệu đã ghi vào SQLite.

## Thư viện, đối chiếu và IoT

- Trang **Thư viện** cho phép admin lưu nguồn nền hoặc nguồn Internet kèm tên, URL, ghi chú và số đo nếu có. Nút **Đọc JSON từ URL** chấp nhận nguồn HTTPS công khai cho phép CORS. JSON có thể chứa `title`, `location`, `note`, `date`, `metric` và `value`. Xem lại nội dung rồi bấm **Lưu vào thư viện**. Bạn cũng có thể nhập tay và giữ URL nguồn.
- Ở **Camera AI**, bấm **Lưu số đo** để lưu ảnh chụp thống kê của lượt hiện tại. Dùng cùng mã vị trí với dữ liệu tham chiếu. Thư viện đối chiếu theo vị trí, chỉ số và khoảng ngày chọn, hiển thị trung bình và số mẫu của từng nhóm bên cạnh chênh lệch. Nút **Hỏi trợ lý** chuyển vị trí và phạm vi đã chọn.
- Tạo token ở **Camera AI → Tạo token IoT**. Thiết bị gửi yêu cầu JSON đến `POST /api/iot` với header `Authorization: Bearer TOKEN_CỦA_CAMERA`. Ví dụ nội dung:

  ```json
  {"location":"diem-quan-sat","readings":[{"metric":"ultrasonic_distance_cm","value":120}]}
  ```

  Thiết bị tính khoảng cách siêu âm và gửi số đo theo cm. Tạo lại token sẽ hủy token cũ. Bản chạy local chỉ nghe loopback. Kết nối một thiết bị qua mạng cần cấu hình máy chủ phù hợp với phần cứng và kết nối HTTPS. Phần VSL trong gói này dùng để xem dữ liệu mô phỏng.

## Chạy kiểm thử V4

Cần Python 3.12+ và Node.js. Trên macOS hoặc Linux, chạy từ thư mục chứa `server.py`.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r tests/requirements-dev.txt
npm install --prefix .venv --no-save --ignore-scripts --no-audit --no-fund leaflet@1.9.4
.venv/bin/python -m playwright install chromium
.venv/bin/python -m pytest
for test in tests/test_*.js; do node "$test" || exit; done
TRAFFIC_ARTIFACTS=.screenshots/v4 .venv/bin/python -m pytest tests/browser_v4.py
.venv/bin/python tests/browser_insights.py
```

Trên Windows PowerShell, tạo môi trường bằng `py -m venv .venv` và thay `.venv/bin/python` bằng `.venv\Scripts\python.exe`. Chạy hai tệp JS bằng `node tests/test_insights.js` và `node tests/test_twin.js`. Đặt `$env:TRAFFIC_ARTIFACTS = '.screenshots/v4'` trước lệnh pytest dành cho trình duyệt.

Playwright mở 20 trang trên máy chủ localhost và dùng SQLite tạm. Các bài kiểm tra Camera, Turnstile, OpenStreetMap và Open-Meteo dùng thiết bị hoặc phản hồi mô phỏng. Smoke test kiểm tra cả trạng thái Camera dành cho khách và Dự báo chưa cấu hình. Thêm `-m "not visual"` vào lệnh pytest dành cho trình duyệt để chỉ chạy smoke test và kiểm tra tính năng.

Bộ hồi quy chụp sáu trang ở chiều rộng 1280 và 390 pixel, với cả giao diện sáng và tối. Cùng một phiên bản Chromium dựng bộ ảnh `reference` từ commit trong `tests/visual-reference.txt` và bộ ảnh `current` từ mã hiện tại. Thư mục `diff` chứa các ảnh vượt ngưỡng sai khác 0,1% pixel. Sau khi duyệt thay đổi giao diện có chủ đích, cập nhật tệp tham chiếu bằng commit chứa thay đổi trong lịch sử repo. Có thể đặt `TRAFFIC_VISUAL_REF` để thử với một commit khác. GitHub Actions chạy các kiểm thử khi có pull request vào `main` hoặc push lên `main`, rồi lưu bộ ảnh trong artifact `traffic-visual`.

### Rà soát khả năng truy cập và ngôn ngữ

Lighthouse trong bộ audit cần Node.js 22.19 trở lên.

```sh
npm install --prefix .venv --no-save --ignore-scripts --no-audit --no-fund leaflet@1.9.4 lighthouse@13.8.0 axe-core@4.14.1
.venv/bin/python -m pytest -s tests/audit_v4.py
.venv/bin/python -m pytest tests/browser_i18n.py
```

Audit ghi điểm Lighthouse mobile và kết quả axe ở 1280px sáng, 390px tối vào `.screenshots/v4-audit/`. Báo cáo ngôn ngữ ghi các chuỗi cần rà soát trong `.screenshots/v4-i18n/english-inventory.json`. Dùng `translate="no"` cho tên riêng hoặc dữ liệu nguồn cần giữ nguyên. Đặt `TRAFFIC_I18N_STRICT=1` để coi các chuỗi còn lại là lỗi khi chạy bài kiểm tra tiếng Anh.

Gắn `data-i18n="key"` vào phần tử chỉ chứa văn bản và giữ văn bản tiếng Việt trong HTML để dự phòng. Các thuộc tính như `aria-label` dùng `data-i18n-aria-label="key"`. Khai báo cùng khoá trong `web/i18n/vi.json` và `web/i18n/en.json`. Pytest kiểm tra sự tương ứng của hai bộ khoá và phát hiện khoá HTML bị thiếu.

## Cập nhật từ bản trước

Dừng máy chủ cũ rồi sao chép `data/accounts.sqlite3` từ bản cũ nếu muốn giữ tài khoản và mã camera đã tạo. Sao chép các tệp cấu hình và dữ liệu bạn đã điền vào đúng vị trí tương ứng. Bản mới tự tạo thêm các bảng khi khởi động.
