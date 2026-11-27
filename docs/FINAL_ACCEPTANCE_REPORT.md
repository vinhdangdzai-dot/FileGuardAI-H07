# Biên bản nghiệm thu CANH GÁC SỐ · local

**Phạm vi**: nhánh h07/soc-ui-prototype trên Windows. Các thay đổi phục vụ kiểm thử local và chuẩn bị staging. [Checklist 12 PI và 5 Use Case](H07_REQUIREMENTS_CHECKLIST.md) dẫn tới mã nguồn, endpoint, test, minh chứng và hạn chế từng tiêu chí.

**Kết quả cuối:** 421 pytest PASS, 0 FAIL, 0 ERROR, 3 SKIP, 15 subtests PASS trong 553,41 giây. Các ca SKIP thuộc test_app.py và test_security.py vì Windows thiếu quyền tạo symlink. Ba test hồi quy có bổ sung assertion về quyền và nguồn quyết định cũng được chạy riêng sau đó, 3/3 PASS. [Log pytest](final_suite.txt). Lượt trung gian chạy đồng thời với thay đổi template có 40 FAIL, trong đó 38 lỗi báo thiếu score_bins ở factory cũ. Bộ kết quả cuối dùng tiến trình khởi tạo từ mã đã đồng bộ.

| Câu hỏi nghiệm thu | Kết luận và căn cứ |
|---|---|
| Đã đủ toàn bộ đề cương và phần mở rộng? | PARTIAL. Các UC cốt lõi có mã và bằng chứng local. PI 2.3/3.1 còn thiếu ba ca symlink Windows. |
| Phần đã hoạt động? | Kho, tải hợp lệ, IDS, IPS, SQLite, tra cứu/lọc log, MFA và dashboard có bằng chứng tại [Bước 5](STEP5_VALIDATION_REPORT.md). |
| Phần còn thiếu? | Hoàn thiện i18n cho nội dung động, các biểu đồ nâng cao và nghiệm thu staging. |
| Có giao diện chưa có backend? | Các trang đã kiểm tra lấy dữ liệu thật. Gemini Intelligence có thể render khi provider offline. Hiển thị trang và đọc SQLite không chứng minh có cuộc gọi live thành công. Chưa kiểm tra mọi nút. |
| Chưa kiểm thử gì? | Gemini live với key mới, Linux symlink và TLS qua reverse proxy staging, toàn bộ luồng phục hồi tài khoản ở cả hai locale. |
| Có lỗi bảo mật nghiêm trọng? | Chưa đủ bằng chứng để loại trừ. Trước phát hành cần phân loại 4 database lịch sử trong Git và thu hồi key từng lộ trong hội thoại. |
| AI tự động? | PASS phạm vi local. score_path chạy trong download; 200 lượt tải benchmark có điểm LR. |
| IPS độc lập? | PASS trong các ca false negative và model error của test_automatic_ai.py. Phạm vi nền tảng còn giới hạn như trên. |
| Gemini hoạt động thật? | SKIP cho nghiệm thu hiện tại. Mock kiểm tra API, lỗi, cách ly worker, cache theo ngôn ngữ. |
| VI/EN đầy đủ? | PARTIAL. Có catalog, cookie, UI và test; còn chuỗi động. |
| Đủ để trình diễn? | Có thể demo các UC đã kiểm tra trên localhost với Gemini offline. Ghi rõ SKIP, nguồn run và hạn chế dữ liệu tổng hợp. |
| Đủ cho production? | NOT VERIFIED. Điều kiện staging và rollback trong [runbook](DEPLOYMENT_AND_ROLLBACK_GUIDE.md). |

## Hiệu năng localhost

Chrome bản cuối: 232/232 PASS, 0 lỗi trình duyệt, 0 lượt render tràn ngang document. [JSON và ảnh trong cùng thư mục](evidence/acceptance_20261126T084354496512Z/results.json).

100 lần tải liên tiếp cùng một tệp công khai ở mỗi cấu hình, kiểm tra đúng nội dung body. Không có lượt gọi Gemini vì cả 200 lượt đều benign. Số đo bao gồm HTTP qua loopback. CPU là giây CPU của process; RAM là peak working set của cùng process tính từ lúc khởi động. Hai phép chạy nối tiếp và có tiến trình kiểm thử đồng thời; chênh lệch thời gian không chứng minh bật worker làm hệ thống nhanh hơn.

| Worker | Đúng nội dung | LR có điểm | Mean / median / p95 / p99 HTTP, ms | Mean IDS / IPS, ms | CPU giây | Peak MiB |
|---|---:|---:|---|---|---:|---:|
| Tắt | 100/100 | 100 | 100,45 / 77,83 / 190,94 / 281,78 | 3,29 / 30,37 | 3,17 | 159,0 |
| Bật, provider mock | 100/100 | 100 | 70,87 / 62,60 / 128,47 / 185,97 | 2,09 / 20,55 | 3,16 | 223,0 |

[JSON đo TCP](evidence/download_benchmark_20261126T082909095986Z.json). Số mẫu benign bị gắn nhãn nghi vấn bằng 0; đây là nhiều lượt của cùng một tệp. Tỷ lệ FN trên holdout được đánh giá riêng tại [báo cáo mô hình](AI_MODEL_EVALUATION_REPORT.md).

## Diễn biến kiểm thử

Lượt pytest đầu chạy khi template và query còn thay đổi, có 39 FAIL. Đã đồng bộ giá trị mean_duration_ms và tách bộ chọn locale khỏi danh sách run evaluation. Lượt trung gian đạt 418 PASS, 3 SKIP. Một lượt khác dừng ở collection vì pytest cố duyệt thư mục tạm của Chrome dưới tài khoản Windows khác. Đã giới hạn discovery vào tests/ là nơi chứa toàn bộ test hiện hành. Lượt benchmark đầu gặp khóa file SQLite lúc dọn fixture. Công cụ đo nay đóng connection rõ ràng và đã xuất JSON mới.

## Theo dõi các giai đoạn

1. Rà soát branch, mã, ma trận lịch sử và bằng chứng trước khi sửa.
2. Lập checklist PI/UC và đối chiếu các khoảng trống UI.
3. Cập nhật sidebar, KPI, bộ lọc thời gian, feed có tạm dừng và truy vấn SQLite.
4. Tách catalog locale và kiểm tra hai theme trên Chrome. Còn chuỗi động trong báo cáo i18n.
5. Thêm ngôn ngữ cho prompt nền và tách cache theo ngôn ngữ. Giữ cơ chế đánh giá độc lập IDS/IPS.
6. Kiểm tra pytest, giao diện, benchmark localhost. Xem kết quả theo run bên dưới.
7. Đối chiếu lại PI/UC theo bằng chứng local, ghi riêng các ca symlink chưa chạy.
8. Lập các báo cáo chuyên đề, hướng dẫn sáu lab và lưu ảnh thực.
9. Chuẩn bị runbook staging và rollback; triển khai thực tế chờ xác nhận.


## Nghiệm thu cảnh báo bảo mật song ngữ · 26/11/2026

- Danh mục gồm 19 mã, có tiêu đề, mô tả và khuyến nghị VI/EN. Giao diện hiển thị mã từ nguồn quyết định và tín hiệu đã ghi. PT-005 dành cho trường hợp xác minh được đích liên kết vượt ranh giới. Chính sách hiện hành từ chối liên kết theo quy tắc chung. [Danh mục cảnh báo](SECURITY_ALERT_CATALOG.md)
- Event ID, IP, đường dẫn yêu cầu, nhãn, điểm AI và nguồn quyết định lấy từ nhật ký. Trạng thái được đọc từ nhóm cảnh báo hoặc bản ghi Gemini tương ứng. Nguồn chặn chỉ xuất hiện khi có quyết định BLOCK và nguồn thực thi đã lưu.
- Các bài kiểm thử bổ sung bao phủ đầy đủ bản dịch của danh mục, ánh xạ IDS/IPS, AI bỏ sót hoặc lỗi, năm mã HTTP, giới hạn quyền xem, escape dữ liệu và Gemini chưa cấu hình.
- Ảnh cảnh báo chụp trên Chrome với cơ sở dữ liệu kiểm thử cục bộ. [Ảnh giao diện](evidence/security_alerts/)
- Đã thử kiểm tra staging qua SSH. VPS từ chối xác thực tài khoản deploy. Backup, restore thử, nghiệm thu staging và triển khai production chưa được thực hiện. [Quy trình staging](STEP6_STAGING_REPORT.md)

## Hiển thị ngày giờ và bộ lọc theo giờ Việt Nam · 27/11/2026

- Tầng hiển thị dùng DD/MM/YYYY - HH:mm:ss, hệ giờ 24 và UTC+7. Đồng hồ Dashboard cập nhật mỗi giây ở trình duyệt. Chú thích biểu đồ và thời điểm làm mới cảnh báo dùng cùng múi giờ.
- Bộ lọc hỗ trợ hôm nay, hôm qua, 24 giờ, 7 ngày, 30 ngày, tháng này, tháng trước và khoảng ngày nhập DD/MM/YYYY. SQLite và CSV giữ timestamp UTC. Nhật ký sắp xếp theo thời điểm thực và dùng ID khi các bản ghi trùng thời điểm.
- [Kiểm tra i18n và ảnh](I18N_VALIDATION_REPORT.md). Kiểm thử định dạng bao gồm đổi ngày, đổi năm, tháng nhuận, dữ liệu đã có offset và giá trị thiếu hoặc không hợp lệ.


- Hồi quy tích hợp trên Windows đạt 463 ca, 15 subtest đạt và 3 ca symlink bỏ qua vì quyền Windows. Bộ kiểm thử thời gian sau khi bổ sung các ca lịch và sắp xếp đạt 15/15.
- Chrome Windows đạt 272 lượt kiểm tra bố cục. Kiểm tra bàn phím xác nhận đổi ngôn ngữ giữ lại phiên quản trị và truy vấn. [Kết quả Chrome](evidence/localization_time/browser-results.json)
