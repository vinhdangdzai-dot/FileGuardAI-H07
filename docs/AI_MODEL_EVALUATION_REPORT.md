# Đánh giá AI

## Đối chiếu ba phương pháp trên cùng 1.501 dòng

Run strict có 6.500 dòng fit và 1.999 dòng validation, chọn C=0,1 cho v2 rồi refit trên 8.499 dòng. Median thời gian end-to-end cho batch 1.501 dòng là 6,0058 ms với Regex, 64,6317 ms với LR v1 và 152,3797 ms với LR v2. Median chỉ tính inference lần lượt là 1,4121 ms và 0,9934 ms cho hai mô hình LR. Đây là số đo benchmark lưu của run; phép đo HTTP ứng dụng có cả kiểm tra đường dẫn và thao tác SQLite. [Artifact metrics và timing](evaluations/20261118T094256Z_8c5825/results.json)

Đã ghép từng dòng theo ba trường path, label, family giữa [dự đoán strict](evaluations/20261118T094256Z_8c5825/holdout_predictions.csv) và [kết quả kiểm tra phạm vi](evaluations/20261118T094256Z_8c5825/policy_comparison.csv). Cả hai file có 1.501 dòng và thứ tự khóa trùng khớp.

| Nhãn | Regex | LR v1 | LR v2 | Kiểm tra phạm vi độc lập | Số dòng |
|---:|---:|---:|---:|---|---:|
| 0 | 0 | 0 | 0 | relative_in_scope_may_be_missing | 1.001 |
| 1 | 1 | 1 | 1 | reject_policy | 500 |

Trong cấu hình kết hợp, tín hiệu LR và quyết định phạm vi đồng thuận trên tập này. Cả 500 đường dẫn nhãn 1 bị chính sách từ chối. Với 1.001 dòng còn lại, tệp có thể không tồn tại hoặc yêu cầu đăng nhập. Bảng chỉ đo quyết định phạm vi; tỷ lệ tải thành công cần đo riêng qua HTTP.

Kết quả đã tính lại từ dự đoán lưu trong [Bước 5](STEP5_VALIDATION_REPORT.md). Strict holdout 20261118T094256Z_8c5825 gồm 1.501 mẫu; LR v1, LR v2 và Regex đều có ma trận [[1001,0],[0,500]] theo TN/FP/FN/TP, Precision, Recall, F1 và Accuracy đều 100%. Trên split này bằng chứng chưa phân biệt được hiệu quả ba phương pháp. Hai split lịch sử 20261116T153255Z_aba50a và 20261116T153450Z_e5b13b có 15 khóa canonical giao nhau mỗi split.

Run mặc định lịch sử có 250 FN, Accuracy 87,506%, Precision 100%, Recall 75%, F1 85,714%. IPS được đánh giá riêng qua kết quả cấp/từ chối quyền tải. Chưa đo một confusion matrix kết hợp trên cùng holdout có ngữ cảnh filesystem/quyền. Model phục vụ 18 đặc trưng; dataset 10.000 dòng. SHA và quy trình duyệt candidate nằm trong [báo cáo staging](STEP6_STAGING_REPORT.md).
