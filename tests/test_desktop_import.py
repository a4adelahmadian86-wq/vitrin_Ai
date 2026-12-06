import os

import pytest


@pytest.mark.skipif(os.name != "nt", reason="Windows desktop import smoke test")
def test_desktop_module_imports_on_windows():
    from vitrin_ai import desktop
    assert callable(desktop.main)
    assert hasattr(desktop, "VitrinApp")



def test_desktop_qa_labels_and_questions_cover_every_required_check():
    from vitrin_ai.desktop import CONTENT_QA_LABELS, CONTENT_QA_QUESTIONS
    from vitrin_ai.operations import BusinessOperations

    expected = set(BusinessOperations.CONTENT_QA_CHECKS)
    assert set(CONTENT_QA_LABELS) == expected
    assert {key for key, _question in CONTENT_QA_QUESTIONS} == expected
    assert "رسانه با بریف تأییدشده مطابقت دارد" == CONTENT_QA_LABELS[
        "media_matches_approved_brief"
    ]
