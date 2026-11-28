
# Báo cáo thiết kế lại CANH GÁC SỐ

Ngày 27/11/2026. Nhánh local h07/ui-redesign-no-gemini được tạo từ 6c4edf0. Bản xem trước chạy trên 127.0.0.1:5057 với thư mục lưu trữ và thông tin đăng nhập thử nghiệm tách riêng.

## Thay đổi

- Header desktop một hàng cao 60 px ở 1440 px, sidebar thu gọn có tooltip, KPI nhỏ gọn và trạng thái dễ phân biệt. Menu được nhóm thành Giám sát, Phân tích, Quản trị và Kho tệp công khai. Giữ VI/EN, hai giao diện và cỡ chữ.
- Dashboard hiển thị số liệu truy vấn SQLite. KPI IDS cộng cảnh báo qua tải tệp và API phân tích. KPI IPS đếm các từ chối có nguồn IPS hoặc ngữ cảnh chính sách đã ghi nhận. Biểu đồ và nhật ký hiển thị giờ Việt Nam. Dữ liệu gốc và định dạng xuất CSV giữ nguyên.
- Threat Logs có lý do đầy đủ, đường dẫn mở rộng và sao chép, drawer chi tiết, liên kết hồ sơ, phân trang và xuất tối đa 500 kết quả khớp bộ lọc. Drawer lấy nội dung bằng textContent. Backend vẫn kiểm soát quyền đọc và quyền xuất CSV.
- Đã bỏ adapter bên ngoài, hàng đợi, cache, hai tuyến giao diện/cấu hình, các mục điều hướng và cấu hình mẫu phục vụ diễn giải từ xa. Hàm chỉ dấu chuyển sang mô-đun cục bộ để giữ nguyên đặc trưng audit, gom nhóm cảnh báo và API phân tích.
- Logistic Regression, model, dữ liệu huấn luyện, cơ chế mở tệp và chính sách IPS giữ nguyên. Dữ liệu lịch sử của phần tích hợp cũ được giữ lại trên đĩa. Script backup vẫn sao lưu file lịch sử nếu file đó tồn tại. Các báo cáo và bằng chứng lịch sử được giữ để đối chiếu.

## Xác minh

| Hạng mục | Kết quả | Bằng chứng |
| --- | --- | --- |
| Khởi động và tải tệp hợp lệ trên localhost | PASS | Health HTTP 200 với model ready, monitor. Tệp thử nghiệm trả HTTP 200. |
| Ma trận Chrome Windows | PASS | 256/256 lượt trên 16 tuyến, 2 ngôn ngữ, 2 giao diện, 1920/1440/768/390 px. Kiểm tra tràn ngang toàn trang, drawer, giữ truy vấn khi đổi ngôn ngữ, clipboard và request bên ngoài. Không ghi nhận lỗi JavaScript hoặc request tới máy chủ bên ngoài trong ma trận. |
| Hồi quy pytest | PASS | 368 PASS, 0 FAIL, 3 SKIP và 15 subtest PASS. Ba ca symlink cần quyền tạo symlink trên Windows. Kiểm tra bổ sung drawer/CSV và số liệu qua lượt riêng đạt 2/2. |
| Production | Ngoài phạm vi giai đoạn này | Các thao tác thực hiện trong workspace và máy chủ loopback. |

[Trước khi sửa](evidence/ui_redesign/before-dashboard-vi-dark-1440.png) · [Sau khi sửa](evidence/ui_redesign/dashboard-vi-dark-1440.png) · [Dashboard di động](evidence/ui_redesign/dashboard-en-dark-390.png) · [Kết quả Chrome](evidence/ui_redesign/browser-results.json)

## File thay đổi


- M .env.example
- D app/ai_explanations.py
- M app/alerts.py
- M app/database.py
- M app/i18n.py
- M app/static/css/soc-shell.css
- D app/templates/_ai_analysis.html
- M app/templates/alerts.html
- M app/templates/base.html
- M app/templates/components/_ai_status.html
- D app/templates/components/_analysis_language.html
- M app/templates/components/_download_overview.html
- M app/templates/dashboard.html
- M app/templates/event_detail.html
- D app/templates/gemini_intelligence.html
- M app/templates/index.html
- M app/templates/ips.html
- M app/templates/layouts/_sidebar.html
- M app/templates/layouts/_topbar.html
- M app/templates/settings.html
- M app/templates/threat_logs.html
- M app/web.py
- M deploy/ubuntu/env.example
- M docs/DEPLOYMENT_AND_ROLLBACK_GUIDE.md
- M docs/STEP6_STAGING_REPORT.md
- D tests/test_ai_explanations.py
- M tests/test_alerts.py
- M tests/test_automatic_ai.py
- M tests/test_deployment.py
- D tests/test_gemini.py
- D tests/test_gemini_comparison.py
- D tests/test_gemini_live.py
- D tests/test_gemini_native.py
- M tests/test_localized_monitoring.py
- M tests/test_mfa.py
- D tests/test_probe_diagnostics.py
- M tests/test_project_scope.py
- M tests/test_security_alert_catalog.py
- M tests/test_soc_prototype.py
- D tools/check_gemini_connection.py
- D tools/compare_gemini_apis.py
- M tools/measure_local_downloads.py
- D tools/run_with_gemini.py
- D tools/ui_ai_analysis_checks.py
- M tools/verify_credentials_tcp.py
- D tools/verify_gemini_live.py
- M tools/verify_ips_http.py
- M tools/verify_project_scope.py
- M tools/verify_step5_browser.py
- M tools/verify_ui_browser.py
- A app/path_indicators.py
- A app/static/js/threat-logs.js
- A docs/evidence/ui_redesign/
- A docs/UI_REDESIGN_REPORT.md

## Logo và sidebar · 27/11/2026

Logo khiên và dấu xác nhận, favicon và 10 biểu tượng điều hướng dùng SVG cục bộ. Sidebar rộng 240 px khi mở, 64 px khi thu gọn và dùng drawer trên mobile. Header desktop cao 60 px. Logo và chân sidebar đứng yên khi menu cuộn.

Chrome Windows đạt 72/72 lượt kiểm tra Dashboard trên sáu chiều rộng từ 390 đến 1920 px, hai giao diện, VI/EN và ba cỡ chữ. Đã xác minh trạng thái thu gọn được giữ khi tải lại, vùng nội dung mở rộng và Escape trả tiêu điểm về nút mở drawer.

[Ảnh trước](evidence/brand_sidebar/before-vi-dark-1440.png) · [Ảnh sau](evidence/brand_sidebar/after-vi-dark-1440.png) · [Thu gọn](evidence/brand_sidebar/after-en-light-1440-collapsed.png) · [Drawer mobile](evidence/brand_sidebar/after-vi-light-390.png) · [Kết quả Chrome](evidence/brand_sidebar/browser-results.json)


## Hoàn thiện toàn website · 28/11/2026

- Giữ logo và sidebar từ đợt chỉnh trước. Dashboard đặt KPI và biểu đồ trước chi tiết xử lý. Phân bố điểm IDS và nguồn chặn dùng toàn bộ dữ liệu SQLite khớp bộ lọc. Biểu đồ xu hướng hiển thị tối đa 30 ngày có sự kiện gần nhất theo giờ Việt Nam. Bảng nhật ký giữ phân trang, xem đường dẫn đầy đủ và drawer.
- Đồng bộ kích thước vùng nội dung và cuộn ngang trong bảng. Sửa nhãn thời gian trên trang quản lý tệp. Rà soát 365 khóa dịch gọi trực tiếp từ template, bổ sung phần mô tả, tiêu đề tab và nhãn bộ lọc VI/EN. Đường dẫn, lý do gốc và dữ liệu sự kiện giữ nguyên nội dung trong SQLite.
- Gỡ tham chiếu cấu hình cuối trong trình cài đặt và hướng dẫn staging. Script cập nhật chỉ đọc và sao lưu SQLite phân tích đời cũ nếu bản cài trước có file đó. Bản xem trước dùng cơ sở dữ liệu riêng, model cục bộ ở chế độ monitor.
- Chrome Windows đạt 92/92 lượt trên 23 tuyến, gồm xác thực hai yếu tố, quản trị, kho tệp và trang lỗi. Mỗi tuyến được kiểm tra ở bốn cấu hình VI/EN, sáng/tối và chiều rộng 390/768/1440/1920 px. Có 47 ảnh, gồm drawer. Không ghi nhận lỗi JavaScript hay request tới miền bên ngoài. [Ảnh và kết quả Chrome](evidence/ui_completion/)
- Kiểm thử bổ sung chặn kết nối socket đã xác minh khởi động và tải tệp hợp lệ không cần API key. Các kiểm thử tổng hợp SQLite xác minh thống kê vượt giới hạn 100 dòng của bảng và xử lý đúng ranh giới nửa đêm UTC+7.

- Lượt hồi quy toàn bộ ghi nhận 369 PASS, 15 subtest PASS, 3 SKIP do quyền symlink trên Windows và 1 FAIL do kiểm thử còn đối chiếu câu chú thích cũ của biểu đồ. Đã cập nhật ca đó để xác minh dữ liệu theo ngày và chạy lại nhóm UI, bản địa hóa và cảnh báo trên mã cuối, đạt 49/49.
- Đã đối chiếu SHA-256 của model và dataset với lần kiểm kê trước. Hai giá trị khớp. Kiểm tra cuối tại cổng 5057 trả HTTP 200, model ready, monitor.

## Nghiệm thu phát hành

- Pytest toàn bộ đạt 371 PASS, 15 subtest PASS, 3 SKIP, 0 FAIL và 0 ERROR. Ba ca SKIP cần quyền symlink trên Windows.
- SHA-256 model: 4d7324aa302ecb3d1b731561210a0041e4aef3f740cc68d9187097a80e5a6322. SHA-256 dataset: 2a2f427ddf77c27815839a29ec9fbf0448feeb7ad1b4a9675cff56e0166182d0. Cả hai khớp bản kiểm kê. Bài kiểm thử khởi động và tải tệp chạy khi socket bị chặn và các biến API key đã được bỏ khỏi môi trường thử nghiệm.
- Tạo DB bằng mã ở 6c4edf0, ghi dữ liệu mẫu và dùng SQLite Backup API tạo bản sao. Bản mới đọc được số liệu, giữ nguyên checksum schema và hàng dữ liệu, đồng thời giữ nguyên SHA-256 sidecar lịch sử. VPS từ chối xác thực public key ở lần kiểm tra SSH chỉ đọc. DB production thật vẫn cần kiểm tra trên bản sao trong staging.
- Quét dấu hiệu token, khóa riêng và hash mật khẩu trên các file chuẩn bị commit, kiểm tra cấu hình mẫu và đối chiếu mẫu token/khóa trong lịch sử Git. Không phát hiện dấu hiệu khớp trong phạm vi quét. Bốn SQLite bằng chứng đã có từ nhánh nền không chứa bảng xác thực hoặc địa chỉ IP công cộng trong access logs. Nhóm ảnh nghiệm thu mới giữ ở local. Commit phát hành không thêm database, ảnh, model, dataset, biến môi trường thật hoặc môi trường Python.
- [Runbook staging, chuyển production và rollback](RELEASE_NO_GEMINI_VPS.md). Các khối Bash và Python đã qua kiểm tra cú pháp. Thao tác production chờ người vận hành duyệt staging.
