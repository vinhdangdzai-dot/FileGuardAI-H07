# Checklist H07 · nghiệm thu kỹ thuật local

Các trạng thái phản ánh môi trường được kiểm tra. Bằng chứng nền là [Bước 5](STEP5_VALIDATION_REPORT.md), [ma trận test HTTP](bao_cao_h07/06_MA_TRAN_KIEM_THU.md) và [ma trận nghiệm thu cũ](bao_cao_h07/12_MA_TRAN_NGHIEM_THU.md). Mỗi dòng ghi yêu cầu, vị trí triển khai, phép kiểm và giới hạn.

| PI | % | Yêu cầu và chức năng | File / hàm | Endpoint | Test và bằng chứng | Trạng thái | Giới hạn / việc tiếp theo |
|---|---:|---|---|---|---|---|---|
|1.1|5|Phân tích CWE-22, tài sản, nguyên nhân và tác động|docs/h07/RUI_RO_CWE22.md, security.py / validate_relative_path|/download|Bảng rủi ro và test_security|PASS|Mức rủi ro là đánh giá định tính|
|1.2|5|Đặc trưng và dự đoán tự động|app/ml_features.py / extract_features, web.py / score_path|/download|test_automatic_ai, Bước 5|PASS|18 đặc trưng; điểm chưa được hiệu chỉnh|
|1.3|10|Luồng IDS và quyết định độc lập|web.py / download|/download|download_activity.puml; test_ips_blocks_traversal_when_ids_misses|PASS|Đối chiếu khi thay chính sách|
|2.1|15|Giám sát gần thời gian thực|web.py / alert_feed, static/alerts.js|Dashboard / feed cảnh báo|test_alerts; Bước 5|PARTIAL|Feed cảnh báo có polling; KPI tải tệp làm mới tối đa mỗi phút. Bảng và biểu đồ cần tải lại.|
|2.2|10|Ghi IP, path, AI, lý do và HTTP|database.py / insert_log|/download|test_app, dữ liệu TCP Bước 5|PASS|Kiểm tra proxy trên staging|
|2.3|5|Ma trận đường dẫn hợp lệ, Unicode, encoding, symlink|security.py / open_authorized|/download|test_security, ma trận HTTP|PARTIAL|3 symlink Windows SKIP|
|3.1|5|IPS giới hạn phạm vi tại tầng ứng dụng|security.py / validate_relative_path, open_authorized|/download|test_automatic_ai; h07/IPS_REPORT.md|PARTIAL|Cần chạy symlink trên Ubuntu; phạm vi bảo vệ là đường tải của app|
|3.2|5|Lưu, tra cứu và phân trang SQLite|database.py / paginated_logs|/dashboard/threat-logs|Bước 5 Chrome lọc path|PASS|Chưa đo với log kích thước production|
|3.3|20|UC01–05 dưới đây|web.py / index, download, dashboard|/, /download, /dashboard|Bước 5; test_automatic_ai|PARTIAL|Symlink thuộc UC04 còn thiếu|
|3.4|10|Giao diện và RBAC|web.py / dashboard; base.html; dashboard.js|/dashboard|test_auth, test_mfa, 43 ảnh Bước 5|PASS|Bootstrap CSS và Chart.js đóng gói cục bộ; phạm vi demo local|
|4.1|5|Chỉ số và so sánh phương pháp|ml/strict_groups.py; web.py / ai_evaluation|/dashboard/ai-evaluation|Bước 5, bao_cao_h07/10_DANH_GIA_MO_HINH.md|PARTIAL|Đã đo 2 × 100 lượt tải benign với worker tắt/bật, gồm CPU, peak RAM, p95/p99. Chưa đo tải có cuộc gọi Gemini thật.|
|4.2|5|Dataset có nhãn và split theo nhóm|ml/generate_dataset.py, ml/strict_groups.py|/dashboard/ai-training|test_strict_groups, audit dataset Bước 5|PASS|Hai split lịch sử có leakage; dùng strict cho kết luận|

## Năm Use Case theo đề bài hiện tại

| UC / actor | Điều kiện, đầu vào | Luồng chính và đầu ra | Ngoại lệ | Test / minh chứng |
|---|---|---|---|---|
|01 · Guest/User|Kho thử hợp lệ, GET /|Liệt kê tệp theo quyền, liên kết tải|Tệp ngoài phạm vi bị loại; kho trống có thông báo|test_security, ảnh public Bước 5|
|02 · Guest/User|Tên tương đối hợp lệ, đủ quyền|GET /download, kiểm tra, trả nội dung qua handle và ghi HTTP 200|Thiếu tệp 404; thiếu quyền 403|test_valid_files_and_unicode, Chrome download|
|03 · hệ thống|Request có path và model sẵn sàng|extract_features → score_path → lưu điểm/nhãn theo Event ID|Model lỗi lưu trạng thái, vẫn kiểm tra IPS|test_automatic_ai, điểm 0.005 trong Bước 5|
|04 · hệ thống|Có policy thư mục và request tệp|Kiểm tra phạm vi, quyền, mở an toàn, ghi quyết định|IPS từ chối dù model bỏ sót; symlink tùy OS|test_ips_blocks_traversal_when_ids_misses, IPS_REPORT|
|05 · Admin|Đăng nhập MFA, chọn bộ lọc|Tra SQLite, phân trang, mở Event ID|Thiếu quyền bị từ chối, bộ lọc không có kết quả hiển thị empty state|test_soc_prototype, ảnh Threat Logs Bước 5|


## Chuẩn hóa cảnh báo bảo mật

| Hạng mục | Tiêu chí nghiệm thu | Minh chứng |
|---|---|---|
| 3.1 · IDS/IPS | Mã cảnh báo phản ánh nguồn thực thi và nguyên nhân. Quyết định IPS được ghi nhận độc lập với nhãn Logistic Regression. | [Danh mục cảnh báo](SECURITY_ALERT_CATALOG.md), tests/test_security_alert_catalog.py |
| 3.2 · Nhật ký | Mã mới lưu cùng Event ID. Giá trị cũ và dữ liệu gốc được giữ để truy vết. Nội dung hiển thị theo VI/EN. | tests/test_security_alert_catalog.py |
| 3.3 · Phân tích hỗ trợ | Gemini có trạng thái riêng. Khi thiếu API key, giao diện mô tả tình trạng khả dụng của Gemini. | tests/test_security_alert_catalog.py |
| 3.4 · Giao diện và RBAC | Thông báo công khai có mã tham chiếu. Trang sự kiện yêu cầu quyền quản trị và escape dữ liệu. | [Ảnh giao diện](evidence/security_alerts/), tests/test_security_alert_catalog.py |
