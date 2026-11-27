# Xác minh VI / EN

Đã kiểm tra AST của catalog: 504 khóa riêng, 0 khóa lặp. Trong 42 template có 34 file trực tiếp gọi helper tr; số này bao gồm các partial, nên không thể dùng làm phần trăm câu đã dịch. Chrome bản cuối kiểm tra locale trên cả 224 lượt render và 4 lần xác minh giữ phiên cùng truy vấn. [Biên bản Chrome](evidence/acceptance_20261126T084354496512Z/results.json).

Ứng dụng chọn locale bằng cookie cgs_locale. Giá trị en dùng tiếng Anh; thiếu hoặc sai giá trị dùng tiếng Việt. Nút ngôn ngữ quay về cùng URL nên query filter được giữ. Catalog app/i18n.py cung cấp nội dung Jinja và tập nhỏ dùng cho JavaScript. Các giá trị nghiệp vụ như tên tệp, IP, model, điểm và Event ID vẫn được hiển thị theo dữ liệu gốc.

Test test_locale_preserves_filename_and_access kiểm tra trang tiếng Anh, tên tệp tiếng Việt, quyền Admin và fallback cookie. Test test_explanation_cache_keeps_languages_separate dùng provider giả, xác nhận prompt theo locale và không tái sử dụng nội dung tiếng Việt cho sự kiện tiếng Anh cùng đặc trưng. Lịch sử Gemini được lưu nguyên văn. Chưa nghiệm thu chất lượng câu trả lời tiếng Anh hay tiếng Việt của Gemini thật.

**PARTIAL.** Kiểm tra lang, thao tác và bố cục qua Chrome không chứng minh mọi câu đã dịch. Các câu ghép có biến, dữ liệu giải thích lịch sử, một số tiêu đề tab, aria-label và thông báo lỗi còn cần rà soát. Ví dụ số đặc trưng trong ai_detection.html và tiêu đề Event ID trong event_detail.html còn phần cố định bằng tiếng Việt. Biên bản và ảnh ở [nghiệm thu](FINAL_ACCEPTANCE_REPORT.md).

## Bộ chọn cờ VI/EN và giờ Việt Nam · 27/11/2026

- Bộ chọn dùng hai SVG cục bộ và hỗ trợ mở, chọn và đóng bằng bàn phím. Escape trả tiêu điểm về nút mở. Đổi ngôn ngữ cập nhật cookie cgs_locale và tải lại URL hiện tại, bao gồm bộ lọc và truy vấn.
- Tiếng Việt là mặc định. Thuộc tính HTML lang khớp cookie hợp lệ. Kết quả Gemini mới dùng prompt và cache theo locale. Bản ghi Gemini mới lưu ngôn ngữ phân tích. Bản ghi lịch sử thiếu thông tin hiển thị trạng thái chưa ghi nhận.
- Đã rà soát và dịch các nhãn giao diện, chỉ báo trạng thái, bộ lọc, cảnh báo và chuỗi động trên trang vận hành. Dữ liệu nhật ký và văn bản Gemini giữ nguyên nội dung gốc.
- [Ảnh VI, giao diện tối, 1440 px](evidence/localization_time/dashboard-vi-dark-1440.png) · [Ảnh EN, giao diện sáng, 768 px](evidence/localization_time/dashboard-en-light-768.png)
- Chrome Windows đạt 272 lượt kiểm tra bố cục trên 17 tuyến, 2 ngôn ngữ, 2 giao diện và 4 chiều rộng (1920, 1440, 768, 390 px). Ở 390 px, phím Enter mở bộ chọn và ảnh SVG tải thành công. Đổi EN sang VI giữ phiên Admin và truy vấn trong URL. [Kết quả Chrome](evidence/localization_time/browser-results.json)
