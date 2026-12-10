# Traffic Usage Lab — Mở bằng VS Code

1. Giải nén ZIP, mở thư mục `Traffic-Usage-Lab` bằng File → Open Folder trong Visual Studio Code.
2. Cài Python 3 (khuyến nghị 3.11 hoặc 3.12) và extension Python của Microsoft nếu chưa có.
3. Mở Terminal → New Terminal, chạy từng lệnh:

Windows (PowerShell):

```powershell
py -m pip install -r requirements.txt
py server.py --offline
```

macOS/Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python server.py --offline
```

4. Mở http://127.0.0.1:8000/ trong trình duyệt. Dừng server bằng Ctrl+C.
5. Để debug bằng F5, chọn Python interpreter đã cài thư viện rồi chọn cấu hình Traffic Usage Lab (local offline).

## Tệp chính
- `server.py`: máy chủ Python và API.
- `web/`: HTML, CSS, JavaScript, tài nguyên giao diện.
- `data/`: cấu hình và dữ liệu đầu vào.
- `README.md`: hướng dẫn gốc, gồm online, tài khoản và AI.

Bản đóng gói giữ mã nguồn và cấu hình gốc, bỏ cache, Git, ảnh chụp kiểm thử, thư mục sao lưu cũ và cơ sở dữ liệu tài khoản SQLite hiện có. Server tự khởi tạo cơ sở dữ liệu mới. Nếu cần dữ liệu tài khoản cũ, hãy giữ ZIP gốc và sao lưu riêng tệp `data/accounts.sqlite3`. Chế độ offline không có các dịch vụ cần Internet; xem README.md.
