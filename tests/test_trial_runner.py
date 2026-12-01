import json
import os

import numpy as np
import pytest

import engines
import phi_clipboard
import trial_runner
from conftest import wait_for
from fakes import ArrayStream, FakeClipboard, FakeEngine, speech_like
from hw_profile import EngineConfig
from settings import Settings
from trial_cases import PAUSE, WARMUP
from trial_report import TrialReport


@pytest.fixture
def workstation(monkeypatch):
    monkeypatch.setattr(trial_runner, "COUNTDOWN_S", .02)
    monkeypatch.setattr(trial_runner, "REST_S", .02)
    monkeypatch.setattr(trial_runner, "SILENCE_S", .25)
    monkeypatch.setattr(trial_runner, "TIMED_RUNS", 1)
    monkeypatch.delenv("MYTRANSCRIBE_DEVICE", raising=False)
    samples = np.concatenate((np.zeros(19000, dtype=np.int16), speech_like(.8),
                              np.zeros(160000, dtype=np.int16)))
    monkeypatch.setattr(trial_runner.TrialWindow, "_open_mic",
                        lambda self: (ArrayStream(samples, pace_s=.006), None))
    clip = FakeClipboard()
    monkeypatch.setattr(trial_runner.TrialWindow, "_clipboard", lambda self: clip)
    monkeypatch.setattr(phi_clipboard, "windows_clipboard_sequence", lambda: clip.sequence)
    return clip


def read_report(report):
    return json.loads((report.directory / "report.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    "default_device, default_model, forced_rows",
    [("cpu", "small.en", 1), ("cuda", "large-v3", 3), ("cpu", "large-v3", 3)],
)
def test_trial_runs_and_exports_without_input(qapp, monkeypatch, tmp_path, workstation,
                                               default_device, default_model, forced_rows):
    loads = []

    def build(*args, **kwargs):
        forced = os.environ.get("MYTRANSCRIBE_DEVICE") == "cpu"
        device = "cpu" if forced else default_device
        model = "small.en" if forced else default_model
        loads.append((device, kwargs["allow_download"]))
        engine = FakeEngine(lambda *_: WARMUP.expected_text)
        engine.config = EngineConfig(model, device, "int8", 4, "test")
        return engine

    monkeypatch.setattr(engines, "build", build)
    report = TrialReport(tmp_path, {"commit": "fixture"})
    trial = trial_runner.ReadAloudTrial(report, Settings(keep_mic_ready=False))
    trial.show()
    try:
        assert wait_for(lambda: trial.phase == "done", timeout=15, app=qapp)
        assert "Median Stop-to-final" in trial.summary.toPlainText()
    finally:
        trial.close()

    result = read_report(report)
    assert result["status"] == "completed", result
    assert loads == [(default_device, False), ("cpu", False)]
    rows = result["attempts"]
    assert [row["case"] for row in rows[:3]] == ["warmup", "formatting", "pause"]
    assert [row["mode"] for row in rows] == ["default"] * 3 + ["forced_cpu"] * forced_rows
    assert all(row["device"] == "cpu" for row in rows[3:])
    assert all(row["outcome"] == "completed" and row["clipboard_verified"] for row in rows)
    assert all(row["stop_to_final_s"] > 0 and row["end_to_stop_s"] >= 0 for row in rows)
    assert all(row["chunk_count"] == 1 for row in rows)
    assert rows[0]["checks_passed"] == rows[0]["checks_total"]
    assert workstation.writes == len(rows)
    assert (report.directory / "measurements.csv").is_file()
    assert (report.directory / "summary.md").is_file()
    assert WARMUP.expected_text not in str(result)


def test_trial_does_not_count_decoder_error_as_a_draft(qapp, monkeypatch, tmp_path, workstation):
    engine = FakeEngine(fail_on=(0,))
    engine.config = EngineConfig("small.en", "cpu", "int8", 4, "test")
    monkeypatch.setattr(engines, "build", lambda *args, **kwargs: engine)
    report = TrialReport(tmp_path, {})
    trial = trial_runner.ReadAloudTrial(report, Settings(keep_mic_ready=False))
    trial.show()
    try:
        assert wait_for(lambda: trial.phase == "done", app=qapp)
    finally:
        trial.close()

    result = read_report(report)
    assert result["status"] == "failed"
    assert result["error_code"] == "decode_failed"
    assert result["attempts"][0]["checks"] == []
    assert "CUDA out of memory" not in str(result)


def test_timing_passage_fits_smaller_window(qapp, monkeypatch, tmp_path, workstation):
    monkeypatch.setattr(trial_runner, "COUNTDOWN_S", 90)
    monkeypatch.setattr(trial_runner.ReadAloudTrial, "_plan_full_mode",
                        lambda self: self.cases.append((PAUSE, 1)))
    engine = FakeEngine()
    engine.config = EngineConfig("small.en", "cpu", "int8", 4, "test")
    monkeypatch.setattr(engines, "build", lambda *args, **kwargs: engine)
    trial = trial_runner.ReadAloudTrial(TrialReport(tmp_path, {}), Settings(keep_mic_ready=False))
    trial.resize(760, 480)
    trial.show()
    try:
        assert wait_for(lambda: trial.phase == "countdown", app=qapp)
        qapp.processEvents()
        assert trial.passage.verticalScrollBar().maximum() == 0
    finally:
        trial.close()


@pytest.mark.parametrize("consent", [False, True])
def test_trial_model_download_requires_consent_and_attempts_once(qapp, monkeypatch, tmp_path,
                                                                  workstation, consent):
    loads = []

    def build(*args, **kwargs):
        loads.append(kwargs["allow_download"])
        raise engines.ModelNotDownloaded("whisper", model="small.en")

    monkeypatch.setattr(engines, "build", build)
    monkeypatch.setattr(engines, "fallback_model", lambda *_: None)
    report = TrialReport(tmp_path, {})
    trial = trial_runner.ReadAloudTrial(report, Settings(keep_mic_ready=False), allow_model_download=consent)
    trial.show()
    try:
        assert wait_for(lambda: trial.phase == "done", app=qapp)
    finally:
        trial.close()

    assert loads == ([False, True] if consent else [False])
    result = read_report(report)
    assert result["status"] == "failed"
    assert result["error_code"] == ("model_load_failed" if consent else "model_not_cached")
    assert result["attempts"] == []


def test_trial_cancel_persists_report(qapp, monkeypatch, tmp_path, workstation):
    engine = FakeEngine()
    engine.config = EngineConfig("small.en", "cpu", "int8", 4, "test")
    monkeypatch.setattr(engines, "build", lambda *args, **kwargs: engine)
    report = TrialReport(tmp_path, {})
    trial = trial_runner.ReadAloudTrial(report, Settings(keep_mic_ready=False))
    trial.show()
    try:
        assert wait_for(lambda: trial.phase == "recording", app=qapp)
        trial.reject()
    finally:
        trial.close()
    assert read_report(report)["status"] == "cancelled"
