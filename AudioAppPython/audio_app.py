"""
AudioAppPython - Voice-activated audio capture and forwarding service.

Listens continuously, records only audio above a RMS threshold,
validates duration (0.3s–2.5s), resamples to 16 kHz mono,
and POSTs the WAV file to the prediction API, then forwards
the resulting command to the controller API.
"""

import io
import time
import logging
import threading
import numpy as np
import sounddevice as sd
import requests
from scipy.io import wavfile
from scipy.signal import resample_poly
from math import gcd
from config import (
    SAMPLE_RATE,
    CHANNELS,
    BLOCK_SIZE,
    RMS_THRESHOLD,
    MIN_DURATION,
    MAX_DURATION,
    TARGET_SAMPLE_RATE,
    SILENCE_TIMEOUT,
    PREDICTION_API_URL,
    CONTROLLER_URL,
    LOG_LEVEL,
)

logging.basicConfig(
    level=getattr(logging, LOG_LEVEL),
    format="%(asctime)s [%(levelname)s] %(message)s",
)
log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def compute_rms(audio: np.ndarray) -> float:
    """Return the RMS energy of a float32 audio block."""
    return float(np.sqrt(np.mean(audio.astype(np.float32) ** 2)))


def to_mono(audio: np.ndarray) -> np.ndarray:
    """Convert multi-channel audio to mono by averaging channels."""
    if audio.ndim == 1:
        return audio
    return audio.mean(axis=1)


def resample_audio(audio: np.ndarray, orig_sr: int, target_sr: int) -> np.ndarray:
    """
    Resample audio from orig_sr to target_sr using polyphase filtering
    (scipy only — no librosa).
    """
    if orig_sr == target_sr:
        return audio
    divisor = gcd(orig_sr, target_sr)
    up = target_sr // divisor
    down = orig_sr // divisor
    resampled = resample_poly(audio, up, down)
    return resampled


def to_wav_bytes(audio: np.ndarray, sample_rate: int) -> bytes:
    """Encode a float32 numpy array as 16-bit PCM WAV in memory."""
    pcm = np.clip(audio, -1.0, 1.0)
    pcm_int16 = (pcm * 32767).astype(np.int16)
    buf = io.BytesIO()
    wavfile.write(buf, sample_rate, pcm_int16)
    buf.seek(0)
    return buf.read()


def send_audio(wav_bytes: bytes) -> None:
    """
    POST WAV bytes to the prediction API, then forward the resulting
    command to the controller API (skips 'desconhecido').
    """
    files = {"file": ("audio.wav", wav_bytes, "audio/wav")}
    try:
        response = requests.post(PREDICTION_API_URL, files=files, timeout=10)
        response.raise_for_status()
        result = response.json()
        log.info("Prediction API response [%d]: %s", response.status_code, result)

        command = result.get("command")
        if command and command != "desconhecido":
            _forward_command(command)

    except requests.exceptions.ConnectionError:
        log.error("Could not reach prediction API at %s", PREDICTION_API_URL)
    except requests.exceptions.Timeout:
        log.error("Prediction API request timed out")
    except requests.exceptions.HTTPError as exc:
        log.error("Prediction API HTTP error: %s", exc)


def _forward_command(command: str) -> None:
    """POST the recognised command to the controller API."""
    try:
        res = requests.post(CONTROLLER_URL, json={"command": command}, timeout=5)
        res.raise_for_status()
        log.info("Command forwarded to controller: %s", command)
    except requests.exceptions.ConnectionError:
        log.error("Could not reach controller API at %s", CONTROLLER_URL)
    except requests.exceptions.Timeout:
        log.error("Controller API request timed out")
    except requests.exceptions.HTTPError as exc:
        log.error("Controller API HTTP error: %s", exc)


# ---------------------------------------------------------------------------
# Recorder state machine
# ---------------------------------------------------------------------------

class VoiceRecorder:
    """
    Stateful recorder that accumulates audio blocks and decides when
    a valid utterance has been captured.

    States:
        IDLE      – waiting for sound above threshold
        RECORDING – capturing an utterance
    """

    def __init__(self):
        self._lock = threading.Lock()
        self._recording = False
        self._frames: list[np.ndarray] = []
        self._silence_blocks = 0
        self._cooldown_until: float = 0.0  # monotonic timestamp; ignore input before this

        # How many consecutive silent blocks end a recording
        blocks_per_second = TARGET_SAMPLE_RATE / BLOCK_SIZE
        self._silence_limit = int(SILENCE_TIMEOUT * blocks_per_second)

    # ------------------------------------------------------------------
    # Internal helpers (called inside the audio callback — no I/O here)
    # ------------------------------------------------------------------

    def _start_recording(self, block: np.ndarray) -> None:
        log.debug("Voice detected — recording started")
        self._recording = True
        self._frames = [block.copy()]
        self._silence_blocks = 0

    def _append(self, block: np.ndarray) -> None:
        self._frames.append(block.copy())

    def _stop_recording(self) -> np.ndarray | None:
        """
        Finalise the current recording.
        Returns the concatenated audio or None if duration is out of range.
        Starts a 1-second cooldown so the next utterance is not captured immediately.
        """
        self._recording = False
        audio = np.concatenate(self._frames)
        self._frames = []
        self._silence_blocks = 0
        self._cooldown_until = time.monotonic() + 1.0
        log.debug("Cooldown started — ignoring input for 1s")

        duration = len(audio) / TARGET_SAMPLE_RATE
        log.debug("Recording stopped — duration: %.3fs", duration)

        if duration < MIN_DURATION:
            log.info("Discarded: too short (%.3fs < %.3fs)", duration, MIN_DURATION)
            return None
        if duration > MAX_DURATION:
            log.info("Discarded: too long (%.3fs > %.3fs)", duration, MAX_DURATION)
            return None

        return audio

    # ------------------------------------------------------------------
    # Public — called from the sounddevice callback (real-time thread)
    # ------------------------------------------------------------------

    def process_block(self, block: np.ndarray) -> np.ndarray | None:
        """
        Feed one audio block.
        Returns a complete, validated audio array when an utterance ends,
        otherwise returns None.
        """
        # Skip input during post-recording cooldown
        if time.monotonic() < self._cooldown_until:
            return None

        rms = compute_rms(block)
        above_threshold = rms >= RMS_THRESHOLD

        with self._lock:
            if not self._recording:
                if above_threshold:
                    self._start_recording(block)
            else:
                if above_threshold:
                    self._silence_blocks = 0
                    self._append(block)

                    # Hard cap: if we have exceeded MAX_DURATION, stop now
                    accumulated_duration = (
                        sum(len(f) for f in self._frames) / TARGET_SAMPLE_RATE
                    )
                    if accumulated_duration >= MAX_DURATION:
                        log.debug("Max duration reached, forcing stop")
                        return self._stop_recording()
                else:
                    self._silence_blocks += 1
                    self._append(block)  # keep trailing silence for naturalness
                    if self._silence_blocks >= self._silence_limit:
                        return self._stop_recording()

        return None


# ---------------------------------------------------------------------------
# Sounddevice integration
# ---------------------------------------------------------------------------

class AudioCapture:
    """
    Opens a sounddevice input stream, feeds blocks to VoiceRecorder,
    and dispatches completed utterances for processing on a worker thread.
    """

    def __init__(self):
        self._recorder = VoiceRecorder()
        self._executor_queue: list[np.ndarray] = []
        self._queue_lock = threading.Lock()
        self._worker_event = threading.Event()
        self._stop_event = threading.Event()

    # ------------------------------------------------------------------
    # Audio callback (runs in PortAudio real-time thread — no blocking)
    # ------------------------------------------------------------------

    def _audio_callback(
        self,
        indata: np.ndarray,
        frames: int,
        time_info,
        status,
    ) -> None:
        if status:
            log.warning("sounddevice status: %s", status)

        # Work on mono float32
        mono = to_mono(indata).astype(np.float32)

        # Resample block to target rate if device rate differs
        if SAMPLE_RATE != TARGET_SAMPLE_RATE:
            mono = resample_audio(mono, SAMPLE_RATE, TARGET_SAMPLE_RATE)

        result = self._recorder.process_block(mono)
        if result is not None:
            with self._queue_lock:
                self._executor_queue.append(result)
            self._worker_event.set()

    # ------------------------------------------------------------------
    # Worker thread — handles encoding and HTTP (blocking is fine here)
    # ------------------------------------------------------------------

    def _worker(self) -> None:
        log.info("Worker thread started")
        while not self._stop_event.is_set():
            self._worker_event.wait(timeout=1.0)
            self._worker_event.clear()

            with self._queue_lock:
                items = list(self._executor_queue)
                self._executor_queue.clear()

            for audio in items:
                self._handle_utterance(audio)

        log.info("Worker thread stopped")

    def _handle_utterance(self, audio: np.ndarray) -> None:
        """Encode and send one utterance."""
        wav_bytes = to_wav_bytes(audio, TARGET_SAMPLE_RATE)
        log.info(
            "Sending utterance — %.2fs, %d bytes",
            len(audio) / TARGET_SAMPLE_RATE,
            len(wav_bytes),
        )
        send_audio(wav_bytes)

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def start(self) -> None:
        log.info(
            "Starting capture — device rate: %d Hz, target: %d Hz, "
            "threshold: %.4f, block: %d samples",
            SAMPLE_RATE,
            TARGET_SAMPLE_RATE,
            RMS_THRESHOLD,
            BLOCK_SIZE,
        )

        worker_thread = threading.Thread(target=self._worker, daemon=True)
        worker_thread.start()

        with sd.InputStream(
            samplerate=SAMPLE_RATE,
            channels=CHANNELS,
            blocksize=BLOCK_SIZE,
            dtype="float32",
            callback=self._audio_callback,
        ):
            log.info("Listening… press Ctrl+C to stop")
            try:
                while not self._stop_event.is_set():
                    time.sleep(0.1)
            except KeyboardInterrupt:
                log.info("Interrupted by user")
            finally:
                self._stop_event.set()
                self._worker_event.set()
                worker_thread.join(timeout=5)
                log.info("Capture stopped")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    AudioCapture().start()
