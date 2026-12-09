# Traffic Usage Lab Studio V3.0 — Ultimate prototype

## Cập nhật từ V2.1

Giữ nguyên file và chức năng gốc; một số file được nối thêm route, menu và style. Không thay đổi Render start command (`python server_online.py`), các biến Owner Admin, Turnstile, GLM/Gemini, hoặc dependencies. Sao lưu toàn bộ project và database trước khi thay thế. Database SQLite cũ được bổ sung bảng bằng `CREATE TABLE IF NOT EXISTS`. Không sao chép đè `.git`, `.env`, data/accounts.sqlite3. Gói update chỉ dùng với V2.1; nếu đang ở bản cũ hơn dùng full ZIP và giữ `.git`/database.

PowerShell:
```
py -m pip install -r requirements.txt
$env:TRAFFIC_TURNSTILE_TEST="1"
py server.py --glm-key
```
Mở http://127.0.0.1:8000/ultimate.html hoặc /twin.html. Khi đã kiểm thử, Ctrl+C rồi `git add .`, `git status` (kiểm tra không có key, DB, backup), `git commit -m "V3.0 Ultimate"`, `git push`. Render Auto-Deploy sẽ cập nhật URL cũ. Không cần mua gói mới hoặc tạo key mới nếu key hợp lệ. Test key Turnstile chỉ dùng localhost.

## Tính năng

- Ultimate Center, chỉ số lượt mở trang thật (không phải số người dùng online), trạng thái AI, nguồn lịch sử, bộ lọc thành phố, xuất CSV và XLSX, In / PDF bằng trình duyệt. Không thêm số liệu Internet chưa được kiểm chứng.
- Digital Twin 2D: mô hình hàng đợi chất lưu 10 phút ở giao lộ giả lập, hai luồng, chu kỳ/tỷ lệ xanh, hệ số thời tiết và năng lực giả định. Có phát lại, biểu đồ, sơ đồ heatmap, so sánh A/B và liên kết các thuật toán đồ thị V2. Không phải mô hình 3D hiệu chuẩn, không dùng để điều khiển tín hiệu thực tế.
- Heatmap cá nhân theo 10 điểm danh mục gần đúng (lưu lượng xe/phút, không phải mật độ) trong 24h; replay trung bình theo giờ trong 7 ngày theo mã đoạn, chỉ dữ liệu của tài khoản. Không lưu thêm video, biển số, khuôn mặt.
- Weather: nút tải gọi Open-Meteo với tọa độ trung tâm 5 thành phố, không GPS, không key. Dữ liệu mô hình, không phải cảm biến tại đường. Chỉ dùng dịch vụ miễn phí nếu đáp ứng điều kiện phi thương mại: https://open-meteo.com/en/docs. Dữ liệu thời tiết chưa được dùng để hiệu chuẩn mô phỏng; hệ số mưa do mô hình giả định. Không kiểm thử gọi API thật.
- Copilot: câu lệnh điều hướng cố định, chọn Dijkstra chạy graph, mở trang báo cáo, đọc trả lời bằng speech synthesis, giữ nhập giọng nói cũ. Không thực hiện lệnh tùy ý từ đầu ra LLM. Không truy cập mic tự động. Khả năng giọng nói tùy trình duyệt; chưa thử trên thiết bị thật.
- PWA manifest, icon 192/512 và service worker cache chỉ trang demo và tài nguyên công khai; không cache API, tài khoản, camera. Install tùy trình duyệt/HTTPS. Dark/light mode V2 giữ nguyên, EN/VI dịch một số tiêu đề/nút V3 (chưa dịch toàn bộ site).
- Quản trị V3: bảo trì chặn thao tác ghi/AI của người dùng thường, vẫn cho login/logout, GET đọc và mô phỏng công khai. Thông báo trong banner, feedback riêng, audit thao tác cấu hình và phân vai. Lỗi máy chủ xem Render Logs; chưa có dashboard lỗi tập trung. Vai trò research là nhãn, các công cụ nghiên cứu vẫn công khai; traffic được admin cấp để xem số liệu tự nguyện từ tối thiểu 3 camera ở điểm chuẩn trong 24h, không có quyền truy cập video hoặc dữ liệu tài khoản khác. Không phải xác minh CSGT, không tích hợp hệ thống nhà nước.
- API: GET /api/v3/open trả JSON các mốc tham chiếu có nguồn; GET /api/v3/status trả phiên bản, trạng thái bảo trì, vai trò của người gọi; GET /api/v3/replay, /api/v3/heatmap cần login; /api/v3/traffic cần vai trò; /api/v3/admin chỉ admin. POST dùng session + Origin check. Không cung cấp CORS công khai; Open API chỉ dữ liệu tham chiếu, không có API key cá nhân.

## Dữ liệu và sao lưu

Render Free có filesystem tạm: dữ liệu SQLite có thể mất khi restart/deploy. Không tự đổi gói, không hứa lưu bền vững. Để dùng SQLite bền vững trên môi trường có ổ đĩa gắn bền vững, cấu hình `TRAFFIC_DATA_DIR` thành thư mục mount ngoài `web/`, chuyển database cũ vào trước khi chạy. Render chỉ hỗ trợ persistent disk với dịch vụ trả phí phù hợp (https://render.com/docs/disks). Chưa cấu hình đĩa hay database cloud thực tế; chưa có migration sang PostgreSQL. Không mua gói nếu chưa được chủ tài khoản đồng ý.

Công cụ sao lưu nhất quán cho máy có quyền truy cập database (local hoặc host có shell), không phải endpoint HTTP. File sao lưu chứa tài khoản và hash mật khẩu, cần lưu ở nơi riêng tư ngoài repository. Tắt máy chủ trước khi phục hồi; không đưa database lên GitHub.
```
py backup_v3.py "C:\Users\Khach\Documents\traffic-backup.sqlite3"
```
Đích phải chưa tồn tại. Nếu dùng đường dẫn dữ liệu khác, chỉ định `--source` hoặc `TRAFFIC_DATA_DIR`. Để phục hồi, sao lưu DB hiện tại, dừng tất cả tiến trình sử dụng DB, bảo toàn backup, thay file DB từ snapshot phù hợp và loại bỏ WAL/SHM cũ sau khi xác nhận server đã dừng; nếu không chắc, nhờ người vận hành. Không thể lấy DB từ Render Free chỉ bằng CLI trên máy cá nhân. Backup tự động ngoài host chưa được cấu hình.

## Kiểm thử

`python -m unittest discover -s tests -q` — 7 test methods, gồm GLM giả lập, 429, fallback, 32 GET đồng thời, endpoint V3, quyền, Origin, bảo trì, backup; không gọi key thật.
`node tests/test_twin.js` — 12 kịch bản bảo toàn xe, các phép kiểm tra thời tiết/đầu vào rỗng/tính lặp lại.
`node --check` mọi JS, Python compile, kiểm chứng file XLSX bằng openpyxl (chỉ dùng trong môi trường test, không cần cài trên server).
Trình duyệt tự động bị môi trường kiểm thử chặn truy cập localhost (ERR_BLOCKED_BY_ADMINISTRATOR); chưa xác nhận tương tác giao diện trên thiết bị, PWA, thời tiết thực, AI thật, Render hoặc tải production. Không tuyên bố đã deploy hay đủ điều kiện vận hành giao thông thực.
