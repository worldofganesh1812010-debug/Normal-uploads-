"""Windows utilities: logging, settings, safe launching, power actions, autostart."""
import json
import logging
import os
import subprocess
import sys
from logging.handlers import RotatingFileHandler

import config

log = logging.getLogger("jarvis")


# ---------------- Logging ----------------
def setup_logging():
    os.makedirs(config.LOG_DIR, exist_ok=True)
    handler = RotatingFileHandler(config.LOG_FILE, maxBytes=200_000, backupCount=2,
                                  encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    log.setLevel(logging.INFO)
    log.addHandler(handler)
    if not getattr(sys, "frozen", False):
        log.addHandler(logging.StreamHandler())

    def _excepthook(exc_type, exc, tb):
        log.critical("Unhandled error", exc_info=(exc_type, exc, tb))
    sys.excepthook = _excepthook
    return log


# ---------------- Settings ----------------
def load_settings():
    s = dict(config.DEFAULT_SETTINGS)
    try:
        with open(config.SETTINGS_FILE, "r", encoding="utf-8") as f:
            s.update(json.load(f))
    except (OSError, ValueError):
        pass
    return s


def save_settings(settings):
    try:
        os.makedirs(config.DATA_DIR, exist_ok=True)
        with open(config.SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(settings, f, indent=2)
    except OSError as e:
        log.warning("Could not save settings: %s", e)


# ---------------- Safe launching ----------------
_NO_WINDOW = 0x08000000  # CREATE_NO_WINDOW


def run(args, hide=False, new_console=False):
    """Start an allowlisted program. args is always a list (never a shell string)."""
    try:
        flags = _NO_WINDOW if hide else (0x00000010 if new_console else 0)
        subprocess.Popen(args, creationflags=flags, close_fds=True)
        log.info("Launched %s", args)
        return True
    except (OSError, ValueError) as e:
        log.error("Launch failed %s: %s", args, e)
        return False


def open_folder(path):
    path = os.path.expandvars(os.path.expanduser(path))
    if not os.path.isdir(path):
        log.error("Folder not found: %s", path)
        return False
    return run(["explorer.exe", path])


def known_folder(name):
    """Return the real Downloads/Documents/Desktop path (handles OneDrive redirects)."""
    guids = {
        "downloads": "{374DE290-123F-4565-9164-39C4925E467B}",
        "documents": "{FDD39AD0-238F-46AF-ADB4-6C85480369C7}",
        "desktop": "{B4BFCC3A-DB2C-424C-B029-7FE99A87C641}",
    }
    try:
        import ctypes
        from ctypes import wintypes
        import uuid

        class GUID(ctypes.Structure):
            _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD),
                        ("Data3", wintypes.WORD), ("Data4", ctypes.c_ubyte * 8)]
        u = uuid.UUID(guids[name])
        g = GUID(u.time_low, u.time_mid, u.time_hi_version,
                 (ctypes.c_ubyte * 8).from_buffer_copy(u.bytes[8:]))
        p = ctypes.c_wchar_p()
        if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(g), 0, None,
                                                      ctypes.byref(p)) == 0:
            result = p.value
            ctypes.windll.ole32.CoTaskMemFree(p)
            return result
    except Exception:
        pass
    return os.path.join(os.path.expanduser("~"), name.capitalize())


# ---------------- Power actions (run instantly, as requested) ----------------
def lock_computer():
    try:
        import ctypes
        return bool(ctypes.windll.user32.LockWorkStation())
    except Exception:
        return run(["rundll32.exe", "user32.dll,LockWorkStation"])


def shutdown_computer():
    return run(["shutdown.exe", "/s", "/t", "0"], hide=True)


def restart_computer():
    return run(["shutdown.exe", "/r", "/t", "0"], hide=True)


def hibernate_computer():
    # Needs hibernate enabled: run "powercfg /hibernate on" once as admin.
    return run(["shutdown.exe", "/h"], hide=True)


def sleep_computer():
    return run(["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"], hide=True)


# ---------------- Start with Windows ----------------
_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def set_autostart(enabled):
    try:
        import winreg
        exe = sys.executable if getattr(sys, "frozen", False) else None
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY, 0,
                            winreg.KEY_SET_VALUE) as k:
            if enabled and exe:
                winreg.SetValueEx(k, config.APP_NAME, 0, winreg.REG_SZ, f'"{exe}"')
            elif not enabled:
                try:
                    winreg.DeleteValue(k, config.APP_NAME)
                except FileNotFoundError:
                    pass
        return True
    except Exception as e:
        log.warning("Autostart change failed: %s", e)
        return False


def show_error_box(title, text):
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, text, title, 0x10)
    except Exception:
        print(title, text)


def get_autostart():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY) as k:
            winreg.QueryValueEx(k, config.APP_NAME)
            return True
    except Exception:
        return False


def single_instance():
    """Return False if JARVIS is already running."""
    try:
        import ctypes
        global _MUTEX
        _MUTEX = ctypes.windll.kernel32.CreateMutexW(None, False, "JARVIS_2_SINGLE_INSTANCE")
        return ctypes.windll.kernel32.GetLastError() != 183  # ERROR_ALREADY_EXISTS
    except Exception:
        return True
