# Nghiệm thu bố cục bảng Sự kiện đã ghi nhận

Nhánh `h07/account-excel-export`, dựa trên commit `694c20cbbbbcddd44748a03945d3c39b4ebbb068`. Ảnh Chrome dùng dữ liệu kiểm thử trong SQLite tạm tại localhost.

## Nguyên nhân và sửa đổi

Mỗi hàng trước đây có 11 ô khớp với 11 tiêu đề. Ô HTTP chứa cả status và mã IPS/AI. Quy tắc CSS `nth-child` đặt `white-space: nowrap` trên ô đó và áp vào các bảng dùng chung `logs-table`, dù mỗi bảng có thứ tự cột khác nhau. Ảnh trước sửa cho thấy badge AI-002 tràn khỏi ô HTTP và đè lên giá trị 126.750 ms. Chuỗi dài làm tăng chiều cao dòng và đẩy các giá trị căn giữa xuống xa tiêu đề. JavaScript xem nhanh đọc theo chỉ số của ô nên cần cập nhật cùng thay đổi cấu trúc.

- [threat_logs.html](../../../app/templates/threat_logs.html) hiển thị 12 tiêu đề và 12 ô dữ liệu theo cùng thứ tự. HTTP, mã quy tắc và tổng thời gian có ba cột riêng. Hàng rỗng phủ đủ 12 cột. Đường dẫn và lý do dài có thể mở ra để đọc toàn bộ.
- [soc-shell.css](../../../app/static/css/soc-shell.css) định chiều rộng theo vai trò cột, cho phép ngắt dòng, bọc badge và giới hạn cuộn ngang vào vùng bảng. Quy tắc dựa vào số thứ tự cột được bỏ khỏi các bảng dùng chung.
- [threat-logs.js](../../../app/static/js/threat-logs.js) lấy giá trị xem nhanh theo tên trường. Panel chi tiết hiển thị cả mã quy tắc, thời gian và toàn bộ lý do/đường dẫn.

## Ảnh trước và sau

| Thiết lập | Trước | Sau |
| --- | --- | --- |
| 390 px · VI · sáng | [Trước](before-vi-light-390.png) | [Sau](after-vi-light-390.png) |
| 1440 px · VI · sáng | [Trước](before-vi-light-1440.png) | [Sau](after-vi-light-1440.png) |
| 1280 px · EN · tối | — | [Sau](after-en-dark-1280.png) |

[Chi tiết sự kiện sau sửa](after-event-detail.png)

## Kiểm thử

- Chrome 158.0.8127.38 đạt 24/24 tổ hợp VI/EN × sáng/tối × 390, 768, 1024, 1280, 1440, 1920 px. Trình duyệt đối chiếu số ô với số tiêu đề và đo phạm vi nội dung từng ô, kiểm tra trang không tràn ngang. Đã mở đường dẫn dài, mở toàn bộ lý do và so lại nội dung trong cửa sổ xem nhanh.
- Tải CSV và XLSX theo bộ lọc ALLOW ngay trong Chrome. Đã đọc CSV và mở workbook bằng openpyxl để xác nhận chỉ có bản ghi khớp bộ lọc và đường dẫn còn nguyên.
- Kiểm tra vùng cuộn của các bảng trên 10 trang liên quan tại 390 và 1440 px, gồm Tổng quan, Cảnh báo, IPS, đánh giá mô hình, bộ dữ liệu, danh sách tài khoản, nhật ký quản trị, quản lý tài liệu, hồ sơ sự kiện và kho công khai.
- SHA-256 của model Logistic Regression, dataset và SQLite local gốc khớp bản nghiệm thu trước. Thay đổi thuộc template, CSS và JavaScript giao diện.
- Toàn bộ pytest đạt **376 PASS, 0 FAIL, 3 SKIP** và **15 subtest PASS**. Ba SKIP nằm tại 	ests/test_app.py:49, 	ests/test_security.py:54 và 	ests/test_security.py:66 vì môi trường Windows thiếu quyền tạo symlink.

