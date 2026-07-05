"""
config.py — Central configuration for AudioAppPython.

Edit the values here to tune detection behaviour and API targets.
"""

# ---------------------------------------------------------------------------
# Audio capture settings
# ---------------------------------------------------------------------------

# Native sample rate of the microphone device (Hz).
# Common values: 44100, 48000, 16000.
SAMPLE_RATE: int = 44100

# Number of input channels from the microphone.
# 1 = mono mic, 2 = stereo mic (will be mixed down to mono before processing).
CHANNELS: int = 1

# Number of samples per callback block.
# Smaller → lower latency, higher CPU. 1024 @ 44100 Hz ≈ 23 ms per block.
BLOCK_SIZE: int = 1024

# ---------------------------------------------------------------------------
# Voice-activity detection
# ---------------------------------------------------------------------------

# RMS amplitude threshold (0.0–1.0 float32 scale).
# Increase if background noise triggers false recordings;
# decrease if speech is not being picked up.
RMS_THRESHOLD: float = 0.01

# How many seconds of silence end the current recording.
SILENCE_TIMEOUT: float = 0.6  # seconds

# ---------------------------------------------------------------------------
# Recording duration filter (seconds)
# ---------------------------------------------------------------------------

# Recordings shorter than this are discarded (too short to be a command).
MIN_DURATION: float = 0.3

# Recordings longer than this are discarded (too long to be a single command).
MAX_DURATION: float = 2.5

# ---------------------------------------------------------------------------
# Output audio settings
# ---------------------------------------------------------------------------

# The WAV file sent to the API is always resampled to this rate.
TARGET_SAMPLE_RATE: int = 16000  # Hz — mono 16 kHz expected by the model

# ---------------------------------------------------------------------------
# Prediction API
# ---------------------------------------------------------------------------

# Full URL of the endpoint that receives the WAV file.
PREDICTION_API_URL: str = "http://127.0.0.1:8000/predict"

# Full URL of the controller that the pygame client polls for commands.
CONTROLLER_URL: str = "http://127.0.0.1:8001/command"

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

# Python logging level: DEBUG | INFO | WARNING | ERROR
LOG_LEVEL: str = "INFO"