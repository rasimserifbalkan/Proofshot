"""Is this the compiled release, and where is its exe. Same code as CloakPaste sistem/derleme.py (start-up
instructions 8.1: no sys.frozen, no _MEIPASS)."""

import ctypes
from pathlib import Path

_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)


def derlenmis():
    """Nuitka defines __compiled__ in every module it compiles; from source it is absent
    (development: the shared client reports GELISTIRICI, which never exists in the exe)."""
    return "__compiled__" in globals()


def exe_yolu():
    """The running process's own exe, from Windows. Not sys.executable: Nuitka standalone points that at a
    python.exe path inside the dist folder that does not exist (measured by CloakPaste's first trial build)."""
    boy = 32768
    tampon = ctypes.create_unicode_buffer(boy)
    n = _kernel32.GetModuleFileNameW(None, tampon, boy)
    if n == 0 or n >= boy:
        raise ctypes.WinError(ctypes.get_last_error())
    return Path(tampon.value)
