"""Allowlisted command registry. Recognised speech is NEVER run as a shell command."""
import datetime
import difflib
import logging
import re
from dataclasses import dataclass, field
from typing import Callable, Optional

import config
import system_utils as su
from voice_engine import normalize

log = logging.getLogger("jarvis")


@dataclass
class Result:
    say: str = ""
    action: Optional[Callable] = None   # run AFTER speaking (power actions)
    exit_app: bool = False
    stop_listening: bool = False
    matched: bool = True


@dataclass
class Command:
    cid: str
    phrases: list
    run: Callable                       # returns Result
    words: list = field(default_factory=list)


# ---------------- helpers ----------------
def _launch(say, args, new_console=False):
    def f():
        ok = su.run(args, new_console=new_console)
        return Result(say=say if ok else f"Sorry, I couldn't {say.lower().rstrip('.')}.")
    return f


def _folder(say, name):
    def f():
        ok = su.open_folder(su.known_folder(name))
        return Result(say=say if ok else f"I couldn't find your {name} folder.")
    return f


def _time():
    now = datetime.datetime.now()
    return Result(say="It's " + now.strftime("%I:%M %p").lstrip("0") + ".")


def _date():
    now = datetime.datetime.now()
    return Result(say="Today is " + now.strftime("%A, %d %B %Y").replace(" 0", " ") + ".")


def _power(say, fn):
    return lambda: Result(say=say, action=fn)


OPEN = ["open", "launch", "start", "show", "run", "go to"]


def _opens(*targets):
    out = []
    for t in targets:
        out.append(t)
        out += [f"{v} {t}" for v in OPEN]
    return out


COMMANDS = [
    Command("notepad", _opens("notepad", "note pad", "notes"),
            _launch("Opening Notepad.", ["notepad.exe"])),
    Command("calc", _opens("calculator", "calc", "calculate"),
            _launch("Opening Calculator.", ["calc.exe"])),
    Command("paint", _opens("paint", "ms paint", "mspaint"),
            _launch("Opening Paint.", ["mspaint.exe"])),
    Command("thispc", _opens("this pc", "my pc", "my computer", "computer",
                             "this computer", "the pc", "pc"),
            _launch("Opening This PC.", ["explorer.exe", "shell:MyComputerFolder"])),
    Command("explorer", _opens("explorer", "file explorer", "files", "file manager",
                               "windows explorer"),
            _launch("Opening File Explorer.", ["explorer.exe"])),
    Command("taskmgr", _opens("task manager", "task manger"),
            _launch("Opening Task Manager.", ["taskmgr.exe"])),
    Command("control", _opens("control panel"),
            _launch("Opening Control Panel.", ["control.exe"])),
    Command("settings", _opens("settings", "windows settings", "setting"),
            _launch("Opening Settings.", ["explorer.exe", "ms-settings:"])),
    Command("cmd", _opens("command prompt", "cmd", "terminal", "command line"),
            _launch("Opening Command Prompt.", ["cmd.exe"], new_console=True)),
    Command("downloads", _opens("downloads", "download", "downloads folder"),
            _folder("Opening Downloads.", "downloads")),
    Command("documents", _opens("documents", "document", "my documents", "documents folder"),
            _folder("Opening Documents.", "documents")),
    Command("desktop", _opens("desktop", "desktop folder"),
            _folder("Opening Desktop.", "desktop")),
    Command("time", ["what time is it", "what's the time", "what is the time", "time",
                     "tell me the time", "current time", "time now"], _time),
    Command("date", ["what is today's date", "what's the date", "what is the date", "date",
                     "today's date", "what day is it", "what is today", "tell me the date"],
            _date),
    # Power actions run instantly (user's choice), after the short spoken reply.
    Command("lock", ["lock", "lock computer", "lock the computer", "lock pc", "lock my pc",
                     "lock screen", "lock the screen", "lock my computer", "lock laptop"],
            _power("Locking.", su.lock_computer)),
    Command("shutdown", ["shutdown", "shut down", "shut down computer", "shutdown computer",
                         "shut down the computer", "turn off computer", "turn off the computer",
                         "shut down pc", "power off", "turn off laptop", "shut down laptop"],
            _power("Shutting down.", su.shutdown_computer)),
    Command("restart", ["restart", "restart computer", "restart the computer", "reboot",
                        "restart pc", "restart laptop"],
            _power("Restarting.", su.restart_computer)),
    Command("hibernate", ["hibernate", "hibernate computer", "hibernate the computer",
                          "hibernate pc", "hibernate laptop"],
            _power("Hibernating.", su.hibernate_computer)),
    Command("sleep", ["sleep", "go to sleep", "sleep computer", "put computer to sleep"],
            _power("Going to sleep.", su.sleep_computer)),
    Command("stop", ["stop listening", "stop listen", "pause listening", "go quiet",
                     "mute yourself", "stop"],
            lambda: Result(say="Okay, I've stopped listening. Press Start to wake me.",
                           stop_listening=True)),
    Command("exit", ["exit", "exit jarvis", "close jarvis", "quit", "quit jarvis",
                     "goodbye", "bye", "shut down jarvis", "close yourself"],
            lambda: Result(say="Goodbye.", exit_app=True)),
]

_FILLER = re.compile(r"\b(please|can you|could you|would you|will you|for me|now|"
                     r"kindly|just|up|um|uh|hmm|the app|app|application|window)\b")

_INDEX = {}
for _c in COMMANDS:
    for _p in _c.phrases:
        _INDEX[normalize(_p)] = _c
_KEYS = sorted(_INDEX, key=len, reverse=True)


def _clean(text):
    t = normalize(text)
    t = _FILLER.sub(" ", t)
    return re.sub(r"\s+", " ", t).strip()


def match(text):
    """Return the Command for this text, or None."""
    t = _clean(text)
    if not t:
        return None
    if t in _INDEX:                                   # 1. exact
        return _INDEX[t]
    padded = f" {t} "
    for k in _KEYS:                                   # 2. phrase inside sentence
        if len(k) >= 4 and f" {k} " in padded:
            return _INDEX[k]
    close = difflib.get_close_matches(t, _KEYS, n=1,  # 3. careful fuzzy match
                                      cutoff=config.FUZZY_CUTOFF)
    return _INDEX[close[0]] if close else None


def handle(text):
    cmd = match(text)
    if cmd is None:
        log.info("No command for: %r", text)
        return Result(say="I didn't understand that command.", matched=False)
    log.info("Command %s from %r", cmd.cid, text)
    try:
        return cmd.run()
    except Exception as e:
        log.exception("Command %s failed", cmd.cid)
        return Result(say="Sorry, that didn't work.")
