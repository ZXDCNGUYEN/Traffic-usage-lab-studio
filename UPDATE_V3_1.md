# Traffic Usage Lab Studio V3.1 – UI & Language Fix

Bản này sửa lỗi giao diện của V3.0: trang chủ trước đây vẫn dùng bố cục cũ, nút EN/VI chỉ được tạo khi có `data-en` (chỉ 2 trong 15 trang có thuộc tính đó).

## Thay đổi
- Trang chủ `web/index.html` có hero mới, minh họa giao thông, bốn ô trạng thái đọc từ API có sẵn và 13 lối vào công cụ; giữ lại phần phản hồi và số liệu truy cập.
- Bộ chọn `Tiếng Việt (VI) / English (EN)` có trên cả 15 trang HTML, lưu vào `localStorage` của trình duyệt. Bản dịch bao phủ các đoạn văn và nhãn giao diện tĩnh; một số thông báo động và nhãn biểu đồ được dịch. Nội dung AI, dữ liệu nguồn, tên người dùng, phản hồi, thông báo động từ server và kết quả xuất báo cáo vẫn có thể là tiếng Việt. Không gọi API dịch và không tự thay đổi nội dung người dùng.
- Thanh đầu trang chia thành hai hàng để bộ chọn ngôn ngữ và giao diện sáng/tối không bị mất khi menu dài. Cập nhật bộ nhớ đệm demo PWA lên V3.1.
- Không thay đổi bất kỳ file Python, cấu hình Render, cơ chế xác thực, GLM hay dữ liệu gốc nào. Số phiên bản V3.1 là phiên bản giao diện; API backend vẫn thuộc V3.0.

## Cập nhật
1. Sao lưu các chỉnh sửa chưa commit. Giải nén gói cập nhật V3.1 vào đúng thư mục V3.0 đang chạy, nơi có `server.py` và thư mục `web/`, chọn thay thế file trùng tên. Không xóa `.git` hay database hiện tại.
2. Dừng máy chủ cũ với Ctrl+C. Trong PowerShell, kiểm tra vị trí và phiên bản:

```powershell
Get-Location
Select-String -Path .\web\index.html -Pattern 'V3.1 ULTIMATE'
```

3. Khởi động như trước (đã cài thư viện):

```powershell
$env:TRAFFIC_TURNSTILE_TEST="1"
py server.py --glm-key
```

4. Mở `http://127.0.0.1:8000/index.html`, nhấn Ctrl+F5. Trang mới có dòng V3.1 ULTIMATE và bộ chọn ngôn ngữ góc trên. Nếu còn giao diện cũ, kiểm tra đang chạy đúng thư mục và có thể thử cửa sổ ẩn danh. Dữ liệu tham chiếu không phải số liệu giao thông trực tiếp.
5. Sau khi kiểm tra xong, dùng `git status`, `git add .`, kiểm tra file staged không có dữ liệu bí mật, `git commit -m "V3.1 UI and language fix"`, `git push`. Không cần thay đổi biến môi trường trên Render.

## Kiểm thử
- 7 bài kiểm thử Python hiện có và 12 kịch bản Digital Twin đã chạy thành công; toàn bộ JavaScript vượt qua `node --check`.
- Đã kiểm tra 15 trang HTML và liên kết tài nguyên local, 584 nút văn bản tiếng Việt tĩnh có bản dịch trong từ điển.
- Chromium kiểm thử giao diện cô lập bằng HTML/CSS/JS thực và API giả lập: đổi VI → EN → VI ở trang chủ, lưu lựa chọn ngôn ngữ, chạy mô phỏng Digital Twin và đổi nhãn bảng kết quả, chiều rộng trang chủ 390 px không tràn ngang. Không có lỗi JavaScript trong hai fixture này.
- Chromium của môi trường kiểm thử chặn điều hướng HTTP localhost trực tiếp. Chưa kiểm thử trình duyệt kết nối backend thật, tất cả trang con, camera, microphone, API GLM thật hoặc Render. Ảnh preview sử dụng trạng thái API giả lập, không phải dữ liệu truy cập thật.
