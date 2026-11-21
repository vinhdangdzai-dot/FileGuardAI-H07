# Pipeline tự động IDS/IPS cho Path Traversal

Ngày rà soát: 21/11/2026. Tài liệu này mô tả thay đổi trên nhánh
`h07/automatic-ai-analysis`; không phải biên bản triển khai production.

## 1. Kiến trúc và phạm vi endpoint

```text
HTTP /download
  -> Logistic Regression (IDS: điểm và nhãn)
  -> phân loại tài liệu và quyền tải
  -> chuẩn hóa + canonical containment + chống symlink/reparse (IPS)
  -> [tùy chọn] IDS enforcement chỉ có thể bổ sung BLOCK
  -> mở handle an toàn và kiểm tra lại
  -> SQLite + Security Alert -> phản hồi 200/403/404
```

| Endpoint/chức năng | Nguồn đường dẫn | Biện pháp |
|---|---|---|
| `GET /download?path=...` | Người dùng | Luôn chạy LR, rồi kiểm tra IPS và quyền; chỉ handle đã kiểm tra được gửi |
| `POST /api/v1/analyze` | JSON người dùng | Chạy LR và chính sách đường dẫn, không mở/đọc tệp |
| AI Evaluation chart | Tên chart/run | Allowlist tên và thư mục kết quả do server quản lý |
| AI Training export | Loại export | Allowlist loại; dataset lấy từ cấu hình server |
| Log export | Bộ lọc | CSV tạo trong bộ nhớ, không nhận đường dẫn đích |
| MFA QR | Server | Ảnh trong bộ nhớ, tên tải cố định |

Trang chủ chỉ liệt kê catalog do server tạo. Không có endpoint tải tệp khác bỏ qua
`app/security.py` và `app/documents.py`.

## 2. Phân định quyết định

- **IDS:** Logistic Regression chạy tự động cho mọi `/download` và
  `/api/v1/analyze`, tạo `score`, `benign/suspicious` và cảnh báo.
- **IPS:** quy tắc encoding/cú pháp, đường dẫn tuyệt đối, containment, symlink hoặc
  junction/reparse point, kiểm tra handle sau khi mở và RBAC. IPS hoạt động độc lập
  khi model lỗi hoặc dự đoán sai.
- **Gemini:** chỉ giải thích sau khi quyết định đã ghi; không thể đổi
  `ALLOW/BLOCK/MISS`.

`AI_ENFORCEMENT_MODE=monitor` là mặc định. Một false positive của LR chỉ cảnh báo,
không chặn tệp hợp lệ. Chế độ `block` cho phép IDS **bổ sung** HTTP 403 khi điểm đạt
`AI_BLOCK_THRESHOLD`; nó không bao giờ biến BLOCK của IPS thành ALLOW. Nguồn quyết
định: `path_policy`, `ips_policy`, `authorization`, `filesystem` hoặc
`ids_enforcement`.

## 3. API phân tích

`POST /api/v1/analyze` yêu cầu session Admin/Auditor/User, CSRF hợp lệ và chịu rate
limit theo tài khoản + IP. JSON phải có đúng một trường chuỗi `path`.

```json
{
  "event_id": 12,
  "label": "suspicious",
  "score": 0.98,
  "action": "BLOCK",
  "reason": "...",
  "decision_source": "ips_policy",
  "enforcement_mode": "monitor",
  "threshold": 0.5,
  "warning": true,
  "would_block": true
}
```

API không lưu đường dẫn nguyên bản. Bảng append-only `analysis_events` chỉ lưu
SHA-256 và các chỉ báo allowlist. Log tải tệp vẫn giữ đường dẫn để Admin điều tra
theo nghiệp vụ hiện có. Không ghi mật khẩu, session, CSRF token hay nội dung tệp.

## 4. Dashboard và SQLite

Dashboard lấy số thực từ `access_logs` và `analysis_events`: tổng lượt phân tích,
lượt API, cảnh báo IDS, block do IDS và lịch sử API. `decision_sources` liên kết 1-1
với Event ID tải tệp và có trigger append-only. Schema mới dùng
`CREATE TABLE IF NOT EXISTS`, không xóa hay sửa log cũ.

## 5. Huấn luyện lại có kiểm soát

Không huấn luyện trực tiếp từ log. `tools/train_reviewed_candidate.py` chỉ nhận CSV
có `path,label,family,reviewed_by,reviewed_at`, từ chối mẫu thiếu nguồn kiểm duyệt
và trùng chính xác. Script chia theo family + canonical group, dùng validation chọn
`C`, chỉ đánh giá test độc lập một lần, rồi xuất Accuracy, Precision, Recall, F1 và
confusion matrix.

```bash
python tools/train_reviewed_candidate.py reviewed_labels.csv \
  --output docs/evaluations/candidate-YYYYMMDD
```

Output trong `artifacts/` bị từ chối. Script không fit từ log và không ghi đè
`artifacts/model.joblib`. Chỉ triển khai candidate sau khi con người duyệt báo cáo,
provenance, split và hash.

## 6. Cấu hình Ubuntu

Thêm vào `/etc/canhgacso/canhgacso.env` (quyền `root:deploy`, mode `640`):

```dotenv
AI_ENFORCEMENT_MODE=monitor
AI_BLOCK_THRESHOLD=0.5
AI_ANALYZE_RATE_LIMIT=30
```

Giữ Gunicorn bind `127.0.0.1:8000`, Nginx là proxy duy nhất. Sau khi kiểm thử trên
staging mới thực hiện:

```bash
sudo systemctl restart canhgacso
sudo systemctl --no-pager --full status canhgacso
curl -fsS https://canhgacso.fun/health
sudo journalctl -u canhgacso -n 100 --no-pager
```

Không chuyển production sang `block` trước khi đo false-positive và có rollback.
API mới không yêu cầu đổi model production.

## 7. Giới hạn

- LR phụ thuộc dữ liệu và có thể false positive/false negative.
- API dùng session + CSRF, chưa phải API token cho tích hợp máy-máy.
- Rate limit SQLite phù hợp đồ án/một cụm nhỏ, không thay distributed limiter.
- Symlink phải được regression test trên đúng OS; Linux dùng `O_NOFOLLOW`, Windows
  kiểm tra reparse point và handle.
- IPS tầng ứng dụng không thay quyền filesystem, sandbox, Nginx hardening hay WAF.
