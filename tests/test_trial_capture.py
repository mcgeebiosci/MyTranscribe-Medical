"""Synthetic frames exercise the automatic trial capture without a microphone."""

import struct

import pytest

from chunked_transcriber import FRAMES_PER_BUFFER, SAMPLE_RATE
from trial_capture import TrialCapture


FRAME_S = FRAMES_PER_BUFFER / SAMPLE_RATE


class CaptureFeed:
    def __init__(self, **options):
        self.now = 0.0
        self.capture = TrialCapture(clock=lambda: self.now, **options)
        self.capture.arm()

    def frames(self, level, count):
        frame = struct.pack("<h", level) * FRAMES_PER_BUFFER
        for _ in range(count):
            self.now += FRAME_S
            self.capture.observe(frame)
        return self.capture.poll()


def test_calibrates_fan_noise_and_requires_more_than_one_loud_frame():
    feed = CaptureFeed()
    assert feed.frames(160, 15).state == "calibrating"
    assert feed.frames(160, 16).state == "waiting"
    # The already-calibrated room is below threshold, including one louder frame.
    assert feed.frames(900, 1).state == "waiting"
    assert feed.frames(250, 4).state == "waiting"
    assert feed.frames(900, 2).state == "speaking"


def test_thinking_pause_and_final_silence_are_distinguished():
    feed = CaptureFeed()
    feed.frames(30, 16)
    first = feed.frames(1200, 3)
    # Longer than a 3 s planned pause, shorter than end-of-reading silence.
    paused = feed.frames(30, 49)
    assert paused.state == "speaking"
    assert paused.last_speech_at == first.last_speech_at
    final_speech = feed.frames(1100, 3)
    assert final_speech.last_speech_at == pytest.approx(feed.now)
    assert feed.frames(30, 70).state == "speaking"  # 4.480 s
    ended = feed.frames(30, 1)
    assert ended.state == "complete"
    assert ended.last_speech_at == final_speech.last_speech_at
    assert ended.captured_s - final_speech.captured_s == pytest.approx(4.544)
    assert feed.frames(1600, 4) == ended           # post-roll cannot change the end measurement


def test_missing_speech_times_out_after_calibration():
    feed = CaptureFeed(start_timeout_s=0.2)
    assert feed.frames(0, 16).state == "waiting"
    assert feed.frames(0, 3).state == "waiting"
    assert feed.frames(0, 1).state == "no_speech"


def test_continuous_speech_has_a_recording_timeout():
    feed = CaptureFeed(max_capture_s=1.4)
    feed.frames(0, 16)
    assert feed.frames(1200, 4).state == "speaking"
    assert feed.frames(1200, 2).state == "timed_out"


def test_missing_input_does_not_count_as_a_completed_reading():
    feed = CaptureFeed(input_timeout_s=1.0)
    feed.frames(0, 16)
    assert feed.frames(1200, 3).state == "speaking"
    feed.now += 5
    assert feed.capture.poll().state == "input_ended"


def test_observer_applies_gain_for_the_detection_threshold_only():
    feed = CaptureFeed(gain=2.0)
    feed.frames(0, 16)
    assert feed.frames(60, 2).state == "speaking"


def test_wrapped_stream_passes_through_frames_errors_and_lifecycle():
    class Stream:
        def __init__(self):
            self.pcm = struct.pack("<h", 100) * FRAMES_PER_BUFFER
            self.error = False
            self.stopped = False
            self.closed = False

        def read(self, n, exception_on_overflow):
            assert n == FRAMES_PER_BUFFER and exception_on_overflow
            if self.error:
                raise OSError("device disconnected")
            return self.pcm

        def stop_stream(self):
            self.stopped = True

        def close(self):
            self.closed = True

    feed = CaptureFeed()
    stream = Stream()
    monitored = feed.capture.wrap(stream)
    assert monitored.read(FRAMES_PER_BUFFER, exception_on_overflow=True) is stream.pcm
    assert feed.capture.poll().captured_s == pytest.approx(FRAME_S)
    stream.error = True
    with pytest.raises(OSError, match="device disconnected"):
        monitored.read(FRAMES_PER_BUFFER, exception_on_overflow=True)
    assert feed.capture.poll().captured_s == pytest.approx(FRAME_S)
    stream.error = False
    stream.pcm = b""
    assert monitored.read(FRAMES_PER_BUFFER, exception_on_overflow=True) == b""
    assert feed.capture.poll().state == "input_ended"
    monitored.stop_stream()
    monitored.close()
    assert stream.stopped and stream.closed
