"""Dictation: speak, and the words are typed into the focused app.

Uses faster-whisper, a CPU-efficient version of OpenAI's Whisper speech-recognition model
(PRETRAINED, third party). Runs fully offline after the model is downloaded once
(~145 MB for "base.en", cached by huggingface_hub in the user's profile).

Flow: start() records from the microphone -> stop() -> transcription runs in a background
thread (a few seconds) -> poll() returns the text once, for the app to type.
Recording also stops by itself after DICTATION_MAX_S.
"""
import threading

import numpy as np

from . import config

WHISPER_RATE = 16000  # Whisper expects 16 kHz mono audio


def resample(audio, rate_in, rate_out=WHISPER_RATE):
    """Linear-interpolation resampling of a 1-D float array (adequate for speech)."""
    audio = np.asarray(audio, dtype=np.float32).ravel()
    if rate_in == rate_out or audio.size == 0:
        return audio
    n_out = int(round(audio.size * rate_out / rate_in))
    t_in = np.arange(audio.size) / rate_in
    t_out = np.arange(n_out) / rate_out
    return np.interp(t_out, t_in, audio).astype(np.float32)


def clean_text(segments_text):
    """Join Whisper segments into one line ready for typing, ending with a space."""
    text = " ".join(s.strip() for s in segments_text if s.strip())
    return (text + " ") if text else ""


class Dictation:
    """States: loading -> ready -> recording -> transcribing -> ready (or error)."""

    def __init__(self, model_name=config.WHISPER_MODEL, max_s=config.DICTATION_MAX_S):
        self.model_name, self.max_s = model_name, max_s
        self.state, self.error = "loading", None
        self._model = None
        self._chunks, self._stream, self._rate = [], None, None
        self._result = None
        self._lock = threading.Lock()
        self.started_at = None
        threading.Thread(target=self._load, daemon=True).start()

    # --- model ---
    def _load(self):
        try:
            from faster_whisper import WhisperModel
            # int8 weights: ~4x less memory than float32 and faster on CPU
            self._model = WhisperModel(self.model_name, device="cpu", compute_type="int8")
            self.state = "ready"
        except Exception as exc:  # e.g. no internet on first run, so no model
            self.state, self.error = "error", exc
            print(f"Dictation unavailable: {exc}")

    def transcribe(self, audio16k):
        """Transcribe 16 kHz float32 audio. Returns text (may be empty)."""
        segments, _ = self._model.transcribe(audio16k, language="en", beam_size=1,
                                             vad_filter=True)  # skip silent parts
        return clean_text(s.text for s in segments)

    # --- recording ---
    def start(self, now):
        if self.state != "ready":
            return False
        import sounddevice as sd
        self._chunks = []
        self._rate = int(sd.query_devices(kind="input")["default_samplerate"])
        self._stream = sd.InputStream(samplerate=self._rate, channels=1, dtype="float32",
                                      callback=self._on_audio)
        self._stream.start()
        self.state, self.started_at = "recording", now
        return True

    def _on_audio(self, indata, frames, time_info, status):
        self._chunks.append(indata[:, 0].copy())

    def stop(self):
        """Stop recording and transcribe in the background."""
        if self.state != "recording":
            return
        self._stream.stop()
        self._stream.close()
        self._stream = None
        audio = np.concatenate(self._chunks) if self._chunks else np.zeros(0, np.float32)
        self.state = "transcribing"
        threading.Thread(target=self._transcribe_bg, args=(audio, self._rate),
                         daemon=True).start()

    def _transcribe_bg(self, audio, rate):
        try:
            text = self.transcribe(resample(audio, rate)) if audio.size else ""
        except Exception as exc:
            print(f"Transcription failed: {exc}")
            text = ""
        with self._lock:
            self._result = text
        self.state = "ready"

    def poll(self, now):
        """Call every frame. Returns finished text once (or None); enforces max length."""
        if self.state == "recording" and now - self.started_at > self.max_s:
            print("Dictation: maximum length reached, stopping.")
            self.stop()
        with self._lock:
            text, self._result = self._result, None
        return text

    def close(self):
        if self._stream is not None:
            self._stream.stop()
            self._stream.close()
