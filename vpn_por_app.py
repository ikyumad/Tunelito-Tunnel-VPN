"""Tunelito — interface gráfica (pt-BR) para usar o Proton VPN só nos apps selecionados."""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import math
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
import tkinter as tk
import tkinter.font as tkfont
from pathlib import Path
from tkinter import filedialog, messagebox

from PIL import Image, ImageDraw, ImageFilter, ImageTk

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))
import atualizacao  # noqa: E402
import diagnostico  # noqa: E402
import i18n  # noqa: E402
import motor  # noqa: E402
import preparo  # noqa: E402

APP_NAME = "Tunelito"
APP_VERSION = "1.0.10"
APP_TITLE = f"{APP_NAME} — Proton VPN"
APP_USER_MODEL_ID = "Tunelito.App.1"
RES_DIR = motor.RES_DIR
ASSETS_DIR = RES_DIR / "assets"
ICON_ICO = ASSETS_DIR / "icon.ico"
ICON_PNG = ASSETS_DIR / "icon.png"
LOGO_LIGHT = ASSETS_DIR / "logotype.png"
LOGO_DARK = ASSETS_DIR / "logotype-dark.png"
ICON_CACHE_DIR = motor.RUNTIME_DIR / "icon_cache"
STATUS_FILE = motor.RUNTIME_DIR / "status.json"
STOP_FILE = motor.RUNTIME_DIR / "stop.flag"
RUNTIME_CONFIG = motor.RUNTIME_DIR / "sing-box.json"
RUNTIME_META = motor.RUNTIME_DIR / "meta.json"
APP_LOG = motor.LOGS_DIR / "app.log"
PROTON_CTL = motor.PROTON_CTL

_MUTEX_HANDLE = None
_WIN32_READY = False

LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)


class WNDCLASSEXW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wt.UINT),
        ("style", wt.UINT),
        ("lpfnWndProc", WNDPROC),
        ("cbClsExtra", ctypes.c_int),
        ("cbWndExtra", ctypes.c_int),
        ("hInstance", wt.HINSTANCE),
        ("hIcon", wt.HICON),
        ("hCursor", wt.HANDLE),
        ("hbrBackground", wt.HBRUSH),
        ("lpszMenuName", wt.LPCWSTR),
        ("lpszClassName", wt.LPCWSTR),
        ("hIconSm", wt.HICON),
    ]


class GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", wt.DWORD),
        ("Data2", wt.WORD),
        ("Data3", wt.WORD),
        ("Data4", ctypes.c_ubyte * 8),
    ]


class NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wt.DWORD),
        ("hWnd", wt.HWND),
        ("uID", wt.UINT),
        ("uFlags", wt.UINT),
        ("uCallbackMessage", wt.UINT),
        ("hIcon", wt.HICON),
        ("szTip", wt.WCHAR * 128),
        ("dwState", wt.DWORD),
        ("dwStateMask", wt.DWORD),
        ("szInfo", wt.WCHAR * 256),
        ("uVersion", wt.UINT),
        ("szInfoTitle", wt.WCHAR * 64),
        ("dwInfoFlags", wt.DWORD),
        ("guidItem", GUID),
        ("hBalloonIcon", wt.HICON),
    ]


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wt.DWORD),
        ("biWidth", wt.LONG),
        ("biHeight", wt.LONG),
        ("biPlanes", wt.WORD),
        ("biBitCount", wt.WORD),
        ("biCompression", wt.DWORD),
        ("biSizeImage", wt.DWORD),
        ("biXPelsPerMeter", wt.LONG),
        ("biYPelsPerMeter", wt.LONG),
        ("biClrUsed", wt.DWORD),
        ("biClrImportant", wt.DWORD),
    ]


class BITMAPINFO(ctypes.Structure):
    _fields_ = [("bmiHeader", BITMAPINFOHEADER), ("bmiColors", wt.DWORD * 3)]


def _init_win32() -> None:
    global _WIN32_READY
    if _WIN32_READY or sys.platform != "win32":
        return
    u = ctypes.windll.user32
    g = ctypes.windll.gdi32
    s = ctypes.windll.shell32
    k = ctypes.windll.kernel32
    k.GetModuleHandleW.restype = wt.HMODULE
    k.GetModuleHandleW.argtypes = [wt.LPCWSTR]
    u.DefWindowProcW.restype = LRESULT
    u.DefWindowProcW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
    u.RegisterClassExW.restype = wt.ATOM
    u.RegisterClassExW.argtypes = [ctypes.POINTER(WNDCLASSEXW)]
    u.CreateWindowExW.restype = wt.HWND
    u.CreateWindowExW.argtypes = [
        wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD, ctypes.c_int, ctypes.c_int,
        ctypes.c_int, ctypes.c_int, wt.HWND, wt.HMENU, wt.HINSTANCE, wt.LPVOID,
    ]
    u.DestroyWindow.argtypes = [wt.HWND]
    u.LoadImageW.restype = wt.HANDLE
    u.LoadImageW.argtypes = [wt.HINSTANCE, wt.LPCWSTR, wt.UINT, ctypes.c_int, ctypes.c_int, wt.UINT]
    u.LoadIconW.restype = wt.HICON
    u.LoadIconW.argtypes = [wt.HINSTANCE, wt.LPCWSTR]
    u.DestroyIcon.argtypes = [wt.HICON]
    u.CreatePopupMenu.restype = wt.HMENU
    u.AppendMenuW.restype = wt.BOOL
    u.AppendMenuW.argtypes = [wt.HMENU, wt.UINT, ctypes.c_size_t, wt.LPCWSTR]
    u.SetMenuDefaultItem.argtypes = [wt.HMENU, wt.UINT, wt.UINT]
    u.TrackPopupMenu.restype = wt.BOOL
    u.TrackPopupMenu.argtypes = [wt.HMENU, wt.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int, wt.HWND, wt.LPVOID]
    u.DestroyMenu.argtypes = [wt.HMENU]
    u.GetCursorPos.argtypes = [ctypes.POINTER(wt.POINT)]
    u.SetForegroundWindow.argtypes = [wt.HWND]
    u.PostMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
    u.PostQuitMessage.argtypes = [ctypes.c_int]
    u.ChangeWindowMessageFilterEx.restype = wt.BOOL
    u.ChangeWindowMessageFilterEx.argtypes = [wt.HWND, wt.UINT, wt.DWORD, wt.LPVOID]
    u.RegisterWindowMessageW.restype = wt.UINT
    u.RegisterWindowMessageW.argtypes = [wt.LPCWSTR]
    u.GetMessageW.restype = wt.BOOL
    u.GetMessageW.argtypes = [ctypes.POINTER(wt.MSG), wt.HWND, wt.UINT, wt.UINT]
    u.TranslateMessage.argtypes = [ctypes.POINTER(wt.MSG)]
    u.DispatchMessageW.restype = LRESULT
    u.DispatchMessageW.argtypes = [ctypes.POINTER(wt.MSG)]
    u.GetSystemMetrics.argtypes = [ctypes.c_int]
    u.SendMessageW.restype = LRESULT
    u.SendMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
    u.GetParent.restype = wt.HWND
    u.GetParent.argtypes = [wt.HWND]
    u.FindWindowW.restype = wt.HWND
    u.FindWindowW.argtypes = [wt.LPCWSTR, wt.LPCWSTR]
    u.ShowWindow.argtypes = [wt.HWND, ctypes.c_int]
    u.GetDC.restype = wt.HDC
    u.GetDC.argtypes = [wt.HWND]
    u.ReleaseDC.argtypes = [wt.HWND, wt.HDC]
    u.DrawIconEx.restype = wt.BOOL
    u.DrawIconEx.argtypes = [wt.HDC, ctypes.c_int, ctypes.c_int, wt.HICON, ctypes.c_int, ctypes.c_int, wt.UINT, wt.HBRUSH, wt.UINT]
    s.Shell_NotifyIconW.restype = wt.BOOL
    s.Shell_NotifyIconW.argtypes = [wt.DWORD, ctypes.POINTER(NOTIFYICONDATAW)]
    s.ExtractIconExW.restype = wt.UINT
    s.ExtractIconExW.argtypes = [wt.LPCWSTR, ctypes.c_int, ctypes.POINTER(wt.HICON), ctypes.POINTER(wt.HICON), wt.UINT]
    g.CreateCompatibleDC.restype = wt.HDC
    g.CreateCompatibleDC.argtypes = [wt.HDC]
    g.CreateDIBSection.restype = wt.HBITMAP
    g.CreateDIBSection.argtypes = [wt.HDC, ctypes.c_void_p, wt.UINT, ctypes.POINTER(ctypes.c_void_p), wt.HANDLE, wt.DWORD]
    g.SelectObject.restype = wt.HGDIOBJ
    g.SelectObject.argtypes = [wt.HDC, wt.HGDIOBJ]
    g.DeleteObject.argtypes = [wt.HGDIOBJ]
    g.DeleteDC.argtypes = [wt.HDC]
    _WIN32_READY = True


def _system_dpi() -> int:
    """DPI real da tela mesmo com o processo DPI-unaware (a barra de tarefas é DPI-aware)."""
    if sys.platform != "win32":
        return 96
    try:
        _init_win32()
        u = ctypes.windll.user32
        hwnd = u.FindWindowW("Shell_TrayWnd", None)
        if hwnd:
            dpi = u.GetDpiForWindow(hwnd)
            if dpi:
                return int(dpi)
    except Exception:
        pass
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\Desktop\WindowMetrics") as key:
            dpi, _ = winreg.QueryValueEx(key, "AppliedDPI")
            if dpi:
                return int(dpi)
    except Exception:
        pass
    return 96


class TrayIcon:
    """Ícone na área de notificação (Shell_NotifyIcon) com janela oculta própria."""

    WM_APP = 0x8000
    WM_TRAY = WM_APP + 1
    WM_ACTIVATE = WM_APP + 2
    ID_OPEN = 1001
    ID_EXIT = 1002
    CLASS_NAME = "TunelitoTrayWnd"
    NIM_ADD, NIM_MODIFY, NIM_DELETE = 0, 1, 2
    NIF_MESSAGE, NIF_ICON, NIF_TIP, NIF_INFO = 0x1, 0x2, 0x4, 0x10
    NIIF_INFO = 0x1
    WM_LBUTTONUP, WM_LBUTTONDBLCLK, WM_RBUTTONUP, WM_CONTEXTMENU = 0x0202, 0x0203, 0x0205, 0x007B
    WM_DESTROY, WM_CLOSE, WM_NULL = 0x0002, 0x0010, 0x0000
    TPM_RIGHTBUTTON, TPM_RETURNCMD = 0x0002, 0x0100
    MSGFLT_ALLOW = 1
    CS_DBLCLKS = 0x0008
    IMAGE_ICON = 1
    LR_LOADFROMFILE = 0x0010
    SM_CXSMICON, SM_CYSMICON = 49, 50

    def __init__(self, icon_path: Path, tooltip: str, on_open, on_exit, get_open_label=None, get_exit_label=None) -> None:
        _init_win32()
        self.icon_path = str(icon_path)
        self.tooltip = tooltip
        self.on_open = on_open
        self.on_exit = on_exit
        self.get_open_label = get_open_label or (lambda: "Abrir Tunelito")
        self.get_exit_label = get_exit_label or (lambda: "Sair")
        self.hwnd = None
        self.hicon = None
        self._thread: threading.Thread | None = None
        self._ready = threading.Event()
        self._proc = None
        self._taskbar_msg = 0
        self._u = ctypes.windll.user32
        self._s = ctypes.windll.shell32
        self._k = ctypes.windll.kernel32

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, name="TunelitoTray", daemon=True)
        self._thread.start()
        self._ready.wait(timeout=3.0)

    def _run(self) -> None:
        try:
            hinst = self._k.GetModuleHandleW(None)
            self._taskbar_msg = self._u.RegisterWindowMessageW("TaskbarCreated")
            self._proc = WNDPROC(self._wndproc)
            wc = WNDCLASSEXW()
            wc.cbSize = ctypes.sizeof(WNDCLASSEXW)
            wc.style = self.CS_DBLCLKS
            wc.lpfnWndProc = self._proc
            wc.hInstance = hinst
            wc.lpszClassName = self.CLASS_NAME
            self._u.RegisterClassExW(ctypes.byref(wc))
            self.hwnd = self._u.CreateWindowExW(
                0, self.CLASS_NAME, "TunelitoTray", 0, 0, 0, 0, 0, None, None, hinst, None
            )
            if not self.hwnd:
                self._ready.set()
                return
            self._u.ChangeWindowMessageFilterEx(self.hwnd, self.WM_TRAY, self.MSGFLT_ALLOW, None)
            if self._taskbar_msg:
                self._u.ChangeWindowMessageFilterEx(self.hwnd, self._taskbar_msg, self.MSGFLT_ALLOW, None)
            self._load_icon()
            self._add_icon()
            self._ready.set()
            msg = wt.MSG()
            while self._u.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                self._u.TranslateMessage(ctypes.byref(msg))
                self._u.DispatchMessageW(ctypes.byref(msg))
        except Exception:
            self._ready.set()

    def _load_icon(self) -> None:
        px = max(16, round(16 * _system_dpi() / 96))
        hicon = self._u.LoadImageW(None, self.icon_path, self.IMAGE_ICON, px, px, self.LR_LOADFROMFILE)
        if not hicon:
            hicon = self._u.LoadIconW(None, ctypes.cast(32512, wt.LPCWSTR))
        self.hicon = hicon

    def _nid(self, flags: int) -> NOTIFYICONDATAW:
        nid = NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
        nid.hWnd = self.hwnd
        nid.uID = 1
        nid.uFlags = flags
        nid.uCallbackMessage = self.WM_TRAY
        nid.hIcon = self.hicon
        nid.szTip = self.tooltip[:127]
        return nid

    def _add_icon(self) -> None:
        for _ in range(8):
            nid = self._nid(self.NIF_MESSAGE | self.NIF_ICON | self.NIF_TIP)
            if self._s.Shell_NotifyIconW(self.NIM_ADD, ctypes.byref(nid)):
                return
            time.sleep(0.5)

    def _remove_icon(self) -> None:
        try:
            nid = self._nid(0)
            self._s.Shell_NotifyIconW(self.NIM_DELETE, ctypes.byref(nid))
        except Exception:
            pass

    def set_tooltip(self, text: str) -> None:
        self.tooltip = text
        try:
            if self.hwnd:
                nid = self._nid(self.NIF_TIP)
                self._s.Shell_NotifyIconW(self.NIM_MODIFY, ctypes.byref(nid))
        except Exception:
            pass

    def notify(self, title: str, text: str) -> None:
        try:
            if not self.hwnd:
                return
            nid = self._nid(self.NIF_INFO)
            nid.szInfoTitle = title[:63]
            nid.szInfo = text[:255]
            nid.dwInfoFlags = self.NIIF_INFO
            self._s.Shell_NotifyIconW(self.NIM_MODIFY, ctypes.byref(nid))
        except Exception:
            pass

    def _call(self, cb) -> None:
        try:
            cb()
        except Exception:
            pass

    def _show_menu(self) -> None:
        menu = self._u.CreatePopupMenu()
        if not menu:
            return
        try:
            open_label = self.get_open_label()
            exit_label = self.get_exit_label()
        except Exception:
            open_label, exit_label = "Abrir Tunelito", "Sair"
        self._u.AppendMenuW(menu, 0x0000, self.ID_OPEN, open_label)
        self._u.AppendMenuW(menu, 0x0000, self.ID_EXIT, exit_label)
        self._u.SetMenuDefaultItem(menu, self.ID_OPEN, 0)
        pt = wt.POINT()
        self._u.GetCursorPos(ctypes.byref(pt))
        self._u.SetForegroundWindow(self.hwnd)
        cmd = self._u.TrackPopupMenu(
            menu, self.TPM_RIGHTBUTTON | self.TPM_RETURNCMD, pt.x, pt.y, 0, self.hwnd, None
        )
        self._u.PostMessageW(self.hwnd, self.WM_NULL, 0, 0)
        self._u.DestroyMenu(menu)
        if cmd == self.ID_OPEN:
            self._call(self.on_open)
        elif cmd == self.ID_EXIT:
            self._call(self.on_exit)

    def _wndproc(self, hwnd, msg, wparam, lparam):
        try:
            if msg == self.WM_TRAY:
                ev = lparam & 0xFFFF
                if ev in (self.WM_LBUTTONUP, self.WM_LBUTTONDBLCLK):
                    self._call(self.on_open)
                elif ev in (self.WM_RBUTTONUP, self.WM_CONTEXTMENU):
                    self._show_menu()
                return 0
            if msg == self.WM_ACTIVATE:
                self._call(self.on_open)
                return 0
            if self._taskbar_msg and msg == self._taskbar_msg:
                self._add_icon()
                return 0
            if msg == self.WM_DESTROY:
                self._remove_icon()
                self._u.PostQuitMessage(0)
                return 0
        except Exception:
            pass
        return self._u.DefWindowProcW(hwnd, msg, wparam, lparam)

    def stop(self) -> None:
        try:
            if self.hwnd:
                self._u.PostMessageW(self.hwnd, self.WM_CLOSE, 0, 0)
            if self._thread is not None:
                self._thread.join(timeout=1.5)
            if self.hicon:
                self._u.DestroyIcon(self.hicon)
                self.hicon = None
        except Exception:
            pass


def extract_icon_image(path: str, size: int = 32) -> Image.Image | None:
    """Extrai o ícone do .exe (32x32 RGBA) via Win32."""
    if sys.platform != "win32" or not path or not Path(path).exists():
        return None
    _init_win32()
    u = ctypes.windll.user32
    g = ctypes.windll.gdi32
    s = ctypes.windll.shell32
    large = wt.HICON()
    small = wt.HICON()
    try:
        s.ExtractIconExW(str(path), 0, ctypes.byref(large), ctypes.byref(small), 1)
        hicon = large.value or small.value
        if not hicon:
            return None
        hdc = u.GetDC(None)
        memdc = g.CreateCompatibleDC(hdc)
        bmi = BITMAPINFO()
        bmi.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        bmi.bmiHeader.biWidth = size
        bmi.bmiHeader.biHeight = -size
        bmi.bmiHeader.biPlanes = 1
        bmi.bmiHeader.biBitCount = 32
        bmi.bmiHeader.biCompression = 0
        bits = ctypes.c_void_p()
        hbmp = g.CreateDIBSection(memdc, ctypes.byref(bmi), 0, ctypes.byref(bits), None, 0)
        old = g.SelectObject(memdc, hbmp)
        u.DrawIconEx(memdc, 0, 0, hicon, size, size, 0, None, 3)
        g.SelectObject(memdc, old)
        buf = ctypes.string_at(bits, size * size * 4)
        g.DeleteObject(hbmp)
        g.DeleteDC(memdc)
        u.ReleaseDC(None, hdc)
        im = Image.frombuffer("RGBA", (size, size), buf, "raw", "BGRA", 0, 1).copy()
        if im.getchannel("A").getextrema()[1] == 0:
            im.putalpha(Image.new("L", (size, size), 255))
        return im
    except Exception:
        return None
    finally:
        try:
            if large.value:
                u.DestroyIcon(large)
            if small.value:
                u.DestroyIcon(small)
        except Exception:
            pass


def fallback_icon(name: str, size: int = 32) -> Image.Image:
    palette = ["#F5A316", "#E5484D", "#3B82F6", "#22A55B", "#8B5CF6", "#EC4899", "#0EA5E9", "#D97706"]
    color = palette[sum(ord(c) for c in name) % len(palette)]
    im = Image.new("RGBA", (size * 4, size * 4), (0, 0, 0, 0))
    from PIL import ImageDraw
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, size * 4 - 1, size * 4 - 1], radius=size, fill=color)
    letter = (name.strip()[:1] or "?").upper()
    try:
        from PIL import ImageFont
        font = ImageFont.truetype(r"C:\Windows\Fonts\segoeuib.ttf", int(size * 2.2))
    except Exception:
        font = None
    box = d.textbbox((0, 0), letter, font=font)
    tw, th = box[2] - box[0], box[3] - box[1]
    d.text(((size * 4 - tw) / 2 - box[0], (size * 4 - th) / 2 - box[1]), letter, fill="#FFFFFF", font=font)
    return im.resize((size, size), Image.LANCZOS)


def elevate_if_needed() -> None:
    if motor.is_admin():
        return
    if getattr(sys, "frozen", False):
        params = subprocess.list2cmdline(sys.argv[1:])
        workdir = str(Path(sys.executable).resolve().parent)
    else:
        params = subprocess.list2cmdline([str(Path(__file__).resolve())] + sys.argv[1:])
        workdir = str(BASE_DIR)
    rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, params, workdir, 1)
    sys.exit(0 if rc > 32 else 1)


def ensure_single_instance() -> None:
    global _MUTEX_HANDLE
    _init_win32()
    kernel32 = ctypes.windll.kernel32
    kernel32.CreateMutexW.restype = ctypes.c_void_p
    _MUTEX_HANDLE = kernel32.CreateMutexW(None, False, "Local\\TunelitoSingleInstance")
    if kernel32.GetLastError() == 183:
        try:
            u = ctypes.windll.user32
            hwnd = u.FindWindowW(TrayIcon.CLASS_NAME, None)
            if hwnd:
                u.PostMessageW(hwnd, TrayIcon.WM_ACTIVATE, 0, 0)
            else:
                hwnd = u.FindWindowW(None, APP_TITLE)
                if hwnd:
                    u.ShowWindow(hwnd, 9)
                    u.SetForegroundWindow(hwnd)
        except Exception:
            pass
        sys.exit(0)


def set_app_user_model_id() -> None:
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)
    except Exception:
        pass


def set_dark_titlebar(win: tk.Misc, dark: bool) -> None:
    if sys.platform != "win32":
        return
    try:
        hwnd = ctypes.windll.user32.GetParent(win.winfo_id()) or win.winfo_id()
        value = ctypes.c_int(1 if dark else 0)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(value), ctypes.sizeof(value))
    except Exception:
        pass


_WINDOW_ICONS: list = []


def set_window_icons(win: tk.Misc) -> None:
    """WM_SETICON com o tamanho físico exato: barra de tarefas (24 px lógicos) e barra de título (16 px lógicos)."""
    if sys.platform != "win32" or not ICON_ICO.exists():
        return
    try:
        _init_win32()
        u = ctypes.windll.user32
        win.update_idletasks()
        hwnd = u.GetParent(win.winfo_id()) or win.winfo_id()
        dpi = _system_dpi()
        big_px = max(16, round(24 * dpi / 96))
        small_px = max(16, round(16 * dpi / 96))
        big = u.LoadImageW(None, str(ICON_ICO), 1, big_px, big_px, 0x0010)
        small = u.LoadImageW(None, str(ICON_ICO), 1, small_px, small_px, 0x0010)
        if big:
            _WINDOW_ICONS.append(big)
            u.SendMessageW(hwnd, 0x0080, 1, big)
        if small:
            _WINDOW_ICONS.append(small)
            u.SendMessageW(hwnd, 0x0080, 0, small)
    except Exception:
        pass


def apply_window_icon(win: tk.Misc, default: bool = False) -> None:
    try:
        if sys.platform == "win32" and ICON_ICO.exists():
            if default:
                win.iconbitmap(default=str(ICON_ICO))
            else:
                win.iconbitmap(str(ICON_ICO))
            set_window_icons(win)
            return
        if ICON_PNG.exists():
            img = tk.PhotoImage(file=str(ICON_PNG))
            win.iconphoto(True, img)
            win._icon_img = img
    except Exception:
        pass


THEMES = {
    "claro": {
        "bg": "#F3EEE7",
        "card": "#FFFBF4",
        "card_border": "#EFE6DA",
        "shadow": "#C9BCA9",
        "text": "#1F1A17",
        "text_soft": "#5B544C",
        "text_muted": "#8A8378",
        "accent": "#F5A316",
        "accent_hover": "#E5940C",
        "green_btn": "#1FA85A",
        "green_btn_hover": "#188C4A",
        "green_bg": "#E0F8E5",
        "green_border": "#9FE0B2",
        "green_text": "#1E8E4E",
        "green_dot": "#22C55E",
        "red": "#EE4442",
        "red_hover": "#D93A38",
        "red_text": "#FFFFFF",
        "chip_bg": "#FAF1E2",
        "chip_border": "#EADFCB",
        "chip_text": "#4A4033",
        "chip_icon": "#8A6A3A",
        "input_bg": "#FDFBF7",
        "input_border": "#DCD4C8",
        "placeholder": "#9A938A",
        "btn_bg": "#FDFBF7",
        "btn_hover": "#F4EDE2",
        "btn_border": "#DDD5C9",
        "btn_text": "#2B2620",
        "row_sep": "#F0E9DF",
        "row_hover": "#FBF5EC",
        "switch_on": "#F5A316",
        "switch_off_track": "#E4E2DE",
        "switch_off_knob": "#6E6E6E",
        "switch_knob_on": "#FFFFFF",
        "run_bg": "#E0F2E3",
        "run_text": "#2E7D4F",
        "log_bg": "#1E2530",
        "log_text": "#DDE3EC",
        "log_time": "#8E97A6",
        "log_ok": "#B9F0C9",
        "log_warn": "#F2C879",
        "log_err": "#FF9B8A",
        "scrollbar": "#BDB5AA",
        "pill_off_bg": "#ECE8E1",
        "pill_off_border": "#D8D1C6",
        "pill_off_text": "#5B544C",
        "pill_off_dot": "#9A938A",
        "pill_warn_bg": "#FDF1D8",
        "pill_warn_border": "#F2CE85",
        "pill_warn_text": "#A16207",
        "pill_warn_dot": "#F59E0B",
        "pill_err_bg": "#FDE7E5",
        "pill_err_border": "#F5B5AF",
        "pill_err_text": "#B42318",
        "pill_err_dot": "#EF4444",
        "disabled_bg": "#CFC8BE",
        "disabled_text": "#F7F4EF",
        "logo": LOGO_LIGHT,
    },
    "escuro": {
        "bg": "#17140F",
        "card": "#221E19",
        "card_border": "#332D26",
        "shadow": "#000000",
        "text": "#F3EEE7",
        "text_soft": "#B8AFA2",
        "text_muted": "#8A8175",
        "accent": "#F5A316",
        "accent_hover": "#FFB52E",
        "green_btn": "#1E9E57",
        "green_btn_hover": "#25B366",
        "green_bg": "#1C3A2A",
        "green_border": "#2F6B47",
        "green_text": "#6EE7A0",
        "green_dot": "#34D399",
        "red": "#E5484D",
        "red_hover": "#F25C60",
        "red_text": "#FFFFFF",
        "chip_bg": "#2A251E",
        "chip_border": "#3A332A",
        "chip_text": "#D8CFC2",
        "chip_icon": "#E0A458",
        "input_bg": "#1B1814",
        "input_border": "#3A332A",
        "placeholder": "#7E766B",
        "btn_bg": "#2A251E",
        "btn_hover": "#352F27",
        "btn_border": "#3A332A",
        "btn_text": "#EDE6DC",
        "row_sep": "#2E2822",
        "row_hover": "#2A251F",
        "switch_on": "#F5A316",
        "switch_off_track": "#3B3631",
        "switch_off_knob": "#8A8580",
        "switch_knob_on": "#FFFFFF",
        "run_bg": "#1C3A2A",
        "run_text": "#6EE7A0",
        "log_bg": "#11141B",
        "log_text": "#DDE3EC",
        "log_time": "#7F8898",
        "log_ok": "#8FE8AC",
        "log_warn": "#F2C879",
        "log_err": "#FF9B8A",
        "scrollbar": "#4A443C",
        "pill_off_bg": "#2A2621",
        "pill_off_border": "#3E3831",
        "pill_off_text": "#B8AFA2",
        "pill_off_dot": "#8A8175",
        "pill_warn_bg": "#3A2E14",
        "pill_warn_border": "#6B5320",
        "pill_warn_text": "#F5C451",
        "pill_warn_dot": "#F59E0B",
        "pill_err_bg": "#3A1D1B",
        "pill_err_border": "#6E2E2A",
        "pill_err_text": "#FF9B8A",
        "pill_err_dot": "#EF4444",
        "disabled_bg": "#3A3530",
        "disabled_text": "#8A8175",
        "logo": LOGO_DARK,
    },
}


def mix(c1: str, c2: str, t: float) -> str:
    a = tuple(int(c1[i:i + 2], 16) for i in (1, 3, 5))
    b = tuple(int(c2[i:i + 2], 16) for i in (1, 3, 5))
    return "#%02x%02x%02x" % tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


def _hex_rgba(color: str, alpha: int) -> tuple[int, int, int, int]:
    return (int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16), max(0, min(255, int(alpha))))


def round_rect_points(x1: float, y1: float, x2: float, y2: float, r: float, steps: int = 7) -> list[float]:
    r = max(0.0, min(r, (x2 - x1) / 2, (y2 - y1) / 2))
    pts: list[float] = []
    corners = [
        (x2 - r, y1 + r, -90, 0),
        (x2 - r, y2 - r, 0, 90),
        (x1 + r, y2 - r, 90, 180),
        (x1 + r, y1 + r, 180, 270),
    ]
    for cx, cy, a0, a1 in corners:
        for i in range(steps + 1):
            ang = math.radians(a0 + (a1 - a0) * i / steps)
            pts.extend((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    return pts


PROGRESS_KEYS = {
    "Iniciando o WSL (Ubuntu)...": "prep_starting_wsl",
    "Desconectando o app Proton VPN do Windows...": "prep_disconnecting_windows_proton",
    "Verificando a conexão do Proton VPN no WSL...": "prep_checking_proton",
    "Conectando o Proton VPN no WSL (pode levar alguns segundos)...": "prep_connecting_proton",
    "Conexão falhou; reiniciando os serviços de rede do WSL...": "prep_retry_network",
    "Conexão falhou; reiniciando o WSL para limpar o estado...": "prep_retry_wsl",
    "Verificando o proxy SOCKS do WSL...": "prep_checking_proxy",
    "Proxy não respondeu; reconectando o Proton VPN no WSL...": "prep_proxy_retry",
}


class App:
    ROW_H = 54

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        # Fica oculta até o primeiro desenho terminar (ver _show_window): a janela já
        # aparece pronta, na proporção certa, sem um piscar vazio.
        try:
            self.root.withdraw()
        except Exception:
            pass
        self.root.title(APP_TITLE)
        apply_window_icon(self.root, default=True)
        self.root.configure(bg=THEMES["claro"]["bg"])
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

        self.prefs = motor.load_prefs()
        self.theme_name = "escuro" if str(self.prefs.get("tema", "claro")).lower() == "escuro" else "claro"
        self.t = THEMES[self.theme_name]
        lang = str(self.prefs.get("idioma", i18n.DEFAULT_LANG))
        self.lang = lang if lang in i18n.LANG_BY_CODE else i18n.DEFAULT_LANG
        self.i18n = i18n.Translator(self.lang)
        self.lang_popup: tk.Toplevel | None = None
        self._lang_cv: tk.Canvas | None = None
        self._lang_rows: dict = {}
        self._lang_hover: str | None = None
        self._lang_toggle_pending = False
        self._lang_btn_rect = (0, 0, 0, 0)
        self._lang_fonts: dict = {}
        self._flag_cache: dict = {}
        self.selected: set[str] = {str(e).lower() for e in self.prefs.get("selecionados", [])}
        self.mode = str(self.prefs.get("modo", motor.MODE_WSL))
        if self.mode not in (motor.MODE_WSL, motor.MODE_WIREGUARD):
            self.mode = motor.MODE_WSL
        self.wsl_host = str(self.prefs.get("wsl_host", motor.WSL_SOCKS_HOST))
        self.wsl_port = str(self.prefs.get("wsl_port", motor.WSL_SOCKS_PORT))
        self.apps: list[dict] = []
        self.vpn_on = False
        self.busy = False
        self.ready = False
        self.preparing = False
        self.proton_info: dict = {}
        self.proton_connected = False
        self.watchdog_proc: subprocess.Popen | None = None
        self.wsl_keepalive: subprocess.Popen | None = None
        self._last_keepalive_try = 0.0
        self.net_info: dict = {}
        self.q: queue.Queue = queue.Queue()
        self._last_net_poll = 0.0
        self._last_status_poll = 0.0
        self._last_health = 0.0
        self._health_busy = False
        self._prep_gen = 0
        self._closing = False
        self._hidden = False
        self.tunnel_delay: int | None = None
        self.physical_iface = ""
        self.pill = ("pill_preparing", "warn")
        self.busy_off = False
        self.status_detail = ""
        self.detail_key = None
        self.progress_text = ""
        self.retry_text: str | None = None
        self.show_ubuntu = False
        self._ui: dict = {}
        self._last_status_y1 = None
        self._logo_cache: dict = {}
        self._icon_cache: dict = {}
        self._img_cache: dict = {}
        self._card_pre: dict = {}
        self._pre_pending: set = set()
        self._pre_gen = 0
        self._last_draw_key = None
        self._hover_map: dict = {}
        self._anims: dict = {}
        self._btn_info: dict = {}
        self._btn_state: dict = {}
        self._btn_dy: dict = {}
        self._switch_pos: dict = {}
        self._row_hover_val: dict = {}
        self._lang_hover_val: dict = {}
        self._hover_row: str | None = None
        self._list_scroll = 0
        self._list_content_h = 0
        self._list_h = 0
        self._list_thumb_h = 0
        self._thumb_drag: tuple[int, int] | None = None
        self._resize_job = None
        self.adv_win: tk.Toplevel | None = None
        self._adv_refs: dict = {}
        self.wsl_status_label: tk.Label | None = None
        self.cfg_label: tk.Label | None = None
        self.proton_label: tk.Label | None = None
        self.proton_btn: tk.Button | None = None
        self.update_info: dict | None = None
        self.update_busy = False
        self.update_btn: tk.Button | None = None
        self.update_status_label: tk.Label | None = None
        self.update_label: tk.Label | None = None
        self.log_label: tk.Label | None = None
        self._update_auto_checked = False
        self._start_time = time.time()
        self.tray: TrayIcon | None = None

        self.mode_var = tk.StringVar(value=self.mode)
        self.wsl_host_var = tk.StringVar(value=self.wsl_host)
        self.wsl_port_var = tk.StringVar(value=self.wsl_port)
        self.auto_off_var = tk.StringVar(value=str(self.prefs.get("auto_desligar_min", 0)))
        self.search_var = tk.StringVar()

        self._init_fonts()
        self._build_ui()
        # Logotipo dos dois temas já carregado: a troca de tema não espera o disco.
        for _name in ("claro", "escuro"):
            try:
                self._load_logo(46, THEMES[_name]["logo"])
            except Exception:
                pass
        self._apply_theme()
        self._bind_events()
        self._start_tray()
        self._load_config_label()
        self._refresh_apps_async()
        self._poll_net_async()
        self.root.after(300, self._tick)
        self._log(self.tr("log_started"))
        self.root.after(80, self._show_window)
        if self.mode == motor.MODE_WSL:
            self._ensure_keepalive()
            self.root.after(200, self._start_prep)
        else:
            self._set_wireguard_ready()

    # ---------- Tradução / fontes / construção ----------
    def tr(self, key: str, **kwargs) -> str:
        return self.i18n.t(key, **kwargs)

    def _init_fonts(self) -> None:
        lang = i18n.LANG_BY_CODE[self.lang]
        fam = lang["font"]
        log_fam = lang["log_font"]
        self.f_title = tkfont.Font(family=fam, size=11, weight="bold")
        self.f_pill = tkfont.Font(family=fam, size=11, weight="bold")
        self.f_chip = tkfont.Font(family=fam, size=10)
        self.f_btn = tkfont.Font(family=fam, size=11, weight="bold")
        self.f_btn_small = tkfont.Font(family=fam, size=9, weight="bold")
        self.f_name = tkfont.Font(family=fam, size=10, weight="bold")
        self.f_exe = tkfont.Font(family=fam, size=9)
        self.f_small = tkfont.Font(family=fam, size=9)
        self.f_tiny = tkfont.Font(family=fam, size=9)
        self.f_sub = tkfont.Font(family=fam, size=10)
        self.f_lang = tkfont.Font(family=fam, size=10)
        self.f_log = tkfont.Font(family=log_fam, size=9)
        for attr in ("search_entry", "log_text", "search_ph"):
            w = getattr(self, attr, None)
            if w is not None:
                try:
                    w.configure(font=self.f_log if attr == "log_text" else self.f_sub)
                except Exception:
                    pass

    def _build_ui(self) -> None:
        self.canvas = tk.Canvas(self.root, bg=self.t["bg"], highlightthickness=0, bd=0)
        self.canvas.pack(fill="both", expand=True)
        self.list_canvas = tk.Canvas(self.canvas, bg=self.t["card"], highlightthickness=0, bd=0)
        self.search_entry = tk.Entry(
            self.canvas, textvariable=self.search_var, bd=0, highlightthickness=0, relief="flat",
            font=self.f_sub, bg=self.t["input_bg"], fg=self.t["text"], insertbackground=self.t["text"],
            selectbackground=self.t["accent"], selectforeground="#FFFFFF",
        )
        self.log_text = tk.Text(
            self.canvas, bd=0, highlightthickness=0, relief="flat", wrap="none", font=self.f_log,
            bg=self.t["log_bg"], fg=self.t["log_text"], insertbackground=self.t["log_text"],
            selectbackground=self.t["accent"], selectforeground="#FFFFFF", padx=0, pady=0,
            spacing1=1, spacing3=1, cursor="arrow",
        )
        self.log_text.configure(state="disabled")
        self.search_ph = tk.Label(
            self.canvas, text=self.tr("search_placeholder"), bd=0, highlightthickness=0,
            bg=self.t["input_bg"], fg=self.t["placeholder"], font=self.f_sub, anchor="w", cursor="xterm",
        )
        self.search_ph.bind("<Button-1>", lambda e: self.search_entry.focus_set())
        self._search_win = self.canvas.create_window(0, 0, window=self.search_entry, anchor="nw", tags=("win",))
        self._ph_win = self.canvas.create_window(0, 0, window=self.search_ph, anchor="nw", tags=("win",))
        self._log_win = self.canvas.create_window(0, 0, window=self.log_text, anchor="nw", tags=("win",))
        self._win_size = (1056, 901)
        self.root.geometry(f"{self._win_size[0]}x{self._win_size[1]}+432+70")
        self.root.minsize(940, 800)

    def _bind_events(self) -> None:
        cv = self.canvas
        cv.bind("<Configure>", self._on_canvas_configure)
        for tag, bgtag, cmd in (
            ("action_btn", "action_bg", self._on_action),
            ("theme_btn", "theme_bg", self._toggle_theme),
            ("refresh_btn", "refresh_bg", self._on_refresh),
            ("add_btn", "add_bg", self._add_app),
            ("adv_btn", "adv_bg", self._open_advanced),
            ("lang_btn", "lang_bg", self._open_lang_popup),
            ("retry_btn", "retry_bg", self._retry_prep),
            ("ubuntu_btn", "ubuntu_bg", self._open_wizard),
            ("update_btn", "update_bg", self._on_header_update),
        ):
            cv.tag_bind(tag, "<ButtonPress-1>", lambda e, b=bgtag: self._btn_press(b))
            cv.tag_bind(tag, "<ButtonRelease-1>", lambda e, b=bgtag, c=cmd: self._btn_release(b, c))
        cv.bind("<ButtonRelease-1>", self._release_stray_btns)
        cv.tag_bind("search_bg", "<Button-1>", lambda e: self.search_entry.focus_set())
        for tag, bgtag in (
            ("action_btn", "action_bg"), ("theme_btn", "theme_bg"), ("refresh_btn", "refresh_bg"),
            ("add_btn", "add_bg"), ("adv_btn", "adv_bg"), ("retry_btn", "retry_bg"), ("ubuntu_btn", "ubuntu_bg"),
            ("lang_btn", "lang_bg"), ("update_btn", "update_bg"),
        ):
            cv.tag_bind(tag, "<Enter>", lambda e, b=bgtag: self._set_hover(b, True))
            cv.tag_bind(tag, "<Leave>", lambda e, b=bgtag: self._set_hover(b, False))
        self.search_var.trace_add("write", lambda *_: self._on_search_change())
        self.search_entry.bind("<FocusIn>", lambda e: self._update_placeholder())
        self.search_entry.bind("<FocusOut>", lambda e: self._update_placeholder())
        self.log_text.bind("<MouseWheel>", self._on_log_wheel)
        self.log_text.configure(yscrollcommand=self._on_log_yscroll)
        lc = self.list_canvas
        lc.bind("<MouseWheel>", self._on_list_wheel)
        lc.bind("<Configure>", self._on_list_configure)
        lc.bind("<Motion>", self._on_list_motion)
        lc.bind("<Leave>", lambda e: self._on_list_motion(None))
        lc.tag_bind("list_thumb", "<Button-1>", self._on_thumb_down)
        lc.tag_bind("list_thumb", "<B1-Motion>", self._on_thumb_move)

    def _start_tray(self) -> None:
        try:
            self.tray = TrayIcon(
                ICON_ICO, APP_TITLE,
                on_open=lambda: self.q.put(("tray_open", None)),
                on_exit=lambda: self.q.put(("tray_exit", None)),
                get_open_label=lambda: self.tr("tray_open"),
                get_exit_label=lambda: self.tr("tray_exit"),
            )
            self.tray.start()
            if not self.tray.hwnd:
                self.tray = None
        except Exception:
            self.tray = None

    # ---------- Tema ----------
    def _apply_theme(self) -> None:
        self.t = THEMES[self.theme_name]
        t = self.t
        self.root.configure(bg=t["bg"])
        self.canvas.configure(bg=t["bg"])
        self.list_canvas.configure(bg=t["card"])
        self.search_entry.configure(
            bg=t["input_bg"], fg=t["text"], insertbackground=t["text"],
            selectbackground=t["accent"], selectforeground="#FFFFFF", font=self.f_sub,
        )
        self.search_ph.configure(bg=t["input_bg"], fg=t["placeholder"], text=self.tr("search_placeholder"), font=self.f_sub)
        self.log_text.configure(
            bg=t["log_bg"], fg=t["log_text"], insertbackground=t["log_text"],
            selectbackground=t["accent"], selectforeground="#FFFFFF", font=self.f_log,
        )
        self.log_text.tag_configure("time", foreground=t["log_time"])
        self.log_text.tag_configure("normal", foreground=t["log_text"])
        self.log_text.tag_configure("ok", foreground=t["log_ok"])
        self.log_text.tag_configure("warn", foreground=t["log_warn"])
        self.log_text.tag_configure("err", foreground=t["log_err"])
        set_dark_titlebar(self.root, self.theme_name == "escuro")
        self._refresh_status()
        self._draw_all()

    def _toggle_theme(self) -> None:
        self._close_lang_popup()
        was_open = self._adv_alive()
        geo = None
        if was_open:
            geo = self.adv_win.geometry()
            self._close_advanced()
        self.theme_name = "escuro" if self.theme_name == "claro" else "claro"
        self.prefs["tema"] = self.theme_name
        motor.save_prefs(self.prefs)
        self._apply_theme()
        if was_open:
            self._open_advanced()
            if geo:
                self.adv_win.geometry(geo)
        self._log(self.tr("log_theme_changed", theme=self.tr("theme_dark" if self.theme_name == "escuro" else "theme_light")))

    # ---------- Desenho (formas com antialiasing via Pillow, supersampling 4x) ----------
    # ---------- Animações (Canvas.after, ~120-200 ms) ----------
    def _tween(self, key, duration, apply, start=0.0, end=1.0, done=None) -> None:
        job = self._anims.pop(key, None)
        if job is not None:
            try:
                self.root.after_cancel(job)
            except Exception:
                pass
        t0 = time.perf_counter()
        dur = max(1, int(duration))

        def tick():
            t = min(1.0, (time.perf_counter() - t0) * 1000.0 / dur)
            e = 1.0 - (1.0 - t) ** 3
            try:
                apply(start + (end - start) * e)
            except Exception:
                pass
            if t < 1.0:
                self._anims[key] = self.root.after(12, tick)
            else:
                self._anims.pop(key, None)
                if done is not None:
                    try:
                        done()
                    except Exception:
                        pass

        self._anims[key] = self.root.after(12, tick)

    def _cancel_tween(self, key) -> None:
        job = self._anims.pop(key, None)
        if job is not None:
            try:
                self.root.after_cancel(job)
            except Exception:
                pass

    def _cancel_tweens(self, prefix: str) -> None:
        for k in list(self._anims):
            if isinstance(k, tuple) and k and k[0] == prefix:
                self._cancel_tween(k)

    def _btn_set(self, bgtag: str, h=None, p=None) -> None:
        info = self._btn_info.get(bgtag)
        if not info:
            return
        st = self._btn_state.setdefault(bgtag, {"h": 0.0, "p": 0.0})
        if h is not None:
            st["h"] = max(0.0, min(1.0, h))
        if p is not None:
            st["p"] = max(0.0, min(1.0, p))
        col = mix(info["fill"], info["hover"], st["h"])
        col = mix(col, info["press"], st["p"])
        photo, _ = self._rr_photo(info["w"], info["h"], info["r"], col, info["outline"], info["width"])
        cv = info["cv"]
        try:
            cv.itemconfigure(bgtag, image=photo)
        except Exception:
            pass
        dy = 1 if st["p"] > 0.5 else 0
        old = self._btn_dy.get(bgtag, 0)
        if dy != old:
            self._btn_dy[bgtag] = dy
            try:
                cv.move(info["tag"], 0, dy - old)
            except Exception:
                pass

    def _btn_press(self, bgtag: str) -> str:
        info = self._btn_info.get(bgtag)
        if info and info["fill"] != info["hover"]:
            st = self._btn_state.setdefault(bgtag, {"h": 0.0, "p": 0.0})
            self._tween(("press", bgtag), 90, lambda v: self._btn_set(bgtag, p=v), start=st["p"], end=1.0)
        return "break"

    def _btn_release(self, bgtag: str, cmd) -> str:
        info_before = self._btn_info.get(bgtag)
        st = self._btn_state.setdefault(bgtag, {"h": 0.0, "p": 0.0})
        if info_before and info_before["fill"] != info_before["hover"]:
            self._tween(("press", bgtag), 150, lambda v: self._btn_set(bgtag, p=v), start=st["p"], end=0.0)
        try:
            cmd()
        except Exception:
            pass
        if self._btn_info.get(bgtag) is not info_before:
            self._cancel_tween(("press", bgtag))
            st["p"] = 0.0
            self._btn_set(bgtag)
        return "break"

    def _release_stray_btns(self, event=None) -> None:
        for bgtag, st in list(self._btn_state.items()):
            if st.get("p", 0.0) > 0.0:
                self._tween(("press", bgtag), 150, lambda v, b=bgtag: self._btn_set(b, p=v), start=st["p"], end=0.0)

    def _reset_btn_dy(self, *bgtags: str) -> None:
        for b in bgtags:
            self._btn_dy[b] = 0

    def _set_hover(self, bgtag: str, on: bool) -> None:
        info = self._btn_info.get(bgtag)
        if not info:
            return
        st = self._btn_state.setdefault(bgtag, {"h": 0.0, "p": 0.0})
        try:
            self.canvas.configure(cursor="hand2" if on and info["fill"] != info["hover"] else "")
        except Exception:
            pass
        self._tween(("hover", bgtag), 140, lambda v: self._btn_set(bgtag, h=v), start=st["h"], end=1.0 if on else 0.0)

    def _rr_photo(self, w, h, r, fill, outline="", width=0):
        w, h = max(1, int(round(w))), max(1, int(round(h)))
        key = ("rr", w, h, round(float(r), 1), fill, outline, round(float(width), 1))
        cached = self._img_cache.get(key)
        if cached is not None:
            return cached
        S = 4
        pad = int(math.ceil(width / 2)) + 2
        W, H = (w + 2 * pad) * S, (h + 2 * pad) * S
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        box = [pad * S, pad * S, (pad + w) * S - 1, (pad + h) * S - 1]
        radius = max(0, int(round(min(r, w / 2, h / 2) * S)))
        d.rounded_rectangle(
            box, radius=radius, fill=fill or None, outline=outline or None,
            width=max(1, int(round(width * S))) if outline else 0,
        )
        # Média de área (BOX) na redução 4x: ~2x mais rápido que LANCZOS e sem os
        # artefatos de ringing nas bordas arredondadas.
        im = im.resize((w + 2 * pad, h + 2 * pad), Image.BOX)
        photo = ImageTk.PhotoImage(im)
        self._img_cache[key] = (photo, pad)
        return photo, pad

    def _rr(self, cv: tk.Canvas, x1, y1, x2, y2, r, fill="", outline="", width=1, tags=()):
        photo, pad = self._rr_photo(x2 - x1, y2 - y1, r, fill, outline, width if outline else 0)
        return cv.create_image(round(x1) - pad, round(y1) - pad, image=photo, anchor="nw", tags=tags)

    def _press_color(self, fill: str) -> str:
        r, g, b = (int(fill[i:i + 2], 16) for i in (1, 3, 5))
        lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0
        return mix(fill, "#FFFFFF", 0.14) if lum < 0.28 else mix(fill, "#000000", 0.16)

    def _button_bg(self, cv: tk.Canvas, x1, y1, x2, y2, r, fill, hover, tags, bgtag, outline="", width=0):
        w, h = x2 - x1, y2 - y1
        press = self._press_color(fill) if hover != fill else fill
        p1, pad = self._rr_photo(w, h, r, fill, outline, width)
        p2, _ = self._rr_photo(w, h, r, hover, outline, width)
        self._hover_map[bgtag] = (p1, p2)
        self._btn_info[bgtag] = {
            "w": w, "h": h, "r": r, "fill": fill, "hover": hover, "press": press,
            "outline": outline, "width": width, "cv": cv, "tag": tags[-1] if tags else bgtag,
        }
        self._btn_dy[bgtag] = 0
        item = cv.create_image(round(x1) - pad, round(y1) - pad, image=p1, anchor="nw", tags=tags + (bgtag,))
        st = self._btn_state.get(bgtag)
        if st and (st["h"] > 0 or st["p"] > 0):
            self._btn_set(bgtag)
        return item

    def _circle_photo(self, fill, r=9):
        d = max(2, int(round(r * 2)))
        key = ("circle", d, fill)
        photo = self._img_cache.get(key)
        if photo is None:
            S = 4
            n = d + 2
            im = Image.new("RGBA", (n * S, n * S), (0, 0, 0, 0))
            ImageDraw.Draw(im).ellipse([S, S, (n - 1) * S, (n - 1) * S], fill=fill)
            im = im.resize((n, n), Image.LANCZOS)
            photo = ImageTk.PhotoImage(im)
            self._img_cache[key] = photo
        return photo

    def _circle(self, cv: tk.Canvas, cx, cy, r, fill, tags=()):
        return cv.create_image(round(cx), round(cy), image=self._circle_photo(fill, r), anchor="center", tags=tags)

    def _card_image(self, w: int, h: int, r: int, theme_name: str):
        """Cartão (sombra + corpo) como imagem PIL. Não toca no Tk: pode rodar em thread."""
        t = THEMES[theme_name]
        pad = 16
        # Sombra já na resolução final (é desfocada de qualquer forma): ~15x mais rápida
        # que desenhar a sombra em 4x e reduzir.
        sh = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
        alpha = 105 if theme_name == "claro" else 175
        ImageDraw.Draw(sh).rounded_rectangle(
            [pad, pad + 4, pad + w - 1, pad + h + 3],
            radius=r, fill=_hex_rgba(t["shadow"], alpha),
        )
        sh = sh.filter(ImageFilter.GaussianBlur(radius=6))
        # Corpo com supersampling 4x e redução por média de área (BOX): borda suave e rápida.
        S = 4
        body = Image.new("RGBA", ((w + 2 * pad) * S, (h + 2 * pad) * S), (0, 0, 0, 0))
        ImageDraw.Draw(body).rounded_rectangle(
            [pad * S, pad * S, (pad + w) * S - 1, (pad + h) * S - 1],
            radius=r * S, fill=t["card"], outline=t["card_border"], width=S,
        )
        body = body.resize((w + 2 * pad, h + 2 * pad), Image.BOX)
        sh.alpha_composite(body)
        return sh, pad

    def _card(self, x0, y0, x1, y1, r=16) -> None:
        t = self.t
        w, h = int(round(x1 - x0)), int(round(y1 - y0))
        key = ("card", w, h, r, t["card"], t["card_border"], t["shadow"], self.theme_name)
        cached = self._img_cache.get(key)
        if cached is None:
            im = self._card_pre.pop(key, None)
            if im is None:
                im, pad = self._card_image(w, h, r, self.theme_name)
            else:
                pad = 16
            cached = (ImageTk.PhotoImage(im), pad)
            self._img_cache[key] = cached
        photo, pad = cached
        self.canvas.create_image(x0 - pad, y0 - pad, image=photo, anchor="nw", tags=("draw",))

    def _prefetch_cards(self) -> None:
        """Pré-renderiza em segundo plano os cartões do outro tema (troca de tema instantânea)."""
        other = "escuro" if self.theme_name == "claro" else "claro"
        t = THEMES[other]
        jobs = []
        for name in ("status", "apps", "log"):
            x0, y0, x1, y1 = self.lay[name]
            w, h = int(round(x1 - x0)), int(round(y1 - y0))
            key = ("card", w, h, 16, t["card"], t["card_border"], t["shadow"], other)
            if key not in self._img_cache and key not in self._card_pre and key not in self._pre_pending:
                jobs.append((key, w, h))
        if not jobs:
            return
        self._pre_gen += 1
        gen = self._pre_gen
        self._pre_pending = {k for k, _, _ in jobs}

        def work():
            for key, w, h in jobs:
                if gen != self._pre_gen:
                    return
                try:
                    im, _ = self._card_image(w, h, 16, other)
                except Exception:
                    im = None
                if gen != self._pre_gen:
                    return
                if im is not None:
                    self._card_pre[key] = im
                    while len(self._card_pre) > 12:
                        self._card_pre.pop(next(iter(self._card_pre)))
                self._pre_pending.discard(key)

        try:
            threading.Thread(target=work, daemon=True).start()
        except Exception:
            self._pre_pending = set()

    def _compute_layout(self) -> dict:
        W, H = self.canvas.winfo_width(), self.canvas.winfo_height()
        if not self.canvas.winfo_ismapped() or W < 900 or H < 760:
            # Janela ainda não apareceu (ou o canvas ainda não recebeu o tamanho real):
            # usa o tamanho inicial (o mesmo de _build_ui) para o primeiro desenho já
            # sair na proporção certa, sem precisar redesenhar depois.
            W, H = self._win_size
        self.W, self.H = W, H
        x0, x1 = 22, W - 22
        wrap = max(200, (x1 - x0) - 44)
        detail = self._ui.get("detail") or ""
        detail_h = 0
        if self._ui.get("show_detail") and detail:
            lines = max(1, math.ceil(self.f_small.measure(detail) / wrap))
            detail_h = 18 * lines + 8
        retry_h = 42 if self._ui.get("retry") else 0
        status_y0 = 110
        status_y1 = status_y0 + 123 + detail_h + retry_h
        apps_y0 = status_y1 + 15
        log_y1 = H - 25
        log_y0 = log_y1 - 185
        apps_y1 = log_y0 - 15
        self.lay = {
            "x0": x0, "x1": x1, "w": x1 - x0, "wrap": wrap, "detail_h": detail_h,
            "status": (x0, status_y0, x1, status_y1),
            "apps": (x0, apps_y0, x1, apps_y1),
            "log": (x0, log_y0, x1, log_y1),
        }
        return self.lay

    def _draw_all(self) -> None:
        self._compute_layout()
        self._last_status_y1 = self.lay["status"][3]
        cv = self.canvas
        cv.delete("draw")
        self._reset_btn_dy("action_bg", "retry_bg", "ubuntu_bg", "refresh_bg", "add_bg", "adv_bg", "theme_bg", "lang_bg", "update_bg")
        # As chaves do cache já incluem cores e tamanhos, então trocar de tema ou de
        # idioma não precisa descartar nada: só um tamanho novo invalida o cache.
        draw_key = (self.W, self.H)
        if draw_key != self._last_draw_key:
            self._last_draw_key = draw_key
            self._img_cache.clear()
            self._card_pre.clear()
            self._pre_pending.clear()
            self._pre_gen += 1
        if len(self._img_cache) > 600:
            self._img_cache.clear()
        cv.configure(bg=self.t["bg"])
        self._draw_header()
        for key in ("status", "apps", "log"):
            self._card(*self.lay[key])
        self._draw_status()
        self._draw_apps_chrome()
        self._draw_log_chrome()
        self._place_widgets()
        self._render_apps_list()
        self._update_log_thumb()
        self._prefetch_cards()

    def _draw_header(self) -> None:
        t = self.t
        cv = self.canvas
        logo = self._load_logo(46)
        if logo is not None:
            cv.create_image(42, 26, image=logo, anchor="nw", tags=("draw",))
        cv.create_text(
            44, 88, text=self.tr("subtitle"),
            anchor="w", fill=t["text_soft"], font=self.f_sub, tags=("draw",),
        )
        bx, by = self.W - 40 - 42, 28
        self._button_bg(cv, bx, by, bx + 42, by + 42, 12, t["card"], t["btn_hover"], ("draw", "theme_btn"), "theme_bg", t["card_border"], 1)
        if self.theme_name == "claro":
            self._draw_icon(cv, "moon", bx + 21, by + 21, t["text_soft"], ("draw", "theme_btn"), bg=t["card"])
        else:
            self._draw_icon(cv, "sun", bx + 21, by + 21, t["text_soft"], ("draw", "theme_btn"))
        lang = i18n.LANG_BY_CODE[self.lang]
        name_w = self.f_lang.measure(lang["name"])
        lw = 14 + 18 + 8 + 20 + 8 + name_w + 8 + 10 + 12
        lx1 = bx - 10
        lx0 = lx1 - lw
        self._lang_btn_rect = (lx0, by, lw, 42)
        self._button_bg(cv, lx0, by, lx1, by + 42, 12, t["card"], t["btn_hover"], ("draw", "lang_btn"), "lang_bg", t["card_border"], 1)
        self._draw_icon(cv, "globe", lx0 + 14 + 9, by + 21, t["text_soft"], ("draw", "lang_btn"))
        flag = self._get_flag(self.lang, 20, 14)
        if flag is not None:
            cv.create_image(lx0 + 14 + 18 + 8, by + 14, image=flag, anchor="nw", tags=("draw", "lang_btn"))
        cv.create_text(lx0 + 14 + 18 + 8 + 20 + 8, by + 21, text=lang["name"], anchor="w", fill=t["text"], font=self.f_lang, tags=("draw", "lang_btn"))
        cx = lx1 - 12 - 5
        cv.create_line(cx - 4, by + 18, cx, by + 23, cx + 4, by + 18, fill=t["text_muted"], width=1.8, capstyle="round", joinstyle="round", tags=("draw", "lang_btn"))
        # Versao do Tunelito; quando ha atualizacao vira o botao "Atualizar".
        if self.update_info:
            txt = self.tr("hdr_update", version=str(self.update_info.get("version") or ""))
            tw = self.f_btn_small.measure(txt)
            ux1 = self.W - 40
            ux0 = ux1 - (tw + 46)
            uy0, uy1 = 76, 100
            self._button_bg(cv, ux0, uy0, ux1, uy1, 9, t["btn_bg"], t["btn_hover"], ("draw", "update_btn"), "update_bg", t["btn_border"], 1)
            self._draw_icon(cv, "refresh", ux0 + 18, uy0 + 12, t["btn_text"], ("draw", "update_btn"), size=16)
            cv.create_text(ux0 + 32, uy0 + 12, text=txt, anchor="w", fill=t["btn_text"], font=self.f_btn_small, tags=("draw", "update_btn"))
        else:
            cv.create_text(self.W - 40, 88, text=f"v{APP_VERSION}", anchor="e", fill=t["text_muted"], font=self.f_small, tags=("draw",))

    def _load_logo(self, height: int, path=None):
        path = path or self.t["logo"]
        key = (str(path), height)
        if key in self._logo_cache:
            return self._logo_cache[key]
        photo = None
        try:
            im = Image.open(path).convert("RGBA")
            w = max(1, round(im.width * height / im.height))
            im = im.resize((w, height), Image.LANCZOS)
            photo = ImageTk.PhotoImage(im)
        except Exception:
            photo = None
        self._logo_cache[key] = photo
        return photo

    def _draw_status(self) -> None:
        cv = self.canvas
        cv.delete("status")
        self._reset_btn_dy("action_bg", "retry_bg", "ubuntu_bg")
        t = self.t
        ui = self._ui
        x0, y0, x1, y1 = self.lay["status"]
        text, kind = ui.get("pill", (self.tr("pill_off"), "off"))
        bg, border, fg, dot = {
            "on": (t["green_bg"], t["green_border"], t["green_text"], t["green_dot"]),
            "off": (t["pill_off_bg"], t["pill_off_border"], t["pill_off_text"], t["pill_off_dot"]),
            "warn": (t["pill_warn_bg"], t["pill_warn_border"], t["pill_warn_text"], t["pill_warn_dot"]),
            "err": (t["pill_err_bg"], t["pill_err_border"], t["pill_err_text"], t["pill_err_dot"]),
        }.get(kind, (t["pill_off_bg"], t["pill_off_border"], t["pill_off_text"], t["pill_off_dot"]))
        px, py = x0 + 22, y0 + 22
        pw = 32 + self.f_pill.measure(text) + 16
        self._rr(cv, px, py, px + pw, py + 34, 17, fill=bg, outline=border, width=1.5, tags=("draw", "status"))
        self._circle(cv, px + 18, py + 17, 5, dot, ("draw", "status"))
        cv.create_text(px + 32, py + 17, text=text, anchor="w", fill=fg, font=self.f_pill, tags=("draw", "status"))

        cx, cy = x0 + 22, y0 + 68
        for ctext, cicon in ui.get("chips", []):
            cw = self._draw_chip(cx, cy, ctext, cicon)
            cx += cw + 10

        btext, bkind = ui.get("btn", (self.tr("btn_connect"), "disabled"))
        bw = max(170, 44 + self.f_btn.measure(btext) + 18)
        bx1 = x1 - 24
        bx0 = bx1 - bw
        by0 = y0 + 40
        by1 = by0 + 44
        if bkind == "red":
            fill, hover, fg = t["red"], t["red_hover"], t["red_text"]
        elif bkind == "green":
            fill, hover, fg = t["green_btn"], t["green_btn_hover"], "#FFFFFF"
        else:
            fill, hover, fg = t["disabled_bg"], t["disabled_bg"], t["disabled_text"]
        self._button_bg(cv, bx0, by0, bx1, by1, 10, fill, hover, ("draw", "status", "action_btn"), "action_bg")
        self._draw_icon(cv, "power", bx0 + 26, by0 + 22, fg, ("draw", "status", "action_btn"))
        cv.create_text(bx0 + 44, by0 + 22, text=btext, anchor="w", fill=fg, font=self.f_btn, tags=("draw", "status", "action_btn"))

        if ui.get("show_detail") and ui.get("detail"):
            dy = y0 + 108
            dcolor = t["pill_warn_text"] if ui.get("detail_warn") else t["text_soft"]
            cv.create_text(
                x0 + 22, dy, text=ui["detail"], anchor="nw", fill=dcolor, font=self.f_small,
                width=self.lay["wrap"], tags=("draw", "status"),
            )
        if ui.get("retry"):
            ry = y0 + 108 + self.lay["detail_h"]
            rx = x0 + 22
            rw = 24 + self.f_btn_small.measure(ui["retry"]) + 12
            self._button_bg(cv, rx, ry, rx + rw, ry + 32, 9, t["btn_bg"], t["btn_hover"], ("draw", "status", "retry_btn"), "retry_bg", t["btn_border"], 1)
            cv.create_text(rx + rw / 2, ry + 16, text=ui["retry"], anchor="center", fill=t["btn_text"], font=self.f_btn_small, tags=("draw", "status", "retry_btn"))
            if ui.get("ubuntu"):
                ux = rx + rw + 10
                uw = 24 + self.f_btn_small.measure(self.tr("btn_open_wizard")) + 12
                self._button_bg(cv, ux, ry, ux + uw, ry + 32, 9, t["btn_bg"], t["btn_hover"], ("draw", "status", "ubuntu_btn"), "ubuntu_bg", t["btn_border"], 1)
                cv.create_text(ux + uw / 2, ry + 16, text=self.tr("btn_open_wizard"), anchor="center", fill=t["btn_text"], font=self.f_btn_small, tags=("draw", "status", "ubuntu_btn"))

    def _draw_chip(self, x, y, text, icon) -> float:
        t = self.t
        cv = self.canvas
        tw = self.f_chip.measure(text)
        w = 12 + 16 + 8 + tw + 14
        self._rr(cv, x, y, x + w, y + 34, 9, fill=t["chip_bg"], outline=t["chip_border"], width=1, tags=("draw", "status"))
        self._draw_icon(cv, "pulse" if icon == "pulse" else "arch", x + 20, y + 17, t["chip_icon"], ("draw", "status"))
        cv.create_text(x + 36, y + 17, text=text, anchor="w", fill=t["chip_text"], font=self.f_chip, tags=("draw", "status"))
        return w

    def _draw_apps_chrome(self) -> None:
        cv = self.canvas
        t = self.t
        cv.delete("appschrome")
        self._reset_btn_dy("refresh_bg", "add_bg")
        x0, y0, x1, y1 = self.lay["apps"]
        cv.create_text(x0 + 22, y0 + 30, text=self.tr("apps_title"), anchor="w", fill=t["text"], font=self.f_title, tags=("draw", "appschrome"))
        sx0, sy0, sx1, sy1 = x0 + 22, y0 + 57, x0 + 22 + 330, y0 + 95
        self._rr(cv, sx0, sy0, sx1, sy1, 10, fill=t["input_bg"], outline=t["input_border"], width=1, tags=("draw", "appschrome", "search_bg"))
        self._draw_icon(cv, "search", sx0 + 20, sy0 + 19, t["placeholder"], ("draw", "appschrome", "search_bg"))

        rb_h = 38
        rb_w = max(116, 40 + self.f_btn_small.measure(self.tr("btn_refresh")) + 16)
        ab_w = max(148, 40 + self.f_btn_small.measure(self.tr("btn_add_app")) + 16)
        rb_x1 = x1 - 22 - ab_w - 10
        rb_x0 = rb_x1 - rb_w
        self._button_bg(cv, rb_x0, sy0, rb_x1, sy0 + rb_h, 10, t["btn_bg"], t["btn_hover"], ("draw", "appschrome", "refresh_btn"), "refresh_bg", t["btn_border"], 1)
        self._draw_icon(cv, "refresh", rb_x0 + 24, sy0 + 19, t["btn_text"], ("draw", "appschrome", "refresh_btn"))
        cv.create_text(rb_x0 + 40, sy0 + 19, text=self.tr("btn_refresh"), anchor="w", fill=t["btn_text"], font=self.f_btn_small, tags=("draw", "appschrome", "refresh_btn"))

        ab_x1 = x1 - 22
        ab_x0 = ab_x1 - ab_w
        self._button_bg(cv, ab_x0, sy0, ab_x1, sy0 + rb_h, 10, t["accent"], t["accent_hover"], ("draw", "appschrome", "add_btn"), "add_bg")
        self._draw_icon(cv, "plus", ab_x0 + 24, sy0 + 19, "#FFFFFF", ("draw", "appschrome", "add_btn"))
        cv.create_text(ab_x0 + 40, sy0 + 19, text=self.tr("btn_add_app"), anchor="w", fill="#FFFFFF", font=self.f_btn_small, tags=("draw", "appschrome", "add_btn"))

    def _draw_log_chrome(self) -> None:
        cv = self.canvas
        t = self.t
        cv.delete("logchrome")
        self._reset_btn_dy("adv_bg")
        x0, y0, x1, y1 = self.lay["log"]
        cv.create_text(x0 + 22, y0 + 22, text=self.tr("log_title"), anchor="w", fill=t["text"], font=self.f_title, tags=("draw", "logchrome"))
        ab_w, ab_h = max(108, 38 + self.f_btn_small.measure(self.tr("advanced_title")) + 14), 34
        ab_x1 = x1 - 22
        ab_x0 = ab_x1 - ab_w
        ab_y0 = y0 + 12
        self._button_bg(cv, ab_x0, ab_y0, ab_x1, ab_y0 + ab_h, 9, t["btn_bg"], t["btn_hover"], ("draw", "logchrome", "adv_btn"), "adv_bg", t["btn_border"], 1)
        self._draw_icon(cv, "gear", ab_x0 + 22, ab_y0 + 17, t["btn_text"], ("draw", "logchrome", "adv_btn"))
        cv.create_text(ab_x0 + 38, ab_y0 + 17, text=self.tr("advanced_title"), anchor="w", fill=t["btn_text"], font=self.f_btn_small, tags=("draw", "logchrome", "adv_btn"))
        self._rr(cv, x0 + 22, y0 + 50, x1 - 22, y0 + 176, 10, fill=t["log_bg"], outline="", tags=("draw", "logchrome"))

    def _place_widgets(self) -> None:
        x0, y0, x1, y1 = self.lay["apps"]
        self.canvas.coords(self._search_win, x0 + 22 + 36, y0 + 57 + 7)
        self.canvas.itemconfigure(self._search_win, width=330 - 36 - 12, height=24)
        self.canvas.coords(self._ph_win, x0 + 22 + 38, y0 + 57 + 7)
        self.canvas.itemconfigure(self._ph_win, width=330 - 38 - 14, height=24)
        self._update_placeholder()
        lx0, ly0, lx1, ly1 = self.lay["log"]
        self.canvas.coords(self._log_win, lx0 + 34, ly0 + 58)
        self.canvas.itemconfigure(self._log_win, width=(lx1 - lx0) - 34 - 42, height=110)
        ax0, ay0, ax1, ay1 = self.lay["apps"]
        self.list_canvas.place(x=ax0 + 16, y=ay0 + 104, width=(ax1 - ax0) - 32, height=max(60, (ay1 - ay0) - 114))

    # ---------- Ícones (Pillow, supersampling 4x) ----------
    def _icon_photo(self, name: str, color: str, size: int = 32, bg: str | None = None):
        key = ("icon", name, color, size, bg)
        photo = self._img_cache.get(key)
        if photo is not None:
            return photo
        S = 4
        N = size * S
        im = Image.new("RGBA", (N, N), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        c = N / 2
        k = size / 32.0

        def pt(x, y):
            return (c + x * k * S, c + y * k * S)

        def L(pts, width, fill=None):
            w = max(1, int(round(width * k * S)))
            d.line([pt(x, y) for x, y in pts], fill=fill or color, width=w, joint="curve")
            for x, y in (pts[0], pts[-1]):
                px, py = pt(x, y)
                rr = w / 2
                d.ellipse([px - rr, py - rr, px + rr, py + rr], fill=fill or color)

        def E(ox, oy, rx, ry=None, outline=None, width=0, fill=None):
            ry = rx if ry is None else ry
            x0, y0 = pt(ox - rx, oy - ry)
            x1, y1 = pt(ox + rx, oy + ry)
            d.ellipse([x0, y0, x1, y1], outline=outline, fill=fill, width=max(1, int(round(width * k * S))) if outline else 0)

        def A(ox, oy, r, start, end, width):
            x0, y0 = pt(ox - r, oy - r)
            x1, y1 = pt(ox + r, oy + r)
            d.arc([x0, y0, x1, y1], start=start, end=end, fill=color, width=max(1, int(round(width * k * S))))

        def PG(pts, fill=None):
            d.polygon([pt(x, y) for x, y in pts], fill=fill or color)

        if name == "power":
            A(0, 0, 7, 300, 240, 2)
            L([(0, -8), (0, -1)], 2)
        elif name == "pulse":
            L([(-8, 0), (-5, 0), (-3, -5), (-1, 5), (1, -3), (3, 0), (8, 0)], 1.6)
        elif name == "arch":
            A(0, 0, 7, 180, 360, 2)
            A(0, 0, 3, 180, 360, 1.6)
            L([(-8, 7), (8, 7)], 2)
        elif name == "search":
            E(-1, -1, 5, outline=color, width=1.6)
            L([(2.5, 2.5), (7, 7)], 1.8)
        elif name == "refresh":
            A(0, 0, 6, 35, 320, 1.8)
            PG([(1, -9), (8, -7), (4, -1)])
        elif name == "plus":
            L([(-6, 0), (6, 0)], 2)
            L([(0, -6), (0, 6)], 2)
        elif name == "gear":
            E(0, 0, 5, outline=color, width=1.6)
            E(0, 0, 1.8, outline=color, width=1.4)
            for i in range(8):
                ang = math.radians(i * 45)
                L([(5 * math.cos(ang), 5 * math.sin(ang)), (7.4 * math.cos(ang), 7.4 * math.sin(ang))], 2.2)
        elif name == "moon":
            E(0, 0, 6, fill=color)
            E(4, -3, 5, fill=bg or "#000000")
        elif name == "sun":
            E(0, 0, 3.5, fill=color)
            for i in range(8):
                ang = math.radians(i * 45)
                L([(6 * math.cos(ang), 6 * math.sin(ang)), (8.6 * math.cos(ang), 8.6 * math.sin(ang))], 1.8)
        elif name == "globe":
            E(0, 0, 7, outline=color, width=1.6)
            E(0, 0, 3, 7, outline=color, width=1.4)
            L([(-7, 0), (7, 0)], 1.4)
            L([(-6, -3.5), (6, -3.5)], 1.2)
            L([(-6, 3.5), (6, 3.5)], 1.2)
        elif name == "check":
            L([(-6, 0), (-1, 5), (8, -6)], 2.2)
        im = im.resize((size, size), Image.LANCZOS)
        photo = ImageTk.PhotoImage(im)
        self._img_cache[key] = photo
        return photo

    def _draw_icon(self, cv, name, cx, cy, color, tags, size=32, bg=None):
        photo = self._icon_photo(name, color, size, bg)
        return cv.create_image(round(cx), round(cy), image=photo, anchor="center", tags=tags)

    # ---------- Lista de aplicativos ----------
    def _render_apps_list(self) -> None:
        cv = self.list_canvas
        if cv is None:
            return
        self._cancel_tweens("switch")
        self._cancel_tweens("rowhover")
        cv.delete("all")
        t = self.t
        cv.configure(bg=t["card"])
        w = max(cv.winfo_width(), 100)
        h = max(cv.winfo_height(), 50)
        self._list_h = h
        term = self.search_var.get().strip().lower()
        rows = [a for a in self.apps if not term or term in f"{a.get('name', '')} {a.get('exe', '')}".lower()]
        self._visible_apps = rows
        content_h = len(rows) * self.ROW_H
        self._list_content_h = content_h
        self._list_scroll = max(0, min(self._list_scroll, max(0, content_h - h)))
        if not rows:
            msg = self.tr("loading_apps") if not self.apps else self.tr("no_apps")
            cv.create_text(w / 2, min(h / 2, 80), text=msg, fill=t["text_muted"], font=self.f_sub)
            return
        y = -self._list_scroll
        for app in rows:
            if y + self.ROW_H > 0 and y < h:
                self._draw_row(cv, app, 0, y, w, self.ROW_H)
            y += self.ROW_H
        self._draw_list_scrollbar(cv, w, h)

    def _draw_row(self, cv, app, x, y, w, h) -> None:
        t = self.t
        key = app["exe"].lower()
        on = key in self.selected
        tags = ("row:" + key,)
        self._row_hover_val[key] = 1.0 if key == self._hover_row else 0.0
        cv.create_rectangle(x, y, x + w, y + h, fill=t["row_hover"] if key == self._hover_row else t["card"], outline="", tags=("rowbg:" + key,) + tags)
        cv.create_line(x + 6, y + h - 0.5, x + w - 14, y + h - 0.5, fill=t["row_sep"], width=1, tags=tags)
        icon = self._get_app_icon(app, 32)
        if icon is not None:
            cv.create_image(x + 6, y + 11, image=icon, anchor="nw", tags=tags)
        sw_x = x + w - 14 - 44
        name = app.get("name") or app["exe"]
        exe_txt = f"({app['exe']})"
        exe_w = self.f_exe.measure(exe_txt)
        avail = sw_x - 12 - (x + 48) - exe_w - 10
        if app.get("running"):
            avail -= self.f_tiny.measure(self.tr("running")) + 22 + 12
        if self.f_name.measure(name) > avail > 30:
            while len(name) > 3 and self.f_name.measure(name + "…") > avail:
                name = name[:-1]
            name += "…"
        cv.create_text(x + 48, y + h / 2, text=name, anchor="w", fill=t["text"], font=self.f_name, tags=tags)
        nw = self.f_name.measure(name)
        cv.create_text(x + 48 + nw + 8, y + h / 2, text=exe_txt, anchor="w", fill=t["text_muted"], font=self.f_exe, tags=tags)
        if app.get("running"):
            ptext = self.tr("running")
            pw = self.f_tiny.measure(ptext) + 22
            px1 = sw_x - 12
            px0 = px1 - pw
            self._rr(cv, px0, y + 15, px1, y + 39, 12, fill=t["run_bg"], outline="", tags=tags)
            cv.create_text((px0 + px1) / 2, y + 27, text=ptext, anchor="center", fill=t["run_text"], font=self.f_tiny, tags=tags)
        self._draw_switch(cv, sw_x, y + 15, on, tags=("switch:" + key,) + tags, key=key)
        cv.tag_bind("row:" + key, "<Button-1>", lambda e, k=key: self._toggle_app(k))

    def _draw_switch(self, cv, x, y, on, tags, key=None) -> None:
        t = self.t
        w, h = 44, 24
        track = t["switch_on"] if on else t["switch_off_track"]
        knob = t["switch_knob_on"] if on else t["switch_off_knob"]
        kx = x + (w - 12 if on else 12)
        ttags = tags + (("swtrack:" + key,) if key else ())
        ktags = tags + (("swknob:" + key,) if key else ())
        self._rr(cv, x, y, x + w, y + h, h / 2, fill=track, outline="", tags=ttags)
        self._circle(cv, kx, y + h / 2, 9, knob, ktags)
        if key:
            self._switch_pos[key] = 1.0 if on else 0.0

    def _draw_list_scrollbar(self, cv, w, h) -> None:
        if self._list_content_h <= h:
            self._list_thumb_h = 0
            return
        t = self.t
        thumb_h = max(30, h * h / self._list_content_h)
        self._list_thumb_h = thumb_h
        max_off = h - thumb_h
        denom = max(1, self._list_content_h - h)
        ty = max_off * (self._list_scroll / denom)
        self._rr(cv, w - 6, ty, w - 2, ty + thumb_h, 2, fill=t["scrollbar"], tags=("list_thumb",))

    def _get_app_icon(self, app: dict, size: int = 32):
        key = app["exe"].lower()
        cache_key = (key, size)
        if cache_key in self._icon_cache:
            return self._icon_cache[cache_key]
        path = self._resolve_exe_path(app)
        png_path = ICON_CACHE_DIR / f"{key}-{size}.png"
        im = None
        if png_path.exists():
            try:
                im = Image.open(png_path).convert("RGBA")
            except Exception:
                im = None
        if im is None and path:
            im = extract_icon_image(path, size)
            if im is not None:
                try:
                    ICON_CACHE_DIR.mkdir(parents=True, exist_ok=True)
                    im.save(png_path)
                except Exception:
                    pass
        if im is None:
            im = fallback_icon(app.get("name") or app["exe"], size)
        try:
            photo = ImageTk.PhotoImage(im)
        except Exception:
            photo = None
        self._icon_cache[cache_key] = photo
        return photo

    def _resolve_exe_path(self, app: dict) -> str | None:
        p = (app.get("path") or "").strip()
        if p and Path(p).exists():
            return p
        exe = app.get("exe") or ""
        found = shutil.which(exe)
        if found:
            return found
        candidates = [
            Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Capy" / exe,
            Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Python" / "Python313" / exe,
            Path(r"C:\Program Files (x86)\Microsoft\Edge\Application") / exe,
            Path(r"C:\Program Files\Microsoft\Edge\Application") / exe,
        ]
        for c in candidates:
            if c.exists():
                return str(c)
        return None

    def _on_search_change(self) -> None:
        self._update_placeholder()
        self._list_scroll = 0
        self._render_apps_list()

    def _update_placeholder(self) -> None:
        try:
            focused = self.root.focus_get() is self.search_entry
        except Exception:
            focused = False
        show = (not self.search_var.get()) and not focused
        self.canvas.itemconfigure(self._ph_win, state="normal" if show else "hidden")

    def _on_list_configure(self, event=None) -> None:
        self._render_apps_list()

    def _on_list_wheel(self, event) -> None:
        if self._list_content_h <= self._list_h:
            return
        step = int(-event.delta / 120) * 2 * self.ROW_H
        self._list_scroll = max(0, min(self._list_scroll + step, max(0, self._list_content_h - self._list_h)))
        self._render_apps_list()

    def _on_list_motion(self, event) -> None:
        key = None
        if event is not None:
            cur = self.list_canvas.find_withtag("current")
            if cur:
                for tag in self.list_canvas.gettags(cur[0]):
                    if tag.startswith("row:"):
                        key = tag[4:]
                        break
        if key != self._hover_row:
            old = self._hover_row
            self._hover_row = key
            if old:
                self._fade_row(old, False)
            if key:
                self._fade_row(key, True)
            try:
                self.list_canvas.configure(cursor="hand2" if key else "")
            except Exception:
                pass

    def _fade_row(self, key: str, on: bool) -> None:
        cv = self.list_canvas
        if cv is None:
            return
        t = self.t
        start = self._row_hover_val.get(key, 0.0)
        end = 1.0 if on else 0.0
        if abs(start - end) < 0.01:
            return

        def apply(v):
            self._row_hover_val[key] = v
            try:
                cv.itemconfigure("rowbg:" + key, fill=mix(t["card"], t["row_hover"], v))
            except Exception:
                pass

        self._tween(("rowhover", key), 130, apply, start=start, end=end)

    def _on_thumb_down(self, event) -> None:
        self._thumb_drag = (event.y, self._list_scroll)

    def _on_thumb_move(self, event) -> None:
        if not self._thumb_drag or self._list_thumb_h <= 0:
            return
        start_y, start_scroll = self._thumb_drag
        max_off = max(1, self._list_h - self._list_thumb_h)
        denom = max(1, self._list_content_h - self._list_h)
        self._list_scroll = max(0, min(int(start_scroll + (event.y - start_y) * denom / max_off), denom))
        self._render_apps_list()

    def _toggle_app(self, key: str) -> None:
        if key in self.selected:
            self.selected.discard(key)
        else:
            self.selected.add(key)
        self._save_selection()
        self._refresh_status()
        self._animate_switch(key)

    def _animate_switch(self, key: str) -> None:
        cv = self.list_canvas
        if cv is None:
            return
        target = 1.0 if key in self.selected else 0.0
        start = self._switch_pos.get(key, 1.0 - target)
        if abs(start - target) < 0.01:
            return
        t = self.t
        off_track, on_track = t["switch_off_track"], t["switch_on"]
        off_knob, on_knob = t["switch_off_knob"], t["switch_knob_on"]
        try:
            coords = cv.coords("swtrack:" + key)
        except Exception:
            coords = ()
        if not coords:
            self._render_apps_list()
            return
        x0, y0 = coords[0] + 2, coords[1] + 2

        def apply(v):
            self._switch_pos[key] = v
            photo, _ = self._rr_photo(44, 24, 12, mix(off_track, on_track, v))
            cv.itemconfigure("swtrack:" + key, image=photo)
            cv.itemconfigure("swknob:" + key, image=self._circle_photo(mix(off_knob, on_knob, v)))
            cv.coords("swknob:" + key, x0 + 12 + 20 * v, y0 + 12)

        self._tween(("switch", key), 170, apply, start=start, end=target, done=self._render_apps_list)

    def _save_selection(self) -> None:
        self.prefs["selecionados"] = sorted(self.selected)
        motor.save_prefs(self.prefs)

    def _add_app(self) -> None:
        path = filedialog.askopenfilename(
            parent=self.root,
            title=self.tr("dlg_choose_exe_title"),
            filetypes=[(self.tr("dlg_file_exe"), "*.exe"), (self.tr("dlg_file_all"), "*.*")],
        )
        if not path:
            return
        p = Path(path)
        exe = p.name
        extras = self.prefs.setdefault("apps_extras", [])
        if not any((e.get("exe") or "").lower() == exe.lower() for e in extras):
            extras.append({"name": p.stem, "exe": exe, "path": str(p)})
            motor.save_prefs(self.prefs)
        self.selected.add(exe.lower())
        self._save_selection()
        self._refresh_apps_async()
        self._log(self.tr("log_app_added", exe=exe))

    def _on_refresh(self) -> None:
        self._log(self.tr("log_refreshing_apps"))
        self._refresh_apps_async()

    # ---------- Log / status ----------
    def _log(self, msg: str, kind: str = "normal") -> None:
        stamp = time.strftime("%H:%M:%S")
        motor.log_line(APP_LOG, msg)
        diagnostico.log(msg, {"ok": "OK", "warn": "AVISO", "err": "ERRO"}.get(kind, "INFO"))
        try:
            self.log_text.configure(state="normal")
            self.log_text.insert("end", f"[{stamp}] ", ("time",))
            self.log_text.insert("end", msg + "\n", (kind,))
            lines = int(self.log_text.index("end-1c").split(".")[0])
            if lines > 600:
                self.log_text.delete("1.0", f"{lines - 500}.0")
            self.log_text.see("end")
            self.log_text.configure(state="disabled")
        except Exception:
            pass

    def _on_log_wheel(self, event) -> str:
        self.log_text.yview_scroll(int(-event.delta / 120), "units")
        return "break"

    def _on_log_yscroll(self, first, last) -> None:
        self._update_log_thumb(float(first), float(last))

    def _update_log_thumb(self, first: float | None = None, last: float | None = None) -> None:
        cv = self.canvas
        try:
            cv.delete("logthumb")
            if first is None or last is None:
                first, last = self.log_text.yview()
            span = last - first
            if span >= 0.999:
                return
            lx0, ly0, lx1, ly1 = self.lay["log"]
            y0 = ly0 + 58
            h = 110
            thumb_h = max(18, h * span)
            max_off = h - thumb_h
            denom = max(1e-6, 1 - span)
            ty = y0 + max_off * (first / denom)
            self._rr(cv, lx1 - 16, ty, lx1 - 12, ty + thumb_h, 2, fill=self.t["scrollbar"], tags=("draw", "logthumb"))
        except Exception:
            pass

    def _set_status(self, pill_key: str, pill_kind: str, detail: str, detail_key=None) -> None:
        self.pill = (pill_key, pill_kind)
        self.status_detail = detail
        self.detail_key = detail_key
        self._refresh_status()

    def _set_progress(self, text: str) -> None:
        self.progress_text = text
        self._refresh_status()

    def _show_retry(self, key: str = "btn_reconnect", show_ubuntu: bool = False) -> None:
        self.retry_text = key
        self.show_ubuntu = show_ubuntu
        self._refresh_status()

    def _hide_retry(self) -> None:
        self.retry_text = None
        self.show_ubuntu = False
        self._refresh_status()

    def _set_busy(self, busy: bool) -> None:
        self.busy = busy
        self._refresh_status()

    def _update_action_button(self) -> None:
        self._refresh_status()

    def _refresh_status(self) -> None:
        detail = self.status_detail
        if self.detail_key:
            try:
                detail = self.tr(self.detail_key[0], **self.detail_key[1])
            except Exception:
                pass
        detail_warn = False
        if self.progress_text:
            detail = self.progress_text
        if self.proton_connected and not self.vpn_on and not self.preparing and not self.retry_text:
            detail = self.tr("detail_proton_windows")
            detail_warn = True
        if self.vpn_on:
            delay = str(self.tunnel_delay) if self.tunnel_delay else "—"
            iface = self.physical_iface or "—"
            chips = [
                (self.tr("chip_tunnel_on", delay=delay, iface=iface), "pulse"),
                (self.tr("chip_tunnel_apps", apps=", ".join(sorted(self.selected)) or "—"), "arch"),
            ]
        else:
            iface = self.physical_iface or "—"
            chips = [(self.tr("chip_tunnel_off", iface=iface), "pulse"), (self.tr("chip_tunnel_none"), "arch")]
        show_detail = bool(detail) and (not self.vpn_on or bool(self.retry_text) or bool(self.progress_text))
        if self.busy:
            btn = (self.tr("btn_disconnecting") if self.busy_off else self.tr("btn_connecting"), "disabled")
        elif self.vpn_on:
            btn = (self.tr("btn_disconnect"), "red")
        elif self.ready and not self.preparing:
            btn = (self.tr("btn_connect"), "green")
        else:
            btn = (self.tr("btn_connect"), "disabled")
        self._ui = {
            "pill": (self.tr(self.pill[0]), self.pill[1]), "chips": chips, "detail": detail, "detail_warn": detail_warn,
            "show_detail": show_detail, "btn": btn, "retry": self.tr(self.retry_text) if self.retry_text else None, "ubuntu": self.show_ubuntu,
        }
        lay = self._compute_layout()
        if lay["status"][3] != self._last_status_y1:
            self._draw_all()
        else:
            self._draw_status()
            self._place_widgets()

    def _on_action(self) -> None:
        if self.busy:
            return
        if self.vpn_on:
            self._turn_off()
            return
        if not self.ready:
            if self.mode == motor.MODE_WSL and not self.preparing:
                self._start_prep()
            return
        self._turn_on()

    def _show_window(self) -> None:
        try:
            self._hidden = False
            self.root.deiconify()
            self.root.state("normal")
            self.root.lift()
            self.root.attributes("-topmost", True)
            self.root.after(500, lambda: self.root.attributes("-topmost", False))
            self.root.focus_force()
        except Exception:
            pass

    def _on_canvas_configure(self, event) -> None:
        if self._resize_job is not None:
            try:
                self.root.after_cancel(self._resize_job)
            except Exception:
                pass
        self._resize_job = self.root.after(50, self._draw_all)

    # ---------- Preparo automático ----------
    def _ensure_keepalive(self) -> None:
        if self.wsl_keepalive is not None and self.wsl_keepalive.poll() is None:
            return
        self._last_keepalive_try = time.time()
        self.wsl_keepalive = preparo.start_keepalive()

    def _start_prep(self) -> None:
        if self.mode != motor.MODE_WSL or self.preparing:
            return
        self.preparing = True
        self.ready = False
        self._prep_gen += 1
        gen = self._prep_gen
        self.retry_text = None
        self.show_ubuntu = False
        self.busy_off = False
        self.pill = ("pill_preparing", "warn")
        self.status_detail = self.tr("detail_prep_start")
        self.detail_key = ("detail_prep_start", {})
        self.progress_text = self.tr("detail_progress", text=self.tr("prep_starting_wsl"))
        self._refresh_status()
        self._log(self.tr("log_prep_start"))
        host = self.wsl_host_var.get().strip() or motor.WSL_SOCKS_HOST
        try:
            port = int(self.wsl_port_var.get() or motor.WSL_SOCKS_PORT)
        except ValueError:
            port = motor.WSL_SOCKS_PORT

        def progress(text: str) -> None:
            self.q.put(("prep_progress", (gen, text)))

        def worker() -> None:
            try:
                res = preparo.preparar_wsl(progress, host, port)
                self.q.put(("prep_ok", (gen, res)))
            except preparo.PrepError as e:
                if e.code != "connect":
                    threading.Thread(
                        target=diagnostico.snapshot,
                        args=(f"falha no preparo ({e.code}): {e.message}",),
                        daemon=True,
                    ).start()
                self.q.put(("prep_error", (gen, e.code, e.message)))
            except Exception as e:
                diagnostico.log_exc(f"erro inesperado no preparo: {e}")
                threading.Thread(
                    target=diagnostico.snapshot,
                    args=(f"erro inesperado no preparo: {e}",),
                    daemon=True,
                ).start()
                self.q.put(("prep_error", (gen, "generic", str(e))))

        threading.Thread(target=worker, daemon=True).start()

    def _retry_prep(self) -> None:
        if self.mode == motor.MODE_WSL:
            if preparo.needs_wizard():
                self._open_wizard()
                return
            self._start_prep()
        else:
            self._set_wireguard_ready()

    def _open_wizard(self) -> None:
        try:
            import wizard
            ok = wizard.run_modal(self.root)
        except Exception as e:
            self._log(str(e), kind="err")
            return
        if ok:
            self._start_prep()

    def _open_ubuntu(self) -> None:
        try:
            subprocess.Popen(["wsl.exe", "-d", preparo.WSL_DISTRO], creationflags=subprocess.CREATE_NEW_CONSOLE)
            self._log(self.tr("log_ubuntu_opened"))
        except Exception as e:
            self._log(self.tr("log_ubuntu_error", error=e), kind="err")

    def _show_ready_status(self, detail_key: str | None = None) -> None:
        if self.vpn_on:
            return
        info = self.proton_info or {}
        server = str(info.get("server_line") or info.get("server") or "Proton VPN")
        ip = str(info.get("proxy_ip") or info.get("ip") or "")
        if detail_key is None:
            detail_key = "detail_ready"
            kwargs = {"server": server, "ip": ip}
        else:
            kwargs = {}
        self._set_status("pill_off", "off", self.tr(detail_key, **kwargs), detail_key=(detail_key, kwargs))

    def _set_wireguard_ready(self) -> None:
        self.preparing = False
        self.progress_text = ""
        if not motor.WG_CONF.exists():
            self.ready = False
            self._set_status("pill_attention", "warn", self.tr("detail_wg_needed"), detail_key=("detail_wg_needed", {}))
            self._show_retry("btn_retry")
        else:
            try:
                wg = motor.parse_wireguard_conf(motor.WG_CONF)
                self.ready = True
                srv = f"{wg['server_ip']}:{wg['server_port']}"
                self._set_status("pill_off", "off", self.tr("detail_wg_ready", server=srv), detail_key=("detail_wg_ready", {"server": srv}))
                self._hide_retry()
            except Exception as e:
                self.ready = False
                self._set_status("pill_attention", "err", self.tr("detail_wg_invalid", error=e), detail_key=("detail_wg_invalid", {"error": str(e)}))
                self._show_retry("btn_retry")
        self._update_action_button()

    # ---------- Modo ----------
    def _on_mode_change(self) -> None:
        if self.vpn_on or self.busy or self.preparing:
            self.mode_var.set(self.mode)
            messagebox.showwarning(APP_TITLE, parent=self.root, message=self.tr("dlg_wait_mode"))
            return
        self.mode = self.mode_var.get()
        self.prefs["modo"] = self.mode
        motor.save_prefs(self.prefs)
        self._apply_mode_ui()
        self._log(self.tr("log_mode_selected", mode=self.tr("mode_wsl" if self.mode == motor.MODE_WSL else "mode_wg")))
        if self.mode == motor.MODE_WSL:
            self._start_prep()
        else:
            self._prep_gen += 1
            self._set_wireguard_ready()

    def _apply_mode_ui(self) -> None:
        if self.mode == motor.MODE_WSL:
            if self.proton_label is not None:
                self.proton_label.configure(text=self.tr("adv_proton_wsl"))
            self._update_wsl_status_label()
            if self._adv_alive():
                self._adv_refs["wg_card"].pack_forget()
                if not self._adv_refs["wsl_card"].winfo_ismapped():
                    self._adv_refs["wsl_card"].pack(fill="x", pady=(0, 10), before=self._adv_refs["session_card"])
        else:
            if self.proton_label is not None:
                self.proton_label.configure(text=self.tr("adv_proton_wg"))
            if self._adv_alive():
                self._adv_refs["wsl_card"].pack_forget()
                if not self._adv_refs["wg_card"].winfo_ismapped():
                    self._adv_refs["wg_card"].pack(fill="x", pady=(0, 10), before=self._adv_refs["session_card"])

    def _update_wsl_status_label(self) -> None:
        if self.wsl_status_label is None:
            return
        try:
            wsl = self.net_info.get("wsl") if isinstance(self.net_info, dict) else None
            if wsl:
                self.wsl_status_label.configure(
                    text=self.tr("adv_wsl_status", alias=wsl.get("alias"), ip=wsl.get("ip"), subnet=self.net_info.get("wsl_subnet") or "?")
                )
            else:
                self.wsl_status_label.configure(text=self.tr("adv_wsl_missing"))
        except Exception:
            pass

    def _test_proxy(self) -> None:
        host = self.wsl_host_var.get().strip() or motor.WSL_SOCKS_HOST
        try:
            port = int(self.wsl_port_var.get() or motor.WSL_SOCKS_PORT)
        except ValueError:
            port = motor.WSL_SOCKS_PORT
        self._log(self.tr("log_testing_proxy", host=host, port=port))

        def worker():
            ok, res = motor.test_socks_proxy(host, port, timeout=8)
            if ok:
                self.q.put(("log", self.tr("log_proxy_ok", ip=res)))
            else:
                self.q.put(("log", self.tr("log_proxy_fail", error=res)))

        threading.Thread(target=worker, daemon=True).start()

    # ---------- Config ----------
    def _load_config_label(self) -> None:
        if self.cfg_label is None:
            return
        if not motor.WG_CONF.exists():
            self.cfg_label.configure(text=self.tr("adv_wg_missing"))
            return
        try:
            wg = motor.parse_wireguard_conf(motor.WG_CONF)
            self.cfg_label.configure(
                text=self.tr("adv_wg_loaded", server=f"{wg['server_ip']}:{wg['server_port']}", addr=wg["addresses"][0])
            )
        except Exception as e:
            self.cfg_label.configure(text=self.tr("adv_wg_invalid", error=e))

    def _choose_config(self) -> None:
        path = filedialog.askopenfilename(
            parent=self.root,
            title=self.tr("dlg_choose_conf_title"),
            filetypes=[(self.tr("dlg_file_wg"), "*.conf"), (self.tr("dlg_file_all"), "*.*")],
        )
        if not path:
            return
        try:
            wg = motor.parse_wireguard_conf(Path(path))
            motor.ensure_dirs()
            shutil.copyfile(path, motor.WG_CONF)
            self._load_config_label()
            self._log(self.tr("log_config_imported", name=Path(path).name, server=f"{wg['server_ip']}:{wg['server_port']}"))
            if self.mode == motor.MODE_WIREGUARD:
                self._set_wireguard_ready()
        except Exception as e:
            messagebox.showerror(APP_TITLE, parent=self.root, message=self.tr("dlg_conf_error", error=e))

    # ---------- Tradução de mensagens do preparo/watchdog ----------
    def tr_progress(self, text: str) -> str:
        key = PROGRESS_KEYS.get(text)
        return self.tr(key) if key else text

    def tr_prep_error(self, code: str, message: str) -> str:
        msg = message or ""
        m = re.search(r"Detalhe:\s*(.*)$", msg)
        detail = m.group(1).strip() if m else ""
        if code == "wsl":
            return self.tr("err_wsl", detail=detail or self.tr("err_no_response"))
        if code == "proton_app":
            return self.tr("err_proton_app", detail=detail or self.tr("err_no_response"))
        if code == "login":
            suffix = (" " + self.tr("err_login_detail", detail=detail)) if detail else ""
            return self.tr("err_login", detail_suffix=suffix)
        if code == "wizard":
            return self.tr("err_wizard", detail=detail or self.tr("err_no_response"))
        if code == "cli":
            return self.tr("err_cli")
        if code == "connect":
            if "proton0" in msg:
                base = self.tr("err_connect_iface")
                return f"{base}{self.tr('err_login_detail', detail=detail)}" if detail else base
            return self.tr("err_connect", detail=detail or self.tr("err_no_response"))
        if code == "proxy":
            if "não está ativo" in msg:
                return self.tr("err_proxy_service", detail=detail or self.tr("err_no_response"))
            m2 = re.search(r"\(([^)]+)\)\s*não respondeu:\s*(.*)$", msg)
            if m2:
                hostport = m2.group(1)
                host, _, port = hostport.rpartition(":")
                return self.tr("err_proxy_timeout", host=host or hostport, port=port or "", error=m2.group(2).strip())
        return msg

    def tr_watchdog(self, msg: str) -> str:
        msg = (msg or "").strip()
        if not msg:
            return msg
        m = re.match(r"^Túnel ativo \(último teste: (\d+) ms\)\.$", msg)
        if m:
            return self.tr("wd_running", delay=m.group(1))
        if msg == "Túnel ativo.":
            return self.tr("wd_running_plain")
        if msg == "Iniciando túnel...":
            return self.tr("wd_starting")
        m = re.match(r"^O sing-box encerrou sozinho \(código (-?\d+)\)\. Fail-open aplicado\.$", msg)
        if m:
            return self.tr("wd_singbox_exited", code=m.group(1))
        if msg == "Desligado pelo usuário.":
            return self.tr("wd_user_off")
        if msg == "A janela da ferramenta foi fechada. Fail-open aplicado.":
            return self.tr("wd_gui_closed")
        if msg == "Tempo máximo de sessão atingido. Desligamento automático (fail-open).":
            return self.tr("wd_max_time")
        if msg == "O app Proton VPN do Windows foi conectado. Desligando a ferramenta (fail-open).":
            return self.tr("wd_proton_windows")
        if msg == "O túnel não iniciou a tempo. Fail-open aplicado.":
            return self.tr("wd_no_start")
        if msg == "O túnel parou de responder. Desligando por segurança (fail-open).":
            return self.tr("wd_no_response")
        m = re.match(r"^Túnel sem resposta \((\d+)/(\d+)\)\.$", msg)
        if m:
            return self.tr("wd_no_response_n", failures=m.group(1), total=m.group(2))
        if msg == "Watchdog interrompido. Fail-open aplicado.":
            return self.tr("wd_interrupted")
        return msg

    # ---------- Idioma ----------
    def _get_flag(self, code: str, w: int = 20, h: int = 14):
        key = (code, w, h)
        if key in self._flag_cache:
            return self._flag_cache[key]
        photo = None
        try:
            lang = i18n.LANG_BY_CODE.get(code) or {}
            path = i18n.FLAGS_DIR / f"{lang.get('flag', code)}.png"
            im = Image.open(path).convert("RGBA").resize((w, h), Image.LANCZOS)
            photo = ImageTk.PhotoImage(im)
        except Exception:
            photo = None
        self._flag_cache[key] = photo
        return photo

    def _lang_font(self, code: str, bold: bool = False):
        key = (code, bold)
        if key not in self._lang_fonts:
            fam = (i18n.LANG_BY_CODE.get(code) or {}).get("font", "Segoe UI")
            self._lang_fonts[key] = tkfont.Font(family=fam, size=10, weight="bold" if bold else "normal")
        return self._lang_fonts[key]

    def _icon_globe(self, cv, cx, cy, color, tags):
        cv.create_oval(cx - 7, cy - 7, cx + 7, cy + 7, outline=color, width=1.6, tags=tags)
        cv.create_oval(cx - 3, cy - 7, cx + 3, cy + 7, outline=color, width=1.4, tags=tags)
        cv.create_line(cx - 7, cy, cx + 7, cy, fill=color, width=1.4, tags=tags)
        cv.create_line(cx - 6, cy - 3.5, cx + 6, cy - 3.5, fill=color, width=1.2, tags=tags)
        cv.create_line(cx - 6, cy + 3.5, cx + 6, cy + 3.5, fill=color, width=1.2, tags=tags)

    def _close_lang_popup(self) -> None:
        self._cancel_tweens("langhover")
        pop = self.lang_popup
        self.lang_popup = None
        self._lang_cv = None
        self._lang_hover = None
        self._lang_toggle_pending = False
        if pop is not None:
            try:
                pop.grab_release()
            except Exception:
                pass
            try:
                if pop.winfo_exists():
                    pop.destroy()
            except Exception:
                pass

    @staticmethod
    def _point_in_rect(px: int, py: int, rect) -> bool:
        if not rect:
            return False
        x, y, w, h = rect
        return x <= px <= x + w and y <= py <= y + h

    def _lang_btn_screen_rect(self):
        """Retangulo do botao "Idioma" em coordenadas de tela (x, y, w, h)."""
        bx, by, bw, bh = self._lang_btn_rect
        if bw <= 0 or bh <= 0:
            return None
        try:
            return (self.root.winfo_rootx() + bx, self.root.winfo_rooty() + by, bw, bh)
        except Exception:
            return None

    def _on_lang_focus_out(self, event=None) -> None:
        """Fecha o popup quando o foco sai dele (clique em outro lugar).

        Excecoes: clique no proprio botao "Idioma" (o popup fecha no release
        do botao; se fechasse aqui, o release do botao reabriria o popup) e
        clique dentro do popup (quem trata e o _on_lang_click do canvas).
        """
        pop = self.lang_popup
        if pop is None:
            return
        try:
            px, py = self.root.winfo_pointerxy()
        except Exception:
            px, py = -1, -1
        if self._point_in_rect(px, py, self._lang_btn_screen_rect()):
            return
        try:
            rect = (pop.winfo_rootx(), pop.winfo_rooty(), pop.winfo_width(), pop.winfo_height())
        except Exception:
            rect = None
        if self._point_in_rect(px, py, rect):
            return
        self._close_lang_popup()

    def _on_lang_popup_press(self, event) -> None:
        """Clique fora do popup com o grab ativo (inclusive no botao Idioma).

        Com o grab do popup, cliques fora dele chegam aqui com
        event.widget == popup e as coordenadas de tela em x_root/y_root.
        Clique no botao "Idioma" fecha no release (se fechasse no press, o
        release do botao reabriria o popup).
        """
        if event.widget is not self.lang_popup:
            return
        if self._point_in_rect(event.x_root, event.y_root, self._lang_btn_screen_rect()):
            self._lang_toggle_pending = True
            return
        self._close_lang_popup()

    def _on_lang_popup_release(self, event) -> None:
        if event.widget is not self.lang_popup:
            return
        pending = self._lang_toggle_pending
        self._lang_toggle_pending = False
        if pending and not self._point_in_rect(event.x_root, event.y_root, self._lang_btn_screen_rect()):
            # Arrastou o mouse para fora do botao antes de soltar: mantem aberto.
            return
        self._close_lang_popup()

    def _open_lang_popup(self) -> None:
        if self.lang_popup is not None and self.lang_popup.winfo_exists():
            self._close_lang_popup()
            return
        t = self.t
        cols, rows = 2, 10
        col_w, row_h, pad, head_h = 252, 34, 12, 42
        pw = pad * 2 + col_w * cols
        ph = pad + head_h + rows * row_h + pad
        pop = tk.Toplevel(self.root)
        pop.overrideredirect(True)
        pop.configure(bg=t["bg"])
        pop.attributes("-topmost", True)
        bx, by, bw, bh = self._lang_btn_rect
        px = self.root.winfo_rootx() + bx + bw - pw
        py = self.root.winfo_rooty() + by + bh + 6
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        if px < 10:
            px = 10
        if px + pw > sw - 10:
            px = sw - pw - 10
        if py + ph > sh - 50:
            py = self.root.winfo_rooty() + by - ph - 6
        pop.geometry(f"{pw}x{ph}+{px}+{py}")
        cv = tk.Canvas(pop, bg=t["bg"], highlightthickness=0, bd=0)
        cv.pack(fill="both", expand=True)
        self.lang_popup = pop
        self._lang_cv = cv
        self._lang_toggle_pending = False
        self._draw_lang_popup()
        pop.bind("<Escape>", lambda e: self._close_lang_popup())
        cv.bind("<Button-1>", self._on_lang_click)
        cv.bind("<Motion>", self._on_lang_motion)
        pop.bind("<FocusOut>", self._on_lang_focus_out)
        pop.bind("<ButtonPress-1>", self._on_lang_popup_press)
        pop.bind("<ButtonRelease-1>", self._on_lang_popup_release)
        pop.focus_force()
        try:
            pop.update_idletasks()
            pop.grab_set()
        except Exception:
            pass
        self._fade_window(pop, 120)

    def _draw_lang_popup(self) -> None:
        cv = self._lang_cv
        if cv is None:
            return
        t = self.t
        cv.delete("all")
        pw = cv.winfo_width() or (12 * 2 + 252 * 2)
        ph = cv.winfo_height() or (12 + 42 + 10 * 34 + 12)
        self._rr(cv, 2, 4, pw - 2, ph - 2, 14, fill=mix(t["bg"], t["shadow"], 0.55))
        self._rr(cv, 2, 2, pw - 2, ph - 4, 14, fill=mix(t["bg"], t["shadow"], 0.32))
        self._rr(cv, 2, 0, pw - 2, ph - 6, 14, fill=t["card"], outline=t["card_border"], width=1)
        self._draw_icon(cv, "globe", 26, 26, t["text_soft"], ())
        cv.create_text(42, 26, text=self.tr("lang_title"), anchor="w", fill=t["text"], font=self.f_name)
        cv.create_line(16, 44, pw - 16, 44, fill=t["row_sep"], width=1)
        self._lang_rows = {}
        for i, lang in enumerate(i18n.LANGUAGES):
            col, row = i // 10, i % 10
            x0 = 12 + col * 252
            y0 = 52 + row * 34
            code = lang["code"]
            tags = ("lang:" + code,)
            self._lang_rows[code] = (x0, y0, x0 + 252, y0 + 34)
            self._lang_hover_val[code] = 1.0 if code == self._lang_hover else 0.0
            self._rr(cv, x0 + 2, y0 + 1, x0 + 250, y0 + 33, 8, fill=t["row_hover"] if code == self._lang_hover else t["card"], tags=("langbg:" + code,) + tags)
            flag = self._get_flag(code, 20, 14)
            if flag is not None:
                cv.create_image(x0 + 10, y0 + 10, image=flag, anchor="nw", tags=tags)
            cv.create_text(x0 + 40, y0 + 17, text=lang["name"], anchor="w", fill=t["text"], font=self._lang_font(code, code == self.lang), tags=tags)
            if code == self.lang:
                self._draw_icon(cv, "check", x0 + 232, y0 + 17, t["green_text"], tags, size=20)

    def _lang_code_at(self, x: int, y: int) -> str | None:
        for code, (x0, y0, x1, y1) in self._lang_rows.items():
            if x0 <= x <= x1 and y0 <= y <= y1:
                return code
        return None

    def _on_lang_motion(self, event) -> None:
        cv = self._lang_cv
        if cv is None:
            return
        code = self._lang_code_at(event.x, event.y)
        if code != self._lang_hover:
            old = self._lang_hover
            self._lang_hover = code
            if old:
                self._fade_lang_row(old, False)
            if code:
                self._fade_lang_row(code, True)
            try:
                cv.configure(cursor="hand2" if code else "")
            except Exception:
                pass

    def _fade_lang_row(self, code: str, on: bool) -> None:
        cv = self._lang_cv
        if cv is None:
            return
        t = self.t
        start = self._lang_hover_val.get(code, 0.0)
        end = 1.0 if on else 0.0
        if abs(start - end) < 0.01:
            return

        def apply(v):
            self._lang_hover_val[code] = v
            photo, _ = self._rr_photo(248, 32, 8, mix(t["card"], t["row_hover"], v))
            try:
                cv.itemconfigure("langbg:" + code, image=photo)
            except Exception:
                pass

        self._tween(("langhover", code), 120, apply, start=start, end=end)

    def _on_lang_click(self, event) -> None:
        code = self._lang_code_at(event.x, event.y)
        if code:
            self._set_language(code)
        else:
            self._close_lang_popup()

    def _set_language(self, code: str) -> None:
        self._close_lang_popup()
        if code not in i18n.LANG_BY_CODE or code == self.lang:
            return
        was_open = self._adv_alive()
        geo = None
        if was_open:
            geo = self.adv_win.geometry()
            self._close_advanced()
        self.lang = code
        self.i18n.set_language(code)
        self.prefs["idioma"] = code
        motor.save_prefs(self.prefs)
        self._init_fonts()
        self._apply_theme()
        if self.tray is not None:
            self.tray.set_tooltip(APP_TITLE)
        if was_open:
            self._open_advanced()
            if geo:
                self.adv_win.geometry(geo)
        self._log(self.tr("log_language_changed", language=i18n.LANG_BY_CODE[code]["name"]))

    # ---------- Avançado ----------
    def _adv_alive(self) -> bool:
        return self.adv_win is not None and bool(self.adv_win.winfo_exists())

    def _adv_card(self, parent) -> tk.Frame:
        t = self.t
        return tk.Frame(parent, bg=t["card"], highlightbackground=t["card_border"], highlightthickness=1)

    def _adv_entry(self, parent, var, width) -> tk.Entry:
        t = self.t
        return tk.Entry(
            parent, textvariable=var, width=width, bg=t["input_bg"], fg=t["text"], insertbackground=t["text"],
            relief="flat", highlightthickness=1, highlightbackground=t["input_border"], highlightcolor=t["accent"],
            font=self.f_sub, selectbackground=t["accent"], selectforeground="#FFFFFF",
        )

    def _fade_window(self, win, duration: int = 140) -> None:
        try:
            win.attributes("-alpha", 0.0)
        except Exception:
            return
        t0 = time.perf_counter()

        def tick():
            try:
                if not win.winfo_exists():
                    return
                t = min(1.0, (time.perf_counter() - t0) * 1000.0 / max(1, duration))
                win.attributes("-alpha", 0.15 + 0.85 * (1.0 - (1.0 - t) ** 3))
                if t < 1.0:
                    win.after(12, tick)
                else:
                    win.attributes("-alpha", 1.0)
            except Exception:
                pass

        win.after(12, tick)

    def _anim_tk_button(self, btn: tk.Button, base: str, hover: str, press: str) -> None:
        state = {"v": 0.0, "job": None}

        def apply(v):
            col = mix(base, hover, v) if v <= 1.0 else mix(hover, press, v - 1.0)
            try:
                btn.configure(bg=col, activebackground=col)
            except Exception:
                pass

        def go(target: float, duration: int = 130) -> None:
            if state["job"] is not None:
                try:
                    btn.after_cancel(state["job"])
                except Exception:
                    pass
            start = state["v"]
            t0 = time.perf_counter()

            def tick():
                t = min(1.0, (time.perf_counter() - t0) * 1000.0 / max(1, duration))
                e = 1.0 - (1.0 - t) ** 3
                state["v"] = start + (target - start) * e
                apply(state["v"])
                if t < 1.0:
                    state["job"] = btn.after(12, tick)
                else:
                    state["job"] = None
                    state["v"] = target

            state["job"] = btn.after(12, tick)

        def release(_e):
            try:
                under = btn.winfo_containing(btn.winfo_pointerx(), btn.winfo_pointery())
            except Exception:
                under = None
            go(1.0 if under is btn else 0.0, 150)

        btn.bind("<Enter>", lambda e: go(1.0, 140), add="+")
        btn.bind("<Leave>", lambda e: go(0.0, 140), add="+")
        btn.bind("<ButtonPress-1>", lambda e: go(2.0, 80), add="+")
        btn.bind("<ButtonRelease-1>", release, add="+")

    def _adv_button(self, parent, text, cmd) -> tk.Button:
        t = self.t
        btn = tk.Button(
            parent, text=text, command=cmd, bg=t["btn_bg"], fg=t["btn_text"], activebackground=t["btn_hover"],
            activeforeground=t["btn_text"], relief="flat", font=self.f_btn_small, padx=12, pady=6,
            cursor="hand2", highlightthickness=0, bd=0,
        )
        self._anim_tk_button(btn, t["btn_bg"], t["btn_hover"], mix(t["btn_hover"], "#000000", 0.12))
        return btn

    def _open_advanced(self) -> None:
        if self._adv_alive():
            self.adv_win.deiconify()
            self.adv_win.lift()
            self.adv_win.focus_force()
            return
        t = self.t
        win = tk.Toplevel(self.root)
        win.title(f"{APP_NAME} — {self.tr('advanced_title')}")
        win.configure(bg=t["bg"])
        w, h = 780, 600
        try:
            rx, ry = self.root.winfo_rootx(), self.root.winfo_rooty()
            rw, rh = self.root.winfo_width(), self.root.winfo_height()
            px, py = rx + max(0, (rw - w) // 2), ry + max(0, (rh - h) // 2)
        except Exception:
            px, py = 200, 120
        win.geometry(f"{w}x{h}+{px}+{py}")
        win.minsize(720, 540)
        win.transient(self.root)
        apply_window_icon(win)
        set_dark_titlebar(win, self.theme_name == "escuro")
        self.adv_win = win
        win.protocol("WM_DELETE_WINDOW", self._close_advanced)
        outer = tk.Frame(win, bg=t["bg"])
        outer.pack(fill="both", expand=True, padx=18, pady=16)
        tk.Label(outer, text=self.tr("adv_title"), bg=t["bg"], fg=t["text"], font=self.f_title).pack(anchor="w", pady=(0, 10))

        mode_card = self._adv_card(outer)
        mode_card.pack(fill="x", pady=(0, 10))
        tk.Label(mode_card, text=self.tr("adv_mode_title"), bg=t["card"], fg=t["text"], font=self.f_name).pack(anchor="w", padx=14, pady=(12, 6))
        row = tk.Frame(mode_card, bg=t["card"])
        row.pack(fill="x", padx=14, pady=(0, 12))
        for val, text in ((motor.MODE_WSL, self.tr("mode_wsl")), (motor.MODE_WIREGUARD, self.tr("mode_wg"))):
            tk.Radiobutton(
                row, text=text, value=val, variable=self.mode_var, command=self._on_mode_change,
                bg=t["card"], fg=t["text"], activebackground=t["card"], activeforeground=t["text"],
                selectcolor=t["input_bg"], font=self.f_sub, highlightthickness=0, bd=0,
            ).pack(side="left", padx=(0, 18))

        pf = tk.Frame(outer, bg=t["pill_warn_bg"], highlightbackground=t["pill_warn_border"], highlightthickness=1)
        self._adv_refs["proton_frame"] = pf
        self.proton_label = tk.Label(pf, text="", bg=t["pill_warn_bg"], fg=t["pill_warn_text"], font=self.f_small, justify="left", wraplength=520)
        self.proton_label.pack(side="left", padx=12, pady=10, fill="x", expand=True)
        self.proton_btn = tk.Button(
            pf, text=self.tr("adv_disconnect_proton"), command=self._disconnect_proton, bg=t["btn_bg"], fg=t["btn_text"],
            activebackground=t["btn_hover"], activeforeground=t["btn_text"], relief="flat", font=self.f_btn_small,
            padx=12, pady=6, cursor="hand2", highlightthickness=0, bd=0,
        )
        self.proton_btn.pack(side="right", padx=10, pady=8)
        self._anim_tk_button(self.proton_btn, t["btn_bg"], t["btn_hover"], mix(t["btn_hover"], "#000000", 0.12))

        wsl_card = self._adv_card(outer)
        self._adv_refs["wsl_card"] = wsl_card
        tk.Label(wsl_card, text=self.tr("adv_proxy_title"), bg=t["card"], fg=t["text"], font=self.f_name).pack(anchor="w", padx=14, pady=(12, 6))
        r1 = tk.Frame(wsl_card, bg=t["card"])
        r1.pack(fill="x", padx=14)
        tk.Label(r1, text=self.tr("adv_host"), bg=t["card"], fg=t["text_soft"], font=self.f_sub).pack(side="left")
        self._adv_entry(r1, self.wsl_host_var, 16).pack(side="left", padx=(6, 10))
        tk.Label(r1, text=self.tr("adv_port"), bg=t["card"], fg=t["text_soft"], font=self.f_sub).pack(side="left")
        self._adv_entry(r1, self.wsl_port_var, 7).pack(side="left", padx=(6, 10))
        self._adv_button(r1, self.tr("adv_test_proxy"), self._test_proxy).pack(side="left")
        self.wsl_status_label = tk.Label(wsl_card, text="", bg=t["card"], fg=t["text_soft"], font=self.f_small, justify="left", wraplength=700)
        self.wsl_status_label.pack(anchor="w", padx=14, pady=(8, 12))

        wg_card = self._adv_card(outer)
        self._adv_refs["wg_card"] = wg_card
        tk.Label(wg_card, text=self.tr("adv_wg_title"), bg=t["card"], fg=t["text"], font=self.f_name).pack(anchor="w", padx=14, pady=(12, 6))
        r2 = tk.Frame(wg_card, bg=t["card"])
        r2.pack(fill="x", padx=14, pady=(0, 12))
        self.cfg_label = tk.Label(r2, text="", bg=t["card"], fg=t["text_soft"], font=self.f_small, justify="left", wraplength=520)
        self.cfg_label.pack(side="left", fill="x", expand=True)
        self._adv_button(r2, self.tr("adv_choose_conf"), self._choose_config).pack(side="right")

        s_card = self._adv_card(outer)
        self._adv_refs["session_card"] = s_card
        s_card.pack(fill="x", pady=(0, 10))
        tk.Label(s_card, text=self.tr("adv_session_title"), bg=t["card"], fg=t["text"], font=self.f_name).pack(anchor="w", padx=14, pady=(12, 6))
        r3 = tk.Frame(s_card, bg=t["card"])
        r3.pack(fill="x", padx=14, pady=(0, 12))
        tk.Label(r3, text=self.tr("adv_auto_off"), bg=t["card"], fg=t["text_soft"], font=self.f_sub).pack(side="left")
        tk.Spinbox(
            r3, from_=0, to=240, width=5, textvariable=self.auto_off_var, bg=t["input_bg"], fg=t["text"],
            buttonbackground=t["btn_bg"], relief="flat", font=self.f_sub, highlightthickness=1,
            highlightbackground=t["input_border"], highlightcolor=t["accent"], insertbackground=t["text"],
        ).pack(side="left", padx=(8, 8))
        tk.Label(r3, text=self.tr("adv_auto_off_hint"), bg=t["card"], fg=t["text_muted"], font=self.f_small).pack(side="left")
        self._adv_button(r3, self.tr("adv_test_connection"), self._test_connection).pack(side="right")

        up_card = self._adv_card(outer)
        self._adv_refs["update_card"] = up_card
        up_card.pack(fill="x", pady=(0, 10))
        tk.Label(up_card, text=self.tr("adv_update_title"), bg=t["card"], fg=t["text"], font=self.f_name).pack(anchor="w", padx=14, pady=(12, 6))
        r4 = tk.Frame(up_card, bg=t["card"])
        r4.pack(fill="x", padx=14)
        self.update_label = tk.Label(r4, text=self.tr("adv_update_current", version=APP_VERSION), bg=t["card"], fg=t["text_soft"], font=self.f_sub)
        self.update_label.pack(side="left")
        self.update_btn = self._adv_button(r4, self.tr("adv_update_check"), self._on_update_click)
        self.update_btn.pack(side="right")
        self.update_status_label = tk.Label(up_card, text="", bg=t["card"], fg=t["text_soft"], font=self.f_small, justify="left", wraplength=700)
        self.update_status_label.pack(anchor="w", padx=14, pady=(8, 4))
        r5 = tk.Frame(up_card, bg=t["card"])
        r5.pack(fill="x", padx=14, pady=(0, 12))
        self.log_label = tk.Label(r5, text=self.tr("adv_log_path", path=str(diagnostico.log_path())), bg=t["card"], fg=t["text_muted"], font=self.f_small, justify="left", wraplength=520)
        self.log_label.pack(side="left", fill="x", expand=True)
        self._adv_button(r5, self.tr("adv_log_open"), self._open_log_folder).pack(side="right")

        foot = tk.Frame(outer, bg=t["bg"])
        foot.pack(fill="x", pady=(4, 0))
        self._adv_button(foot, self.tr("adv_close"), self._close_advanced).pack(side="right")

        self._apply_mode_ui()
        self._load_config_label()
        self._update_proton_banner()
        self._update_wsl_status_label()
        if self.update_info:
            ver = str(self.update_info.get("version") or "")
            self._set_update_status(self.tr("adv_update_available", version=ver))
            self._set_update_button(self.tr("adv_update_download", version=ver))
        self._fade_window(win, 140)

    def _close_advanced(self) -> None:
        try:
            if self.adv_win is not None and self.adv_win.winfo_exists():
                self.adv_win.destroy()
        except Exception:
            pass
        self.adv_win = None
        self._adv_refs = {}
        self.wsl_status_label = None
        self.cfg_label = None
        self.proton_label = None
        self.proton_btn = None
        self.update_btn = None
        self.update_status_label = None
        self.update_label = None
        self.log_label = None

    # ---------- Apps (rede) ----------
    def _refresh_apps_async(self) -> None:
        threading.Thread(target=self._refresh_apps_worker, daemon=True).start()

    def _refresh_apps_worker(self) -> None:
        try:
            apps = motor.list_apps()
            self.q.put(("apps", apps))
        except Exception as e:
            self.q.put(("log", self.tr("log_apps_error", error=e)))

    # ---------- Network / Proton ----------
    def _poll_net_async(self) -> None:
        threading.Thread(target=self._poll_net_worker, daemon=True).start()

    def _poll_net_worker(self) -> None:
        try:
            info = motor.get_network_info()
            self.q.put(("net", info))
        except Exception as e:
            self.q.put(("log", self.tr("log_net_error", error=e)))

    def _update_proton_banner(self) -> None:
        if not self._adv_alive():
            return
        pf = self._adv_refs.get("proton_frame")
        if pf is None:
            return
        if self.proton_connected:
            if not pf.winfo_ismapped():
                pf.pack(fill="x", pady=(0, 10), before=self._adv_refs["session_card"])
        else:
            if pf.winfo_ismapped():
                pf.pack_forget()

    def _disconnect_proton(self) -> None:
        if self.proton_btn is not None:
            self.proton_btn.configure(state="disabled")
        self._log(self.tr("log_disconnecting_proton"))

        def worker():
            try:
                proc = subprocess.run(
                    ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(PROTON_CTL), "-Action", "disconnect"],
                    capture_output=True, timeout=45, creationflags=motor.CREATE_NO_WINDOW,
                )
                out = proc.stdout.decode("utf-8", "replace").strip()
                self.q.put(("log", self.tr("log_proton_result", out=out or self.tr("err_no_response"))))
            except Exception as e:
                self.q.put(("log", self.tr("log_proton_disconnect_error", error=e)))
            self.q.put(("proton_btn", None))
            self._poll_net_async()

        threading.Thread(target=worker, daemon=True).start()

    # ---------- Atualizacao / log ----------
    def _open_log_folder(self) -> None:
        try:
            os.startfile(str(diagnostico.log_path().parent))
        except Exception as e:
            self._log(str(e), kind="err")

    def _on_header_update(self) -> None:
        self._open_advanced()
        if self.update_info and not self.update_busy:
            self._download_update()

    def _set_update_status(self, text: str) -> None:
        if self.update_status_label is not None:
            try:
                self.update_status_label.configure(text=text)
            except Exception:
                pass

    def _set_update_button(self, text: str, disabled: bool = False) -> None:
        if self.update_btn is not None:
            try:
                self.update_btn.configure(text=text, state="disabled" if disabled else "normal")
            except Exception:
                pass

    def _on_update_click(self) -> None:
        if self.update_busy:
            return
        if self.update_info:
            self._download_update()
        else:
            self._check_update()

    def _check_update(self, silent: bool = False) -> None:
        if self.update_busy:
            return
        self.update_busy = True
        if not silent:
            self._set_update_status(self.tr("adv_update_checking"))
            self._set_update_button(self.tr("adv_update_check"), disabled=True)

        def worker():
            try:
                info = atualizacao.check_latest()
                self.q.put(("update_checked", (info, silent)))
            except Exception as e:
                self.q.put(("update_error", (str(e), silent)))

        threading.Thread(target=worker, daemon=True).start()

    def _download_update(self) -> None:
        info = self.update_info
        if not info or self.update_busy:
            return
        self.update_busy = True
        version = str(info.get("version") or "")
        self._set_update_status(self.tr("adv_update_downloading", version=version, pct=0))
        self._set_update_button(self.tr("adv_update_download", version=version), disabled=True)
        self._log(self.tr("log_update_downloading", version=version))
        last = [-1]

        def progress(pct: int) -> None:
            if pct >= 100 or last[0] < 0 or pct - last[0] >= 2:
                last[0] = pct
                self.q.put(("update_progress", (version, pct)))

        def worker():
            try:
                path = atualizacao.download(info, progress=progress)
                self.q.put(("update_downloaded", str(path)))
            except Exception as e:
                self.q.put(("update_error", (str(e), False)))

        threading.Thread(target=worker, daemon=True).start()

    def _start_update_installer(self, installer: Path) -> None:
        """Fecha o Tunelito e deixa um ajudante rodar o instalador silencioso."""
        try:
            subprocess.Popen(
                [sys.executable, "--apply-update", str(installer), str(os.getpid())],
                creationflags=subprocess.DETACHED_PROCESS,
                close_fds=True,
            )
        except Exception as e:
            self.update_busy = False
            self._set_update_status(self.tr("adv_update_error", error=e))
            self._log(self.tr("log_update_error", error=e), kind="err")
            return
        self.quit_app()

    # ---------- VPN on/off ----------
    def _turn_on(self) -> None:
        mode = self.mode
        wg = None
        socks_host = motor.WSL_SOCKS_HOST
        socks_port = motor.WSL_SOCKS_PORT
        if mode == motor.MODE_WIREGUARD:
            if not motor.WG_CONF.exists():
                messagebox.showwarning(APP_TITLE, parent=self.root, message=self.tr("dlg_wg_missing"))
                return
            try:
                wg = motor.parse_wireguard_conf(motor.WG_CONF)
            except Exception as e:
                messagebox.showerror(APP_TITLE, parent=self.root, message=self.tr("dlg_wg_invalid", error=e))
                return
        else:
            socks_host = self.wsl_host_var.get().strip() or motor.WSL_SOCKS_HOST
            try:
                socks_port = int(self.wsl_port_var.get() or motor.WSL_SOCKS_PORT)
            except ValueError:
                messagebox.showerror(APP_TITLE, parent=self.root, message=self.tr("dlg_bad_port"))
                return
            self.prefs["wsl_host"] = socks_host
            self.prefs["wsl_port"] = str(socks_port)
        selected_exes = sorted(self.selected)
        if not selected_exes:
            messagebox.showwarning(APP_TITLE, parent=self.root, message=self.tr("dlg_no_apps"))
            return
        if self.proton_connected:
            if mode == motor.MODE_WSL:
                messagebox.showwarning(APP_TITLE, parent=self.root, message=self.tr("dlg_proton_wsl"))
            else:
                messagebox.showwarning(APP_TITLE, parent=self.root, message=self.tr("dlg_proton_wg"))
            return
        try:
            auto_off = max(0, int(self.auto_off_var.get() or 0))
        except ValueError:
            auto_off = 0
        self.prefs["auto_desligar_min"] = auto_off
        self._save_selection()

        self.busy = True
        self.busy_off = False
        self.progress_text = ""
        self.pill = ("pill_connecting", "warn")
        self.status_detail = self.tr("detail_busy_on")
        self.detail_key = ("detail_busy_on", {})
        self._refresh_status()
        self._log(self.tr(
            "log_turning_on",
            mode=self.tr("log_mode_wsl" if mode == motor.MODE_WSL else "log_mode_wg"),
            apps=", ".join(selected_exes),
        ))

        def worker():
            try:
                self._cleanup_stale()
                if mode == motor.MODE_WSL:
                    okp, res = motor.test_socks_proxy(socks_host, socks_port, timeout=8)
                    if not okp:
                        raise RuntimeError(self.tr("err_proxy_wsl_down"))
                net = motor.get_network_info()
                if not net.get("physical"):
                    raise RuntimeError(self.tr("err_no_physical"))
                if net.get("proton_connected"):
                    raise RuntimeError(self.tr("err_proton_connected_during"))
                if mode == motor.MODE_WSL:
                    # A rede do WSL precisa ficar fora das rotas do TUN do
                    # Windows; le do eth0 do WSL (o Get-NetAdapter nem sempre
                    # lista o vEthernet (WSL)).
                    ws = preparo.wsl_subnet()
                    if ws:
                        net["wsl_subnet"] = ws
                    config, meta = motor.build_singbox_config_wsl(selected_exes, net, socks_host, socks_port)
                else:
                    config, meta = motor.build_singbox_config(wg, selected_exes, net)
                gw = net.get("gateway") or {}
                eps = meta.get("wireguard_endpoints") or []
                diagnostico.log(
                    "rede: fisica={} | gateway={} (virtual={}, metrica={}, ip={}) | direct={} | endpoints WireGuard={} | mtu_tun={} (gateway mtu={})".format(
                        meta.get("physical_interface") or "-",
                        gw.get("alias") or "-",
                        gw.get("virtual"),
                        gw.get("metric"),
                        gw.get("ip") or "-",
                        meta.get("direct_interface") or meta.get("physical_interface") or "-",
                        ", ".join(eps) if eps else "(nenhum)",
                        meta.get("tun_mtu") or motor.TUN_MTU_DEFAULT,
                        gw.get("mtu") or "?",
                    ),
                    "INFO",
                )
                motor.write_json(RUNTIME_CONFIG, config)
                motor.write_json(RUNTIME_META, meta)
                ok, out = motor.check_singbox_config(RUNTIME_CONFIG)
                if not ok:
                    raise RuntimeError(self.tr("err_singbox_rejected", output=out))
                try:
                    STOP_FILE.unlink()
                except FileNotFoundError:
                    pass
                if getattr(sys, "frozen", False):
                    watchdog_cmd = [sys.executable, "--watchdog"]
                else:
                    watchdog_cmd = [sys.executable, str(BASE_DIR / "watchdog.py")]
                cmd = watchdog_cmd + [
                    "--config", str(RUNTIME_CONFIG),
                    "--sing-box", str(motor.SING_BOX),
                    "--gui-pid", str(os.getpid()),
                    "--clash-port", str(meta["clash_port"]),
                    "--clash-secret", meta["clash_secret"],
                    "--endpoint", meta["endpoint_tag"],
                    "--mode", mode,
                    "--health-url", motor.HEALTH_URL,
                    "--interval", "5",
                    "--failures", "3",
                    "--max-minutes", str(auto_off),
                    "--status-file", str(STATUS_FILE),
                    "--stop-file", str(STOP_FILE),
                    "--log", str(motor.LOGS_DIR / "watchdog.log"),
                ]
                if mode == motor.MODE_WSL:
                    cmd.append("--check-proton")
                self.watchdog_proc = subprocess.Popen(cmd, creationflags=motor.CREATE_NO_WINDOW)
                t_spawn = time.time()
                deadline = t_spawn + 30
                ready = False
                last_err = ""
                while time.time() < deadline:
                    time.sleep(0.6)
                    st = motor.read_json(STATUS_FILE, {}) or {}
                    fresh = float(st.get("updated_at") or 0) >= t_spawn - 2
                    if self.watchdog_proc.poll() is not None:
                        rc = self.watchdog_proc.returncode
                        if fresh and st.get("state") == "stopped" and st.get("message"):
                            last_err = self.tr_watchdog(st.get("message") or "") or self.tr("err_tunnel_stopped")
                        else:
                            last_err = self.tr("err_watchdog_exited")
                        diagnostico.log(f"watchdog encerrou durante a inicializacao (codigo {rc}); ultimo estado: {st.get('state') or '?'} / {st.get('message') or '-'}", "ERRO")
                        break
                    if fresh and st.get("state") == "stopped":
                        last_err = self.tr_watchdog(st.get("message") or "") or self.tr("err_tunnel_stopped")
                        break
                    if fresh and st.get("state") == "running":
                        okd, delay, err = motor.clash_delay(meta["clash_port"], meta["clash_secret"], meta["endpoint_tag"], motor.HEALTH_URL, 4000)
                        if okd:
                            ready = True
                            break
                        last_err = err
                if not ready:
                    self._stop_watchdog()
                    diagnostico.tunnel_snapshot(f"tunel nao ficou pronto: {last_err or 'sem detalhe'}")
                    raise RuntimeError(self.tr("err_tunnel_not_ready", error=last_err))
                self.q.put(("on", meta))
            except Exception as e:
                diagnostico.log_exc(f"erro ao ligar o tunel: {e}")
                self.q.put(("on_error", str(e)))

        threading.Thread(target=worker, daemon=True).start()

    def _stop_watchdog(self) -> None:
        try:
            motor.ensure_dirs()
            STOP_FILE.write_text("stop", encoding="utf-8")
        except Exception:
            pass
        proc = self.watchdog_proc
        if proc is not None:
            try:
                proc.wait(timeout=6)
            except Exception:
                try:
                    proc.terminate()
                    proc.wait(timeout=3)
                except Exception:
                    pass
        st = motor.read_json(STATUS_FILE, {}) or {}
        pid = st.get("singbox_pid") or 0
        if pid:
            subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True, creationflags=motor.CREATE_NO_WINDOW)
        self.watchdog_proc = None

    def _cleanup_stale(self) -> None:
        st = motor.read_json(STATUS_FILE, {}) or {}
        wpid = st.get("watchdog_pid") or 0
        spid = st.get("singbox_pid") or 0
        if wpid and st.get("state") in ("starting", "running"):
            try:
                STOP_FILE.write_text("stop", encoding="utf-8")
            except Exception:
                pass
            time.sleep(1.5)
            subprocess.run(["taskkill", "/PID", str(wpid), "/F"], capture_output=True, creationflags=motor.CREATE_NO_WINDOW)
        if spid:
            subprocess.run(["taskkill", "/PID", str(spid), "/F"], capture_output=True, creationflags=motor.CREATE_NO_WINDOW)
        try:
            STOP_FILE.unlink()
        except FileNotFoundError:
            pass

    def _turn_off(self, silent: bool = False) -> None:
        self.busy = True
        self.busy_off = True
        self.pill = ("pill_disconnecting", "warn")
        self.status_detail = self.tr("detail_busy_off")
        self.detail_key = ("detail_busy_off", {})
        self._refresh_status()
        if not silent:
            self._log(self.tr("log_turning_off"), kind="warn")

        def worker():
            try:
                self._stop_watchdog()
                deadline = time.time() + 8
                while time.time() < deadline:
                    info = motor.get_network_info()
                    if not info.get("tun_present"):
                        break
                    time.sleep(0.5)
                self.q.put(("off", None))
            except Exception as e:
                self.q.put(("off_error", str(e)))

        threading.Thread(target=worker, daemon=True).start()

    def _test_connection(self) -> None:
        self._log(self.tr("log_testing_connection"))
        mode = self.mode
        host = self.wsl_host_var.get().strip() or motor.WSL_SOCKS_HOST
        try:
            port = int(self.wsl_port_var.get() or motor.WSL_SOCKS_PORT)
        except ValueError:
            port = motor.WSL_SOCKS_PORT

        def worker():
            ip = motor.get_direct_ip()
            self.q.put(("log", self.tr("log_direct_ip", ip=ip)))
            if mode == motor.MODE_WSL:
                okp, res = motor.test_socks_proxy(host, port, timeout=8)
                if okp:
                    self.q.put(("log", self.tr("log_proxy_ip", ip=res)))
                else:
                    self.q.put(("log", self.tr("log_proxy_unavailable", error=res)))
            if self.vpn_on:
                meta = motor.read_json(RUNTIME_META, {}) or {}
                if meta:
                    ok, delay, err = motor.clash_delay(meta["clash_port"], meta["clash_secret"], meta["endpoint_tag"], motor.HEALTH_URL, 4000)
                    if ok:
                        self.q.put(("log", self.tr("log_tunnel_ok", delay=delay)))
                    else:
                        self.q.put(("log", self.tr("log_tunnel_no_response", error=err)))
            else:
                self.q.put(("log", self.tr("log_vpn_off_direct")))

        threading.Thread(target=worker, daemon=True).start()

    # ---------- Event loop ----------
    def _tick(self) -> None:
        if self._closing:
            return
        now = time.time()
        if (motor.RUNTIME_DIR / "quit.flag").exists():
            try:
                (motor.RUNTIME_DIR / "quit.flag").unlink()
            except Exception:
                pass
            self.quit_app()
            return
        try:
            while True:
                kind, payload = self.q.get_nowait()
                if kind == "apps":
                    self.apps = payload
                    self._render_apps_list()
                elif kind == "net":
                    self.net_info = payload
                    self.proton_connected = bool(payload.get("proton_connected"))
                    if not self.vpn_on:
                        phys = payload.get("physical") or {}
                        alias = phys.get("alias") if isinstance(phys, dict) else ""
                        if alias and alias != self.physical_iface:
                            self.physical_iface = alias
                            self._refresh_status()
                    self._update_proton_banner()
                    self._update_wsl_status_label()
                    self._refresh_status()
                elif kind == "log":
                    self._log(str(payload))
                elif kind == "proton_btn":
                    if self.proton_btn is not None:
                        self.proton_btn.configure(state="normal")
                elif kind == "prep_progress":
                    gen, text = payload
                    if gen == self._prep_gen:
                        translated = self.tr_progress(text)
                        self._set_progress(self.tr("detail_progress", text=translated))
                        self._log(translated)
                elif kind == "prep_ok":
                    gen, res = payload
                    if gen != self._prep_gen:
                        continue
                    self.preparing = False
                    self.ready = True
                    self.proton_info = res or {}
                    self.progress_text = ""
                    self.retry_text = None
                    self.show_ubuntu = False
                    self._show_ready_status()
                    self._log(
                        self.tr(
                            "log_ready",
                            server=str(self.proton_info.get("server_line") or self.proton_info.get("server")),
                            ip=str(self.proton_info.get("proxy_ip")),
                        ),
                        kind="ok",
                    )
                elif kind == "prep_error":
                    gen, code, message = payload
                    if gen != self._prep_gen:
                        continue
                    self.preparing = False
                    self.ready = False
                    self.progress_text = ""
                    translated = self.tr_prep_error(code, message)
                    self._set_status("pill_attention", "err", translated)
                    self._show_retry("btn_retry", show_ubuntu=(code in ("login", "wizard")))
                    if code == "proton_app":
                        self._update_proton_banner()
                    self._log(self.tr("log_prep_error", message=translated), kind="err")
                elif kind == "health":
                    ok, res = payload
                    self._health_busy = False
                    if not ok and self.ready and not self.vpn_on and not self.preparing and self.mode == motor.MODE_WSL:
                        self.ready = False
                        self._set_status("pill_attention", "err", self.tr("detail_proton_down"), detail_key=("detail_proton_down", {}))
                        self._show_retry("btn_reconnect")
                        self._log(self.tr("log_proxy_down", error=res), kind="err")
                    elif ok and self.ready and self.mode == motor.MODE_WSL and not self.vpn_on:
                        if self.proton_info and res and res != self.proton_info.get("proxy_ip"):
                            self.proton_info["proxy_ip"] = res
                            self._show_ready_status()
                elif kind == "on":
                    self.vpn_on = True
                    self.busy = False
                    meta = payload or {}
                    self.physical_iface = meta.get("physical_interface") or self.physical_iface
                    self.tunnel_delay = None
                    apps_txt = ", ".join(sorted(self.selected))
                    iface = str(meta.get("direct_interface") or meta.get("physical_interface") or "")
                    if meta.get("mode") == motor.MODE_WSL:
                        detail = self.tr("detail_on_wsl", apps=apps_txt, iface=iface)
                    else:
                        detail = self.tr("detail_on_wg", apps=apps_txt, iface=iface)
                    self._set_status("pill_on", "on", detail)
                    self._log(self.tr("log_vpn_on", apps=apps_txt, iface=iface), kind="ok")
                elif kind == "on_error":
                    self.vpn_on = False
                    self.busy = False
                    self._set_status("pill_attention", "err", self.tr("detail_on_error"), detail_key=("detail_on_error", {}))
                    self._log(self.tr("log_on_error", error=payload), kind="err")
                    low = str(payload).lower()
                    if self.mode == motor.MODE_WSL and ("proxy" in low or "socks" in low):
                        self.ready = False
                        self._show_retry("btn_reconnect")
                    if self._hidden:
                        self._show_window()
                    messagebox.showerror(APP_TITLE, parent=self.root, message=self.tr("dlg_on_error", error=payload))
                elif kind == "off":
                    self.vpn_on = False
                    self.busy = False
                    self.tunnel_delay = None
                    if self.mode == motor.MODE_WSL and self.ready:
                        self._show_ready_status("detail_vpn_off")
                    else:
                        self._set_status("pill_off", "off", self.tr("detail_off"), detail_key=("detail_off", {}))
                    self._log(self.tr("log_vpn_off"), kind="warn")
                elif kind == "off_error":
                    self.vpn_on = False
                    self.busy = False
                    self._set_status("pill_off", "off", self.tr("detail_off_short"), detail_key=("detail_off_short", {}))
                    self._log(self.tr("log_off_warning", error=payload), kind="err")
                elif kind == "tray_open":
                    self._show_window()
                elif kind == "tray_exit":
                    self.quit_app()
                    return
                elif kind == "update_checked":
                    info, silent = payload
                    self.update_busy = False
                    ver = str(info.get("version") or "")
                    if atualizacao.is_newer(ver, APP_VERSION):
                        self.update_info = info
                        self._set_update_status(self.tr("adv_update_available", version=ver))
                        self._set_update_button(self.tr("adv_update_download", version=ver))
                        self._log(self.tr("log_update_found", version=ver))
                        self._draw_all()
                    else:
                        self.update_info = None
                        self._set_update_status(self.tr("adv_update_latest", version=APP_VERSION))
                        self._set_update_button(self.tr("adv_update_check"))
                        if not silent:
                            self._log(self.tr("log_update_latest", version=APP_VERSION))
                        self._draw_all()
                elif kind == "update_progress":
                    version, pct = payload
                    self._set_update_status(self.tr("adv_update_downloading", version=version, pct=pct))
                elif kind == "update_downloaded":
                    self.update_busy = False
                    self._set_update_status(self.tr("adv_update_installing"))
                    self._log(self.tr("log_update_installing"))
                    self._start_update_installer(Path(payload))
                    return
                elif kind == "update_error":
                    msg, silent = payload
                    self.update_busy = False
                    self._set_update_status(self.tr("adv_update_error", error=msg))
                    if self.update_info:
                        self._set_update_button(self.tr("adv_update_download", version=str(self.update_info.get("version") or "")))
                    else:
                        self._set_update_button(self.tr("adv_update_check"))
                    if not silent:
                        self._log(self.tr("log_update_error", error=msg), kind="err")
        except queue.Empty:
            pass

        if self.vpn_on and not self.busy and now - self._last_status_poll >= 1.0:
            self._last_status_poll = now
            st = motor.read_json(STATUS_FILE, {}) or {}
            state = st.get("state")
            if state == "stopped":
                msg = self.tr_watchdog(st.get("message") or "")
                self.vpn_on = False
                self.watchdog_proc = None
                self.ready = False
                self.tunnel_delay = None
                self._set_status("pill_off", "off", self.tr("detail_fail_open", msg=msg), detail_key=("detail_fail_open", {"msg": msg}))
                self._show_retry("btn_reconnect")
                self._log(self.tr("log_fail_open", msg=msg), kind="err")
            elif state == "running" and st.get("message"):
                m = re.search(r"(\d+)\s*ms", st.get("message") or "")
                if m:
                    d = int(m.group(1))
                    if d != self.tunnel_delay:
                        self.tunnel_delay = d
                        self._refresh_status()

        if (
            self.mode == motor.MODE_WSL
            and self.ready
            and not self.vpn_on
            and not self.busy
            and not self.preparing
            and not self._health_busy
            and now - self._last_health >= 12.0
        ):
            self._last_health = now
            self._health_busy = True
            host = self.wsl_host_var.get().strip() or motor.WSL_SOCKS_HOST
            try:
                port = int(self.wsl_port_var.get() or motor.WSL_SOCKS_PORT)
            except ValueError:
                port = motor.WSL_SOCKS_PORT

            def health_worker():
                ok, res = motor.test_socks_proxy(host, port, timeout=8)
                self.q.put(("health", (ok, res)))

            threading.Thread(target=health_worker, daemon=True).start()

        if self.mode == motor.MODE_WSL and now - self._last_keepalive_try >= 5.0:
            if self.wsl_keepalive is None or self.wsl_keepalive.poll() is not None:
                self._ensure_keepalive()

        if now - self._last_net_poll >= 3.0:
            self._last_net_poll = now
            self._poll_net_async()

        if not self._update_auto_checked and now - self._start_time >= 4.0:
            self._update_auto_checked = True
            self._check_update(silent=True)

        self.root.after(300, self._tick)

    # ---------- Fechar / bandeja ----------
    def on_close(self) -> None:
        if self._closing:
            return
        if self.tray is None:
            self.quit_app()
            return
        self.hide_to_tray()

    def hide_to_tray(self) -> None:
        if self._closing:
            return
        self._close_lang_popup()
        self._hidden = True
        try:
            self.root.withdraw()
        except Exception:
            pass
        self._log(self.tr("log_hidden_tray"))
        if not self.prefs.get("tray_hint_shown"):
            self.prefs["tray_hint_shown"] = True
            motor.save_prefs(self.prefs)
            if self.tray is not None:
                self.tray.notify(self.tr("tray_notify_title"), self.tr("tray_notify_text"))

    def quit_app(self) -> None:
        if self._closing:
            return
        self._closing = True
        self._close_lang_popup()
        try:
            self._log(self.tr("log_quitting"), kind="warn")
        except Exception:
            pass
        try:
            if self.vpn_on or self.watchdog_proc is not None:
                self._stop_watchdog()
                deadline = time.time() + 8
                while time.time() < deadline:
                    if not motor.get_network_info().get("tun_present"):
                        break
                    time.sleep(0.4)
        except Exception:
            pass
        try:
            preparo.stop_keepalive(self.wsl_keepalive)
        except Exception:
            pass
        try:
            if self.tray is not None:
                self.tray.stop()
        except Exception:
            pass
        try:
            self.root.destroy()
        except Exception:
            pass


def _apply_update(argv: list[str]) -> int:
    """Ajudante do botao Atualizar: espera o Tunelito fechar e roda o instalador."""
    try:
        idx = argv.index("--apply-update")
        installer = Path(argv[idx + 1])
        pid = int(argv[idx + 2])
    except Exception:
        return 2
    if not installer.exists():
        return 3
    try:
        kernel32 = ctypes.windll.kernel32
        kernel32.OpenProcess.restype = ctypes.c_void_p
        handle = kernel32.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE
        if handle:
            kernel32.WaitForSingleObject(ctypes.c_void_p(handle), 30000)
            kernel32.CloseHandle(ctypes.c_void_p(handle))
    except Exception:
        pass
    time.sleep(1.5)
    try:
        subprocess.Popen(
            [str(installer), "/SILENT", "/NORESTART"],
            close_fds=True,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except Exception:
        return 1
    return 0


def main() -> None:
    elevate_if_needed()
    ensure_single_instance()
    set_app_user_model_id()
    motor.ensure_dirs()
    try:
        (motor.RUNTIME_DIR / "quit.flag").unlink()
    except Exception:
        pass
    diagnostico.set_version(APP_VERSION)
    threading.Thread(target=diagnostico.header, daemon=True).start()
    if preparo.needs_wizard():
        import wizard
        if not wizard.run_standalone():
            return
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    if "--watchdog" in sys.argv[1:]:
        import watchdog
        sys.exit(watchdog.main())
    if "--apply-update" in sys.argv[1:]:
        sys.exit(_apply_update(sys.argv))
    main()
