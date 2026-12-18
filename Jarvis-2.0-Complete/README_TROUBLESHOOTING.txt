JARVIS 2.0 - TROUBLESHOOTING
============================
Log file (open with Notepad): %LOCALAPPDATA%\JARVIS\logs\jarvis.log
The window also shows "Heard: ..." - exactly what JARVIS understood.

JARVIS DOES NOT HEAR "JARVIS"
  - Mic dot in the window must be green.
  - Settings > Privacy & security > Microphone: turn ON "Microphone access"
    and "Let desktop apps access your microphone".
  - Settings > System > Sound > Input: choose the right microphone, speak and
    check the bar moves. Raise input volume to 80-100.
  - Look at "Heard:". If it writes something like "service" or "travis",
    that is already accepted. If it writes another word, add that word to
    WAKE_WORDS in src\config.py and rebuild.

IT HEARS "JARVIS" BUT IGNORES THE COMMAND
  - Look at "Heard:". If the words are wrong, speak slower and closer.
  - If the words are right but nothing happens, add that phrase to the
    command's list in src\command_handler.py and rebuild.

THIS PC DOES NOT OPEN
  - Try saying "Open My Computer" or "Open Computer".
  - Test by hand: Win+R, type   explorer.exe shell:MyComputerFolder   Enter.
    If that fails, Windows Explorer itself has a problem.

NO SPOKEN REPLY
  - Check speakers / volume are not muted.
  - Settings > Time & language > Speech: make sure a voice (e.g. Microsoft
    David or Zira) is installed. Press "Preview voice".
  - Check that "Speak confirmations" is ticked.

MODEL MISSING (error at start)
  This file must exist:
     D:\Jarvis\models\vosk-model-small-en-in-0.4\conf\model.conf
  If you see ...\vosk-model-small-en-in-0.4\vosk-model-small-en-in-0.4\conf
  move the inner folders (am, conf, graph, ivector) up one level.

BUILD.BAT FAILS
  - It prints which step failed. Your files are not changed.
  - "Python 3.11 64-bit is required": uninstall other Pythons or install
    python-3.11.9-amd64.exe and tick "Add to PATH".
  - "A required wheel is missing": pip names the package. Download its
    .whl file for "cp311" and "win_amd64" from pypi.org on another device
    and put it in offline_wheels\.

INSTALLER NOT CREATED
  - Run BUILD.bat first (dist\JARVIS\JARVIS.exe must exist).
  - Install Inno Setup 6 in its default folder.

SHUT DOWN / HIBERNATE DOES NOTHING
  - Hibernate: run "powercfg /hibernate on" in an administrator Command Prompt.

APP CLOSES UNEXPECTEDLY
  - Open the log file above; the last lines show the error.

SLOW LAPTOP (2 GB RAM)
  - Untick "Show floating orb" to save CPU.
  - Close Chrome/Edge while using JARVIS.
  - In src\config.py set ANIM_FPS = 15 and rebuild.
