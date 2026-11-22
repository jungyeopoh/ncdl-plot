"""F-024: put the figure on the Windows clipboard in the formats PowerPoint pastes reliably.

Qt's own clipboard path offered DIB plus custom "image/png" / "image/svg+xml" formats; PowerPoint pasted nothing
(PI, 2026-11-22). Here the clipboard gets, through the Win32 API:
  CF_ENHMETAFILE  an EMF holding the 600 dpi picture at its physical size (PowerPoint keeps the mm size)
  "PNG"           the PNG itself (registered format name Office reads)
  CF_DIB          the same picture as a 24-bit bitmap, white background
"""
from __future__ import annotations

import ctypes
import io
import sys
from ctypes import wintypes

CF_DIB = 8
CF_ENHMETAFILE = 14
GMEM_MOVEABLE = 0x0002
DIB_RGB_COLORS = 0
SRCCOPY = 0x00CC0020
HORZSIZE, VERTSIZE, HORZRES, VERTRES = 4, 6, 8, 10


def _api():
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
    H, P = wintypes.HANDLE, ctypes.c_void_p
    user32.OpenClipboard.argtypes, user32.OpenClipboard.restype = [wintypes.HWND], wintypes.BOOL
    user32.CloseClipboard.restype = wintypes.BOOL
    user32.EmptyClipboard.restype = wintypes.BOOL
    user32.SetClipboardData.argtypes, user32.SetClipboardData.restype = [wintypes.UINT, H], H
    user32.RegisterClipboardFormatW.argtypes, user32.RegisterClipboardFormatW.restype = [wintypes.LPCWSTR], wintypes.UINT
    user32.EnumClipboardFormats.argtypes, user32.EnumClipboardFormats.restype = [wintypes.UINT], wintypes.UINT
    user32.GetClipboardFormatNameW.argtypes = [wintypes.UINT, wintypes.LPWSTR, ctypes.c_int]
    user32.GetDC.argtypes, user32.GetDC.restype = [wintypes.HWND], wintypes.HDC
    user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
    kernel32.GlobalAlloc.argtypes, kernel32.GlobalAlloc.restype = [wintypes.UINT, ctypes.c_size_t], H
    kernel32.GlobalLock.argtypes, kernel32.GlobalLock.restype = [H], P
    kernel32.GlobalUnlock.argtypes = [H]
    gdi32.CreateEnhMetaFileW.argtypes = [wintypes.HDC, wintypes.LPCWSTR, ctypes.POINTER(wintypes.RECT), wintypes.LPCWSTR]
    gdi32.CreateEnhMetaFileW.restype = wintypes.HDC
    gdi32.CloseEnhMetaFile.argtypes, gdi32.CloseEnhMetaFile.restype = [wintypes.HDC], H
    gdi32.GetDeviceCaps.argtypes, gdi32.GetDeviceCaps.restype = [wintypes.HDC, ctypes.c_int], ctypes.c_int
    gdi32.StretchDIBits.argtypes = [wintypes.HDC] + [ctypes.c_int] * 8 + [P, P, wintypes.UINT, wintypes.DWORD]
    gdi32.StretchDIBits.restype = ctypes.c_int
    return user32, kernel32, gdi32


def _global(kernel32, data: bytes):
    h = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(data))
    if not h:
        raise OSError("GlobalAlloc failed")
    p = kernel32.GlobalLock(h)
    ctypes.memmove(p, data, len(data))
    kernel32.GlobalUnlock(h)
    return h


def _dib(png: bytes, dpi: float) -> tuple[bytes, int, int]:
    from PIL import Image
    im = Image.open(io.BytesIO(png)).convert("RGB")      # white background, no alpha (PowerPoint shows alpha black)
    buf = io.BytesIO()
    im.save(buf, "BMP", dpi=(dpi, dpi))
    return buf.getvalue()[14:], im.width, im.height       # drop BITMAPFILEHEADER -> packed DIB


def _emf(gdi32, user32, dib: bytes, w_px: int, h_px: int, size_mm: tuple[float, float]):
    screen = user32.GetDC(None)
    try:
        px_mm_x = gdi32.GetDeviceCaps(screen, HORZRES) / gdi32.GetDeviceCaps(screen, HORZSIZE)
        px_mm_y = gdi32.GetDeviceCaps(screen, VERTRES) / gdi32.GetDeviceCaps(screen, VERTSIZE)
    finally:
        user32.ReleaseDC(None, screen)
    rect = wintypes.RECT(0, 0, round(size_mm[0] * 100), round(size_mm[1] * 100))   # 0.01 mm
    hdc = gdi32.CreateEnhMetaFileW(None, None, ctypes.byref(rect), "NCDL Plot\0figure\0\0")
    if not hdc:
        raise OSError("CreateEnhMetaFile failed")
    header_size = int.from_bytes(dib[:4], "little")
    bits = ctypes.create_string_buffer(dib[header_size:])
    bmi = ctypes.create_string_buffer(dib[:header_size])
    gdi32.StretchDIBits(hdc, 0, 0, round(size_mm[0] * px_mm_x), round(size_mm[1] * px_mm_y),
                        0, 0, w_px, h_px, bits, bmi, DIB_RGB_COLORS, SRCCOPY)
    return gdi32.CloseEnhMetaFile(hdc)


def copy_figure(png: bytes, dpi: float, size_mm: tuple[float, float]) -> list[str]:
    """Returns the clipboard formats written (for the status line and the build self-test)."""
    if sys.platform != "win32":
        raise OSError("Windows only")
    user32, kernel32, gdi32 = _api()
    dib, w, h = _dib(png, dpi)
    written = []
    if not user32.OpenClipboard(None):
        raise OSError("clipboard is busy (another program has it open)")
    try:
        user32.EmptyClipboard()
        try:
            hemf = _emf(gdi32, user32, dib, w, h, size_mm)
            if hemf and user32.SetClipboardData(CF_ENHMETAFILE, hemf):
                written.append("EMF")
        except OSError:
            pass
        if user32.SetClipboardData(user32.RegisterClipboardFormatW("PNG"), _global(kernel32, png)):
            written.append("PNG")
        if user32.SetClipboardData(CF_DIB, _global(kernel32, dib)):
            written.append("DIB")
    finally:
        user32.CloseClipboard()
    return written


def formats_on_clipboard() -> list[str]:
    """Names of the formats now on the clipboard (self-test)."""
    user32, _, _ = _api()
    names = {CF_DIB: "CF_DIB", CF_ENHMETAFILE: "CF_ENHMETAFILE", 17: "CF_DIBV5", 2: "CF_BITMAP", 3: "CF_METAFILEPICT"}
    out = []
    if not user32.OpenClipboard(None):
        return ["(busy)"]
    try:
        f = user32.EnumClipboardFormats(0)
        while f:
            if f in names:
                out.append(names[f])
            else:
                buf = ctypes.create_unicode_buffer(64)
                n = user32.GetClipboardFormatNameW(f, buf, 64)
                out.append(buf.value if n else str(f))
            f = user32.EnumClipboardFormats(f)
    finally:
        user32.CloseClipboard()
    return out
