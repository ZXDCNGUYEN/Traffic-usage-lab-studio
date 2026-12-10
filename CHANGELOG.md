# Thay đổi của Traffic Usage Lab Studio

## V4 chưa phát hành

- Bộ nhận diện V4 gồm logo, biểu tượng ứng dụng và giao diện sáng/tối.
- CSP giới hạn nguồn tải tài nguyên. Camera và mic chỉ được cấp cho cùng nguồn. Tệp tĩnh có phiên bản và tài sản thương hiệu có thời gian cache riêng.
- Biểu đồ phân tích có bảng màu theo giao diện, chú giải kèm giá trị, tooltip dùng được bằng bàn phím và trạng thái rỗng song ngữ.
- Bộ khoá tiếng Việt và tiếng Anh hỗ trợ dịch từng phần tử. Tiến độ chuyển các trang sang `data-i18n` được theo dõi bằng báo cáo tiếng Anh.
- Pytest và Playwright kiểm tra backend, 20 trang và hồi quy giao diện. Lighthouse và axe có lệnh chạy riêng để rà soát hiệu năng và khả năng truy cập.
- Sửa theo audit: axe không còn lỗi trên 20 trang ở cả giao diện sáng và tối. Nút `button-quiet` và nút chế độ đăng nhập đủ tương phản trong chế độ tối, bảng cuộn nhận focus bằng bàn phím, menu tài khoản và logo có tên đọc khớp chữ hiển thị.
- Giảm dịch chuyển bố cục: footer luôn nằm dưới màn hình đầu tiên, các khung trang Tài khoản chỉ hiện khi đã biết trạng thái đăng nhập.
- Chế độ tiếng Anh dịch cả nội dung do script chèn sau khi tải, các chuỗi có số (đếm điểm, kết quả mô phỏng, nhãn biểu đồ) và nút Tìm kiếm. Ngôn ngữ đã lưu được áp dụng ngay khi trang dựng.
- Xoá biểu tượng cũ `traffic-icon.webp` và `icon-192.png` không còn được dùng.

## V5 skin chưa phát hành

- Giao diện phẳng theo phong cách Royal Gambit: nền xám ấm, màu nhấn xanh ngọc có gradient, nút dạng phím bấm, bỏ hiệu ứng mờ kính và bóng mềm.
- Phông Be Vietnam Pro tự lưu trong `web/fonts/` (giấy phép OFL), không tải từ Google Fonts.
- Logo, biểu tượng ứng dụng và ảnh hero ngã tư vẽ lại bằng SVG phẳng. Bộ biểu tượng `brand/icons.svg` thay số thứ tự trên các ô công cụ ở trang chủ. Xoá `icon-512.png` cũ.
- AI nhận xét kết quả (`/api/ai/insight`, `ai_insight.py`) trên Digital Twin, Workspace, Chỉ đường và Đồ thị: kiểm tra theo công thức (Webster, tỷ lệ xanh theo nhu cầu, hàng chờ dư) chạy cục bộ; khi đã đăng nhập, GLM hoặc Gemini viết thêm nhận xét.
- Traffic Copilot dạng trò chuyện: danh sách hội thoại lưu trên thiết bị, gợi ý mở đầu, sao chép, đọc, tạo lại câu trả lời, xuất `.txt`, và hộp Cài đặt (phong cách, ngôn ngữ, cỡ chữ, phím gửi, ngữ cảnh vị trí, dữ liệu).
