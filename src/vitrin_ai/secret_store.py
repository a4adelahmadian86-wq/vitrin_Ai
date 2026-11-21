from __future__ import annotations

import ctypes
import os
import re
from ctypes import wintypes
from pathlib import Path


class _DataBlob(ctypes.Structure):
    _fields_ = [
        ("cbData", wintypes.DWORD),
        ("pbData", ctypes.POINTER(ctypes.c_byte)),
    ]


class SecretStoreError(RuntimeError):
    pass


class WindowsSecretStore:
    """Encrypt small secrets for the current Windows user using DPAPI."""

    def __init__(self, directory: Path | None = None):
        if os.name != "nt":
            raise SecretStoreError("ذخیره امن کلید فقط در نسخه ویندوز فعال است.")
        root = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        self.directory = directory or (Path(root) / "VitrinAI" / "secrets")
        self.directory.mkdir(parents=True, exist_ok=True)
        self._crypt32 = ctypes.WinDLL("Crypt32.dll", use_last_error=True)
        self._kernel32 = ctypes.WinDLL("Kernel32.dll", use_last_error=True)
        self._crypt32.CryptProtectData.argtypes = [
            ctypes.POINTER(_DataBlob), wintypes.LPCWSTR, ctypes.POINTER(_DataBlob),
            wintypes.LPVOID, wintypes.LPVOID, wintypes.DWORD, ctypes.POINTER(_DataBlob),
        ]
        self._crypt32.CryptProtectData.restype = wintypes.BOOL
        self._crypt32.CryptUnprotectData.argtypes = [
            ctypes.POINTER(_DataBlob), ctypes.POINTER(wintypes.LPWSTR),
            ctypes.POINTER(_DataBlob), wintypes.LPVOID, wintypes.LPVOID,
            wintypes.DWORD, ctypes.POINTER(_DataBlob),
        ]
        self._crypt32.CryptUnprotectData.restype = wintypes.BOOL
        self._kernel32.LocalFree.argtypes = [ctypes.c_void_p]
        self._kernel32.LocalFree.restype = ctypes.c_void_p

    def _path(self, name: str) -> Path:
        if not re.fullmatch(r"[a-zA-Z0-9_-]{1,48}", name):
            raise SecretStoreError("شناسه کلید نامعتبر است.")
        return self.directory / f"{name}.dpapi"

    @staticmethod
    def _blob(data: bytes):
        buffer = ctypes.create_string_buffer(data)
        blob = _DataBlob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_byte)))
        return blob, buffer

    def _protect(self, data: bytes) -> bytes:
        source, keepalive = self._blob(data)
        target = _DataBlob()
        ok = self._crypt32.CryptProtectData(
            ctypes.byref(source), "Vitrin local secret", None, None, None,
            0x1, ctypes.byref(target),
        )
        if not ok:
            raise SecretStoreError(f"رمزگذاری کلید ناموفق بود (Windows error {ctypes.get_last_error()}).")
        try:
            return ctypes.string_at(target.pbData, target.cbData)
        finally:
            self._kernel32.LocalFree(ctypes.cast(target.pbData, ctypes.c_void_p))

    def _unprotect(self, data: bytes) -> bytes:
        source, keepalive = self._blob(data)
        target = _DataBlob()
        ok = self._crypt32.CryptUnprotectData(
            ctypes.byref(source), None, None, None, None, 0x1, ctypes.byref(target)
        )
        if not ok:
            raise SecretStoreError(f"بازیابی کلید ناموفق بود (Windows error {ctypes.get_last_error()}).")
        try:
            return ctypes.string_at(target.pbData, target.cbData)
        finally:
            self._kernel32.LocalFree(target.pbData)

    def set(self, name: str, value: str) -> None:
        if not value or not value.strip():
            raise SecretStoreError("کلید خالی قابل ذخیره نیست.")
        encrypted = self._protect(value.strip().encode("utf-8"))
        path = self._path(name)
        temporary = path.with_suffix(".tmp")
        temporary.write_bytes(encrypted)
        os.replace(temporary, path)

    def get(self, name: str) -> str | None:
        path = self._path(name)
        if not path.is_file():
            return None
        try:
            return self._unprotect(path.read_bytes()).decode("utf-8")
        except (OSError, UnicodeError) as exc:
            raise SecretStoreError("خواندن کلید رمزگذاری‌شده ناموفق بود.") from exc

    def delete(self, name: str) -> None:
        path = self._path(name)
        try:
            path.unlink(missing_ok=True)
        except OSError as exc:
            raise SecretStoreError("حذف کلید ذخیره‌شده ناموفق بود.") from exc
