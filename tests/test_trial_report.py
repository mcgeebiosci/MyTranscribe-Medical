import csv
import json

import pytest

from trial_report import TrialReport


def _read(report):
    return json.loads((report.directory / "report.json").read_text(encoding="utf-8"))


def test_report_keeps_partial_data_and_excludes_unfinished_timings(tmp_path):
    report = TrialReport(tmp_path / "Reports", {"commit": "8c65bce", "platform": "Windows 11"})
    assert _read(report)["status"] == "running"

    report.add_attempt("default", "warmup", 1, outcome="completed", stop_to_final_s=20)
    report.add_attempt("default", "pause", 1, outcome="completed", stop_to_final_s=1, end_to_stop_s=4,
                       clipboard_verified=True)
    report.add_attempt("default", "pause", 2, outcome="completed", stop_to_final_s=3, end_to_stop_s=4,
                       clipboard_verified=False)
    report.add_attempt("default", "pause", 3, outcome="timed_out", stop_to_final_s=100, error_code="input_timed_out")
    report.add_attempt("forced_cpu", "pause", 1, outcome="completed", stop_to_final_s=2.5)

    report.finish("partial", error_code="input_timed_out")
    data = _read(report)
    assert data["status"] == "partial" and data["error_code"] == "input_timed_out"
    assert data["finished_at"] is not None
    assert data["timing_summary"]["default"] == {
        "timed_attempts": 3,
        "timed_completed": 2,
        "median_stop_to_final_s": 2,
        "max_stop_to_final_s": 3,
        "median_speech_to_final_s": 6,
    }
    assert data["timing_summary"]["forced_cpu"]["median_stop_to_final_s"] == 2.5
    assert data["attempts"][1]["speech_to_final_s"] == 5
    assert data["quality_summary"]["default"] == {
        "readings": 4, "completed": 3, "checks_passed": 0, "checks_total": 0,
        "clipboard_verified": 1, "clipboard_checked": 2,
    }

    summary = (report.directory / "summary.md").read_text(encoding="utf-8")
    assert "partial (input_timed_out)" in summary
    assert "| default | 2 / 3 | 2.000 s | 3.000 s | 6.000 s |" in summary
    assert "| default | 3 / 4 | 0 / 0 | 1 / 2 |" in summary
    assert "Stop-to-final 3.000 s. Clipboard unverified" in summary
    assert sorted(path.name for path in report.directory.iterdir()) == ["measurements.csv", "report.json", "summary.md"]


def test_trial_report_whitelists_score_data_and_updates_retried_attempt(tmp_path):
    marker = "Fictional transcript to keep in memory"
    report = TrialReport(tmp_path, {
        "commit": "8c65bce", "microphone": "USB microphone", "text": marker,
        "capture_settings": {"silence_s": 4.5, "raw_text": marker},
    })
    score = {
        "checks_passed": 0, "checks_total": 1, "word_errors": 1, "reference_words": 4,
        "approx_word_error_rate": 0.25, "text": marker,
        "checks": [{"name": "Final word", "passed": False, "text": marker}],
    }
    report.add_attempt("default", "formatting", 1, outcome="completed", score=score, text_chars=17,
                       model=r"C:\Users\FictionalUser\small.en", device="cpu", clipboard_verified=False,
                       decoded_audio_s=0, decode_s=0)
    assert _read(report)["attempts"][0]["decode_realtime_factor"] is None

    report.add_attempt("default", "formatting", 1, outcome="completed", score=score, text_chars=20,
                       model=r"C:\Users\FictionalUser\small.en", device="cpu", clipboard_verified=True,
                       compute_type="int8", cpu_threads=4, recording_s=18, decode_s=5, decoded_audio_s=20)

    data = _read(report)
    assert data["metadata"]["capture_settings"] == {"silence_s": 4.5}
    assert len(data["attempts"]) == 1
    attempt = data["attempts"][0]
    assert attempt["checks"] == [{"name": "Final word", "passed": False}]
    assert attempt["model"] == "small.en" and attempt["clipboard_verified"] is True
    assert attempt["text_chars"] == 20
    assert attempt["decode_realtime_factor"] == 0.25
    assert data["quality_summary"]["default"]["checks_total"] == 1

    with (report.directory / "measurements.csv").open(encoding="utf-8-sig", newline="") as stream:
        row, = csv.DictReader(stream)
    assert row["commit"] == "8c65bce" and row["microphone"] == "USB microphone"
    assert row["failed_checks"] == "Final word" and row["approx_word_error_rate"] == "0.25"
    assert row["decoded_audio_s"] == "20" and row["decode_realtime_factor"] == "0.25"
    summary = (report.directory / "summary.md").read_text(encoding="utf-8")
    assert "| default | small.en | cpu | int8 | 4 |" in summary
    assert "Recorded 18.000 s. Decoding took 25% of decoded audio time. Clipboard matched" in summary
    for path in report.directory.iterdir():
        text = path.read_text(encoding="utf-8-sig")
        assert marker not in text and "FictionalUser" not in text


def test_cancelled_report_is_saved_and_invalid_measurement_is_rejected(tmp_path):
    report = TrialReport(tmp_path, {})
    with pytest.raises(ValueError, match="finite nonnegative"):
        report.add_attempt("default", "pause", 1, outcome="completed", stop_to_final_s=float("nan"))
    report.finish("cancelled", error_code="window_closed")
    data = _read(report)
    assert data["status"] == "cancelled" and data["attempts"] == []
    assert "No readings recorded yet" in (report.directory / "summary.md").read_text(encoding="utf-8")
