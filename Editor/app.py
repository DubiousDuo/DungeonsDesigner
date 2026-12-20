"""Dungeons Designer in a window of its own. build.bat makes it into DungeonsDesigner.exe.

The window is drawn by Windows' Edge engine (pywebview). Where that cannot be done it opens in the browser.
"""
import ctypes
import sys
import threading
import webbrowser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))     # works with python -I too
from home import HOME  # noqa: E402
from version import VERSION  # noqa: E402

TITLE = f"Dungeons Designer {VERSION}"
if sys.stdout is None:                                       # the .exe has no console
    sys.stdout = sys.stderr = open(HOME / "designer.log", "w", encoding="utf-8", buffering=1)

import server  # noqa: E402


def tell(message):
    ctypes.windll.user32.MessageBoxW(None, message, TITLE, 0x40)


def has_webview2():
    """Whether the Edge engine that draws the window is here. Windows 11 and an updated Windows 10 have it."""
    import winreg
    key = r"Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
    for hive, path in ((winreg.HKEY_LOCAL_MACHINE, "SOFTWARE\\WOW6432Node\\"), (winreg.HKEY_LOCAL_MACHINE, "SOFTWARE\\"),
                       (winreg.HKEY_CURRENT_USER, "Software\\")):
        try:
            with winreg.OpenKey(hive, path + key) as found:
                if winreg.QueryValueEx(found, "pv")[0] not in ("", "0.0.0.0"):
                    return True
        except OSError:
            pass
    return False


def show_window(address):
    """The page in a window of its own, until it is closed. False if that cannot be done here."""
    try:
        if not has_webview2():
            return False
        import webview
        webview.create_window(TITLE, address, width=1400, height=900, min_size=(800, 560), maximized=True,
                              background_color="#15161b", text_select=True)
        # not private: the page keeps key binds and view settings in the window's own storage
        webview.start(gui="edgechromium", private_mode=False, storage_path=str(HOME / "webview"))
    except Exception as error:      # anything at all: the browser still works
        print("no window:", error, flush=True)
        return False
    return True


def main():
    try:
        viewer, address, _ = server.make_server(sys.argv[1:])
    except SystemExit as stop:
        if not isinstance(stop.code, str):
            raise
        return tell(stop.code)                               # already open, or no game files where asked
    threading.Thread(target=viewer.serve_forever, daemon=True).start()
    if show_window(address):
        return                                               # the window was closed: so is the Designer
    webbrowser.open(address)
    # closing a browser tab does not stop a program, so leave something on screen that does
    tell(f"Dungeons Designer is open in your browser:\n{address}\n\nPress OK to close it.")


if __name__ == "__main__":
    main()
