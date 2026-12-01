"""Fixed fictional passages and local scoring for the workstation trial."""

import re
from dataclasses import dataclass

from rapidfuzz.distance import Levenshtein


@dataclass(frozen=True)
class TrialCase:
    id: str
    title: str
    lines: tuple[str, ...]
    expected_text: str
    checks: tuple[tuple[str, str], ...]
    paragraph_breaks: int | None = None


WARMUP = TrialCase(
    id="warmup",
    title="Warm-up",
    lines=("This is a fictional microphone check period", "The room is quiet period"),
    expected_text="This is a fictional microphone check. The room is quiet.",
    checks=(
        ("opening_words", r"\AThis is a fictional microphone check\b"),
        ("closing_words", r"\bthe room is quiet[.!?…]*\Z"),
    ),
)

FORMATTING = TrialCase(
    id="formatting",
    title="Formatting",
    lines=(
        "Blood pressure one twenty slash eighty comma temperature thirty seven point two degrees Celsius period",
        "New paragraph medications colon Jardiance slash empagliflozin ten milligrams daily period",
        "Concentration two point five milligrams forward slash milliliter period",
        "New paragraph plan dash continue monitoring comma follow hyphen up in two weeks period",
        "New line one period repeat reading period",
        "New line two period review the DASH diet comma repeat in two en dash four weeks period",
        "The sigmoid colon is normal period her last period was in April period",
    ),
    expected_text=(
        "Blood pressure 120/80, temperature 37.2 °C.\n\n"
        "Medications: Jardiance/empagliflozin 10 mg daily. Concentration 2.5 mg/mL.\n\n"
        "Plan — continue monitoring, follow-up in 2 weeks.\n"
        "1. Repeat reading.\n"
        "2. Review the DASH diet, repeat in 2–4 weeks. The sigmoid colon is normal. Her last period was in April."
    ),
    checks=(
        ("blood_pressure", r"\bblood pressure 120/80\b(?![./]\d)"),
        ("temperature", r"\btemperature 37\.2 °(?-i:C)\b"),
        ("medication_pair", r"\b(?-i:Jardiance)/empagliflozin\b"),
        ("medication_dose_frequency", r"\bempagliflozin 10 (?-i:mg) daily\b"),
        ("concentration", r"\bconcentration 2\.5 (?-i:mg/mL)\b(?!/)"),
        ("paragraph_locations", r"\n\nMedications: [^\n]+\n\nPlan\b"),
        ("em_dash", r"^Plan — continue monitoring\b"),
        ("hyphen", r"\bfollow-up\b"),
        ("en_dash_range", r"\brepeat in 2–4 weeks\b"),
        ("commas", r"\b120/80, temperature\b[\s\S]*\bmonitoring, follow-up\b"),
        ("numbered_lines", r"^1\. Repeat reading\.\n2\. Review\b"),
        ("sentence_periods", r"\bsigmoid colon is normal\. Her last period was in April\.\Z"),
        ("literal_clinical_words", r"\bDASH diet\b[^\n]*\bsigmoid colon\b[^\n]*\blast period\b"),
    ),
    paragraph_breaks=2,
)

PAUSE = TrialCase(
    id="pause",
    title="Pause and timing",
    lines=(
        "This is a fictional microphone timing test period",
        "The home log [Pause 1.5 seconds] includes a reading before breakfast and a reading after the evening walk period",
        "The first blood pressure was one twenty slash eighty comma and the second blood pressure was one twenty four slash eighty two period",
        "The record also includes three notes about walking indoors and two notes about walking outside period",
        "[Pause 3 seconds] New paragraph [Pause 1.5 seconds]",
        "Plan colon compare the two readings with the notes in the home log period",
        "Read each number slowly comma then read it again at a normal pace period",
        "Check that the beginning and end of this recording match the words spoken into the microphone period",
        "The final words in this test are cedar lantern",
    ),
    expected_text=(
        "This is a fictional microphone timing test. The home log includes a reading before breakfast and a reading "
        "after the evening walk. The first blood pressure was 120/80, and the second blood pressure was 124/82. "
        "The record also includes three notes about walking indoors and two notes about walking outside.\n\n"
        "Plan: compare the two readings with the notes in the home log. Read each number slowly, then read it again "
        "at a normal pace. Check that the beginning and end of this recording match the words spoken into the "
        "microphone. The final words in this test are cedar lantern"
    ),
    checks=(
        ("opening_words", r"\AThis is a fictional microphone timing test\b"),
        ("short_pause_continuity", r"\bthe home log includes a reading before breakfast and a reading after the evening walk\b"),
        ("first_blood_pressure", r"\bfirst blood pressure was 120/80\b(?![./]\d)"),
        ("second_blood_pressure", r"\bsecond blood pressure was 124/82\b(?![./]\d)"),
        ("content_before_long_pause", r"\b(?:three|3) notes about walking indoors and (?:two|2) notes about walking outside\b"),
        ("paragraph_after_long_pause", r"\n\nPlan: compare the (?:two|2) readings with the notes in the home log\b"),
        ("closing_words", r"\bcedar lantern[.!?…]*\Z"),
    ),
    paragraph_breaks=1,
)

CASES = (WARMUP, FORMATTING, PAUSE)

_WORD = re.compile(r"\d+(?:\.\d+)?|[^\W\d_]+(?:'[^\W\d_]+)*")
_BREAK = re.compile(r"\n(?: *\n)+")


def score(case: TrialCase, text: str) -> dict:
    """Return fixed check results and approximate word error without retaining any text."""
    text = re.sub(r"[ \t]+", " ", text.replace("\r\n", "\n").replace("\r", "\n")).strip()
    checks = [
        {"name": name, "passed": re.search(pattern, text, re.I | re.M) is not None}
        for name, pattern in case.checks
    ]
    if case.paragraph_breaks is not None:
        breaks = _BREAK.findall(text)
        checks.append({
            "name": "paragraph_breaks",
            "passed": len(breaks) == case.paragraph_breaks and all(br.count("\n") == 2 for br in breaks),
        })

    reference = _WORD.findall(case.expected_text.casefold().replace("’", "'"))
    observed = _WORD.findall(text.casefold().replace("’", "'"))
    edits = Levenshtein.distance(reference, observed)
    return {
        "checks_passed": sum(check["passed"] for check in checks),
        "checks_total": len(checks),
        "checks": checks,
        "word_errors": edits,
        "reference_words": len(reference),
        "approx_word_error_rate": edits / len(reference),
    }
