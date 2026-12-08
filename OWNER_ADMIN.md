# Tài khoản chủ website (Owner Admin)

## Render
Trong Web Service → Environment, thêm hai biến trước khi mở website cho người khác:

- `TRAFFIC_OWNER_EMAIL`: địa chỉ Gmail của chủ website (nhập chính email của bạn).
- `TRAFFIC_OWNER_PASSWORD`: mật khẩu riêng của website, do bạn đặt, 12–128 ký tự. Nên dùng mật khẩu ngẫu nhiên dài và không dùng mật khẩu Gmail. Không gửi mật khẩu vào chat, không lưu trong source.
- `TRAFFIC_OWNER_NAME` (tùy chọn): tên hiển thị, mặc định `Chủ website`.

Giữ Start Command `python server_online.py`. Lưu và redeploy. Log `Owner administrator ready.` xác nhận tài khoản đã được chuẩn bị. Mở trang Tài khoản, chọn Đăng nhập (không đăng ký), nhập email và mật khẩu riêng đã đặt, hoàn thành Turnstile. Giao diện Quản trị viên và quyền API quản trị có sẵn sẽ tự bật. Người khác không thể đăng ký trùng email hoặc lấy quyền bằng cách khai báo email/role ở trình duyệt.

Máy chủ tạo tài khoản trước khi nhận yêu cầu HTTP, lưu hash mật khẩu bằng scrypt của hệ thống gốc. Nếu email đã có tài khoản, chỉ cấp quyền khi mật khẩu cấu hình khớp; nếu không khớp, máy chủ dừng thay vì cấp quyền nhầm. Không đổi email/mật khẩu trong Environment để tự reset tài khoản đã tồn tại. Nếu cần chuyển chủ hoặc đổi mật khẩu, phải quản lý cơ sở dữ liệu một cách xác thực, thu hồi quyền và phiên cũ; bản này không tự chuyển quyền hoặc reset. Nếu không đặt cả hai biến, hành vi như bản online cũ, không tự cấp quyền. Nếu chỉ đặt một biến, máy chủ dừng.

Đây là đăng nhập email + mật khẩu riêng của web, không phải Google OAuth hay xác minh quyền sở hữu Gmail qua Google. Cloudflare Turnstile vẫn phải dùng khóa thật. Các quyền admin khác đã cấp thủ công trước đây được giữ nguyên. Free Render có thể mất SQLite sau restart/deploy; owner sẽ được tạo lại từ Environment nhưng dữ liệu cũ không được phục hồi. Không sử dụng dữ liệu thật trong bản demo; để lưu lâu dài cần persistent disk và sao lưu.

## Localhost (không thay đổi server.py)
Với tài khoản chưa tồn tại, chạy `py manage.py create-account EMAIL_CUA_BAN --name "Chu website" --admin`, nhập mật khẩu riêng khi terminal hỏi. Nếu đã đăng ký đúng tài khoản local của bạn, dùng `py manage.py set-admin EMAIL_CUA_BAN`. Sau đó chạy localhost như trước. Không cấp quyền cho tài khoản local không do bạn kiểm soát.
