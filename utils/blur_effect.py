"""
Windows 毛玻璃 / 亚克力模糊效果

通过 ctypes 调用 DWM API 实现窗口背景模糊：
  - Windows 11: DWM_SYSTEMBACKDROP_TYPE (Mica/Acrylic)
  - Windows 10: DwmEnableBlurBehindWindow
  - 回退: SetWindowCompositionAttribute (Acrylic)
"""

import ctypes
from ctypes import wintypes
import platform

user32 = ctypes.windll.user32
dwmapi = ctypes.windll.dwmapi

# ── 常量 ──────────────────────────────────────────

# DWM Window Attributes
DWMWA_USE_IMMERSIVE_DARK_MODE = 20
DWMWA_SYSTEMBACKDROP_TYPE = 38  # Windows 11 22H2+
DWMWA_MICA = 2                   # Windows 11
DWMWA_ACRYLIC = 3                # Windows 11 (Acrylic)
DWMWA_BORDER_COLOR = 34
DWMWA_CAPTION_COLOR = 35
DWMWA_TEXT_COLOR = 36

# Window Composition Attributes (fallback for Win10)
ACCENT_ENABLE_BLURBEHIND = 3
ACCENT_ENABLE_ACRYLICBLURBEHIND = 4

WCA_ACCENT_POLICY = 19


class ACCENTPOLICY(ctypes.Structure):
    _fields_ = [
        ("AccentState", ctypes.c_int),
        ("AccentFlags", ctypes.c_int),
        ("GradientColor", ctypes.c_int),
        ("AnimationId", ctypes.c_int),
    ]


class WINCOMPATTRDATA(ctypes.Structure):
    _fields_ = [
        ("Attribute", ctypes.c_int),
        ("Data", ctypes.POINTER(ACCENTPOLICY)),
        ("SizeOfData", ctypes.c_size_t),
    ]


def apply_blur(hwnd: int) -> bool:
    """
    为指定窗口应用毛玻璃模糊效果。

    Args:
        hwnd: 窗口句柄（可通过 int(win.winId()) 获取）

    Returns:
        是否成功应用
    """
    win_ver = _get_windows_version()

    # 方法 1: Windows 11 Acrylic (Mica 太模糊，Acrylic 更接近毛玻璃)
    if win_ver >= (10, 0, 22000):
        try:
            # 尝试 Acrylic backdrop
            result = dwmapi.DwmSetWindowAttribute(
                wintypes.HWND(hwnd),
                wintypes.DWORD(DWMWA_SYSTEMBACKDROP_TYPE),
                ctypes.byref(ctypes.c_int(DWMWA_ACRYLIC)),
                ctypes.sizeof(ctypes.c_int),
            )
            if result == 0:
                return True
        except Exception:
            pass

    # 方法 2: SetWindowCompositionAttribute (Win10 Acrylic)
    try:
        accent = ACCENTPOLICY()
        accent.AccentState = ACCENT_ENABLE_ACRYLICBLURBEHIND
        accent.AccentFlags = 2  # 绘制所有边框
        accent.GradientColor = 0x00FFFFFF  # 完全透明

        data = WINCOMPATTRDATA()
        data.Attribute = WCA_ACCENT_POLICY
        data.SizeOfData = ctypes.sizeof(accent)
        data.Data = ctypes.pointer(accent)

        SetWindowCompositionAttribute = user32.SetWindowCompositionAttribute
        result = SetWindowCompositionAttribute(
            wintypes.HWND(hwnd),
            ctypes.pointer(data),
        )
        if result:
            return True
    except Exception:
        pass

    # 方法 3: 基础 DWM Blur (Win7+)
    try:
        bb = wintypes.DWM_BLURBEHIND()
        bb.dwFlags = 0x1  # DWM_BB_ENABLE
        bb.fEnable = True
        bb.hRgnBlur = None

        result = dwmapi.DwmEnableBlurBehindWindow(
            wintypes.HWND(hwnd),
            ctypes.byref(bb),
        )
        if result == 0:
            return True
    except Exception:
        pass

    return False


def apply_dark_mode(hwnd: int, dark: bool = True) -> bool:
    """
    设置窗口标题栏的深色/浅色模式。

    Args:
        hwnd: 窗口句柄
        dark: True=深色, False=浅色
    """
    try:
        value = ctypes.c_int(1 if dark else 0)
        result = dwmapi.DwmSetWindowAttribute(
            wintypes.HWND(hwnd),
            wintypes.DWORD(DWMWA_USE_IMMERSIVE_DARK_MODE),
            ctypes.byref(value),
            ctypes.sizeof(value),
        )
        return result == 0
    except Exception:
        return False


def _get_windows_version():
    """返回 Windows 版本元组 (major, minor, build)"""
    try:
        ver = platform.version()
        parts = ver.split('.')
        if len(parts) >= 3:
            return (int(parts[0]), int(parts[1]), int(parts[2]))
    except Exception:
        pass
    return (0, 0, 0)
