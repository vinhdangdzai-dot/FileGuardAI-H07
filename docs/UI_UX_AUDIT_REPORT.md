# Kiểm tra UI và UX

Lượt cuối **232/232 PASS**, 0 lỗi browser được ghi nhận, 13 PNG. Có 224 lượt render và 8 check tương tác/trạng thái. Nút chuyển ngôn ngữ giữ được truy vấn tìm kiếm trong phiên Admin. Đã điều chỉnh bảng Overview để IP, nhãn và nguồn quyết định không bị bẻ giữa từ; bảng dài cuộn trong vùng dữ liệu. [Kết quả máy đọc](evidence/acceptance_20261126T084354496512Z/results.json) · [Overview tiếng Anh, light](evidence/acceptance_20261126T084354496512Z/en-light-overview-1440.png) · [Overview tiếng Việt, dark](evidence/acceptance_20261126T084354496512Z/vi-dark-overview-1440.png).

Chrome chạy với Flask localhost và SQLite thử cô lập. Bước 5 đã xác minh 46/46 check với 43 ảnh. Ma trận mới mở 14 route ở 1920, 1440, 768, 390 px, với VI/EN và Light/Dark. Mỗi check trang kiểm tra HTTP 200, không tràn ngang toàn document và Chart.js đã khởi tạo cho canvas. Ảnh chọn lọc được lưu cho Overview, Gemini và kho tệp.

Các thay đổi gồm nhóm sidebar theo nhiệm vụ, bộ chọn ngôn ngữ, khoảng thời gian đặt sẵn và hiển thị nguồn quyết định. Dashboard hiển thị tỷ lệ chặn, thời gian xử lý trung bình trong tập lọc và thời gian nhận bản cập nhật cảnh báo. Pause tạm ngừng polling; số liệu KPI tải tệp được cập nhật tối đa một lần/phút khi tab hiển thị. Bảng nhật ký, biểu đồ và số liệu API có chu kỳ cập nhật khác và vẫn cần tải lại trang.

Trình kiểm tra phát hiện overflow toàn trang. Để xác nhận khả năng trình chiếu còn phải đọc từng ô và kiểm tra focus, zoom, thao tác chạm, màu tương phản và trường hợp dữ liệu dài. Bước 5 ghi nhận các cột IP, label và nguồn quyết định có thể xuống dòng nhiều. Xem [kết quả nghiệm thu](FINAL_ACCEPTANCE_REPORT.md) và [ảnh Bước 5](STEP5_VALIDATION_REPORT.md).
