"""JARVIS 2.0 - startup and the central state manager."""
import os
import queue
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import config                       # noqa: E402
import system_utils as su           # noqa: E402

log = su.setup_logging()

IDLE, LISTENING, PROCESSING, SPEAKING, FOLLOWUP, DISABLED = (
    "idle", "listening", "processing", "speaking", "followup", "disabled")


class Assistant(threading.Thread):
    """The ONE state manager. Every voice/speech/UI event goes through self.q."""

    def __init__(self, ui_q, settings):
        super().__init__(daemon=True, name="brain")
        from voice_engine import Speaker, VoiceEngine
        self.ui_q = ui_q
        self.settings = settings
        self.q = queue.Queue()
        self.state = IDLE
        self.after_speech = IDLE          # state to enter when speech finishes
        self.pending_action = None        # power action to run after speaking
        self.pending_exit = False
        self.deadline = None              # time.monotonic() when window closes
        self._token = 0
        self.state_before = IDLE
        self.followup_deadline = None
        self.speaker = Speaker(on_start=lambda: None,
                               on_done=lambda tok: self.q.put(("speech_done", tok)),
                               rate=settings.get("voice_rate", 175))
        self.voice = VoiceEngine(self.q, self.speaker)

    # ---------------- startup ----------------
    def start_all(self):
        model_cfg = os.path.join(config.MODEL_DIR, "conf", "model.conf")
        if not os.path.exists(model_cfg):
            raise RuntimeError(
                "Speech model not found.\n\nExtract vosk-model-small-en-in-0.4 so that this "
                f"file exists:\n{model_cfg}")
        self.voice.load_model()
        self.speaker.start()
        self.speaker.ready.wait(10)
        if self.speaker.error:
            self.ui_q.put(("error", self.speaker.error))
        self.voice.start()
        self.start()

    def shutdown(self):
        self.voice.stop()
        self.speaker.stop()
        self.q.put(("quit",))

    # ---------------- helpers ----------------
    def set_state(self, s):
        if s != self.state:
            log.info("State %s -> %s", self.state, s)
        self.state = s
        self.ui_q.put(("state", s))
        if s in (LISTENING,):
            self.deadline = time.monotonic() + config.COMMAND_WAIT_SECONDS
        elif s == FOLLOWUP:
            self.deadline = time.monotonic() + config.FOLLOW_UP_SECONDS
        elif s in (IDLE, DISABLED):
            self.deadline = None

    def speak(self, text, then):
        self.after_speech = then
        if not text:
            self._finish_speech()
            return
        self._token += 1
        self.set_state(SPEAKING)
        self.speaker.say(text, self._token)

    def _finish_speech(self):
        if self.pending_action:
            act, self.pending_action = self.pending_action, None
            act()
        if self.pending_exit:
            self.ui_q.put(("quit",))
            return
        self.set_state(self.after_speech)

    def run_command(self, text, quiet_unknown=False):
        import command_handler
        self.set_state(PROCESSING)
        res = command_handler.handle(text)
        if not res.matched and self.state_before == FOLLOWUP \
                and not config.SPEAK_UNKNOWN_IN_FOLLOW_UP:
            # Background talk during the follow-up window: stay quiet.
            self.set_state(FOLLOWUP)
            self.deadline = self.followup_deadline
            return
        if not res.matched and quiet_unknown:
            # "Jarvis" heard in the middle of normal talk: ignore quietly.
            self.set_state(IDLE)
            return
        if res.stop_listening:
            self.voice.enabled.clear()
            self.speak(res.say, DISABLED)
            return
        if res.exit_app:
            self.pending_exit = True
            self.speak(res.say, IDLE)
            return
        if res.action:
            self.pending_action = res.action
            self.speak(res.say, IDLE)       # power actions: speak, then act
            return
        nxt = FOLLOWUP if res.matched else LISTENING
        say = res.say
        if res.matched and not self.settings.get("speak_confirmations", True) \
                and not res.say.startswith(("It's", "Today")):
            say = ""
        self.speak(say, nxt)

    # ---------------- main loop ----------------
    def run(self):
        while True:
            timeout = None
            if self.deadline is not None and self.state in (LISTENING, FOLLOWUP):
                timeout = max(0.0, self.deadline - time.monotonic())
            try:
                ev = self.q.get(timeout=timeout if timeout is not None else 0.5)
            except queue.Empty:
                if self.deadline and time.monotonic() >= self.deadline \
                        and self.state in (LISTENING, FOLLOWUP):
                    self.set_state(IDLE)            # silent return to standby
                continue

            kind = ev[0]
            if kind == "quit":
                break
            if kind in ("level", "mic"):
                self.ui_q.put(ev)
                continue
            if kind == "exit":
                self.pending_exit = True
                self.speak("Goodbye.", IDLE)
                continue
            if kind == "speech_done":
                if ev[1] == self._token:
                    self._finish_speech()
                continue
            if kind == "enable":
                if ev[1]:
                    self.voice.enabled.set()
                    self.set_state(IDLE)
                else:
                    self.voice.enabled.clear()
                    self.set_state(DISABLED)
                continue
            if kind == "partial":
                if self.state == IDLE:
                    from voice_engine import split_wake
                    if split_wake(ev[1])[0]:
                        self.ui_q.put(("state", LISTENING))   # visual only, instant feedback
                continue
            if kind != "final" or self.state in (SPEAKING, PROCESSING, DISABLED):
                continue

            from voice_engine import split_wake
            text = ev[1]
            self.ui_q.put(("heard", text))
            wake, rest = split_wake(text)
            self.state_before = self.state
            self.followup_deadline = self.deadline

            if self.state == IDLE:
                if not wake:
                    self.ui_q.put(("state", IDLE))   # undo the visual hint
                    continue
                if rest:
                    mid = rest.split()[-1:] == ["jarvis"] or " jarvis " in f" {rest} "
                    self.run_command(rest, quiet_unknown=mid)   # "Jarvis, open Notepad"
                else:
                    self.speak("Yes?", LISTENING)    # "Jarvis." -> "Yes?"
            elif self.state in (LISTENING, FOLLOWUP):
                if wake and not rest:
                    self.speak("Yes?", LISTENING)
                elif rest:
                    self.run_command(rest)


def main():
    if not su.single_instance():
        su.show_error_box("JARVIS", "JARVIS is already running.")
        return
    settings = su.load_settings()
    if getattr(sys, "frozen", False):
        settings["start_with_windows"] = su.get_autostart()

    ui_q = queue.Queue()
    brain = Assistant(ui_q, settings)

    from visualizer import App

    def on_toggle(enabled):
        brain.q.put(("enable", enabled))

    def on_setting(key, val):
        su.save_settings(settings)
        if key == "start_with_windows":
            su.set_autostart(val)

    def on_exit():
        brain.q.put(("exit",))
        # Safety net: close even if the speech engine is stuck
        app.root.after(4000, app.root.destroy)

    app = App(ui_q, settings, on_toggle, on_exit, on_setting)

    try:
        brain.start_all()
    except Exception as e:
        log.exception("Startup failed")
        su.show_error_box("JARVIS - startup problem", str(e))
        app.root.destroy()
        return

    ui_q.put(("state", IDLE))
    log.info("JARVIS %s started", config.APP_VERSION)
    try:
        app.run()
    finally:
        brain.shutdown()
        time.sleep(0.3)
        log.info("JARVIS closed")


if __name__ == "__main__":
    main()
