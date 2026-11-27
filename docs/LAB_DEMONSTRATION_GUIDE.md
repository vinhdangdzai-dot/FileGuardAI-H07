# Sáu bài lab local

## Hồ sơ bằng chứng để trình chiếu

| Lab | Kết quả và giới hạn | Minh chứng |
|---|---|---|
| 1 | 10.000 dòng, 0 trùng nguyên văn, 32 dòng dư khi canonical, 0 nhóm xung đột nhãn. Lần nghiệm thu này sử dụng model đã huấn luyện. | [Audit CSV](datasets/audit_20261126T073529Z_3e07f5/audit.json) |
| 2 | Benchmark trả đúng body cho 200/200 lượt tải công khai localhost. | [JSON TCP](evidence/download_benchmark_20261126T082909095986Z.json), [kho tệp](evidence/acceptance_20261126T084354496512Z/vi-dark-public-1440.png) |
| 3 | Bộ pytest trước có ba SKIP symlink Windows. Chưa có bằng chứng phiên Burp thủ công. | [Ma trận HTTP](bao_cao_h07/06_MA_TRAN_KIEM_THU.md), [kết quả Bước 5](STEP5_VALIDATION_REPORT.md) |
| 4 | Test dùng model thay thế có kiểm soát kiểm tra false negative và model error; điểm 0,005 trong lần tải PDF của Bước 5 đến từ model thật. | [Test](../tests/test_automatic_ai.py), [Bước 5](STEP5_VALIDATION_REPORT.md) |
| 5 | Trình duyệt đăng nhập Admin, xác minh bốn lần giữ phiên và bộ lọc khi dùng locale, tra log theo tên PDF và mở/đóng điều hướng mobile. | [JSON Chrome](evidence/acceptance_20261126T084354496512Z/results.json), [Dashboard](evidence/acceptance_20261126T084354496512Z/en-light-overview-1440.png) |
| 6 | 1.501 dòng dự đoán khớp theo khóa giữa benchmark và policy fixture. Tải thật được đo riêng qua TCP; chưa có latency Gemini live. | [Bảng đối chiếu run](AI_MODEL_EVALUATION_REPORT.md), [đo HTTP](evidence/download_benchmark_20261126T082909095986Z.json) |

Dùng bản sao repo, Python trong venv, tài khoản và SQLite thử riêng. Đối chiếu bằng chứng [Bước 5](STEP5_VALIDATION_REPORT.md), [IPS](h07/IPS_REPORT.md) và [bộ ảnh, log Chrome](evidence/step5_20261126T073825507659Z/results.json). Cất log mới vào thư mục run riêng. Không có ảnh cho mọi lab.

| Lab / mục tiêu | Chuẩn bị, thao tác và lệnh | Mong đợi / bằng chứng hiện có |
|---|---|---|
|1 · Dataset và training|Xem audit, chạy python -m pytest -q tests/test_training_dataset.py tests/test_strict_groups.py trong checkout thử. Xem điều kiện candidate trong tests/test_automatic_ai.py.|Hash, nhãn, chia nhóm tái lập. Bước 5 đếm 10.000 dòng và 0 overlap ở ba strict split.|
|2 · Kho và tải hợp lệ|Mở kho local, tải PDF công khai, so nội dung với fixture. Chạy python -m pytest -q tests/test_app.py.|HTTP 200, log có điểm AI. Biên bản Chrome có sự kiện tải PDF thực.|
|3 · Kiểm soát đường dẫn|Chạy python -m pytest -q -rs tests/test_security.py. Có thể dùng HTTP history của Burp Community để quan sát lượt tải fixture hợp lệ; xem kết quả từ chối trong log test.|Ghi mã trạng thái từng ca và giữ rõ SKIP khi không tạo được symlink.|
|4 · IDS và IPS|Chạy python -m pytest -q tests/test_automatic_ai.py, đọc các test false positive, false negative và model error.|Khi IDS bỏ sót, policy vẫn từ chối; monitor cho phép tệp hợp lệ.|
|5 · Giám sát và quyền|Chạy python -m pytest -q tests/test_alerts.py tests/test_auth.py. Mở Threat Logs, lọc tên PDF thử và đối chiếu Event ID.|Admin xem được sự kiện, guest/user bị hạn chế. Ảnh logs, overview Bước 5.|
|6 · Đánh giá|Mở run strict trong AI Evaluation. Đối chiếu predictions, ma trận và metrics trong AI_MODEL_EVALUATION_REPORT.md. Tách riêng thời gian quyết định và truyền HTTP.|Ba phương pháp cùng đạt 100% trên holdout tổng hợp. Dùng log hiệu năng lịch sử ở Chương 4; p99 lần chạy mới chưa đo.|
