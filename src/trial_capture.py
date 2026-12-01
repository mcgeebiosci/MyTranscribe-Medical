"""End detection for the owner trial's microphone stream.

The app still receives every frame. This observer keeps levels, sample counts
and monotonic times only, so it can signal Stop without changing recognition.
"""

import math
import threading
import time
from dataclasses import dataclass
from statistics import median
from typing import Callable, Optional

from chunked_transcriber import BYTES_PER_SAMPLE, LEVEL_THRESHOLD_RMS, SAMPLE_RATE, rms_int16

TERMINAL_STATES = frozenset(("complete", "no_speech", "timed_out", "input_ended"))


@dataclass(frozen=True)
class CaptureSnapshot:
    state: str
    captured_s: float
    last_speech_at: Optional[float]


class TrialCapture:
    """Track a single reading, with a brief room-noise check before the prompt.

    A sustained level above the calibrated threshold starts the reading. Stop
    requires a longer quiet interval than any prescribed pause. That interval
    is measured in captured samples, so a stalled microphone cannot look like
    a successful reading. The GUI polls this state and calls its usual Stop.
    """

    def __init__(self, *, silence_s: float = 4.5, calibration_s: float = 1.0,
                 start_timeout_s: float = 15.0, max_capture_s: float = 95.0,
                 input_timeout_s: float = 4.0, gain: float = 1.0,
                 clock: Callable[[], float] = time.perf_counter) -> None:
        self._clock = clock
        self._silence_samples = math.ceil(silence_s * SAMPLE_RATE)
        self._calibration_samples = math.ceil(calibration_s * SAMPLE_RATE)
        self._onset_samples = math.ceil(0.12 * SAMPLE_RATE)
        self._start_timeout_s = start_timeout_s
        self._max_capture_s = max_capture_s
        self._input_timeout_s = input_timeout_s
        self._gain = gain
        self._lock = threading.Lock()
        self._armed_at: Optional[float] = None
        self._ready_at: Optional[float] = None
        self._last_frame_at: Optional[float] = None
        self._last_speech_at: Optional[float] = None
        self._samples = 0
        self._last_speech_sample = 0
        self._loud_samples = 0
        self._noise_levels: list[float] = []
        self._threshold = float(LEVEL_THRESHOLD_RMS)
        self._input_ended = False
        self._result: Optional[CaptureSnapshot] = None

    def arm(self) -> None:
        """Set the timeouts just before starting the app recording."""
        with self._lock:
            if self._armed_at is not None:
                raise RuntimeError("trial capture is already armed")
            self._armed_at = self._clock()

    def wrap(self, stream):
        """Observe the stream the app reads, leaving its owner and PCM intact."""
        return _MonitoredStream(stream, self)

    def observe(self, data: bytes) -> None:
        """Called by the capture thread, before handing the frame to the app."""
        now = self._clock()
        level = rms_int16(data) * self._gain
        with self._lock:
            if self._armed_at is None or self._result is not None:
                return
            if not data:
                self._input_ended = True
                return
            count = len(data) // BYTES_PER_SAMPLE
            self._samples += count
            self._last_frame_at = now
            if self._ready_at is None:
                self._noise_levels.append(level)
                if self._samples >= self._calibration_samples:
                    self._threshold = max(self._threshold, 3 * median(self._noise_levels))
                    self._noise_levels.clear()
                    self._ready_at = now
                return
            if level >= self._threshold:
                self._loud_samples += count
                if self._last_speech_at is not None or self._loud_samples >= self._onset_samples:
                    self._last_speech_at = now
                    self._last_speech_sample = self._samples
            else:
                self._loud_samples = 0

    def poll(self) -> CaptureSnapshot:
        """Return one consistent state for the GUI thread without waiting for audio."""
        with self._lock:
            if self._result is not None:
                return self._result
            state = self._state(self._clock())
            snapshot = CaptureSnapshot(state, self._samples / SAMPLE_RATE, self._last_speech_at)
            if state in TERMINAL_STATES:
                self._result = snapshot           # later post-roll frames still reach the app
            return snapshot

    def _state(self, now: float) -> str:
        if self._armed_at is None:
            return "waiting"
        last_frame = self._armed_at if self._last_frame_at is None else self._last_frame_at
        if self._input_ended or now - last_frame >= self._input_timeout_s:
            return "input_ended"
        if self._last_speech_at is not None and self._samples - self._last_speech_sample >= self._silence_samples:
            return "complete"
        if now - self._armed_at >= self._max_capture_s:
            return "timed_out"
        if self._ready_at is None:
            return "calibrating"
        if self._last_speech_at is not None:
            return "speaking"
        if now - self._ready_at >= self._start_timeout_s:
            return "no_speech"
        return "waiting"


class _MonitoredStream:
    def __init__(self, stream, capture: TrialCapture) -> None:
        self._stream = stream
        self._capture = capture

    def read(self, n: int, exception_on_overflow: bool = False) -> bytes:
        data = self._stream.read(n, exception_on_overflow=exception_on_overflow)
        self._capture.observe(data)
        return data

    def stop_stream(self) -> None:
        self._stream.stop_stream()

    def close(self) -> None:
        self._stream.close()
