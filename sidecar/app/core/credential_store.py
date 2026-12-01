"""Windows-user API key storage. Only DPAPI ciphertext is written to disk."""
import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import tempfile

GEMINI_KEYS = tuple(f"gemini-{slot}" for slot in range(1, 6))
YOUTUBE_KEY = "youtube"
TYPECAST_KEY = "typecast"
CRYPTPROTECT_UI_FORBIDDEN = 0x1


class DataBlob(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("data", ctypes.c_void_p)]


def dpapi(data, decrypt=False):
    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    function = crypt32.CryptUnprotectData if decrypt else crypt32.CryptProtectData
    blob_pointer = ctypes.POINTER(DataBlob)
    function.argtypes = [blob_pointer, ctypes.c_void_p, blob_pointer, ctypes.c_void_p,
                         ctypes.c_void_p, wintypes.DWORD, blob_pointer]
    function.restype = wintypes.BOOL
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    kernel32.LocalFree.restype = ctypes.c_void_p
    buffer = ctypes.create_string_buffer(data)
    source = DataBlob(len(data), ctypes.addressof(buffer))
    result = DataBlob()
    try:
        if not function(ctypes.byref(source), None, None, None, None,
                        CRYPTPROTECT_UI_FORBIDDEN, ctypes.byref(result)):
            raise ctypes.WinError(ctypes.get_last_error())
        return ctypes.string_at(result.data, result.size)
    finally:
        if result.data:
            if decrypt:
                ctypes.memset(result.data, 0, result.size)
            kernel32.LocalFree(result.data)
        ctypes.memset(ctypes.addressof(buffer), 0, len(buffer))


class ApiKeyStore:
    def __init__(self):
        local = os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local"
        directory = os.environ.get("ISOM_CREDENTIALS_DIR") or Path(local) / "Isom Studio" / "Credentials"
        self.directory = Path(directory)

    @property
    def available(self):
        return os.name == "nt"

    def path(self, name):
        if name not in (*GEMINI_KEYS, YOUTUBE_KEY, TYPECAST_KEY):
            raise ValueError("지원하지 않는 API 키 설정입니다.")
        return self.directory / (name + ".dpapi")

    def load(self, name):
        if not self.available:
            return ""
        try:
            return dpapi(self.path(name).read_bytes(), decrypt=True).decode("utf-8")
        except (OSError, UnicodeError):
            return ""

    def save(self, name, key):
        if not self.available:
            return
        target = self.path(name)
        temporary = None
        try:
            if not key:
                target.unlink(missing_ok=True)
                return
            encrypted = dpapi(key.encode("utf-8"))
            target.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(mode="wb", dir=target.parent, delete=False) as output:
                temporary = Path(output.name)
                output.write(encrypted)
                output.flush()
                os.fsync(output.fileno())
            temporary.replace(target)
        except OSError:
            raise ValueError("Windows에 API 키 변경을 저장하지 못했습니다. 잠시 뒤 다시 시도하세요.") from None
        finally:
            if temporary:
                try:
                    temporary.unlink(missing_ok=True)
                except OSError:
                    pass
