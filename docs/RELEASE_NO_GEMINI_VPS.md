# Phát hành CANH GÁC SỐ từ `h07/ui-redesign-no-gemini`

Runbook dành cho người vận hành Ubuntu 24.04. Giai đoạn staging dùng cổng loopback 8001 và dữ liệu riêng. Chỉ chạy khối chuyển production sau khi staging được duyệt. Các khối trên VPS dùng cùng một phiên Bash root để giữ biến và hàm.

## 1. Kiểm kê và sao lưu trên VPS

Mở phiên SSH hiện có từ máy quản trị.
```bash
ssh deploy@180.93.127.208
sudo -i
```

Điền SHA 40 ký tự được cung cấp trong biên bản phát hành. Nếu bất kỳ kiểm tra nào thất bại, dừng tại bước đó.
```bash
set -Eeuo pipefail
umask 077
APP=/home/deploy/apps/canhgacso
ENV=/etc/canhgacso/canhgacso.env
UNIT=canhgacso
BRANCH=h07/ui-redesign-no-gemini
EXPECTED_OLD=6c4edf0bee3c6baa9bf27b942965c4a133dcd93d
RELEASE_SHA=DIEN_SHA_40_KY_TU_TU_BIEN_BAN
DB="$APP/instance/events.sqlite3"
MODEL_SHA=4d7324aa302ecb3d1b731561210a0041e4aef3f740cc68d9187097a80e5a6322
DATA_SHA=2a2f427ddf77c27815839a29ec9fbf0448feeb7ad1b4a9675cff56e0166182d0
[[ $RELEASE_SHA =~ ^[0-9a-f]{40}$ ]]
g() { sudo -u deploy git -C "$APP" "$@"; }
[[ $(g rev-parse HEAD) == "$EXPECTED_OLD" ]]
[[ -z $(g status --porcelain --untracked-files=no) ]]
[[ -f $DB && -f $ENV && -r $APP/instance/admin_password.hash ]]
systemctl is-active --quiet "$UNIT"
systemctl is-active --quiet nginx
df -h "$APP" /var/backups
free -h
curl -fsS --max-time 15 https://canhgacso.fun/health
printf '%s  %s\n' "$MODEL_SHA" "$APP/artifacts/model.joblib" "$DATA_SHA" "$APP/data/paths_synthetic.csv" | sha256sum --check --strict

snapshot() {
  local target=$1 item
  [[ ! -e $target ]]
  install -d -m 0700 "$target"
  sqlite3 -readonly "$DB" '.timeout 10000' ".backup '$target/events.sqlite3'"
  [[ $(sqlite3 -readonly "$target/events.sqlite3" 'PRAGMA quick_check;') == ok ]]
  if [[ -f "$APP/instance/ai_explanations.sqlite3" ]]; then
    sqlite3 -readonly "$APP/instance/ai_explanations.sqlite3" '.timeout 10000' ".backup '$target/ai_explanations.sqlite3'"
    [[ $(sqlite3 -readonly "$target/ai_explanations.sqlite3" 'PRAGMA quick_check;') == ok ]]
  fi
  for item in admin_password.hash auditor_password.hash mfa_keys.json; do
    if [[ -f "$APP/instance/$item" ]]; then cp -a "$APP/instance/$item" "$target/$item"; fi
  done
  cp -a "$ENV" "$target/canhgacso.env"
  g rev-parse HEAD > "$target/previous_commit.txt"
  g symbolic-ref -q --short HEAD > "$target/previous_branch.txt" || true
  systemctl cat "$UNIT" > "$target/canhgacso.service.txt"
  (cd "$target"; sha256sum events.sqlite3 canhgacso.env > SHA256SUMS)
}

STAGE_BACKUP="/var/backups/canhgacso/staging-$(date -u +%Y%m%dT%H%M%SZ)"
snapshot "$STAGE_BACKUP"
g fetch --no-tags origin "refs/heads/$BRANCH:refs/remotes/origin/$BRANCH"
[[ $(g rev-parse "refs/remotes/origin/$BRANCH") == "$RELEASE_SHA" ]]
g merge-base --is-ancestor "$EXPECTED_OLD" "$RELEASE_SHA"
```

## 2. Staging cô lập và kiểm tra tương thích SQLite

DB tương thích là một bản sao chỉ dùng để kiểm tra và nằm ngoài kho tệp phục vụ. Staging dùng DB ứng dụng riêng, tài khoản Admin thử nghiệm và cổng loopback. App mới dùng chung schema nghiệp vụ với bản 6c4edf0. Sidecar cũ được giữ riêng vì bản mới không cần chạy chuyển đổi dữ liệu.

```bash
STAGE="/home/deploy/apps/canhgacso-stage-${RELEASE_SHA:0:12}"
[[ ! -e $STAGE ]]
[[ -z $(ss -Hltn 'sport = :8001') ]]
g worktree add --detach "$STAGE" "$RELEASE_SHA"
sudo -u deploy install -d -m 0700 "$STAGE/instance" "$STAGE/artifacts" "$STAGE/data"
install -o deploy -g deploy -m 0600 "$APP/artifacts/model.joblib" "$STAGE/artifacts/model.joblib"
install -o deploy -g deploy -m 0600 "$APP/data/paths_synthetic.csv" "$STAGE/data/paths_synthetic.csv"
printf '%s  %s\n' "$MODEL_SHA" "$STAGE/artifacts/model.joblib" "$DATA_SHA" "$STAGE/data/paths_synthetic.csv" | sha256sum --check --strict
if [[ -f "$STAGE_BACKUP/ai_explanations.sqlite3" ]]; then
  install -o deploy -g deploy -m 0600 "$STAGE_BACKUP/ai_explanations.sqlite3" "$STAGE/instance/legacy-compat.sqlite3"
fi
install -o deploy -g deploy -m 0600 "$STAGE_BACKUP/events.sqlite3" "$STAGE/instance/compat.sqlite3"
sudo -u deploy python3 -m venv "$STAGE/.venv"
sudo -u deploy "$STAGE/.venv/bin/python" -m pip install -r "$STAGE/requirements.txt"
sudo -u deploy sh -c 'cd "$1" && exec .venv/bin/python -' sh "$STAGE" <<'PY'
from contextlib import closing
import hashlib
from pathlib import Path
import sqlite3
from app.database import dashboard_distributions, init_db

db = Path('instance/compat.sqlite3')
sidecar = Path('instance/legacy-compat.sqlite3')
def checksum():
    with closing(sqlite3.connect(db)) as con:
        assert con.execute('PRAGMA quick_check').fetchone() == ('ok',)
        return hashlib.sha256('\n'.join(con.iterdump()).encode()).digest()

before = checksum()
legacy = hashlib.sha256(sidecar.read_bytes()).digest() if sidecar.exists() else None
init_db(db)
dashboard_distributions(db)
assert before == checksum(), 'Schema or rows changed on the copied business DB'
if legacy is not None:
    assert legacy == hashlib.sha256(sidecar.read_bytes()).digest()
print('PASS SQLite copy, schema, rows, dashboard and optional legacy sidecar')
PY
sudo -u deploy sh -c 'cd "$1" && exec .venv/bin/python -m pytest -q -ra' sh "$STAGE"
sudo -u deploy sh -c 'cd "$1" && exec .venv/bin/python tools/manage_credentials.py --role admin' sh "$STAGE"
systemd-run --unit=canhgacso-stage --collect --uid=deploy --gid=deploy --working-directory="$STAGE" \
  --setenv=COOKIE_SECURE=0 --setenv=TRUST_PROXY=0 --setenv=AI_ENFORCEMENT_MODE=monitor \
  "$STAGE/.venv/bin/gunicorn" --worker-class gthread --workers 1 --threads 4 \
  --bind 127.0.0.1:8001 'app:create_app()'
curl -fsS --retry 8 --retry-connrefused --retry-delay 1 http://127.0.0.1:8001/health
```

Từ máy quản trị, mở đường hầm đến staging. Kiểm tra đăng nhập với MFA thử nghiệm, đăng xuất, tải tệp hợp lệ, nhật ký, drawer, CSV, Dashboard, VI/EN và sáng/tối. Dùng các ca IDS/IPS trong pytest trên staging để xác minh quyết định độc lập. Giữ bằng chứng trong thư mục riêng.

```bash
ssh -N -L 127.0.0.1:8001:127.0.0.1:8001 deploy@180.93.127.208
```

Trình duyệt mở `http://127.0.0.1:8001`. Khi hoàn tất, có thể dừng riêng staging bằng `sudo systemctl stop canhgacso-stage`. Bình duyệt khả năng tương thích, quyền truy cập, RAM và dung lượng trước khi tiếp tục. Giữ worktree và backup cho tới khi nghiệm thu kết thúc.

## 3. Chuyển production sau phê duyệt

Chỉ thực hiện trong cửa sổ bảo trì. Bản phát hành hiện tại giữ yêu cầu Python như 6c4edf0. Kiểm tra môi trường hiện hành. Nếu có lệch dependency, dừng để xử lý trên staging bằng môi trường Python riêng trước khi cập nhật production.

```bash
[[ $(g rev-parse HEAD) == "$EXPECTED_OLD" ]]
[[ -z $(g status --porcelain --untracked-files=no) ]]
g diff --quiet "$EXPECTED_OLD" "$RELEASE_SHA" -- requirements.txt
sudo -u deploy "$APP/.venv/bin/python" -m pip check
printf '%s  %s\n' "$MODEL_SHA" "$APP/artifacts/model.joblib" "$DATA_SHA" "$APP/data/paths_synthetic.csv" | sha256sum --check --strict
nginx -t

TMP_ENV=$(mktemp --tmpdir="$(dirname "$ENV")" .canhgacso-release.XXXXXX)
cp -a "$ENV" "$TMP_ENV"
python3 - "$TMP_ENV" <<'PY'
from pathlib import Path
import re
import sys

path = Path(sys.argv[1])
lines = path.read_bytes().splitlines(keepends=True)
key = re.compile(rb'^[ \t]*AI_EXPLANATION_[A-Z0-9_]+[ \t]*=')
for line in lines:
    if key.match(line) and line.rstrip(b'\r\n').endswith(b'\\'):
        raise SystemExit('Multiline legacy setting: inspect locally before continuing')
path.write_bytes(b''.join(line for line in lines if not key.match(line)))
PY
PRE="/var/backups/canhgacso/pre-release-$(date -u +%Y%m%dT%H%M%SZ)"
trap 'rc=$?; systemctl start "$UNIT" || true; exit "$rc"' ERR
systemctl stop "$UNIT"
snapshot "$PRE"
trap - ERR
printf 'Backup directory: %s\n' "$PRE"
g switch --detach "$RELEASE_SHA"
mv -T "$TMP_ENV" "$ENV"
if grep -Eq '^[[:space:]]*AI_EXPLANATION_[A-Z0-9_]+[[:space:]]*=' "$ENV"; then exit 1; fi
systemctl start "$UNIT"
systemctl is-active --quiet "$UNIT"
[[ $(g rev-parse HEAD) == "$RELEASE_SHA" ]]
curl -fsS --retry 8 --retry-connrefused --retry-delay 1 http://127.0.0.1:8000/health
curl -fsS --max-time 15 https://canhgacso.fun/health
curl -fsSI --max-time 15 https://canhgacso.fun/
journalctl -u "$UNIT" -n 60 --no-pager
```

Kiểm tra `model_loaded: true`, `ai_enforcement_mode: monitor`, HTTPS và chứng chỉ đang phục vụ. Đăng nhập Admin bằng MFA hiện có, kiểm tra nhật ký cũ, bảng cảnh báo, Dashboard, bộ lọc ngày và tải một tệp công khai hợp lệ. Đăng xuất và xác minh phiên đã đóng. Dùng kết quả thử IDS/IPS cô lập để nghiệm thu cơ chế bảo vệ. Nếu health, TLS, dữ liệu hoặc quyền truy cập sai lệch, thực hiện rollback mã và cấu hình.

## 4. Rollback mã và cấu hình về 6c4edf0

Mở phiên Bash root mới nếu phiên cập nhật đã thoát. Điền biến `PRE` bằng đường dẫn backup được in ở bước phát hành. Rollback mặc định giữ DB đang phục vụ để bảo toàn nhật ký và thay đổi tài khoản phát sinh. Không áp dụng restore dữ liệu tự động. Nếu cần phục hồi do DB hỏng, giữ cả DB hiện tại lẫn WAL/SHM để điều tra và lập phương án hợp nhất sự kiện mới trước khi duyệt restore.

```bash
set -Eeuo pipefail
umask 077
APP=/home/deploy/apps/canhgacso
ENV=/etc/canhgacso/canhgacso.env
UNIT=canhgacso
DB="$APP/instance/events.sqlite3"
EXPECTED_OLD=6c4edf0bee3c6baa9bf27b942965c4a133dcd93d
PRE=/var/backups/canhgacso/pre-release-DIEN_MOC_BACKUP
g() { sudo -u deploy git -C "$APP" "$@"; }
[[ $(cat "$PRE/previous_commit.txt") == "$EXPECTED_OLD" ]]
(cd "$PRE"; sha256sum --check --strict SHA256SUMS)
systemctl stop "$UNIT"
ROLLBACK_BACKUP="/var/backups/canhgacso/pre-rollback-$(date -u +%Y%m%dT%H%M%SZ)"
[[ ! -e $ROLLBACK_BACKUP ]]
install -d -m 0700 "$ROLLBACK_BACKUP"
sqlite3 -readonly "$DB" '.timeout 10000' ".backup '$ROLLBACK_BACKUP/events.sqlite3'"
[[ $(sqlite3 -readonly "$ROLLBACK_BACKUP/events.sqlite3" 'PRAGMA quick_check;') == ok ]]
cp -a "$ENV" "$ROLLBACK_BACKUP/canhgacso.env"
g rev-parse HEAD > "$ROLLBACK_BACKUP/previous_commit.txt"
[[ -z $(g status --porcelain --untracked-files=no) ]]
g switch --detach "$EXPECTED_OLD"
ROLLBACK_ENV=$(mktemp --tmpdir="$(dirname "$ENV")" .canhgacso-rollback.XXXXXX)
cp -a "$PRE/canhgacso.env" "$ROLLBACK_ENV"
mv -T "$ROLLBACK_ENV" "$ENV"
systemctl start "$UNIT"
systemctl is-active --quiet "$UNIT"
curl -fsS --retry 8 --retry-connrefused --retry-delay 1 http://127.0.0.1:8000/health
curl -fsS --max-time 15 https://canhgacso.fun/health
g rev-parse HEAD
```
