"""Drug names put right where a drug belongs (part of Extra corrections)."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

pytest.importorskip("rapidfuzz")
pytest.importorskip("jellyfish")
pytest.importorskip("wordfreq")

import drug_names  # noqa: E402
from text_fixes import format_readings  # noqa: E402


@pytest.mark.parametrize("raw, want", [
    # ordinary words that together sound like the drug, before a dose
    ("Okay to renew Ram and Pearl 5 mg daily for 3 months.", "Okay to renew ramipril 5 mg daily for 3 months."),
    ("Current medications include dorsal amide 2 mg daily.", "Current medications include dorzolamide 2 mg daily."),
    # a leading digit heard for a syllable
    ("He takes budesonide and 4-Motorol twice daily and cetirizine 10 mg as needed.",
     "He takes budesonide and formoterol twice daily and cetirizine 10 mg as needed."),
    # a unit said twice: the correction is what was meant
    ("She takes levothyroxine 75 mg micrograms daily.", "She takes levothyroxine 75 mcg daily."),
    # near misses anywhere
    ("Started osmertinib last month.", "Started osimertinib last month."),
    # looser in a drug position; the "and" before it stays
    ("Home medications are caprigolin 0.5 mg weekly.", "Home medications are cabergoline 0.5 mg weekly."),
    ("She takes amlodipine 10 mg daily and labatol 100 mg twice daily.",
     "She takes amlodipine 10 mg daily and labetalol 100 mg twice daily."),
    ("Lfusacin 10 mg at bedtime was renewed.", "Alfuzosin 10 mg at bedtime was renewed."),
    # Medication list and brand/generic contexts for possible recognizer mishearings.
    ("Medication reconciliation lists jardines and apixaban. Confirm the dose at the next visit.",
     "Medication reconciliation lists Jardiance and apixaban. Confirm the dose at the next visit."),
    ("The medication list contains jardines and apixaban.",
     "The medication list contains Jardiance and apixaban."),
    ("Medication reconciliation lists chartians and apixaban.",
     "Medication reconciliation lists Jardiance and apixaban."),
    ("The chart lists chardians and empagliflozin separately, but she confirmed that both entries refer to the same prescription.",
     "The chart lists Jardiance and empagliflozin separately, but she confirmed that both entries refer to the same prescription."),
    ("The chart lists jardines and empagliflozin separately, but she confirmed that both entries refer to the same prescription.",
     "The chart lists Jardiance and empagliflozin separately, but she confirmed that both entries refer to the same prescription."),
    ("She takes jardines 10 mg daily.", "She takes Jardiance 10 mg daily."),
    ("The medication list includes Jardines.", "The medication list includes Jardiance."),
    ("Medication list includes empa gliflozin 10 mg daily.",
     "Medication list includes empagliflozin 10 mg daily."),
    ("She takes Jardines slash empagliflozin.", "She takes Jardiance slash empagliflozin."),
    ("The chart lists Chardines, forward slash, empagliflozin 10 mg daily.",
     "The chart lists Jardiance, forward slash, empagliflozin 10 mg daily."),
])
def test_drug_names_fixed(raw, want):
    assert drug_names.apply(raw) == want


@pytest.mark.parametrize("heard", ["jardines", "chartians", "chardines"])
def test_past_tense_chart_brand_with_matching_generic(heard):
    raw = f"The chart listed {heard} and empagliflozin separately."
    assert drug_names.apply(raw) == "The chart listed Jardiance and empagliflozin separately."


@pytest.mark.parametrize("text", [
    "He takes ramipril 10 mg daily, metformin 1000 mg twice daily and rosuvastatin 20 mg daily.",
    "Thank you for seeing Mr. Luis Castellano, a 45-year-old man with a changing mole on his upper back.",
    "Thank you for seeing Mrs. Evelyn Marchetti, an 81-year-old woman with 2 falls in the past month.",
    "She takes no regular medications. Her mother has migraine.",
    "Please call and advise the potassium is slightly high at 5.4. Repeat the lab next week.",
    "Hemoglobin is 118, slightly low. Start iron once daily and recheck in 3 months.",
    "He takes tiotropium once daily, apixaban 5 mg twice daily, bisoprolol 5 mg daily and allopurinol 300 mg daily.",
    "The pain is worse on stairs and after sitting. She uses acetaminophen as needed with partial relief.",
    "Oxygen saturation was 93% on room air and respiratory rate was 18.",
    "He drinks 2 beers a day and has never smoked.",
    "Medications include thymol mouthwash twice daily.",          # a real ingredient that is not a target
    "Dr. Jardines reviewed the medication list.",
    "The medication list includes Jardines Pharmacy and a note about refills.",
    "Mrs Jardines takes apixaban 5 mg twice daily.",
    "The shuttle takes Jardines.",
    "The shuttle takes Chartians.",
    "The medication list includes Chartians Pharmacy and a note about refills.",
    "The chart lists Chardians and apixaban separately.",
    "The chart lists Chardines, forward slash, apixaban 5 mg twice daily.",
    "The chart lists Jardines and apixaban separately.",
    "The chart lists Chardians Pharmacy and empagliflozin separately.",
    "The chart lists Jardines Pharmacy and empagliflozin separately.",
    "The chart lists Chardians. She takes empagliflozin.",
    "The chart listed Chartians and apixaban separately.",
    "The chart listed Chardines Pharmacy and empagliflozin separately.",
    "The chart listed Jardines. She takes empagliflozin.",
    "The shuttle took Chardines.",
    "Mrs Chardians takes empagliflozin.",
    "She takes Jardiance slash empagliflozin 10 mg daily.",
    "She visits the Jardines gardens daily.",
])
def test_correct_text_is_left_alone(text):
    assert drug_names.apply(text) == text


def test_misheard_brand_name_is_put_right():
    # Jardiance is a brand in the bundled vocabulary (empagliflozin (Jardiance)).
    raw = "She takes metformin 1000 mg twice daily and Jardientz 25 mg daily."
    assert drug_names.apply(raw) == "She takes metformin 1000 mg twice daily and Jardiance 25 mg daily."


def test_name_after_title_is_not_a_drug():
    assert drug_names.apply("Dr. Labatol takes over the clinic daily.") == "Dr. Labatol takes over the clinic daily."


@pytest.mark.parametrize("name", ["Jardines", "Chartians"])
def test_custom_vocabulary_protects_exact_aliases(name):
    correct = drug_names.make_drug_corrector(known=[name], brands=["Jardiance"])
    text = f"Medication reconciliation lists {name} and apixaban."
    assert correct(text) == text


@pytest.mark.parametrize("name, verb", [
    ("Chardians", "lists"), ("Jardines", "lists"), ("Chartians", "listed"), ("Chardines", "listed"),
])
def test_custom_vocabulary_protects_chart_brand_alias(name, verb):
    correct = drug_names.make_drug_corrector(known=[name], brands=["Jardiance"])
    text = f"The chart {verb} {name} and empagliflozin separately."
    assert correct(text) == text


def test_list_has_targets_and_protected_names():
    targets, protected = drug_names.load_names()
    assert "ramipril" in targets and "formoterol" in targets
    assert "thymol" in protected and "thymol" not in targets


def test_part_of_extra_corrections():
    assert format_readings("Okay to renew Ram and Pearl five milligrams daily.") == "Okay to renew ramipril 5 mg daily."


def test_missing_list_passes_text_through(tmp_path):
    assert drug_names.load_names(tmp_path / "none.txt") == ([], [])
