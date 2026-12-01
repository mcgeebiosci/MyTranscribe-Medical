"""Synthetic English recognition output through the Qt copy flow."""

from conftest import wait_for
from fakes import ArrayStream, FakeEngine, speech_like
from settings import Settings
from test_gui_med import make_window  # noqa: F401


def test_spoken_marks_and_medical_cleanup_reach_the_clipboard(qapp, make_window):
    chunks = (
        "Fictional note period new",
        "paragraph blood pressure one twenty slash",
        "eighty period new paragraph medication list colon Jardiance forward slash empagliflozin twenty five "
        "milligrams daily comma continue as prescribed period new line follow hyphen up dash in two en dash four weeks period",
    )
    expected = (
        "Fictional note.\n\nBlood pressure 120/80.\n\n"
        "Medication list: Jardiance/empagliflozin 25 mg daily, continue as prescribed.\n"
        "Follow-up — in 2–4 weeks."
    )
    window = make_window(engine=FakeEngine(text_fn=lambda i, a: chunks[i] if i < len(chunks) else ""),
                         stream=ArrayStream(speech_like(4)),
                         settings=Settings(start_compact=False, spoken_punctuation=True))
    window._transcriber.chunk_target_s = 1.0
    window._transcriber.cut_search_s = 0.25
    window._on_start_clicked()
    assert wait_for(lambda: window.copy_ok is True, app=qapp)
    assert window._transcriber.transcriptions == list(chunks)
    assert window.clip.text() == expected
    assert window._text_area.toPlainText() == expected
