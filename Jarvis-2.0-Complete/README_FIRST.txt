JARVIS 2.0 - READ ME FIRST
==========================
Offline voice assistant for Windows. Say "Jarvis" and give a command.

WHAT IS ALREADY IN THIS ZIP
  - All program code (src\)
  - Your logo and icon (assets\)
  - The offline speech model: models\vosk-model-small-en-in-0.4\
  - All Python packages as offline files: offline_wheels\
    (made for Python 3.11, 64-bit)

WHAT YOU MUST DOWNLOAD (on any computer or phone with internet)
  1. Python 3.11.9, 64-bit:
     https://www.python.org/ftp/python/3.11.9/python-3.11.9-amd64.exe
  2. Inno Setup 6:
     https://jrsoftware.org/isdl.php   (innosetup-6.x.exe)
  Copy both files to the laptop with a pen drive.

STEP-BY-STEP ON THE LAPTOP
  1. Extract this ZIP so the folder is exactly:  D:\Jarvis
     (D:\Jarvis\BUILD.bat must exist - not D:\Jarvis\Jarvis-2.0-Complete\BUILD.bat)
  2. Install Python 3.11.9. On the first screen TICK "Add python.exe to PATH".
  3. Install Inno Setup 6 (default options).
  4. Optional test: double-click RUN_JARVIS.bat after step 5.
  5. Double-click BUILD.bat. Wait for "SUCCESS". (5-15 minutes on a slow laptop)
  6. Double-click BUILD_INSTALLER_OFFLINE.bat. Wait for "SUCCESS".
  7. Run D:\Jarvis\release\Jarvis-Setup.exe and install.
  8. Open JARVIS from the Start Menu. No internet is needed from now on.

HOW TO TALK TO IT
  "Jarvis, open Notepad"        -> does it straight away
  "Jarvis"  ...  "Yes?"  ...  "Open This PC"
  For 10 seconds after a command you can say another one without "Jarvis":
     "Open Calculator" ... "Open Downloads"
  Other talk (TV, people) in those 10 seconds is ignored silently.
  After 10 quiet seconds it goes back to waiting for "Jarvis".

COMMANDS
  Open Notepad / Calculator / Paint / This PC (My Computer) / Explorer
  Open Task Manager / Control Panel / Settings / Command Prompt
  Open Downloads / Documents / Desktop
  What time is it? / What is today's date?
  Lock computer / Shut down / Restart / Hibernate / Sleep   (run INSTANTLY)
  Stop listening   (press Start in the window to wake it again)
  Exit Jarvis

  WARNING: Shut down, Restart and Hibernate happen immediately with no
  "are you sure". Save your work. Hibernate needs to be switched on once:
  open Command Prompt as administrator and type:  powercfg /hibernate on

THE WINDOW
  - Close (X) hides the window; JARVIS keeps running in the floating orb.
  - Drag the orb anywhere. Double-click it to open the window.
    Right-click it for Show / Hide / Exit.
  - Settings: floating orb, keep on top, start with Windows, spoken replies.

TIPS
  - Speak clearly, about 30 cm from the laptop microphone.
  - Changing words or adding sound-alikes for "Jarvis": edit WAKE_WORDS in
    src\config.py, then run BUILD.bat and the installer again.
  - Log file: %LOCALAPPDATA%\JARVIS\logs\jarvis.log
