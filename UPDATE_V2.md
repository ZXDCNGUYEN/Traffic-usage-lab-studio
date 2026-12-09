# Traffic Usage Lab Studio – bản mở rộng V2

## Cập nhật trên GitHub/Render
1. Sao lưu project và database hiện tại ở máy tính (không đưa database, API Key, mật khẩu lên GitHub).
2. Giải nén gói V2 chồng vào **thư mục project đang liên kết GitHub**; không xóa `.git` hay dữ liệu cục bộ. Gói không chứa database hoặc bí mật.
3. Local: `py -m pip install -r requirements.txt`, sau đó `$env:TRAFFIC_TURNSTILE_TEST="1"` và `py server.py --gemini-key`.
4. Kiểm thử rồi chạy `git add .`, `git status`; kiểm tra file trước khi commit. `git commit -m "Add traffic studio V2"`, `git push`.
5. Render dùng Start Command cũ `python server_online.py` và biến môi trường cũ. Auto-Deploy On Commit sẽ triển khai; nếu tắt, Manual Deploy → Deploy latest commit. Không cần tạo lại website.

## Chức năng mới
- Logo/favicon, menu xổ xuống cho Bản đồ, Thư viện, Mô phỏng & VSL và Camera; trang Hướng dẫn.
- Thư viện số liệu nhóm theo mã đoạn, chỉ số và phạm vi ngày, dùng dữ liệu riêng của người đang đăng nhập. Nguồn công bố lịch sử nằm trong `web/published-traffic.json`. Có ba mốc có URL; không phải cơ sở dữ liệu trực tuyến đầy đủ. Admin có thể thêm nguồn từ thư viện gốc; dùng mã đoạn chuẩn trên bản đồ để đối chiếu. Nguồn xe/giờ có thể quy đổi sang xe/phút; chỉ chênh lệch số học lịch sử, không kết luận sai số hoặc ùn tắc khi không cùng phạm vi. Không so sánh xe/khung với lưu lượng. Trợ lý tự chọn mã nếu câu hỏi chứa tên địa điểm đầy đủ duy nhất hoặc mã, hoặc người dùng chọn địa điểm; câu hỏi số liệu trả lời xác định từ dữ liệu lưu trữ.
- 5 thành phố, mỗi thành phố 2 điểm khảo sát đề xuất. Tọa độ gần đúng chưa kiểm chứng thực địa; không phải bản đồ camera thật hay điểm ùn tắc trực tiếp.
- BFS, DFS, Dijkstra, Tarjan SCC và Edmonds–Karp trên đồ thị giả lập. Có thể chỉnh trọng số, công suất, đóng cạnh trong mô phỏng. Không điều khiển giao thông thật.
- Camera: mã TL hiện có, QR được sinh trên máy chủ (qrcode/Pillow), mã nhập tay hoặc đọc QR từ ảnh với BarcodeDetector nếu trình duyệt hỗ trợ. Không tự bật camera, không truy cập camera người khác. Ước tính lưu lượng thử nghiệm bằng tâm bounding box xe qua vạch giữa khung, cả hai chiều, tối thiểu 60 giây. Có thể bỏ sót/đếm sai; thử bằng dữ liệu được phép sử dụng tại nơi an toàn. Không lưu ID theo dõi, hình ảnh, biển số hay khuôn mặt.
- Bảng tổng hợp dành riêng admin dự án: thống kê 24 giờ các camera tự nguyện chia sẻ (chỉ số xe/khung và xe/phút), không phải hệ thống CSGT chính thức. Bật/tắt chia sẻ trong Camera AI. Không cấp quyền CSGT thật; triển khai chính thức cần thỏa thuận, bảo mật, kiểm định và hạ tầng phù hợp.
- Giữ nhận dạng giọng nói tiếng Việt sẵn có và bổ sung hướng dẫn quyền mic/giới hạn trình duyệt. Không tự gửi câu hỏi.

## Giới hạn và kiểm thử
- Đã kiểm tra cú pháp Python/JS, thuật toán bằng dữ liệu mẫu, bộ đếm xe bằng chuỗi bbox giả lập, SQLite thống kê/chênh lệch, QR, kiểm tra sở hữu camera và chia sẻ. Chưa kiểm thử webcam, micro, QR trên thiết bị thật, Gemini thật hay deploy Render thật.
- Render Free không đảm bảo database SQLite bền vững; tính năng chia sẻ, tài khoản và số đo có thể mất khi instance được thay thế. Không lưu dữ liệu cá nhân nhạy cảm hoặc dùng nguyên mẫu để xử phạt/điều khiển giao thông.
- Không sửa cấu hình admin, Turnstile hay `server_online.py`. `server.py`, HTML, JS, dữ liệu vị trí và requirements được bổ sung để nối chức năng mới với phần cũ; không tuyên bố các file đó giống từng byte.
