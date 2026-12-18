"""JARVIS 2.0 - paths, settings and constants."""
import os
import sys

APP_NAME = "JARVIS"
APP_VERSION = "2.0.0"


def _base_dir():
    # Packaged by PyInstaller (onedir): files live next to / inside _internal
    if getattr(sys, "frozen", False):
        return getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    # Running from source: project root is one folder above src/
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


BASE_DIR = _base_dir()
MODEL_NAME = "vosk-model-small-en-in-0.4"
MODEL_DIR = os.path.join(BASE_DIR, "models", MODEL_NAME)
ASSETS_DIR = os.path.join(BASE_DIR, "assets")
LOGO_PNG = os.path.join(ASSETS_DIR, "jarvis_logo.png")
LOGO_SMALL_PNG = os.path.join(ASSETS_DIR, "jarvis_logo_small.png")
ICON_ICO = os.path.join(ASSETS_DIR, "jarvis_icon.ico")

LOCAL_APPDATA = os.environ.get("LOCALAPPDATA", os.path.expanduser("~"))
DATA_DIR = os.path.join(LOCAL_APPDATA, APP_NAME)
LOG_DIR = os.path.join(DATA_DIR, "logs")
LOG_FILE = os.path.join(LOG_DIR, "jarvis.log")
SETTINGS_FILE = os.path.join(DATA_DIR, "settings.json")

# ---------------- Audio ----------------
SAMPLE_RATE = 16000
CHANNELS = 1
CHUNK = 4000            # samples per read (0.25 s). Try 2000 for faster response.

# ---------------- Wake word ----------------
# Small Vosk models often mishear "Jarvis"; these sound-alikes also wake it.
WAKE_WORDS = [
    "jarvis", "jarvas", "jervis", "javis", "jarvi", "jarviss",
    "travis", "service", "jar vis", "jar of is", "jarvis's", "darvis",
]
WAKE_PREFIXES = ["hey", "hi", "okay", "ok", "o k", "hello"]

# ---------------- Conversation ----------------
FOLLOW_UP_SECONDS = 10.0     # window after a command where no wake word is needed
COMMAND_WAIT_SECONDS = 8.0   # after "Jarvis" alone, how long to wait for a command
# In follow-up mode, unrecognised speech (TV, people talking) is IGNORED silently.
SPEAK_UNKNOWN_IN_FOLLOW_UP = False
FUZZY_CUTOFF = 0.80          # 0..1, higher = stricter command matching

# ---------------- UI ----------------
ANIM_FPS = 20
UI_POLL_MS = 40

# Defaults for user-changeable settings (saved in settings.json)
DEFAULT_SETTINGS = {
    "floating_orb": True,
    "orb_on_top": True,
    "start_with_windows": True,
    "voice_rate": 175,
    "speak_confirmations": True,
}
