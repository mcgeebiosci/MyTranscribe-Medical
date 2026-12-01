"""Read-aloud workstation trial with the app's real capture, recognition and copy paths."""

import argparse
import logging
import os
import platform
import subprocess
import sys
import time
from collections import deque
from pathlib import Path

from PySide6.QtCore import QTimer, QUrl, Qt
from PySide6.QtGui import QDesktopServices, QTextDocument
from PySide6.QtWidgets import QApplication, QDialog, QLabel, QPlainTextEdit, QPushButton, QTextBrowser, QVBoxLayout

import audio_devices
import engines
import hw_profile
import settings as settings_store
from chunked_transcriber import ERROR_PREFIX
from gui_med import AppState, MedTranscriptionWindow, apply_app_theme
from qt_gc import GuiThreadCollector
from trial_capture import TERMINAL_STATES, TrialCapture
from trial_cases import FORMATTING, PAUSE, WARMUP, score
from trial_report import TrialReport

logger = logging.getLogger(__name__)
SILENCE_S = 4.5
START_TIMEOUT_S = 15.0
CAPTURE_LIMIT_S = 95.0
FINAL_TIMEOUT_S = 90.0
COUNTDOWN_S = 3.0
REST_S = 2.0
TIMED_RUNS = 3


class TrialWindow(MedTranscriptionWindow):
    """Use the normal Stop, editor and clipboard, with timings taken on the GUI thread."""

    def __init__(self, settings, allow_model_download):
        self.download_allowed = allow_model_download
        self._download_requested = False
        self.stop_at = self.draft_at = None
        super().__init__(settings=settings, autopaste=False, install_hooks=False)

    def _confirm_download(self, engine: str, model: str = "") -> bool:
        if not self.download_allowed or self._download_requested:
            return False
        self._download_requested = True
        return True

    def _reload_engine(self) -> None:
        self._download_requested = False
        super()._reload_engine()

    def _stop_recording(self, from_hotkey: bool = False) -> None:
        if self._state != AppState.IDLE:
            self.stop_at = time.perf_counter()
        super()._stop_recording(from_hotkey)

    def _show_text(self, text: str, flagged: list) -> None:
        super()._show_text(text, flagged)
        self.draft_at = time.perf_counter()


class ReadAloudTrial(QDialog):
    def __init__(self, report, settings, *, cpu_only=False, allow_model_download=False):
        super().__init__()
        self.report = report
        self.allow_model_download = allow_model_download
        self.mode = "forced_cpu" if cpu_only else "default"
        self.default_config = None
        self.window = TrialWindow(settings, allow_model_download)
        self.phase = "loading"
        self.deadline = self._load_deadline()
        self.cases = deque()
        self.case = None
        self.attempt = 0
        self.attempt_count = 0
        self.capture = None
        self.capture_snapshot = None
        self.stream_factory = None
        self.read_state = None
        self.outcome = None
        self.had_errors = False

        self.setWindowTitle("MyTranscribe Medical — workstation trial")
        screen = self.screen().availableGeometry()
        self.resize(min(900, screen.width() - 32), min(600, screen.height() - 48))
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.status.setStyleSheet("font-size: 16pt; font-weight: bold;")
        self.reading = QLabel()
        self.reading.hide()
        self.instructions = QLabel(
            "Read only when prompted. Say punctuation commands aloud. Pause silently at bracketed cues. "
            "Use the fictional text shown here."
        )
        self.instructions.setWordWrap(True)
        self.passage = QPlainTextEdit()
        self.passage.setReadOnly(True)
        self.passage.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.summary = QTextBrowser()
        self.summary.setOpenLinks(False)
        self.summary.hide()
        self.open_report = QPushButton("Open report folder")
        self.open_report.clicked.connect(self._open_report)
        self.open_report.hide()
        self.leave = QPushButton("Cancel trial")
        self.leave.clicked.connect(self.close)
        layout = QVBoxLayout(self)
        for widget in (self.status, self.reading, self.instructions, self.passage, self.summary,
                       self.open_report, self.leave):
            layout.addWidget(widget)
        self.status.setText("Loading the speech model. Stay quiet for now.")

        self.timer = QTimer(self)
        self.timer.setInterval(40)
        self.timer.timeout.connect(self._tick)
        self.timer.start()

    def _load_deadline(self):
        return time.perf_counter() + (1200.0 if self.allow_model_download else 120.0)

    def _open_report(self):
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.report.directory)))

    def _fit_passage(self):
        viewport = self.passage.viewport()
        document = QTextDocument()
        document.setPlainText(self.passage.toPlainText())
        document.setTextWidth(viewport.width())
        font = self.passage.font()
        for points in range(15, 9, -1):
            font.setPointSize(points)
            document.setDefaultFont(font)
            if document.size().height() <= viewport.height():
                break
        self.passage.setStyleSheet(f"font-size: {font.pointSize()}pt;")

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.case is not None and self.phase != "done":
            self._fit_passage()

    def _tick(self):
        now = time.perf_counter()
        try:
            if self.phase == "loading":
                self._poll_load(now)
            elif self.phase == "countdown":
                if now >= self.deadline:
                    self._start_case()
            elif self.phase == "recording":
                self._poll_recording()
            elif self.phase == "finishing":
                self._poll_final(now)
            elif self.phase == "rest" and now >= self.deadline:
                self._next_case()
        except Exception:
            logger.exception("Workstation trial failed")
            self._finish(self._failure_state(), "trial_error",
                         "The trial encountered an error. The report contains saved results.")

    def _failure_state(self):
        return "partial" if self.attempt_count else "failed"

    def _poll_load(self, now):
        if self.window.ready:
            if self.mode == "forced_cpu" and self.window._device != "cpu":
                self._finish(self._failure_state(), "cpu_override_failed",
                             "The model did not load on the CPU. See the saved report.")
                return
            if self.default_config is not None and self.mode == "forced_cpu":
                if self.default_config == self._engine_signature():
                    self.cases.append((PAUSE, 1))
                else:
                    self._plan_full_mode()
            self._next_case()
        elif not self.window._load_timer.isActive() and self.window._load_error:
            if isinstance(self.window._load_exc, engines.ModelNotDownloaded) and not self.allow_model_download:
                code = "model_not_cached"
                message = "A trial model is missing. To approve its download, restart with -Trial -AllowModelDownload."
            else:
                code = "model_load_failed"
                message = "The speech model could not load. The report contains saved results."
            self._finish(self._failure_state(), code, message)
        elif now >= self.deadline:
            self._finish(self._failure_state(), "model_load_timeout", "Model loading timed out.")

    def _plan_full_mode(self):
        self.cases.extend([(WARMUP, 1), (FORMATTING, 1), *((PAUSE, i) for i in range(1, TIMED_RUNS + 1))])

    def _next_case(self):
        if self.case is None:
            self._plan_full_mode()
        if not self.cases:
            if self.mode == "default":
                self._force_cpu()
            else:
                state = "partial" if self.had_errors else "completed"
                self._finish(state, None, "Trial finished. Your report is ready.")
            return
        self.case, self.attempt = self.cases.popleft()
        mode = "Default" if self.mode == "default" else "Forced CPU"
        self.reading.setText(f"{mode} · {self.case.title} · Reading {self.attempt_count + 1}")
        self.reading.show()
        self.passage.setPlainText("\n".join(self.case.lines))
        self._fit_passage()
        self.passage.verticalScrollBar().setValue(0)
        self.status.setText("Get ready. Stay quiet until you see Read now.")
        self.phase = "countdown"
        self.deadline = time.perf_counter() + COUNTDOWN_S

    def _engine_signature(self):
        config = self.window._engine.config
        return config.device, config.model, config.compute_type, config.cpu_threads

    def _force_cpu(self):
        self.default_config = self._engine_signature()
        self.mode = "forced_cpu"
        os.environ["MYTRANSCRIBE_DEVICE"] = "cpu"
        self.phase = "loading"
        self.deadline = self._load_deadline()
        self.reading.hide()
        self.passage.clear()
        self.status.setText("Loading the CPU model. Stay quiet for now.")
        self.window._reload_engine()

    def _start_case(self):
        transcriber = self.window._transcriber
        self.capture = TrialCapture(silence_s=SILENCE_S, start_timeout_s=START_TIMEOUT_S,
                                    max_capture_s=CAPTURE_LIMIT_S, gain=transcriber.gain)
        self.capture_snapshot = None
        self.read_state = None
        self.outcome = None
        self.stream_factory = transcriber._stream_factory
        transcriber._stream_factory = self._monitored_stream
        self.window.copy_ok = None
        self.window.stop_at = self.window.draft_at = None
        self.status.setText("Calibrating the microphone. Stay quiet.")
        self.capture.arm()
        self.window._on_start_clicked()
        self.phase = "recording"
        if self.window._state == AppState.IDLE:
            self.outcome = "microphone_unavailable"
            self._save_attempt()
            self._finish("partial" if self.attempt_count > 1 else "failed", self.outcome,
                         "The microphone could not open. Check the Windows input device and its permissions.")

    def _monitored_stream(self):
        stream, owner = self.stream_factory()
        return self.capture.wrap(stream), owner

    def _poll_recording(self):
        snapshot = self.capture.poll()
        if snapshot.state in TERMINAL_STATES or self.window.stop_at is not None:
            self.capture_snapshot = snapshot
            self.outcome = snapshot.state if snapshot.state in TERMINAL_STATES else "input_ended"
            self.phase = "finishing"
            self.status.setText("Recording stopped. Waiting for the finished draft.")
            if self.window.stop_at is None:
                self.window._on_stop_clicked()
            self.deadline = (self.window.stop_at or time.perf_counter()) + FINAL_TIMEOUT_S
        elif snapshot.state != self.read_state and snapshot.state in ("waiting", "speaking"):
            self.status.setText("Read now. Stay quiet when you finish.")
            self.read_state = snapshot.state

    def _poll_final(self, now):
        if now >= self.deadline:
            self.outcome = "final_timeout"
            self._save_attempt()
            self._finish("partial", self.outcome, "The app timed out while finishing the draft.")
        elif not self.window._finishing and (
            self.window.draft_at is None or self.window.copy_ok is not None
        ):
            self._save_attempt()
            if self.outcome == "input_ended":
                self._finish("partial" if self.attempt_count > 1 else "failed", self.outcome,
                             "The microphone stopped delivering audio. The report contains saved results.")
            elif self.case == WARMUP and self.outcome in ("no_speech", "no_text", "decode_failed"):
                self._finish("partial" if self.attempt_count > 1 else "failed", self.outcome,
                             "The warm-up could not produce a draft. See the saved report.")
            else:
                self.phase = "rest"
                self.deadline = now + REST_S
                self.status.setText("Reading finished. Stay quiet for now.")

    def _save_attempt(self):
        transcriber = self.window._transcriber
        transcriber._stream_factory = self.stream_factory
        snapshot, stop, draft = self.capture_snapshot, self.window.stop_at, self.window.draft_at
        config = self.window._engine.config
        text = self.window._text_area.toPlainText() if draft is not None else ""
        if self.outcome == "complete":
            if transcriber.capture_error:
                self.outcome = "input_ended"
            elif any(piece.startswith(ERROR_PREFIX) for piece in transcriber.transcriptions):
                self.outcome = "decode_failed"
            else:
                self.outcome = "completed" if text else "no_text"
        outcome = self.outcome
        copy_failed = self.window.copy_ok is False
        if outcome != "completed" or copy_failed:
            self.had_errors = True
        chunks = list(transcriber.chunk_stats)
        last_speech = snapshot.last_speech_at if snapshot else None
        self.report.add_attempt(
            self.mode, self.case.id, self.attempt, outcome=outcome,
            stop_to_final_s=draft - stop if draft is not None and stop is not None else None,
            end_to_stop_s=stop - last_speech if stop is not None and last_speech is not None
            and last_speech <= stop else None,
            recording_s=transcriber.captured_s if stop is not None else None,
            model=str(config.model),
            device=config.device, compute_type=config.compute_type, cpu_threads=config.cpu_threads,
            clipboard_verified=self.window.copy_ok,
            chunk_count=len(chunks), decode_s=sum(c.elapsed_s for c in chunks),
            decoded_audio_s=sum(c.audio_s for c in chunks),
            text_chars=len(text),
            score=score(self.case, text) if text and outcome not in ("decode_failed", "input_ended") else None,
            error_code=outcome if outcome != "completed" else "clipboard_unverified" if copy_failed else None,
        )
        self.attempt_count += 1
        self.capture = self.capture_snapshot = self.stream_factory = None

    def _finish(self, state, error_code, message):
        if self.phase == "done":
            return
        self.phase = "done"
        self.timer.stop()
        self.window._load_timer.stop()
        try:
            self.report.finish(state, error_code=error_code)
            self.summary.setMarkdown((self.report.directory / "summary.md").read_text(encoding="utf-8"))
        except OSError:
            logger.exception("Could not finish the workstation trial report")
            message = "Could not save the final report. Check the report folder for earlier results."
            self.summary.setPlainText(str(self.report.directory))
        self.window.close()
        self.reading.hide()
        self.passage.clear()
        self.passage.hide()
        self.summary.show()
        self.status.setText(message)
        self.instructions.setText("Results are saved locally. Open the report folder to see the metrics.")
        self.open_report.show()
        self.leave.setText("Close")

    def closeEvent(self, event):
        if self.phase != "done":
            self._finish("cancelled", None, "Trial cancelled. The report contains saved results.")
        super().closeEvent(event)

    def reject(self):
        if self.phase != "done":
            self._finish("cancelled", None, "Trial cancelled. The report contains saved results.")
        super().reject()


def workstation_metadata(settings, cpu_only):
    import psutil

    repo = Path(__file__).resolve().parent.parent
    try:
        commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, check=True,
                                capture_output=True, text=True, timeout=5,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        commit = None
    gpu = hw_profile._query_nvidia_smi().get("name")
    input_names, default_mic = audio_devices.snapshot()
    mic = settings.input_device
    if mic and mic not in input_names:
        mic = next((name for name in input_names if mic.startswith(name) or name.startswith(mic)), "")
    return {
        "commit": commit,
        "platform": platform.platform(),
        "windows_build": sys.getwindowsversion().build if sys.platform == "win32" else None,
        "cpu": platform.processor(),
        "gpu": gpu,
        "physical_cores": psutil.cpu_count(logical=False),
        "logical_cores": psutil.cpu_count(),
        "ram_gb": round(psutil.virtual_memory().total / 1024**3, 1),
        "microphone": mic or default_mic or "System default",
        "silence_s": SILENCE_S,
        "start_timeout_s": START_TIMEOUT_S,
        "max_capture_s": CAPTURE_LIMIT_S,
        "mode_selection": "cpu_only" if cpu_only else "default_and_cpu",
        "keep_mic_ready": settings.keep_mic_ready,
        "capture_settings": {"mic_gain": settings.mic_gain, "pause_aware": settings.pause_aware},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reports-dir", type=Path, required=True)
    parser.add_argument("--cpu-only", action="store_true")
    parser.add_argument("--allow-model-download", action="store_true")
    args = parser.parse_args()

    profile = args.reports_dir.resolve().parent
    mic_options = settings_store.load(profile / "Roaming" / "MyTranscribe" / "settings.json", env={})
    os.environ["APPDATA"] = str(profile / "TrialRoaming")
    os.environ["LOCALAPPDATA"] = str(profile / "TrialLocal")
    for key in list(os.environ):
        if key.startswith("MYTRANSCRIBE_"):
            del os.environ[key]
    if args.cpu_only:
        os.environ["MYTRANSCRIBE_DEVICE"] = "cpu"
    settings = settings_store.Settings(input_device=mic_options.input_device, mic_gain=mic_options.mic_gain,
                                       spoken_punctuation=True, chime_volume=0, start_compact=False)
    metadata = workstation_metadata(settings, args.cpu_only)
    report = TrialReport(args.reports_dir.resolve(), metadata)
    app = QApplication([])
    app.setApplicationName("MyTranscribe Medical Workstation Trial")
    apply_app_theme(app)
    collector = GuiThreadCollector(parent=app)
    trial = ReadAloudTrial(report, settings, cpu_only=args.cpu_only, allow_model_download=args.allow_model_download)
    trial.show()
    code = app.exec()
    collector.timer.stop()
    print(f"Trial report: {report.directory}")
    return code


if __name__ == "__main__":
    sys.exit(main())
