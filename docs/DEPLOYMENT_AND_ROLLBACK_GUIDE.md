# Triển khai và phục hồi

Bản phát hành nhánh h07/ui-redesign-no-gemini dùng [lệnh staging, cập nhật và rollback riêng](RELEASE_NO_GEMINI_VPS.md).

[Runbook staging đã đối chiếu mã nguồn](STEP6_STAGING_REPORT.md) bao gồm kiểm kê VPS, hash model/dataset, venv và SQLite riêng, Gunicorn loopback, Nginx/TLS, nghiệm thu Logistic Regression cục bộ, backup và rollback. Chưa chạy staging. Chỉ chuyển release sau khi kiểm tra restore độc lập, symlink Linux, TLS, MFA và được người vận hành xác nhận. Bảo toàn các sự kiện phát sinh sau thời điểm backup khi quyết định phục hồi.
