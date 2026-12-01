"""Check the fictional trial references and verify that scores contain counts only."""

import json
import re

import pytest

from text_fixes import finish
from trial_cases import CASES, FORMATTING, PAUSE, score
from voice_commands import apply


@pytest.mark.parametrize("case", CASES, ids=lambda case: case.id)
def test_production_formatting_matches_the_trial_reference(case):
    spoken = re.sub(r"\[Pause [^\]]+\]", "", " ".join(case.lines))
    spoken = " ".join(spoken.split())
    result = apply(finish(spoken), lenient=True, punctuation=True)
    assert result == case.expected_text
    scores = score(case, result.replace("\n", "\r\n"))
    assert scores["checks_passed"] == scores["checks_total"] > 0
    assert scores["approx_word_error_rate"] == 0


def test_formatting_score_detects_wrong_numeric_values_and_marks():
    text = (FORMATTING.expected_text.replace("120/80", "120/86")
            .replace("10 mg daily", "100 mg daily")
            .replace("2.5 mg/mL", "12.5 mg/mL")
            .replace("continue monitoring, follow-up", "continue monitoring follow up")
            .replace("2–4 weeks", "2—4 weeks")
            .replace("\n\nPlan", "\n\n\nPlan"))
    result = score(FORMATTING, text)
    failed = {item["name"] for item in result["checks"] if not item["passed"]}
    assert {"blood_pressure", "concentration", "medication_dose_frequency", "commas", "hyphen",
            "en_dash_range", "paragraph_breaks"} <= failed
    assert result["word_errors"] == 3


def test_pause_score_detects_clipped_ends_and_split_sentence():
    text = (PAUSE.expected_text.removeprefix("This is a fictional microphone timing test. ")
            .replace("home log includes", "home log. Includes")
            .replace("\n\nPlan", "\nPlan")
            .removesuffix("lantern"))
    result = score(PAUSE, text)
    failed = {item["name"] for item in result["checks"] if not item["passed"]}
    assert failed == {"opening_words", "short_pause_continuity", "paragraph_after_long_pause", "paragraph_breaks",
                      "closing_words"}
    assert result["approx_word_error_rate"] > 0


def test_metrics_can_be_saved_without_including_dictated_text():
    bogus_reading = "Fictional stray words mango pencil"
    result = score(PAUSE, bogus_reading)
    assert result["checks_passed"] == 0
    assert result["word_errors"] > 0
    assert "mango" not in json.dumps(result)


def test_empty_and_partial_dictation_have_word_errors():
    empty = score(PAUSE, "")
    assert empty["checks_passed"] == 0
    assert empty["approx_word_error_rate"] == 1
    partial = score(PAUSE, "This is a fictional microphone timing test.")
    assert partial["checks_passed"] == 1
    assert 0 < partial["approx_word_error_rate"] < 1
