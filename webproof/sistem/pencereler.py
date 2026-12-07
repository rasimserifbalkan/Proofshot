"""Top-level windows by title (Win32), for the video recorder.

Why not frames: Windows Graphics Capture sends a frame only when the window content changes, so a still page gives
no frames either; "no frame for a second" is not "minimised" (measured 2026-09-30: a false pause at 2.7 s on a still
Wikipedia page). The window state itself is asked instead. A window covered by another one still counts as shown:
capture keeps getting its content (D4v-2).
"""

import ctypes
from ctypes import wintypes

_u32 = ctypes.WinDLL("user32", use_last_error=True)
_ENUM = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
_u32.EnumWindows.argtypes = [_ENUM, wintypes.LPARAM]
_u32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
_u32.IsWindowVisible.argtypes = [wintypes.HWND]
_u32.IsIconic.argtypes = [wintypes.HWND]
_u32.IsWindow.argtypes = [wintypes.HWND]


def bul(baslik_parcasi):
    """Handle of the first visible top-level window whose title contains `baslik_parcasi`, or None."""
    bulunan = []

    def geri(hwnd, _):
        tampon = ctypes.create_unicode_buffer(512)
        _u32.GetWindowTextW(hwnd, tampon, 512)
        if baslik_parcasi in tampon.value and _u32.IsWindowVisible(hwnd):
            bulunan.append(hwnd)
            return False
        return True

    _u32.EnumWindows(_ENUM(geri), 0)
    return bulunan[0] if bulunan else None


def gosteriliyor(hwnd):
    """True while the window exists, is visible and not minimised."""
    return bool(_u32.IsWindow(hwnd) and _u32.IsWindowVisible(hwnd) and not _u32.IsIconic(hwnd))
