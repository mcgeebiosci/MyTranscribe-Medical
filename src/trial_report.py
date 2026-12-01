"""Write the workstation trial's measurements without saving dictated text or audio."""

import csv
import io
import json
import math
import re
import statistics
import tempfile
from collections.abc import Mapping
from datetime import datetime
from pathlib import Path


METADATA_FIELDS = (
    "commit", "platform", "windows_build", "microphone", "cpu", "gpu", "cpu_count",
    "physical_cores", "logical_cores", "ram_gb", "silence_s", "start_timeout_s",
    "max_capture_s", "mode_selection", "keep_mic_ready",
)
SCORE_FIELDS = ("checks_passed", "checks_total", "word_errors", "reference_words", "approx_word_error_rate")
CSV_FIELDS = (
    "commit", "platform", "microphone", "mode", "case", "attempt", "outcome", "error_code",
    "model", "device", "compute_type", "cpu_threads", "recording_s", "end_to_stop_s",
    "stop_to_final_s", "speech_to_final_s", "chunk_count", "decode_s", "decoded_audio_s",
    "decode_realtime_factor", "text_chars",
    "clipboard_verified", *SCORE_FIELDS, "failed_checks",
)
FINAL_STATUSES = {"completed", "partial", "failed", "cancelled"}


def _metric(value):
    if value is None:
        return None
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        raise ValueError("Trial measurements must be finite nonnegative numbers")
    return value


def _label(value):
    if value is None or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", value):
        return value
    raise ValueError("Use a short identifier for a trial label or error code")


def _metadata(source):
    values = {key: source[key] for key in METADATA_FIELDS if key in source}
    settings = source.get("capture_settings")
    if isinstance(settings, Mapping):
        values["capture_settings"] = {
            key: value for key, value in settings.items()
            if type(value) in (int, float, bool) and math.isfinite(value)
        }
    return values


def _timing_summary(attempts):
    summaries = {}
    for mode in dict.fromkeys(attempt["mode"] for attempt in attempts):
        trials = [row for row in attempts if row["mode"] == mode and row["case"] == "pause"]
        measured = [row for row in trials if row["outcome"] == "completed" and row["stop_to_final_s"] is not None]
        stop = [row["stop_to_final_s"] for row in measured]
        speech = [row["speech_to_final_s"] for row in measured if row["speech_to_final_s"] is not None]
        summaries[mode] = {
            "timed_attempts": len(trials),
            "timed_completed": len(measured),
            "median_stop_to_final_s": statistics.median(stop) if stop else None,
            "max_stop_to_final_s": max(stop) if stop else None,
            "median_speech_to_final_s": statistics.median(speech) if speech else None,
        }
    return summaries


def _quality_summary(attempts):
    summaries = {}
    for mode in dict.fromkeys(attempt["mode"] for attempt in attempts):
        rows = [row for row in attempts if row["mode"] == mode]
        summaries[mode] = {
            "readings": len(rows),
            "completed": sum(row["outcome"] == "completed" for row in rows),
            "checks_passed": sum(row["checks_passed"] or 0 for row in rows),
            "checks_total": sum(row["checks_total"] or 0 for row in rows),
            "clipboard_verified": sum(row["clipboard_verified"] is True for row in rows),
            "clipboard_checked": sum(row["clipboard_verified"] is not None for row in rows),
        }
    return summaries


def _atomic_write(path, text, encoding="utf-8"):
    temp = path.with_suffix(path.suffix + ".tmp")
    try:
        temp.write_text(text, encoding=encoding, newline="")
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def _markdown_value(value):
    if value is None:
        return "—"
    return str(value).replace("\r", " ").replace("\n", " ").replace("|", r"\|")


def _seconds(value):
    return f"{value:.3f} s" if value is not None else "—"


class TrialReport:
    """Save progress after each reading. JSON holds the full set of measurements."""

    def __init__(self, root: Path, metadata: Mapping):
        self.started_at = datetime.now().astimezone()
        root.mkdir(parents=True, exist_ok=True)
        self.directory = Path(tempfile.mkdtemp(prefix=self.started_at.strftime("trial-%Y%m%d-%H%M%S-"), dir=root))
        self._metadata = _metadata(metadata)
        self._status = "running"
        self._finished_at = None
        self._error_code = None
        self._attempts = {}
        self._write()

    def add_attempt(self, mode, case, attempt, *, outcome, stop_to_final_s=None, end_to_stop_s=None,
                    recording_s=None, model=None, device=None, compute_type=None, cpu_threads=None,
                    clipboard_verified=None, chunk_count=None, decode_s=None, decoded_audio_s=None,
                    text_chars=None, score=None, error_code=None):
        """Add a reading or update the same attempt if a write is retried."""
        stop_to_final_s = _metric(stop_to_final_s)
        end_to_stop_s = _metric(end_to_stop_s)
        speech_to_final_s = None
        if stop_to_final_s is not None and end_to_stop_s is not None:
            speech_to_final_s = end_to_stop_s + stop_to_final_s
        decode_s = _metric(decode_s)
        decoded_audio_s = _metric(decoded_audio_s)
        decode_realtime_factor = None
        if decode_s is not None and decoded_audio_s:
            decode_realtime_factor = decode_s / decoded_audio_s
        if model is not None:
            # Local model overrides can contain a username in their path.
            model = model.replace("\\", "/").rstrip("/").rsplit("/", 1)[-1]
        row = {
            "mode": _label(mode), "case": _label(case), "attempt": _metric(attempt),
            "outcome": _label(outcome), "error_code": _label(error_code),
            "model": model, "device": _label(device), "compute_type": _label(compute_type),
            "cpu_threads": _metric(cpu_threads), "recording_s": _metric(recording_s),
            "end_to_stop_s": end_to_stop_s, "stop_to_final_s": stop_to_final_s,
            "speech_to_final_s": speech_to_final_s, "chunk_count": _metric(chunk_count),
            "decode_s": decode_s, "decoded_audio_s": decoded_audio_s,
            "decode_realtime_factor": decode_realtime_factor, "text_chars": _metric(text_chars),
            "clipboard_verified": None if clipboard_verified is None else bool(clipboard_verified),
        }
        score = score or {}
        row.update({key: _metric(score.get(key)) for key in SCORE_FIELDS})
        row["checks"] = [{"name": item["name"], "passed": bool(item["passed"])} for item in score.get("checks", [])]
        self._attempts[(mode, case, attempt)] = row
        self._write()

    def finish(self, status, error_code=None):
        if status not in FINAL_STATUSES:
            raise ValueError(f"Unknown trial status {status!r}")
        self._error_code = _label(error_code)
        self._status = status
        self._finished_at = datetime.now().astimezone()
        self._write()

    def _write(self):
        attempts = list(self._attempts.values())
        report = {
            "schema_version": 1,
            "status": self._status,
            "started_at": self.started_at.isoformat(timespec="seconds"),
            "finished_at": self._finished_at.isoformat(timespec="seconds") if self._finished_at else None,
            "error_code": self._error_code,
            "metadata": self._metadata,
            "attempts": attempts,
            "timing_summary": _timing_summary(attempts),
            "quality_summary": _quality_summary(attempts),
        }
        _atomic_write(self.directory / "report.json", json.dumps(report, indent=2, allow_nan=False) + "\n")

        output = io.StringIO(newline="")
        writer = csv.DictWriter(output, fieldnames=CSV_FIELDS)
        writer.writeheader()
        for row in attempts:
            fields = {key: row.get(key, self._metadata.get(key)) for key in CSV_FIELDS}
            fields["failed_checks"] = " | ".join(item["name"] for item in row["checks"] if not item["passed"])
            writer.writerow(fields)
        _atomic_write(self.directory / "measurements.csv", output.getvalue(), "utf-8-sig")
        _atomic_write(self.directory / "summary.md", self._summary(report))

    def _summary(self, report):
        status = report["status"]
        if report["error_code"]:
            status = f"{status} ({report['error_code']})"
        lines = ["# MyTranscribe workstation trial", "", f"**Status** {status}",
                 f"**Started** {report['started_at']}"]
        for field, label in (("commit", "Commit"), ("platform", "Platform"), ("microphone", "Microphone"),
                             ("cpu", "CPU"), ("gpu", "GPU")):
            if self._metadata.get(field):
                lines.append(f"**{label}** {_markdown_value(self._metadata[field])}")
        engines = dict.fromkeys(
            (row["mode"], row["model"], row["device"], row["compute_type"], row["cpu_threads"])
            for row in report["attempts"] if row["model"] is not None
        )
        if engines:
            lines += ["", "## Engines", "", "| Mode | Loaded model | Device | Compute type | CPU threads |",
                      "| --- | --- | --- | --- | ---: |"]
            for config in engines:
                lines.append("| " + " | ".join(_markdown_value(value) for value in config) + " |")
        lines += ["", "## Timing", "",
                  "Stop-to-final starts at the automatic Stop request and ends when the final draft is ready. "
                  "Speech-to-final also includes the estimated wait after speech ends.",
                  "", "| Mode | Completed timing runs | Median Stop-to-final | Max Stop-to-final | Median speech-to-final |",
                  "| --- | ---: | ---: | ---: | ---: |"]
        for mode, stats in report["timing_summary"].items():
            count = f"{stats['timed_completed']} / {stats['timed_attempts']}"
            lines.append(f"| {mode} | {count} | {_seconds(stats['median_stop_to_final_s'])} | "
                         f"{_seconds(stats['max_stop_to_final_s'])} | {_seconds(stats['median_speech_to_final_s'])} |")

        if report["quality_summary"]:
            lines += ["", "## Quality and clipboard", "",
                      "| Mode | Readings completed | Checkpoints passed | Clipboard matches |",
                      "| --- | ---: | ---: | ---: |"]
            for mode, stats in report["quality_summary"].items():
                lines.append(f"| {mode} | {stats['completed']} / {stats['readings']} | "
                             f"{stats['checks_passed']} / {stats['checks_total']} | "
                             f"{stats['clipboard_verified']} / {stats['clipboard_checked']} |")

        lines += ["", "## Readings", ""]
        for row in report["attempts"]:
            outcome = row["outcome"]
            if row["error_code"] and row["error_code"] != outcome:
                outcome = f"{outcome} ({row['error_code']})"
            detail = f"- {row['mode']} {row['case']} {row['attempt']}, {outcome}"
            if row["recording_s"] is not None:
                detail += f". Recorded {_seconds(row['recording_s'])}"
            if row["stop_to_final_s"] is not None:
                detail += f". Stop-to-final {_seconds(row['stop_to_final_s'])}"
            if row["decode_realtime_factor"] is not None:
                detail += f". Decoding took {row['decode_realtime_factor']:.0%} of decoded audio time"
            if row["clipboard_verified"] is not None:
                detail += ". Clipboard matched" if row["clipboard_verified"] else ". Clipboard unverified"
            if row["checks_total"]:
                detail += f". {row['checks_passed']} / {row['checks_total']} checkpoints"
            failures = [item["name"] for item in row["checks"] if not item["passed"]]
            if failures:
                detail += ". Review " + ", ".join(_markdown_value(failure) for failure in failures)
            lines.append(detail)
        if not report["attempts"]:
            lines.append("No readings recorded yet.")
        return "\n".join(lines) + "\n"
