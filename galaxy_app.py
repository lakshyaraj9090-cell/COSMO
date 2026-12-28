"""Launch the local Galaxy AI desktop interface."""
from pathlib import Path
import logging
import webview
from galaxy_backend import GalaxyBridge
from local_chat import set_windows_app_identity

ROOT = Path(__file__).resolve().parent
_window_icons = []


def apply_window_icon():
    """Set the Windows title-bar and taskbar window icons."""
    import os
    if os.name != 'nt':
        return
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
    user32.FindWindowW.restype = wintypes.HWND
    user32.LoadImageW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT,
                                  ctypes.c_int, ctypes.c_int, wintypes.UINT]
    user32.LoadImageW.restype = wintypes.HANDLE
    user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.SendMessageW.restype = ctypes.c_ssize_t
    hwnd = user32.FindWindowW(None, 'COSMO')
    if hwnd:
        for size, kind in ((32, 1), (16, 0)):
            icon = user32.LoadImageW(None, str(ROOT / 'cosmo.ico'), 1, size, size, 0x10)
            if icon:
                _window_icons.append(icon)
                user32.SendMessageW(hwnd, 0x0080, kind, icon)

if __name__ == '__main__':
    logging.basicConfig(filename=str(ROOT / 'galaxy-startup.log'), level=logging.WARNING)
    set_windows_app_identity()
    bridge = GalaxyBridge()
    window = webview.create_window('COSMO', str(ROOT / 'galaxy' / 'index.html'),
                                   js_api=bridge, width=1180, height=780, min_size=(700, 480),
                                   background_color='#F5F5F7', text_select=True)
    bridge._window = window
    window.events.shown += apply_window_icon
    try:
        webview.start(gui='edgechromium', private_mode=True, icon=str(ROOT / 'cosmo.ico'))
    except Exception:
        logging.exception('Galaxy desktop startup failed')
        raise
    finally:
        bridge._shutdown()
