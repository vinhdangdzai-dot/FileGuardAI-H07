# Bước 6 · Chuẩn bị nghiệm thu staging

Ngày 26/11/2026. Phạm vi đã chạy là 6.1 trên Windows. Các lệnh Ubuntu bên dưới dành cho người vận hành. Chưa có số đo VPS hay kết quả HTTPS staging.

| Hạng mục | Kết quả | Minh chứng hoặc điều kiện còn thiếu |
|---|---|---|
| Nhánh và diff | PASS | `h07/soc-ui-prototype`, HEAD `3e8eeb7d034ac338bec55a9bd6946c4c16ee4a2e`. Index trống lúc kiểm tra. 11 file tracked sửa, +197/−14. `git diff --check` chỉ cảnh báo chuyển CRLF sang LF. |
| Bằng chứng Bước 5 | PASS | [Báo cáo](STEP5_VALIDATION_REPORT.md). JSON lượt Chrome cuối có 46 check thành công, 0 lỗi, thư mục có 43 PNG. Pytest theo báo cáo gốc 418 PASS, 0 FAIL/ERROR, 3 SKIP symlink, 15 subtests PASS. Chưa chạy lại ở Bước 6. |
| Artifact phục vụ | PASS | Tính lại SHA-256 local khớp cả hai giá trị trong lệnh bên dưới. Git ignore model phục vụ, CSV và hash Admin. |
| Tiêu chí Git không chứa database | **FAIL** | Index đã theo dõi bốn file events.sqlite3 trong docs/evaluations/http_{292f5a56f68c,3245b6dbb578} và docs/evidence/tcp_{20261116T152600Z_66df95,20261116T155000Z_ee53b7}. Có 11 model joblib lịch sử. Cần chủ dự án phân loại nguồn gốc, quyền công bố và xử lý riêng. |
| Mẫu khóa đã biết | Không thấy kết quả khớp | Quét text tracked và untracked ngoài ignore cho các tiền tố Google, GitHub, sk- và private-key PEM. Kiểm tra diff lịch sử các ref local cho mẫu Google/GitHub/PEM. Phạm vi này không chứng nhận ảnh, binary, mật khẩu tùy ý hoặc mọi ref trên remote. Giữ ảnh MFA/tài khoản ở local cho đến khi kiểm tra thủ công. |
| VPS, Ubuntu pytest/symlink, TLS, cookie, tải, giao diện, hiệu năng | CHƯA CHẠY | Chờ người vận hành và release candidate. |
| Gemini thật | CHƯA CHẠY | Bước 5 kiểm thử mock. Key đã từng xuất hiện trong hội thoại phải được thu hồi và cấp mới trước staging. |

## Phạm vi commit đề xuất

Commit giao diện gồm app/{ai_explanations,database,web}.py, app/static/css/soc-shell.css, app/static/js/soc-shell.js, app/templates/{ai_evaluation,ai_training,base,documents,ai_detection,gemini_intelligence,settings,threat_logs}.html, app/templates/layouts/{_sidebar,_topbar}.html và app/templates/components/_model_nav.html. Bốn route GET mới có admin_required. Phần xác minh gồm tools/verify_step5_browser.py, docs/STEP5_VALIDATION_REPORT.md và báo cáo này. Kiểm duyệt riêng hai thư mục ảnh step5, audit dataset và các bằng chứng cũ chưa track. Không gom toàn bộ docs vào commit. Giữ nguyên bản gốc cục bộ.

Khi đã duyệt đúng danh sách, tạo commit local, kiểm tra `git diff --cached --name-status` trước khi commit. Tạo gói từ **SHA mới chứa Bước 4**, ghi SHA vào biên bản. HEAD nêu trên thiếu thay đổi working tree. Ví dụ từ PowerShell sau khi có commit:

```powershell
git archive -o ../canhgacso-candidate.tar HEAD
Get-FileHash ../canhgacso-candidate.tar
scp ../canhgacso-candidate.tar deploy@180.93.127.208:~/canhgacso-candidate.tar
```

Archive chứa cả bằng chứng đã track. Chỉ chuyển sau khi đã duyệt các file lịch sử, phục vụ nghiệm thu riêng tư. Bằng chứng không phải tài nguyên công khai của Nginx.

## 1. Kiểm kê trên Ubuntu, chỉ đọc

```bash
nproc
uptime
free -h
df -h /srv /home
df -i /srv
du -sh /home/deploy/apps/canhgacso/{.venv,instance,artifacts,data,docs}
sudo ss -ltnp '( sport = :8000 or sport = :8001 or sport = :8443 )'
systemctl show canhgacso.service -p ActiveState -p MemoryCurrent -p MemoryPeak
sudo nginx -t
```

Chỉ tiếp tục nếu 8001/8443 trống, có chỗ cho release, venv, bằng chứng, bản sao lưu và RAM dự phòng ngoài tải đỉnh production. Unit mẫu cho phép tới 768 MiB; pytest chạy ngoài unit cũng cần RAM. Nếu thiếu tài nguyên hãy dùng máy staging khác. Ghi số đo trước và sau thử vào biên bản.

## 2. Dựng staging riêng sau khi duyệt gói

Chạy trong cùng phiên Bash, bắt đầu từ tài khoản deploy. Lệnh dừng nếu thư mục release đã tồn tại. Thay SHA gói bằng digest đo ở Windows. Dùng tài khoản Linux riêng; không thêm vào nhóm deploy.

```bash
set -eu
S=/srv/canhgacso-staging
P=/home/deploy/apps/canhgacso
read -rp 'SHA256 archive đã duyệt: ' release_hash
printf '%s  %s\n' "$release_hash" "$HOME/canhgacso-candidate.tar" | sha256sum -c -
test ! -e "$S"
id cgs-stage >/dev/null 2>&1 || sudo useradd --system --user-group --home-dir "$S" --shell /usr/sbin/nologin cgs-stage
sudo install -d -m 0750 -o cgs-stage -g cgs-stage "$S"
sudo -u cgs-stage tar --no-same-owner -xf - -C "$S" < "$HOME/canhgacso-candidate.tar"
```

Với quyền 0750 mặc định, thực hiện khối tiếp theo trong shell quản trị `sudo -i`, bằng đường dẫn tuyệt đối:

```bash
set -eu
S=/srv/canhgacso-staging
P=/home/deploy/apps/canhgacso
cd "$S"
install -d -o cgs-stage -g cgs-stage -m 0700 instance
install -d artifacts data
for f in artifacts/model.joblib data/paths_synthetic.csv; do
  test ! -e "$S/$f"
  install -o root -g cgs-stage -m 0440 "$P/$f" "$S/$f"
done
sha256sum -c <<'HASHES'
4d7324aa302ecb3d1b731561210a0041e4aef3f740cc68d9187097a80e5a6322  artifacts/model.joblib
2a2f427ddf77c27815839a29ec9fbf0448feeb7ad1b4a9675cff56e0166182d0  data/paths_synthetic.csv
HASHES
sudo -u cgs-stage python3.12 -m venv .venv
sudo -u cgs-stage .venv/bin/pip install -r requirements.txt 'scikit-learn==1.9.1'
sudo -u cgs-stage .venv/bin/pip check
for f in deploy/ubuntu/*.sh; do bash -n "$f"; done
sudo -u cgs-stage .venv/bin/python -m pytest -q -rs
sudo -u cgs-stage .venv/bin/python tools/manage_credentials.py --role admin
```

Sử dụng mật khẩu staging riêng và hoàn tất enrollment MFA khi đăng nhập. Trong kết quả pytest ghi đủ PASS/FAIL/ERROR/SKIP và tên ca symlink. Kiểm tra quyền truy cập thực tế của cgs-stage đối với thư mục instance/env production trước khi chạy dịch vụ; dừng nếu tài khoản này đọc được bí mật production.

## 3. Unit và cấu hình staging

Trong shell root ở thư mục staging, các đường dẫn đích phải còn trống. Unit sử dụng factory app:create_app(), một worker và bốn thread. Khởi tạo SQLite/sidecar từ instance riêng.

```bash
set -eu
cd /srv/canhgacso-staging
E=/etc/canhgacso-staging/service.env
U=/etc/systemd/system/canhgacso-staging.service
test ! -e "$E" && test ! -e "$U" || exit 1
install -d -m 0700 /etc/canhgacso-staging
umask 077
sed -e '/^SECRET_KEY=$/d' \
    -e 's@https://canhgacso.fun@https://staging.canhgacso.fun:8443@' \
    -e 's/^AI_EXPLANATION_HOURLY_LIMIT=.*/AI_EXPLANATION_HOURLY_LIMIT=3/' deploy/ubuntu/env.example > "$E"
printf 'SECRET_KEY=' >> "$E"
openssl rand -hex 32 >> "$E"
sed -e 's@/home/deploy/apps/canhgacso@/srv/canhgacso-staging@g' \
    -e 's@/etc/canhgacso/canhgacso.env@/etc/canhgacso-staging/service.env@' \
    -e 's/^User=deploy$/User=cgs-stage/' -e 's/^Group=deploy$/Group=cgs-stage/' \
    -e 's/127.0.0.1:8000/127.0.0.1:8001/' deploy/ubuntu/canhgacso.service > "$U"
chmod 0644 "$U"
systemd-analyze verify "$U"
systemctl daemon-reload
systemctl start canhgacso-staging.service
systemctl is-active canhgacso-staging.service
curl -fsS http://127.0.0.1:8001/health
```

## 4. TLS staging qua SSH tunnel

Đề xuất staging.canhgacso.fun. Có thể nghiệm thu riêng ngay trên loopback bằng Nginx chạy độc lập và certificate staging được máy thử tin cậy. Cách này không cần sửa DNS công khai, reload Nginx production hay mở firewall. Ví dụ trong shell root; dùng cert/key riêng có SAN staging.canhgacso.fun do CA thử nghiệm cấp, cài tại /etc/canhgacso-staging/tls.{crt,key}. Key mode 0600. Cần chain đầy đủ. Chỉ tiếp tục khi certificate đã sẵn sàng.

```bash
set -eu
D=/etc/canhgacso-staging
test -s "$D/tls.crt" && test -s "$D/tls.key"
test ! -e "$D/nginx.conf"
cat > "$D/nginx.conf" <<'NGINX'
pid /run/canhgacso-staging-nginx.pid;
error_log /var/log/nginx/canhgacso-staging-error.log warn;
events {}
http {
  access_log off;
  server {
    listen 127.0.0.1:8443 ssl;
    server_name staging.canhgacso.fun;
    ssl_certificate /etc/canhgacso-staging/tls.crt;
    ssl_certificate_key /etc/canhgacso-staging/tls.key;
    ssl_protocols TLSv1.2 TLSv1.3;
    client_max_body_size 64k;
    location / {
      proxy_set_header Host staging.canhgacso.fun:8443;
      proxy_set_header X-Forwarded-For $remote_addr;
      proxy_set_header X-Forwarded-Proto $scheme;
      proxy_pass http://127.0.0.1:8001;
    }
  }
}
NGINX
nginx -t -c "$D/nginx.conf"
nginx -c "$D/nginx.conf"
```

Trên máy thử, ánh xạ staging.canhgacso.fun tới 127.0.0.1 trong hosts cục bộ, mở `ssh -N -L 127.0.0.1:8443:127.0.0.1:8443 deploy@180.93.127.208`. Dùng CA staging tin cậy để mở https://staging.canhgacso.fun:8443. Kiểm tra certificate/hostname và cookie phiên qua DevTools sau login (Secure, HttpOnly, SameSite=Lax); không xuất cookie hay mã MFA vào evidence. Để chuyển sang domain công khai cần xác nhận riêng cho DNS, ACL và certificate.

## 5. Gemini và nghiệm thu ứng dụng

Chạy trong shell root tương tác ở /srv/canhgacso-staging:

```bash
sudo -u cgs-stage .venv/bin/python tools/verify_gemini_live.py --native --prompt-key --choose-model
```

Nhập key mới ở prompt ẩn, chọn model văn bản từ discovery. Giữ report.json có probe và pipeline; discovery riêng chưa đủ để đạt. Nếu cả hai thành công, dùng sudoedit /etc/canhgacso-staging/service.env điền AI_EXPLANATION_PROVIDER=gemini-native, AI_EXPLANATION_MODEL đúng ID vừa thử và AI_EXPLANATION_API_KEY. Không bật shell tracing. Chỉ restart canhgacso-staging.service, bật giải thích trong Settings Admin. Kiểm tra trạng thái Local AI và Gemini riêng. Mock Bước 5 đã kiểm tra cache, quota, worker và timeout; cần ghi nhận Event ID, thời gian xử lý nền và trạng thái thực trên staging.

Đăng nhập bằng Admin+MFA và User staging. Đối chiếu quyền, tải tệp công khai và hạn chế, nhật ký HTTP, nguồn quyết định và điểm LR. Đối chiếu các ca IPS với fixture vô hại của bộ pytest. Xem Overview, Logs, AI Detection, Gemini và Settings ở 1440/768/390px. Đo curl time_total qua TLS, lặp với tải thấp, ghi số mẫu, trung vị và đỉnh; lấy MemoryCurrent, MemoryPeak và CPUUsageNSec của unit staging. Ghi rõ SKIP nếu thiếu CA, key, model, quyền hoặc tài nguyên. Các ca chưa thực hiện giữ trạng thái CHƯA CHẠY.

Kết quả nghiên cứu chính dùng strict holdout 20261118T094256Z_8c5825 (1.501 mẫu, 0 khóa giao); hai split lịch sử 20261116T153255Z_aba50a và 20261116T153450Z_e5b13b có 15 khóa canonical giao nhau mỗi split. Bảng số liệu và giới hạn tổng quát hóa ở báo cáo Bước 5.

## 6. Điều kiện phát hành và rollback

Chưa duyệt production. Trước cửa sổ cập nhật cần release SHA bất biến, checksum artifact, log Ubuntu, kiểm tra TLS và biên bản người vận hành. Giữ release cũ và venv cũ. Backup nhất quán từng SQLite đang mở bằng SQLite Online Backup, chạy integrity_check trên bản sao; với thay đổi nhiều DB phối hợp, đặt ứng dụng vào cửa sổ tạm dừng ghi đã duyệt để có mốc phục hồi đồng nhất. Sao lưu đầy đủ instance (hash, khóa MFA và các bí mật phiên), env, model, dataset, systemd unit, Nginx, tài liệu hạn chế và quyền sở hữu sang kho mã hóa giới hạn quyền. Thử restore trong môi trường cô lập trước chuyển phiên bản.

Nếu staging lỗi, dừng đúng service staging và dùng nginx -s quit -c /etc/canhgacso-staging/nginx.conf cho master thử nghiệm. Giữ bằng chứng. Sau này nếu phát hành production đã được duyệt mà health/RBAC/IPS lỗi, chuyển về release và venv cũ trong cửa sổ vận hành, kiểm tra schema tương thích trước khi phục vụ. Chỉ phục hồi DB khi có quyết định riêng về các sự kiện mới kể từ lúc backup. Xác nhận lại HTTPS, đăng nhập/MFA, health và Event ID sau rollback.
