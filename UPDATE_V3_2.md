# V3.2 — Smart Routing

Thay lối vào thuật toán trên trang chủ và menu bằng chức năng chỉ đường trên mạng đường thật. `graph.html` vẫn còn cho nghiên cứu; không dùng đồ thị minh họa đó làm nguồn chỉ đường.

- Từ Bản đồ hoặc Mô phỏng & VSL, chọn Chỉ đường thông minh. Hoặc mở `/route.html`.
- Chọn điểm A và B trên bản đồ, nhập tọa độ `vĩ độ, kinh độ`, hoặc chọn địa điểm có sẵn. Danh mục tọa độ cũ chỉ gần đúng; xác nhận vị trí trên bản đồ trước khi tính.
- Xác nhận gửi vị trí cho nhà cung cấp, chọn tiêu chí, nhấn Tìm đường. Xem quãng đường, thời gian ước tính, hình học tuyến và từng đoạn.
- OSRM demo sử dụng mạng đường OpenStreetMap, chỉ phục vụ ô tô, sắp xếp các phương án trả về theo thời gian hoặc chiều dài. Không bảo đảm tuyến ngắn nhất tuyệt đối trên toàn mạng. Mặc định chỉ bật trên localhost khi không có ORS_API_KEY. Demo chỉ dùng với lượng yêu cầu nhỏ, phi thương mại, tối đa 1 yêu cầu/giây theo chính sách https://github.com/Project-OSRM/osrm-backend/wiki/Demo-server . Backend giới hạn 1 yêu cầu mỗi 1.1 giây và 2 yêu cầu đồng thời trên mỗi tiến trình; không dùng demo cho lưu lượng sản xuất.
- Để triển khai chính thức, cấu hình `ORS_API_KEY` trên máy chủ (openrouteservice, https://openrouteservice.org/). Khi có key, hỗ trợ tìm địa chỉ theo yêu cầu, ô tô/đi bộ/xe đạp và tiêu chí fastest/shortest từ nhà cung cấp. Hạn mức tùy gói; kiểm tra điều khoản và chi phí trước khi dùng. Key được giữ ở backend, không gửi cho trình duyệt. Không sử dụng key Gemini/GLM cho định tuyến.
- Để bật demo online cho thử nghiệm nhỏ, có thể đặt `TRAFFIC_ROUTE_DEMO=1` trên Render nếu không có ORS_API_KEY. Mặc định online tắt demo để tránh dùng dịch vụ công cộng cho lượng truy cập lớn. Không cần đổi Start Command hoặc biến quản trị hiện tại.
- Chạy local: `py server.py --glm-key --port 8001` cùng cấu hình Turnstile test cũ. Nếu cần ORS local, đặt `$env:ORS_API_KEY="<key của bạn>"` trước khi chạy. Không gửi key lên GitHub.
- Không thu vị trí thiết bị tự động, không lưu lịch sử tuyến trong app. Dịch vụ bên ngoài nhận điểm được người dùng chọn; không gửi thông tin nhạy cảm. Không có giao thông trực tiếp, không có mô hình xe máy riêng. Đây là công cụ lập kế hoạch, không dùng để điều khiển giao thông thật hoặc thao tác khi đang lái xe.
- OSRM hỗ trợ Contraction Hierarchies hoặc Multi-Level Dijkstra tùy cấu hình máy chủ. Không tuyên bố đã triển khai cả BFS/DFS/Tarjan cho tìm đường; các thuật toán đó không tự giải bài toán đường nhanh nhất có trọng số. ORS được dùng theo API của nhà cung cấp.
- Kiểm thử: 13 bài Python (6 bài định tuyến sử dụng phản hồi giả lập), 12 kịch bản Digital Twin, kiểm tra cú pháp route.js. Chưa kiểm thử API thật, bản đồ thật trên trình duyệt hoặc Render.

Cập nhật: sao lưu, giải nén gói update vào thư mục V3.1 đang dùng Git, giữ nguyên .git, .env, database, cấu hình Render. Dừng server cũ, chạy server mới. Sau khi kiểm tra, git add, git status, commit và push. Không đăng dữ liệu tài khoản hoặc API key.
