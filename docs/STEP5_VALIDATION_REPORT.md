# Bước 5 · Kiểm thử CANH GÁC SỐ

Ngày kiểm thử 26/11/2026 (Asia/Saigon), nhánh `h07/soc-ui-prototype`. Website chạy trên localhost qua Werkzeug với SQLite tạm và tài khoản Admin thử nghiệm, dùng các artifact hiện hữu. Ảnh chụp hiển thị dữ liệu phát sinh từ một lượt tải tệp thật trên bản local và các kết quả đánh giá đã lưu. Working tree Bước 4 được giữ lại.

| Hạng mục | Kết quả | Phạm vi đã xác minh |
|---|---|---|
| Pytest toàn bộ | 418 PASS, 0 FAIL, 0 ERROR, 3 SKIP, 15 subtests PASS | `python -m pytest -q -rs`, 462,91 giây |
| Chrome localhost | 46 PASS, 0 FAIL | 14 route ở mỗi chiều rộng 1440, 768, 390 px, cùng các thao tác tải, lọc, mở và đóng drawer |
| Console và HTTP trong lượt Chrome | 0 lỗi quan sát được | JavaScript page errors, console error và phản hồi HTTP từ 400 trở lên trong luồng Chrome đã chạy |
| Audit CSV | 7 PASS | 10.000 dòng, cân bằng nhãn, 35 nhóm, header chính xác, SHA và tái lập trong bộ nhớ |
| Gemini trực tiếp | SKIP | Hai biến môi trường key và model vắng mặt trong phiên chạy |

## Giao diện và bằng chứng

- **Công khai và tài khoản:** kho tài liệu, login, Accounts, đổi mật khẩu và quản lý MFA. Phiên Chrome thực hiện đăng nhập và MFA cho Admin thử nghiệm.
- **Giám sát:** Overview, Threat Logs, AI Detection, Gemini Intelligence, File Security, Security Alerts, Application IPS và Settings.
- **Model Analytics:** AI Evaluation, AI Training và các canvas có Chart.js instance sau render. Bộ test hiện hữu kiểm tra sự tương thích của số liệu biểu đồ với dữ liệu nguồn.
- **Tương tác đã chạy:** tải tệp hợp lệ, lọc Threat Logs theo đường dẫn, mở sidebar ở 390 px và đóng bằng Escape. Mỗi route chụp ở ba chiều rộng đều trả 200 và không tràn ngang toàn trang.
- **Phát hiện và xử lý:** lượt đầu 45/46 vì verifier đếm nội dung trước khi chắc chắn đã chuyển sang trang kết quả lọc. Verifier được sửa để chờ URL sau submit và chỉ đếm hàng trong bảng. Lượt chạy lại 46/46. Quan sát ảnh Overview desktop còn thấy IP, nhãn và nguồn quyết định bị xuống dòng nhiều trong ô hẹp. Điểm trình bày này được ghi nhận và chưa chỉnh CSS.
- **Phạm vi còn thiếu:** lượt Chrome này chưa bao phủ mọi nút, mọi tổ hợp filter, theme/zoom, luồng đăng ký/khôi phục đầy đủ và toàn bộ biến thể trình duyệt.

[Kết quả Chrome và danh sách checks](evidence/step5_20261126T073825507659Z/results.json) · [Lượt đầu](evidence/step5_20261126T073513883073Z/results.json)

43 ảnh nằm cùng thư mục với kết quả lượt cuối. Ảnh chọn lọc: [Đăng nhập](evidence/step5_20261126T073825507659Z/login-1440.png), [Overview desktop](evidence/step5_20261126T073825507659Z/overview-1440.png), [Threat Logs tablet](evidence/step5_20261126T073825507659Z/logs-768.png), [AI Detection mobile](evidence/step5_20261126T073825507659Z/ids-390.png), [Gemini offline](evidence/step5_20261126T073825507659Z/gemini-1440.png), [Model Analytics](evidence/step5_20261126T073825507659Z/evaluation-1440.png).

## AI tự động, Gemini và bảo mật

- Lượt tải tệp hợp lệ trên Chrome tự tạo bản ghi `ALLOW` HTTP 200, điểm LR hiển thị 0,005 và nguồn `path_policy`. Overview đọc bản ghi khi tải trang. Cảnh báo có polling sẵn, còn KPI trong lượt này được xác minh sau khi điều hướng.
- Pytest hiện hữu kiểm tra chế độ monitor trước false positive, IPS chặn khi LR bỏ sót, fallback khi model lỗi và chế độ block chỉ bổ sung từ chối với nguồn `ids_enforcement`. Kiểm tra quy tắc IPS vẫn ưu tiên trong quyết định bảo vệ.
- Pytest hiện hữu bao phủ phân quyền Admin/người dùng, CSRF, thoát nội dung HTML, phiên và cookie, rate limit, API và kiểm tra giới hạn thư mục. Các ca junction hiện hữu chạy trên Windows. Ba ca symlink trong `tests/test_app.py` và `tests/test_security.py` bị SKIP vì quyền Windows. Không chạy kiểm thử tấn công trên production.
- Gemini dùng REST phía server, với `AI_EXPLANATION_API_KEY`, `AI_EXPLANATION_MODEL` và `AI_EXPLANATION_PROVIDER` (chọn `gemini-native` hoặc `gemini` cho adapter Gemini). Backend đưa sự kiện phù hợp vào hàng đợi sau khi có quyết định xử lý. Worker dùng đặc trưng cấu trúc đã làm sạch. Kết quả tư vấn có dấu hiệu, mức rủi ro và khuyến nghị.
- Test mock kiểm tra timeout, quota, lỗi xác thực, lỗi mạng, bảo vệ dữ liệu gửi đi, escape kết quả, cache, rate limit và phản hồi file độc lập với provider chậm hoặc lỗi. Chrome xác nhận trạng thái offline. Chưa có bằng chứng kết nối Gemini thật, hạn mức thực tế hoặc chất lượng giải thích từ provider thật.

## Model và dữ liệu

- `artifacts/model.joblib` nạp thành công dưới dạng Pipeline, 18 đặc trưng, nhãn 0 và 1. SHA-256: `4d7324aa302ecb3d1b731561210a0041e4aef3f740cc68d9187097a80e5a6322`.
- CSV có 0 dòng trùng nguyên văn, 32 dòng dư sau chuẩn hóa và 0 nhóm chuẩn hóa xung đột nhãn. SHA-256: `2a2f427ddf77c27815839a29ec9fbf0448feeb7ad1b4a9675cff56e0166182d0`. [Bằng chứng audit](datasets/audit_20261126T073529Z_3e07f5/audit.json).
- Đếm giao giữa train/validation và test bằng khóa chuẩn hóa của dự án. Hai split lịch sử `20261116T153255Z_aba50a` và `20261116T153450Z_e5b13b` có 15 khóa giao mỗi split. Ba split strict `20261116T181019Z_dea9ec`, `20261117T081416Z_5cb7da` và `20261118T094256Z_8c5825` có 0 khóa giao.
- Run mặc định `20261116T172733Z_800c38` qua validator, khớp 2.001 mẫu và ma trận LR v1 `[[1001, 0], [250, 750]]` (TN/FP, FN/TP). Accuracy 87,506%, Precision 100%, Recall 75%, F1 85,714%.
- Tính lại độc lập từ dự đoán đã lưu của strict holdout `20261118T094256Z_8c5825`. Cả LR v1, LR v2 và Regex có Accuracy, Precision, Recall và F1 100%, ma trận `[[1001, 0], [0, 500]]` trên 1.501 mẫu. Các giá trị khớp artifact. Kết quả áp dụng cho holdout này, với giới hạn tổng quát hóa của tập thử.
- Quy trình huấn luyện lại đề xuất: duyệt nguồn và nhãn, khóa tập test theo nhóm canonical, chỉnh tham số trên validation, lưu hash và báo cáo của candidate, đối chiếu false positive và false negative trên staging ở monitor mode, rồi trình duyệt trước khi thay model phục vụ.

## Đánh giá triển khai

**Đủ bằng chứng để tiếp tục nghiệm thu trên staging.** Xác nhận production còn phụ thuộc vào kiểm tra symlink trên hệ điều hành triển khai, smoke test Gemini bằng key/model staging và kiểm tra TLS/cookie qua chuỗi Nginx/Gunicorn. Bước 5 không thao tác VPS, merge, push hay thay thế artifact hoặc dữ liệu production.
