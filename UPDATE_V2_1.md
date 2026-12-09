# V2.1 — GLM và ổn định máy chủ

Bản này dựa trên V2.0. Giữ nguyên các trang, tài khoản, phân quyền Owner Admin, camera, thư viện, mô phỏng và Start Command `python server_online.py`. Không yêu cầu thêm SDK. Không chứa API key thật.

## Render

1. Sao lưu dữ liệu tài khoản nếu có thể trước khi cập nhật. Render Free có filesystem tạm thời; SQLite và phiên đăng nhập có thể mất khi redeploy/restart/spin down. Bản này không chuyển sang database bền vững.
2. Nếu chưa cài V2.0, dùng bản ZIP toàn bộ V2.1. Nếu đã cài V2.0, dùng ZIP cập nhật V2.1. Giải nén vào thư mục project Git hiện tại, không xóa `.git`, dữ liệu local hoặc các chỉnh sửa riêng chưa sao lưu.
3. Tại https://z.ai/manage-apikey/apikey-list tạo key Z.ai nếu tài khoản đủ điều kiện. Không đưa key vào Git hay chat.
4. Trong Render → dịch vụ hiện tại → Environment, thêm `GLM_API_KEY` (key mới) và `GLM_MODEL=glm-4.7-flash`. Giữ `TRAFFIC_OWNER_*`, Turnstile và các biến hiện có. `TRAFFIC_GEMINI_FALLBACK=0` mặc định: không gọi Gemini khi GLM đã được cấu hình. Nếu muốn dùng Gemini dự phòng và chấp nhận hạn mức/chi phí, đặt `1` và giữ key Gemini hợp lệ. Nếu không có GLM key, Gemini vẫn hoạt động như trước.
5. Kiểm tra `git status`, `git diff` và không stage dữ liệu riêng tư, secrets, database. Commit và push. Render tự deploy nếu Auto-Deploy bật. Nếu không, chọn Manual Deploy. Không cần thay Start Command hay tạo service mới.
6. Mở trang Trợ lý, đăng nhập, hỏi câu thông thường không thuộc phép tính thư viện. Kiểm tra nhãn phản hồi `glm-4.7-flash`. Nếu AI giới hạn lượt gọi, trang hiển thị diễn giải cục bộ; không phải phản hồi GLM thành công.

## Localhost PowerShell

```
$env:TRAFFIC_TURNSTILE_TEST="1"
py server.py --glm-key
```
Nhập key khi được yêu cầu (ẩn ký tự), mở http://localhost:8000/. Nếu cần cài thư viện của V2.0: `py -m pip install -r requirements.txt`. Lệnh `--gemini-key` và `--offline` cũ vẫn được hỗ trợ.

## Giới hạn nội bộ (không phải hạn mức của Z.ai hoặc Render)

| Biến tùy chọn | Mặc định | Ý nghĩa |
|---|---:|---|
| TRAFFIC_HTTP_CONCURRENT | 24 | Số kết nối đang xử lý trên máy chủ online; backlog 64, khi hết slot trả 503 |
| TRAFFIC_AI_CONCURRENT | 2 | Tối đa tác vụ gọi AI đồng thời trên một tiến trình |
| TRAFFIC_AI_PER_USER_MIN | 6 | Số lần thử gọi AI mỗi tài khoản trong 60 giây |
| TRAFFIC_AI_GLOBAL_MIN | 12 | Tổng số lần thử gọi AI trong 60 giây trên một tiến trình |
| TRAFFIC_AUTH_CONCURRENT | 1 | Giới hạn xử lý đăng nhập/đăng ký đồng thời nhằm tránh nhiều phép băm mật khẩu tốn RAM |

Không tăng các giá trị này tùy tiện trên máy chủ 512 MB. Khi quá tải AI, chức năng thư viện và diễn giải cục bộ vẫn có thể hoạt động. Khi quá tải HTTP, yêu cầu mới có thể bị từ chối 503. Giới hạn tính trên lượt gọi API (bao gồm lần thử dự phòng), không phải lượt xem trang. Bộ đếm nằm trong RAM và reset khi tiến trình khởi động lại; không thay thế giới hạn phía nhà cung cấp. GLM nhận HTTP 429 thì tạm dừng tối thiểu 120 giây, tối đa 3600 giây theo Retry-After dạng số nếu có; không cố gọi liên tục. Không tự chuyển sang model GLM tính phí. Số liệu thư viện có câu trả lời xác định không gọi AI. Lịch sử gửi AI chỉ giữ 4 tin gần nhất, mỗi tin tối đa 700 ký tự; toàn bộ đoạn chat hiện tại vẫn hiển thị trên trang. Không dùng cache chung cho câu hỏi riêng tư. SQLite WAL và thời gian chờ khóa 10 giây giúp đọc/ghi đồng thời; thư viện ML được import khi cần huấn luyện, tránh tải nặng lúc khởi động.

Chính sách giá và hạn mức có thể đổi: https://docs.z.ai/guides/overview/pricing ; https://docs.z.ai/api-reference/llm/chat-completion ; https://render.com/docs/free . GLM vẫn cần key, tài khoản và hạn mức hợp lệ; không đảm bảo miễn phí vô hạn. Render Free chỉ có một instance, 0.1 CPU và 512 MB RAM, không có autoscaling. Không khẳng định số người dùng đồng thời hay lượt/ngày thực tế khi chưa benchmark trên hosting.

## Kiểm thử

`py -m unittest discover -s tests -v`

Bộ test dùng key giả và mock, không gửi dữ liệu ra mạng: payload GLM, định tuyến, cooldown 429, không chuyển model khi bị từ chối nội dung, hạn mức mỗi phút, HTTP online có xác thực, 32 request kiểm tra status (8 worker) và mô phỏng hết slot trả 503. Không phải load test thực tế của Render; API GLM thật và các chức năng webcam/micro chưa kiểm thử ở phiên bản này.
