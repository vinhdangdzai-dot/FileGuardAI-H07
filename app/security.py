"""Path access boundary. AI scores never grant filesystem access.

On POSIX, directory fds and O_NOFOLLOW protect per-component opening. Windows
also verifies the normalized final path of the actual opened handle before
streaming, closing the check/open junction-swap gap. Trusted repository ACLs
remain required: this is not isolation against an OS-level adversary.
"""
from __future__ import annotations

import os
import re
import stat
from pathlib import Path


class RejectedPath(ValueError):
    """The requested path violates the file repository policy."""

    def __init__(self, message, *, alert_code=None):
        super().__init__(message)
        self.alert_code = alert_code


_WINDOWS_RESERVED = re.compile(
    r"^(?:CON|PRN|AUX|NUL|CONIN\$|CONOUT\$|COM[1-9¹²³]|LPT[1-9¹²³])(?:\..*)?$", re.IGNORECASE
)
_WINDOWS_DRIVE = re.compile(r"^[A-Za-z]:")
# Reserved URL escapes after Flask's single transport decode. %25 is reserved
# too, so nested encodings are rejected in constant passes, never unwrapped.
_RESIDUAL_STRUCTURE = re.compile(r"%(?:25|2e|2f|5c|00|3a)", re.IGNORECASE)


def _link_or_reparse(metadata):
    return (stat.S_ISLNK(metadata.st_mode)
            or bool(getattr(metadata, 'st_file_attributes', 0)
                    & getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 0x400)))


def validate_relative_path(raw: str) -> tuple[str, ...]:
    """Validate a framework-decoded path exactly once; do not URL-decode again."""
    if not isinstance(raw, str) or not raw or len(raw) > 4096:
        raise RejectedPath("Đường dẫn trống hoặc quá dài",
                           alert_code="PT-007" if isinstance(raw, str) and raw else None)
    if _RESIDUAL_STRUCTURE.search(raw):
        raise RejectedPath("Đường dẫn chứa mã hóa cấu trúc URL còn sót lại")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in raw):
        raise RejectedPath("Đường dẫn chứa ký tự điều khiển")
    if "\x00" in raw or "\\" in raw or _WINDOWS_DRIVE.match(raw) or raw.startswith("/"):
        raise RejectedPath("Đường dẫn tuyệt đối hoặc ký tự phân cách không hợp lệ",
                           alert_code="PT-003" if _WINDOWS_DRIVE.match(raw) or raw.startswith("/") else "PT-006")
    if any(ch in raw for ch in ':*?"<>|'):
        raise RejectedPath("Tên tệp chứa ký tự không hợp lệ")
    parts = tuple(raw.split("/"))
    if any(
        p in {"", ".", ".."}
        or p.endswith(".") or p.endswith(" ")
        or _WINDOWS_RESERVED.fullmatch(p.split('.', 1)[0].rstrip(' '))
        for p in parts
    ):
        raise RejectedPath("Đường dẫn chứa thành phần không hợp lệ",
                           alert_code="PT-001" if ".." in parts else None)
    return parts


def _windows_dos_path(value):
    """Normalize only Win32 extended prefixes; never re-resolve a handle."""
    if value.startswith('\\\\?\\UNC\\'):
        value = '\\\\' + value[8:]
    elif value.startswith('\\\\?\\'):
        value = value[4:]
    return Path(value)


def _windows_opened_path(file):
    """Return the normalized DOS/UNC name of the actual opened kernel handle."""
    import ctypes
    from ctypes import wintypes
    import msvcrt
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    get_path = kernel.GetFinalPathNameByHandleW
    get_path.argtypes = [wintypes.HANDLE, wintypes.LPWSTR, wintypes.DWORD, wintypes.DWORD]
    get_path.restype = wintypes.DWORD
    handle = wintypes.HANDLE(msvcrt.get_osfhandle(file.fileno()))
    needed = get_path(handle, None, 0, 0)
    if not 0 < needed <= 32768:
        raise RejectedPath('Không xác minh được đường dẫn của handle')
    buffer = ctypes.create_unicode_buffer(needed + 1)
    written = get_path(handle, buffer, len(buffer), 0)
    if not written or written >= len(buffer):
        raise RejectedPath('Không xác minh được đường dẫn của handle')
    return _windows_dos_path(buffer.value)


def safe_path(base: Path, raw: str) -> Path:
    """Resolve links, compare path components, reject any symlink in path."""
    parts = validate_relative_path(raw)
    base = Path(base).resolve(strict=True)
    if not base.is_dir():
        raise RejectedPath("Thư mục lưu trữ không hợp lệ")
    candidate = base.joinpath(*parts)
    current = base
    for name in parts:
        current = current / name
        try:
            metadata = current.lstat()
        except FileNotFoundError:
            continue
        if _link_or_reparse(metadata):
            raise RejectedPath("Không cho phép symlink hoặc reparse point")
    target = candidate.resolve(strict=False)
    if not target.is_relative_to(base):
        raise RejectedPath("Truy cập ngoài thư mục cho phép")
    return target


def open_authorized(base: Path, raw: str):
    """Return an open *regular file*; caller must close after streaming.

    Windows checks the actual opened handle, not a fresh resolution of the
    request string. Repository ACLs are still required.
    """
    base = Path(base).resolve(strict=True)
    path = safe_path(base, raw)
    parts = validate_relative_path(raw)
    if os.name == 'posix' and hasattr(os, 'O_NOFOLLOW'):
        dflags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
        base_fd = os.open(str(Path(base).resolve(strict=True)), dflags)
        current_fd = base_fd
        try:
            for name in parts[:-1]:
                next_fd = os.open(name, dflags, dir_fd=current_fd)
                if current_fd != base_fd:
                    os.close(current_fd)
                current_fd = next_fd
            flags = os.O_RDONLY | os.O_NOFOLLOW | getattr(os, 'O_NONBLOCK', 0)
            file_fd = os.open(parts[-1], flags, dir_fd=current_fd)
            if not stat.S_ISREG(os.fstat(file_fd).st_mode):
                os.close(file_fd)
                raise RejectedPath("Chỉ được phép tải tệp thông thường")
            return os.fdopen(file_fd, 'rb')
        except OSError as exc:
            if exc.errno in {getattr(__import__('errno'), 'ELOOP'), getattr(__import__('errno'), 'ENOTDIR')}:
                raise RejectedPath("Liên kết hoặc thư mục không hợp lệ") from exc
            raise
        finally:
            if current_fd != base_fd:
                os.close(current_fd)
            os.close(base_fd)
    if path.is_dir():
        raise RejectedPath("Chỉ được phép tải tệp thông thường")
    try:
        f = open(path, 'rb')
    except IsADirectoryError as exc:
        raise RejectedPath("Chỉ được phép tải tệp thông thường") from exc
    try:
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
            raise RejectedPath("Chỉ được phép tải tệp thông thường")
        if os.name == 'nt':
            final = _windows_opened_path(f)
            if not final.is_relative_to(_windows_dos_path(str(base))):
                raise RejectedPath('Handle trỏ ngoài thư mục cho phép')
    except Exception as exc:
        f.close()
        if isinstance(exc, RejectedPath):
            raise
        raise RejectedPath('Không xác minh được tệp đã mở') from exc
    return f


def list_allowed_files(base: Path) -> list[str]:
    """Bounded walk, rejecting links/reparse points BEFORE descending.

    Path.rglob can visit Windows junctions before individual files are checked.
    Never enumerate an outside target, even when no file would be authorized.
    """
    root = Path(base).resolve(strict=True)
    result = []
    pending = [root]
    inspected = 0
    while pending and inspected < 10000 and len(result) < 200:
        directory = pending.pop()
        try:
            with os.scandir(directory) as entries:
                for entry in entries:
                    inspected += 1
                    if inspected > 10000 or len(result) >= 200:
                        break
                    try:
                        metadata = entry.stat(follow_symlinks=False)
                        if _link_or_reparse(metadata):
                            continue
                        p = Path(entry.path)
                        rel = p.relative_to(root).as_posix()
                        safe_path(root, rel)
                        if stat.S_ISDIR(metadata.st_mode):
                            pending.append(p)
                        elif stat.S_ISREG(metadata.st_mode):
                            result.append(rel)
                    except (RejectedPath, OSError):
                        continue
        except OSError:
            continue
    return sorted(result, key=str.casefold)
