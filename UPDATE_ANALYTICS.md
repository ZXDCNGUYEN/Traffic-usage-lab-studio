# TRAFFIC USAGE LAB STUDIO — Bản nâng cấp phân tích và trải nghiệm

Bản này dựa trên `traffic-usage-lab-studio-full.zip` (bản đã thống nhất thương hiệu). Giữ tên sản phẩm, các trang cũ, Owner Admin, Guest Mode, GLM, Gemini tùy chọn, cấu hình Render hiện có. Không chứa API key, mật khẩu, database, ảnh camera hay thông tin phiên đăng nhập.

## Chạy và cập nhật

1. Sao lưu thư mục project và database ở ngoài web/ và ngoài Git. Dừng localhost trước khi chép các file. Dùng gói update trên thư mục đã kết nối GitHub, không xóa `.git`, database hoặc file riêng.
2. `py -m pip install -r requirements.txt`
3. ` $env:TRAFFIC_TURNSTILE_TEST="1" ` (chỉ localhost)
4. `py server.py --glm-key --port 8002` hoặc `py server.py --offline --port 8002` nếu chỉ kiểm tra biểu đồ/mô phỏng. Đừng chia sẻ key.
5. Mở http://127.0.0.1:8002/ ; thử `analytics.html`, `workspace.html`, `help.html`. Thay cổng giúp tách cache/Service Worker cũ.
6. Kiểm tra `git add .`, `git status` và `git diff --cached --stat` trước khi commit; không đưa database/key/backup lên GitHub. `git commit -m "Add traffic analytics and workspace"` rồi `git push`. Giữ nguyên Build/Start Command và biến Render cũ. Kiểm tra Logs và đăng nhập Owner Admin sau deploy.

## Công cụ mới

- **Thống kê** (`analytics.html`): nguồn tham chiếu/quan sát của chính tài khoản, lọc thành phố rồi đoạn đường, ngày, nguồn, chỉ số. Biểu đồ quạt/Donut cho tổng lượt xuất hiện theo loại phương tiện ở các khung đã lưu, biểu đồ cột/đường/vùng cho mẫu của một đoạn. Có bảng dữ liệu, chênh lệch trung bình/tỷ lệ, MAE/RMSE/Bias/MAPE trên các cặp do người dùng xác nhận tương đương. Không tự gọi chênh lệch trung bình là sai số camera. Tối đa 1000 mẫu chuỗi; hiển thị 80 mẫu cuối trong biểu đồ và 100 dòng gần nhất trong bảng. Nguồn lịch sử công bố và liên kết gốc vẫn ở thư viện số liệu cũ. Tùy chỉnh hiển thị lưu trong trình duyệt. Nút dữ liệu giả lập có nhãn riêng; không lưu vào thư viện. CSV và in/lưu PDF, Excel qua trung tâm báo cáo cũ.
- **Dự báo**: persistence baseline 15/30/45/60 phút, cần 8 khoảng 15 phút liên tiếp (mỗi khoảng >=2 mẫu), cùng một đoạn, nguồn quan sát lưu lượng, gần thời điểm hiện tại; MAE hồi kiểm một bước. Không có khoảng tin cậy đã hiệu chuẩn. Kiểm tra tốc độ thấp có ngưỡng do người dùng chọn, >=5 mẫu trong 30 phút, trải ít nhất 5 phút. Đây không phải phát hiện ùn tắc trực tiếp được xác minh; không dùng để chỉ đạo giao thông.
- **Camera AI**: đếm 5 nhóm COCO-SSD theo khung và lưu số đo theo cơ chế quyền sở hữu camera hiện tại khi bấm lưu. Biểu đồ phiên camera tạm tối đa 60 mẫu lấy cách nhau ít nhất 2 giây, chỉ trong RAM trình duyệt. Có báo cáo CSV theo phiên, xóa mẫu. Không thêm nhận dạng biển số, khuôn mặt hoặc video server. Số xe trong khung không phải số xe duy nhất/xe qua vạch.
- **Chỉ đường**: giữ OSRM/ORS, so sánh ứng viên theo thời gian, khoảng cách, nhiên liệu và CO₂ theo hệ số người dùng. Không định tuyến theo ùn tắc thời gian thực. Kết quả phụ thuộc nhà cung cấp và cấu hình. Không gửi địa chỉ/vị trí lên cộng đồng.
- **Workspace**: mô phỏng 10 phút, so sánh 117 phương án chu kỳ và tỷ lệ xanh theo mô hình hàng đợi, so với thời tiết khô. Hệ số mưa là giả lập; dữ liệu thời tiết mô hình thực ở trung tâm phân tích cũ. Không điều khiển đèn thật. Khách lưu tối đa 50 cấu hình giả lập trong localStorage; tài khoản lưu tối đa 50 trên server. Chia sẻ báo cáo chỉ các tham số giả lập dưới bí danh, opt-in, có thể thu hồi; không chia sẻ tên dự án, camera, tài khoản hoặc vị trí. Địa điểm yêu thích chỉ trong trình duyệt. Cần đăng nhập để xem báo cáo cộng đồng.
- **Trợ giúp**: ảnh minh họa SVG có chuyển động theo nhóm chủ đề trên mỗi trang; hỗ trợ `prefers-reduced-motion`. 20 hướng dẫn theo trang, 3 bước VI/EN. Ctrl+K tìm công cụ, Alt+H trợ giúp. Tìm kiếm danh mục công cụ, không lập chỉ mục dữ liệu cá nhân. Giữ hướng dẫn onboarding cũ. Một số nội dung mới chuyên sâu/động vẫn bằng tiếng Việt.
- **Copilot**: lệnh mở thống kê, workspace, trợ giúp; nút giải thích biểu đồ cục bộ; mở GLM với câu hỏi đối chiếu theo đoạn/ngày. Không gửi tự động lịch sử hay camera riêng sang bên ngoài; người dùng xác nhận gửi câu hỏi. Guest vẫn dùng xử lý cục bộ.
- **Admin**: `system-admin.html` có lượt mở trang server/cookie trình duyệt, mẫu thời gian đến lúc bắt đầu phản hồi p95, uptime, HTTP 5xx gần đây; không đếm truy cập giả. Số liệu giới hạn bộ nhớ 2000 mẫu/100 lỗi, reset khi restart. Không phải đo tải cực đại, không phải số người duy nhất. Không có log dữ liệu yêu cầu ở bảng mới.

## Backup và PostgreSQL (tùy chọn)

SQLite mặc định không đổi; Render Free không đảm bảo dữ liệu bền vững. Thử backup trên localhost, ngoài Git:

```
py storage_tools.py backup C:\\Backups\\traffic-copy.sqlite3
```

Khôi phục: DỪNG SERVER trước, kiểm tra đúng database và có bản backup hiện tại. Cần thư mục đích sẵn có; công cụ sao lưu file hiện tại trước rồi thu hồi phiên đăng nhập sau phục hồi.

```
py storage_tools.py restore C:\\Backups\\traffic-copy.sqlite3 --previous C:\\Backups\\before-restore.sqlite3 --server-stopped
```

Các file này chứa thông tin tài khoản; hạn chế quyền truy cập và tuyệt đối không đưa lên GitHub. Không có endpoint tải/khôi phục DB từ trình duyệt.

PostgreSQL: có adapter tùy chọn `postgres_store.py`. Cài psycopg từ requirements; kiểm thử trên **database PostgreSQL mới và riêng biệt** trước, cấu hình biến bí mật `TRAFFIC_DATABASE_URL` (DSN từ nhà cung cấp, dùng SSL theo yêu cầu). Ứng dụng tạo schema mới khi khởi động; không tự sao chép tài khoản hoặc dữ liệu SQLite. Không bật trên Render đang dùng cho đến khi kiểm thử schema, Owner Admin, đăng ký/đăng nhập, đọc/ghi thư viện và khôi phục. Không tự tạo database trả phí. Adapter được kiểm tra chuyển đổi SQL nhưng chưa thử với PostgreSQL thật trong môi trường này; chưa chứng nhận tương thích toàn bộ. PostgreSQL dùng `pg_dump`/`pg_restore` của nhà cung cấp, không dùng công cụ SQLite. Gỡ biến `TRAFFIC_DATABASE_URL` để trở lại SQLite cũ. Không đưa DSN lên GitHub.

## Kiểm thử

`python -m unittest discover -s tests`, `node tests/test_insights.js`, `node tests/test_twin.js`. Kiểm tra cú pháp JS. `tests/browser_insights.py` là smoke test localhost trực tiếp (cài Playwright riêng). Môi trường tạo ZIP chặn navigation HTTP(S) trực tiếp; đã dùng Chromium nạp HTML/CSS/JS qua set_content + cầu nối Python HTTP vào backend thử nghiệm; localStorage thử được mô phỏng và không dùng camera/API thật. Đã kiểm tra biểu đồ, sai số cặp, tutorial, tìm kiếm, lưu dự án khách và yêu thích, chiều rộng 390 px. Không thay cho kiểm thử end-to-end trên Render thật. Chưa thử live GLM, Turnstile, định tuyến, thời tiết, webcam/micro, PostgreSQL hoặc tải nhiều người dùng trên Render. Dữ liệu mô phỏng không phải dữ liệu thực địa.
