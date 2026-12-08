# Triển khai Traffic Usage Lab lên Render từ GitHub

Ba file mới (server_online.py, render.yaml, DEPLOY_ONLINE.md) không thay thế file cũ. Localhost vẫn dùng `py server.py --gemini-key` và cấu hình kiểm thử local như trước.

1. Đưa toàn bộ source đã giải nén lên repository GitHub (không đưa ZIP, API key hoặc SQLite tài khoản lên GitHub).
2. Vào https://dashboard.render.com/ → New → Web Service → kết nối repository. Chọn Python, Free (demo), Build Command `pip install -r requirements.txt`, Start Command `python server_online.py`, Health Check Path `/healthz`. Hoặc dùng New → Blueprint với render.yaml.
3. Trong Environment, đặt `PYTHON_VERSION=3.12.10`, `TRAFFIC_TURNSTILE_TEST=0`. Render tự cấp PORT và RENDER_EXTERNAL_HOSTNAME. Không cần đặt chúng thủ công. Không dùng khóa Turnstile thử nghiệm online.
4. Sau khi biết hostname onrender.com thật, tạo widget Turnstile tại https://dash.cloudflare.com/ với hostname đó. Đặt TURNSTILE_SITE_KEY và TURNSTILE_SECRET_KEY trong Environment, không ghi vào source. Đặt GEMINI_API_KEY nếu cần trợ lý Gemini. Redeploy. Thiếu Turnstile thì vẫn xem được trang công khai nhưng không thể đăng ký/đăng nhập; thiếu Gemini thì trợ lý dùng chế độ quy tắc sau khi đăng nhập.
5. Mở URL HTTPS do Render cấp, thử đăng ký, đăng nhập, trợ lý, camera (cấp quyền trình duyệt) và các chức năng khác. Các tính năng cần Internet hoặc dữ liệu vẫn có điều kiện như README gốc. Không chia sẻ dữ liệu cá nhân hoặc hình ảnh người khác khi thử nghiệm.

## Dữ liệu và giới hạn
Free là lựa chọn demo: SQLite có thể mất khi restart/redeploy; dịch vụ có thể ngủ. Muốn lưu lâu dài, dùng gói hỗ trợ persistent disk, mount tại `/var/data`, đặt `TRAFFIC_DATA_DIR=/var/data`. Chỉ chạy một instance SQLite. Không đưa dữ liệu thật lên demo miễn phí. Tài khoản chủ online được thiết lập bằng biến môi trường như hướng dẫn OWNER_ADMIN.md; manage.py gốc vẫn chỉ dùng database local. Không có mật khẩu admin mặc định. Cần bổ sung kiểm thử tải, giới hạn tần suất, giám sát, sao lưu và rà soát bảo mật trước khi công khai rộng rãi; server gốc dựa trên http.server, đây là adapter demo, không phải máy chủ production đã kiểm định.

## Cập nhật GitHub
```
git add server_online.py render.yaml DEPLOY_ONLINE.md owner_admin.py OWNER_ADMIN.md
git commit -m "Add Render online deployment"
git push
```
