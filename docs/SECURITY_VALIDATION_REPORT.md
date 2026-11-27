# Xác minh bảo mật

Kiểm tra hồi quy bổ sung chạy riêng: 3 PASS trong 11,90 giây. Test khách xác minh route fragment /dashboard/overview-metrics và Settings được bảo vệ cả khi locale là en. Test thống kê dùng hai bản ghi BLOCK với nguồn khác nhau để kiểm tra số sự kiện IPS, số log và số chặn trên biểu đồ; chỉ sự kiện có nguồn IPS được tính. Test Gemini dùng provider mock để xác minh chọn ngôn ngữ và tái sử dụng cache đúng locale. [Mã kiểm thử](../tests/test_localized_monitoring.py).

[Biên bản Bước 5](STEP5_VALIDATION_REPORT.md) ghi nhận RBAC, CSRF, session, rate limit, fallback model, quyền tải, SQLite và các test Gemini mock. Kiểm tra bắt buộc ở app/security.py và app/web.py vẫn nằm trên luồng tải. API Gemini chạy ở worker sau quyết định. Key từ AI_EXPLANATION_API_KEY và model từ AI_EXPLANATION_MODEL; môi trường kiểm tra hiện tại thiếu key, đánh dấu SKIP live. Dùng key mới qua prompt ẩn theo [hướng dẫn staging](STEP6_STAGING_REPORT.md).

Chưa đủ bằng chứng để kết luận không có lỗ hổng nghiêm trọng. Còn ba ca symlink Windows, xác minh TLS/cookie qua proxy staging và phân loại bốn SQLite lịch sử trong Git. Báo cáo này không chứng nhận hệ thống Internet.
