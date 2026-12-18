"""Microphone capture, Vosk recognition, wake-word parsing and offline speech (SAPI5)."""
import audioop  # stdlib in Python 3.11 (deprecated in 3.13, fine here)
import json
import logging
import queue
import re
import threading
import time

import config

log = logging.getLogger("jarvis")


# =====================================================================
# Text helpers
# =====================================================================
def normalize(text):
    text = (text or "").lower()
    text = re.sub(r"[^a-z0-9' ]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


_WAKE_SORTED = sorted(config.WAKE_WORDS, key=len, reverse=True)


def split_wake(text):
    """Return (wake_found, remaining_command).

    "hey jarvis open notepad" -> (True, "open notepad")
    "open notepad"            -> (False, "open notepad")
    The words after the wake word are never thrown away.
    """
    t = " " + normalize(text) + " "
    best = None
    for w in _WAKE_SORTED:
        i = t.find(" " + w + " ")
        if i != -1 and (best is None or i < best[0]):
            best = (i, len(w) + 2)
    if best is None:
        return False, t.strip()
    before = t[:best[0]].strip().split()
    while before and before[0] in config.WAKE_PREFIXES:
        before.pop(0)
    if before:
        # e.g. "exit jarvis" / "open notepad jarvis": keep the whole sentence
        return True, " ".join(before + ["jarvis"] + t[best[0] + best[1]:].split())
    rest = t[best[0] + best[1]:].strip()
    return True, rest


# =====================================================================
# Speech output (one engine, one thread, never overlapping)
# =====================================================================
class Speaker(threading.Thread):
    def __init__(self, on_start, on_done, rate=175):
        super().__init__(daemon=True, name="speech")
        self.q = queue.Queue()
        self.on_start = on_start
        self.on_done = on_done
        self.rate = rate
        self.speaking = threading.Event()
        self.ready = threading.Event()
        self.error = None

    def say(self, text, token=None):
        self.q.put((text, token))

    def set_rate(self, rate):
        self.q.put(("__rate__", rate))

    def stop(self):
        self.q.put(None)

    def run(self):
        engine = sapi = None
        try:
            import pythoncom
            pythoncom.CoInitialize()
        except Exception:
            pass
        try:
            import pyttsx3
            engine = pyttsx3.init("sapi5")
            engine.setProperty("rate", self.rate)
        except Exception as e:
            log.warning("pyttsx3 failed (%s), trying SAPI.SpVoice directly", e)
            try:
                import win32com.client
                sapi = win32com.client.Dispatch("SAPI.SpVoice")
            except Exception as e2:
                self.error = f"Speech engine could not start: {e2}"
                log.error(self.error)
        self.ready.set()

        while True:
            item = self.q.get()
            if item is None:
                break
            text, token = item
            if text == "__rate__":
                if engine:
                    engine.setProperty("rate", token)
                continue
            self.speaking.set()
            self.on_start()
            try:
                if engine:
                    engine.say(text)
                    engine.runAndWait()
                elif sapi:
                    sapi.Speak(text)
            except Exception as e:
                log.error("Speech failed: %s", e)
            finally:
                time.sleep(0.25)          # let the room echo die before the mic reopens
                self.speaking.clear()
                self.on_done(token)


# =====================================================================
# Microphone + Vosk (one stream, one recognizer, one worker)
# =====================================================================
class VoiceEngine(threading.Thread):
    """Posts events to out_q:
        ("level", 0..1)      microphone loudness for the waveform
        ("partial", text)    words heard so far
        ("final", text)      a finished sentence
        ("mic", ok, message) microphone status
    """

    def __init__(self, out_q, speaker):
        super().__init__(daemon=True, name="voice")
        self.out_q = out_q
        self.speaker = speaker
        self.enabled = threading.Event()
        self.enabled.set()
        self._stop = threading.Event()
        self.model = None
        self.rec = None

    def load_model(self):
        from vosk import Model, KaldiRecognizer, SetLogLevel
        SetLogLevel(-1)
        self.model = Model(config.MODEL_DIR)           # loaded once, reused
        self.rec = KaldiRecognizer(self.model, config.SAMPLE_RATE)
        self.rec.SetWords(False)

    def stop(self):
        self._stop.set()

    def _open_stream(self, pa):
        import pyaudio
        return pa.open(format=pyaudio.paInt16, channels=config.CHANNELS,
                       rate=config.SAMPLE_RATE, input=True,
                       frames_per_buffer=config.CHUNK)

    def run(self):
        import pyaudio
        pa = pyaudio.PyAudio()
        stream = None
        was_gated = False
        last_partial = ""
        try:
            while not self._stop.is_set():
                if stream is None:
                    try:
                        stream = self._open_stream(pa)
                        self.out_q.put(("mic", True, "Microphone ready"))
                    except Exception as e:
                        log.error("Microphone open failed: %s", e)
                        self.out_q.put(("mic", False,
                                        "No microphone found. Check Settings > Privacy > Microphone."))
                        self._stop.wait(5)
                        continue
                try:
                    data = stream.read(config.CHUNK, exception_on_overflow=False)
                except Exception as e:
                    log.error("Microphone read failed: %s", e)
                    self.out_q.put(("mic", False, "Microphone disconnected. Retrying..."))
                    try:
                        stream.close()
                    except Exception:
                        pass
                    stream = None
                    self._stop.wait(2)
                    continue

                # Do not listen to our own voice, or while switched off
                if self.speaker.speaking.is_set() or not self.enabled.is_set():
                    was_gated = True
                    self.out_q.put(("level", 0.0))
                    continue
                if was_gated:
                    self.rec.Reset()
                    was_gated = False
                    last_partial = ""

                rms = audioop.rms(data, 2)
                self.out_q.put(("level", min(1.0, rms / 3000.0)))

                if self.rec.AcceptWaveform(data):
                    text = json.loads(self.rec.Result()).get("text", "")
                    last_partial = ""
                    if text.strip():
                        self.out_q.put(("final", text))
                else:
                    p = json.loads(self.rec.PartialResult()).get("partial", "")
                    if p and p != last_partial:
                        last_partial = p
                        self.out_q.put(("partial", p))
        finally:
            try:
                if stream:
                    stream.stop_stream()
                    stream.close()
            except Exception:
                pass
            pa.terminate()
            log.info("Microphone released")
