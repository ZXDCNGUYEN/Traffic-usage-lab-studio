# V3.3 — Guest, onboarding & accounts

Dựa trên V3.2 Smart Routing. Giữ định tuyến, GLM, Gemini, Owner Admin, Render và Cloudflare. Không đổi requirements.txt. Không chép database vào ZIP.

## Cách thử

1. Sao lưu thư mục project và database. Giải nén full hoặc chép gói update vào đúng thư mục V3.2 (giữ `.git` và `data/accounts.sqlite3`).
2. Dừng server cũ bằng Ctrl+C. Từ thư mục project chạy PowerShell:

```powershell
$env:TRAFFIC_TURNSTILE_TEST="1"
py server.py --glm-key --port 8001
```

Hoặc `py server.py --offline --port 8001` để thử không cần API key (đăng nhập tài khoản local có sẵn, không đăng ký online hoặc định tuyến online). Mở http://127.0.0.1:8001/index.html. Nếu cũ, Ctrl+F5 hoặc cửa sổ riêng tư. Trang chủ phải có V3.3 ULTIMATE.

## Mới

- Tutorial 6 bước, xuất hiện lần đầu ở trang chủ; có nút khách, đăng nhập, quay lại, tiếp theo, bỏ qua, mở công cụ và tiếp tục hướng dẫn. Mở lại trong menu tài khoản hoặc cài đặt. Tiến độ lưu trên trình duyệt.
- Menu tên tài khoản ở đầu trang, cập nhật theo session. Guest không phải tài khoản giả: không đăng nhập, không có đặc quyền. Guest dùng mô phỏng, bản đồ, dự báo (khi có dữ liệu), đọc thư viện tham chiếu, trợ lý tra cứu cục bộ và webcam phân tích trên thiết bị; chỉ đường cần dịch vụ định tuyến đã bật. Webcam không có mã lưu hoặc quyền ghi server ở chế độ thử.
- Tài khoản: hồ sơ riêng, đổi tên, giao diện, ngôn ngữ, hướng dẫn, camera đã đăng ký, đổi mật khẩu có xác minh mật khẩu hiện tại và thu hồi mọi session. Owner Admin online không đổi mật khẩu qua UI; giữ cơ chế provision_owner và cấu hình Render.
- Cộng đồng chỉ cho thành viên đăng nhập xem mốc tự khai mà người khác chủ động chọn chia sẻ, alias ngẫu nhiên, mặc định tắt. Không ghi hay công khai lịch sử duyệt, lộ trình, vị trí, camera, email, nội dung chat, thời điểm hoạt động. Không có tin nhắn hay theo dõi cá nhân. Tắt chia sẻ xóa alias và các mốc. Không xác minh người dùng thực sự hoàn thành mốc. Các tính năng đánh giá cũ vẫn tồn tại, không phải feed cộng đồng mới.
- Cài đặt giao diện và ngôn ngữ lưu cục bộ, nhãn mới hỗ trợ VI/EN. Bản dịch cũ và nội dung động có thể vẫn chưa đầy đủ.

## Giới hạn

GLM/Gemini đầy đủ, lưu số đo, QR thật, IoT, báo cáo riêng, quản trị yêu cầu đăng nhập. Demo trợ lý không gọi API ngoài; định tuyến online cần ORS_API_KEY hoặc bật TRAFFIC_ROUTE_DEMO phù hợp điều khoản của nhà cung cấp. Webcam cần quyền trình duyệt và model tải được; không kiểm thử thiết bị thật. SQLite Render Free vẫn có thể mất dữ liệu. Không tự đổi gói hosting, không có migration xóa dữ liệu.

## Kiểm thử

14 unittest (bao gồm truy cập HTTP thật, cô lập số đo, chia sẻ tự nguyện, đổi tên/mật khẩu và thu hồi session); 12 kịch bản Digital Twin; node --check toàn bộ JS. Chromium kiểm thử bằng HTML/JS nạp trực tiếp + cầu nối tới backend HTTP thật do môi trường chặn navigation localhost; chưa kiểm thử đường dẫn mạng, cookie thực, Turnstile, camera thật, GLM thật hoặc Render thực. 

Sau khi thử, `git add .`, `git status` (đảm bảo không chứa bí mật/database), `git commit -m "V3.3 Guest and Account Experience"`, `git push`. Giữ nguyên các biến môi trường Render hiện tại. Không cần tạo repo mới.
