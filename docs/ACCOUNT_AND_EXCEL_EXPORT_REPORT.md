# CANH GÁC SỐ · Nghiệm thu tài khoản và xuất dữ liệu

Bản gốc trên production là `40e496d033d18b9cf6e22d29ce5473ae1be98ecc`. Nhánh nâng cấp cục bộ là `h07/account-excel-export`. Toàn bộ kiểm tra dùng môi trường local. Chủ tài khoản sẽ xác nhận đăng nhập bằng mật khẩu production và thiết bị MFA trên staging sau khi có phê duyệt.

## Tài khoản và quyền

| Vai trò | Phạm vi |
| --- | --- |
| Super Admin | Quản trị hệ thống, quản lý tài khoản ở mọi cấp, truy cập báo cáo và nhật ký. |
| Admin | Quản trị hệ thống. Được quản lý tài khoản User/Auditor và xuất danh sách tài khoản. |
| Auditor | Xem giám sát, thống kê, báo cáo, cảnh báo và nhật ký quản trị. Được xuất các báo cáo này. |
| User | Dùng kho tệp theo quyền hiện có, chỉnh tên hiển thị, đổi mật khẩu và cài đặt MFA của mình. |

Admin và Super Admin bắt buộc MFA. Auditor và User có thể bật MFA trong hồ sơ. Sau khi bật, lần đăng nhập tiếp theo yêu cầu yếu tố thứ hai. Vô hiệu hóa phiên cũ khi đổi hoặc đặt lại mật khẩu, khóa, mở khóa hay đổi quyền. Cơ chế bảo vệ Super Admin cuối cùng có kiểm tra trong giao dịch và trigger SQLite. Tài khoản báo cáo và kho dữ liệu tiếp tục qua kiểm tra quyền ở backend.

Lần khởi động đầu tiên nhập nguyên hash đã xác minh từ `admin_password.hash` vào `auth_users` với username `admin` và vai trò Super Admin. Có thể cấu hình `ROOT_ADMIN_DISPLAY_NAME` trước lần nhập, mặc định là Đặng Hữu Vinh. Nếu có Auditor cũ đã cấu hình, hệ thống cũng nhập hash của tài khoản đó. Định danh MFA cũ được giữ vì mã hóa và hash mã dự phòng gắn với định danh này. Bản ghi MFA, số đếm chống phát lại và mã dự phòng vẫn dùng được. Phiên và thử thách đăng nhập cũ được thu hồi khi nhập. Những lần khởi động tiếp theo sử dụng bản ghi SQLite đã nhập và giữ thay đổi mật khẩu trong SQLite. File hash cũ được giữ nguyên cho quy trình rollback.

## Xuất CSV và Excel

Các mục xuất gồm nhật ký truy cập và xác thực, cảnh báo, ngăn chặn Path Traversal, phát hiện AI, trọng số mô hình, kết quả đánh giá, bộ dữ liệu CSV, danh sách tài khoản và nhật ký quản trị. Các trang có bộ lọc cung cấp hai phạm vi theo bộ lọc hiện tại hoặc toàn bộ. Báo cáo IPS luôn giới hạn theo tiêu chí IPS của trang. Tệp được tạo từ SQLite hoặc artifact hiện hành.

Workbook có sheet **Tổng hợp** và **Chi tiết**, người xuất, thời gian UTC+7, tiêu đề CANH GÁC SỐ, định dạng theo kiểu dữ liệu, màu trạng thái, bộ lọc và hàng đầu cố định. Nếu số dòng vượt giới hạn của Excel, workbook thêm sheet chi tiết. Giá trị chuỗi trong XLSX được ghi như văn bản, đồng thời CSV trích dẫn các trường và vô hiệu hóa tiền tố có thể được diễn giải thành công thức. Mỗi báo cáo có danh sách cột cụ thể để loại thông tin xác thực.

## Kết quả nghiệm thu

**Pytest toàn bộ** · **376 PASS, 0 FAIL, 3 SKIP** và **15 subtest PASS**. Lệnh `python -m pytest -q -rfs --tb=short` hoàn tất trong 4 phút 17 giây. Các bài thực nghiệm AI trong pytest chỉ sử dụng fixture tạm theo thiết kế của suite. SHA-256 artifact triển khai được kiểm chứng trước và sau.

| SKIP | Nguyên nhân pytest báo |
| --- | --- |
| `tests/test_app.py:49` | Windows yêu cầu quyền tạo symlink hoặc Developer Mode. |
| `tests/test_security.py:54` | Hệ thống Windows chạy kiểm thử không cấp quyền tạo symlink. |
| `tests/test_security.py:66` | Fixture symlink thứ hai cũng không tạo được trong môi trường kiểm thử. |

**Chrome 158.0.8127.38** · Đăng nhập username/mật khẩu và TOTP, hiện/ẩn mật khẩu, header/dropdown, tạo tài khoản, tải CSV/XLSX, đối chiếu workbook với SQLite, chuyển VI/EN, giao diện tối/sáng và bố cục ở chiều rộng 390, 768 và 1440 px đều đạt. Các trang báo cáo mở được và có điều khiển xuất dữ liệu hoạt động.

| Kiểm tra | Bằng chứng |
| --- | --- |
| Admin gốc, mật khẩu cũ, MFA và migration lặp lại | Kiểm thử dùng hash cũ thực trong bản sao DB local để xác minh hash nhập đúng từng byte. Kiểm thử tạo thông tin xác thực và MFA bằng chính mã nguồn `40e496d`, dùng nguyên mật khẩu và mã dự phòng để đăng nhập sau migration, rồi thử lại với bản baseline được khôi phục. |
| SQL injection, thông báo lỗi chung, password-only, XSS, CSRF, IDOR và vượt quyền | Kiểm thử tuyến đăng nhập, hồ sơ, chỉnh sửa và xuất báo cáo qua Flask test client. |
| Khóa, mở khóa, đổi quyền, đặt lại mật khẩu và vô hiệu hóa phiên | Kiểm thử thao tác dữ liệu thực qua các endpoint, kiểm tra cả cookie đang hoạt động và giới hạn Super Admin cuối cùng. |
| Workbook và SQLite | openpyxl kiểm tra giá trị, kiểu ô, Unicode, màu, bộ lọc, Freeze Panes, công thức và định dạng số. Chrome tải báo cáo theo bộ lọc trang để đối chiếu ID, đường dẫn và quyết định với SQLite. |
| Tương thích và rollback | Chạy migration ba lần trên bản sao SQLite local, so sánh nhật ký trước/sau, kiểm tra đúng một tài khoản `admin`, xác minh `quick_check`. Chạy ứng dụng lấy từ commit `40e496d` trên bản khôi phục trước migration và kiểm tra `/health`, `/login`, dữ liệu nghiệp vụ. SHA-256 DB local gốc không đổi. |

### Ảnh nghiệm thu

- [Trang đăng nhập](evidence/account_excel_export/01-login.png)
- [Quản lý tài khoản](evidence/account_excel_export/02-accounts.png)
- [Dropdown xuất dữ liệu](evidence/account_excel_export/03-export-menu.png)
- [Ảnh xem trước XLSX](evidence/account_excel_export/04-xlsx-preview.png), hiển thị trong Chrome từ giá trị và kiểu ô của workbook đã tải bằng openpyxl.

Các ảnh sử dụng phiên Flask local với tài khoản và SQLite kiểm thử riêng. Màn hình đăng nhập được chụp trước khi điền thông tin xác thực.

### SHA-256 trước và sau

| Tệp | SHA-256 trước và sau |
| --- | --- |
| `artifacts/model.joblib` | `4d7324aa302ecb3d1b731561210a0041e4aef3f740cc68d9187097a80e5a6322` |
| `data/paths_synthetic.csv` | `2a2f427ddf77c27815839a29ec9fbf0448feeb7ad1b4a9675cff56e0166182d0` |

## Triển khai VPS sau khi được xác nhận

### Chuẩn bị và lưu dữ liệu xác thực

1. Dùng phiên SSH vận hành hiện có. Xác nhận thư mục `/home/deploy/apps/canhgacso`, service `canhgacso`, commit đang chạy và vị trí SQLite, file hash, keyring, cấu hình bí mật. Nếu keyring hoặc cấu hình nằm ngoài `instance/`, dùng đường dẫn thật của dịch vụ. Ghi nhận SHA-256 hai artifact và commit đích 40 ký tự đã được thông qua.
2. Sao lưu bằng SQLite Online Backup. Giữ riêng DB, `admin_password.hash`, `auditor_password.hash` nếu có, MFA keyring, file môi trường và các bản sao tương ứng trong secret manager. Giới hạn quyền thư mục sao lưu cho người vận hành. Không sao chép các file này vào Git hoặc khu vực phục vụ tài liệu.
3. Dùng một bản sao lạnh/khôi phục của DB và keyring trên staging loopback với cùng cấu hình liên quan. Cài requirements, chạy kiểm tra trước/sau, xác nhận chủ tài khoản đăng nhập được bằng `admin`, mật khẩu hiện tại và MFA hiện tại. Xác nhận màn hình quản lý và thử xuất XLSX theo bộ lọc trước khi chuyển production.

Ví dụ chụp backup cuối trước khi chuyển phiên bản, chạy trong Bash với quyền vận hành. Các biến phải trỏ tới đường dẫn dịch vụ thực tế.

```bash
set -Eeuo pipefail
umask 077
APP=/home/deploy/apps/canhgacso
BASE=40e496d033d18b9cf6e22d29ce5473ae1be98ecc
DB="$APP/instance/events.sqlite3"
ENV=/etc/canhgacso/canhgacso.env
BACKUP="/var/backups/canhgacso/account-upgrade-$(date -u +%Y%m%dT%H%M%SZ)"
test "$(sudo -u deploy git -C "$APP" rev-parse HEAD)" = "$BASE"
test -z "$(sudo -u deploy git -C "$APP" status --porcelain --untracked-files=no)"
install -d -m 0700 "$BACKUP"
systemctl stop canhgacso
sqlite3 -readonly "$DB" '.timeout 10000' ".backup '$BACKUP/events.sqlite3'"
test "$(sqlite3 -readonly "$BACKUP/events.sqlite3" 'PRAGMA quick_check;')" = ok
for name in admin_password.hash auditor_password.hash mfa_keys.json; do
  if [ -f "$APP/instance/$name" ]; then cp -a -- "$APP/instance/$name" "$BACKUP/$name"; fi
done
cp -a -- "$ENV" "$BACKUP/canhgacso.env"
printf '%s
' "$BASE" > "$BACKUP/previous_commit.txt"
```

Nếu dùng keyring ngoài thư mục mặc định, sao lưu keyring đó hoặc ghi lại phiên bản secret manager trước khi tiếp tục. Xác nhận bản sao có thể mở trước lúc thay đổi checkout.

### Chuyển sang bản mới

1. Dùng commit đích đã duyệt sau khi GitHub được phép publish. Fetch commit trước khi dừng dịch vụ nếu có thể. Kiểm tra commit mới là hậu duệ trực tiếp hoặc gián tiếp của baseline. Dùng `git switch --detach "$RELEASE_SHA"` trong cây làm việc sạch. Giữ quyền đọc/ghi của người dùng dịch vụ đối với thư mục instance.
2. Cài dependency mới và xác minh thư viện bằng Python của service.

```bash
sudo -u deploy "$APP/.venv/bin/python" -m pip install -r "$APP/requirements.txt"
sudo -u deploy "$APP/.venv/bin/python" -c 'import openpyxl; print(openpyxl.__version__)'
systemctl start canhgacso
systemctl is-active canhgacso
curl -fsS http://127.0.0.1:8000/health
sqlite3 -readonly "$DB" 'PRAGMA quick_check;'
```

3. Kiểm tra lại SHA-256 model/dataset, kết quả tải tệp hợp lệ, log và cảnh báo. Xác nhận đăng nhập username `admin` cùng mật khẩu và MFA hiện có, rồi thử xuất CSV/XLSX. Đặt `ROOT_ADMIN_DISPLAY_NAME` trước lần khởi động mới nếu muốn dùng tên khác. Nếu đã migrate, cập nhật tên qua giao diện tài khoản.

### Rollback về 40e496d

Dùng bản sao **trước migration**. Ứng dụng cũ có cách đăng nhập và cơ chế cấp phiên khác. Khôi phục SQLite, hash file và keyring từ cùng thời điểm. Dữ liệu được ghi sau thời điểm backup thuộc snapshot sau nâng cấp và có thể cần đối soát sau khi rollback.

1. Dừng service. Tạo thêm snapshot post-upgrade bằng SQLite Online Backup, kèm keyring/hash và file môi trường tương ứng, rồi chạy `PRAGMA quick_check`. Giữ DB hiện hành và các sidecar nguyên vẹn trong thư mục lưu trữ riêng, quyền 0700.
2. Checkout commit `40e496d033d18b9cf6e22d29ce5473ae1be98ecc` khi cây làm việc sạch. Cài dependency của baseline trên venv dịch vụ hoặc dùng bản venv baseline đã chuẩn bị.
3. Chép bản backup trước migration vào đường dẫn DB dịch vụ với owner `deploy:deploy` và mode `0600`. Trước khi chép, di chuyển DB hiện hành, `events.sqlite3-wal` và `events.sqlite3-shm` nếu có sang cùng thư mục lưu trữ offline. Khôi phục file hash và keyring đúng phiên bản; nếu keyring dùng secret manager thì chọn lại phiên bản đã ghi ở bước backup. Chỉ thực hiện khi dịch vụ đã dừng để tránh kết hợp SQLite với WAL thuộc DB khác.
4. Chạy `PRAGMA quick_check` trên bản phục hồi. Khởi động service, kiểm tra `/health`, đăng nhập theo luồng baseline và đối chiếu dữ liệu nghiệp vụ. Giữ snapshot post-upgrade đến khi xử lý xong các bản ghi phát sinh sau backup. Không cần thay đổi SSH, Nginx hoặc SSL.

## Rà soát Git

Đã rà soát `git diff`, chạy `git diff --check` và kiểm tra `git status` trước commit. Đã quét 66 tệp thay đổi hoặc mới thuộc phạm vi bàn giao để tìm khóa riêng, token, URL chứa thông tin xác thực, hash mật khẩu, seed URI, giá trị bí mật gán trực tiếp và nội dung khớp tệp xác thực local. Kết quả có 0 mẫu phù hợp. Bốn ảnh PNG đã được kiểm tra metadata và nội dung hiển thị. Các thư mục bằng chứng của các đợt trước đã có sẵn trong worktree.

Nhánh phát hành là h07/account-excel-export, xây dựng từ 40e496d. Việc đưa nhánh lên GitHub và việc triển khai VPS cần được duyệt riêng.
