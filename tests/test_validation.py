from __future__ import annotations

import pytest

from app.config import DESCRIPTION_MAX_LENGTH, TITLE_MAX_LENGTH
from app.validation import TaskValidationError, validate_new_task, validate_task_update

ZWNJ = "‌"


def error_codes(exc: pytest.ExceptionInfo[TaskValidationError]) -> dict[str, str]:
    return {e.field: e.code for e in exc.value.errors}


def test_valid_title_is_trimmed():
    data = validate_new_task("  خرید نان  ")
    assert data.title == "خرید نان"
    assert data.description is None


def test_internal_zwnj_is_preserved():
    title = f"می{ZWNJ}خواهم کتاب بخوانم"
    assert validate_new_task(title).title == title


def test_edge_zwnj_and_zero_width_space_are_trimmed():
    assert validate_new_task(f"{ZWNJ}​کار{ZWNJ} ").title == "کار"


def test_title_is_nfc_normalised():
    decomposed = "Café"
    assert validate_new_task(decomposed).title == "Café"


@pytest.mark.parametrize("length", [1, TITLE_MAX_LENGTH])
def test_pbi02_ac3_title_length_boundaries_accepted(length):
    assert len(validate_new_task("ب" * length).title) == length


def test_duplicate_titles_are_allowed():
    assert validate_new_task("ورزش").title == validate_new_task("ورزش").title


@pytest.mark.parametrize(
    "title",
    [None, "", " ", "    ", "\t", " ", "　", ZWNJ, f" {ZWNJ} ​ ", "‏‎"],
    ids=[
        "none",
        "empty",
        "space",
        "spaces",
        "tab",
        "nbsp",
        "ideographic-space",
        "zwnj",
        "mixed-invisible",
        "rlm-lrm",
    ],
)
def test_pbi02_ac1_ac2_blank_or_invisible_title_rejected(title):
    with pytest.raises(TaskValidationError) as exc:
        validate_new_task(title)
    assert error_codes(exc) == {"title": "title_required"}


def test_pbi02_ac3_title_over_limit_rejected():
    with pytest.raises(TaskValidationError) as exc:
        validate_new_task("ب" * (TITLE_MAX_LENGTH + 1))
    assert error_codes(exc) == {"title": "title_too_long"}


def test_length_is_measured_after_trimming():
    padded = "   " + "ب" * TITLE_MAX_LENGTH + "   "
    assert len(validate_new_task(padded).title) == TITLE_MAX_LENGTH


def test_length_counts_characters_not_bytes():
    assert validate_new_task("🙂" * TITLE_MAX_LENGTH).title


@pytest.mark.parametrize("title", ["line1\nline2", "tab\there", "nul\x00byte", "be\x07ll"])
def test_pbi02_ac4_control_chars_in_title_rejected(title):
    with pytest.raises(TaskValidationError) as exc:
        validate_new_task(title)
    assert error_codes(exc) == {"title": "title_invalid_chars"}


def test_non_string_title_rejected():
    with pytest.raises(TaskValidationError) as exc:
        validate_new_task(123)
    assert error_codes(exc) == {"title": "invalid_type"}


@pytest.mark.parametrize("description", [None, "", "   ", f"\n{ZWNJ}\t "])
def test_pbi01_ac2_empty_description_becomes_none(description):
    assert validate_new_task("کار", description).description is None


def test_description_keeps_internal_newlines():
    assert validate_new_task("کار", "  خط اول\nخط دوم  ").description == "خط اول\nخط دوم"


def test_description_at_limit_accepted():
    assert len(validate_new_task("کار", "a" * DESCRIPTION_MAX_LENGTH).description) == DESCRIPTION_MAX_LENGTH


def test_pbi02_ac5_description_over_limit_rejected():
    with pytest.raises(TaskValidationError) as exc:
        validate_new_task("کار", "a" * (DESCRIPTION_MAX_LENGTH + 1))
    assert error_codes(exc) == {"description": "description_too_long"}


def test_description_with_control_char_rejected():
    with pytest.raises(TaskValidationError) as exc:
        validate_new_task("کار", "bad\x00text")
    assert error_codes(exc) == {"description": "description_invalid_chars"}


def test_all_field_errors_reported_together():
    with pytest.raises(TaskValidationError) as exc:
        validate_new_task("", "a" * (DESCRIPTION_MAX_LENGTH + 1))
    assert error_codes(exc) == {"title": "title_required", "description": "description_too_long"}


def test_error_messages_are_readable_english():
    with pytest.raises(TaskValidationError) as exc:
        validate_new_task("")
    assert exc.value.errors[0].message == "Title can't be empty or only spaces."


def test_persian_and_mixed_scripts_are_accepted():
    assert validate_new_task("خرید نان and milk").title == "خرید نان and milk"


def update_codes(raw: dict) -> dict[str, str]:
    with pytest.raises(TaskValidationError) as exc:
        validate_task_update(raw)
    return error_codes(exc)


def test_pbi08_ac1_update_title_uses_same_cleaning_as_create():
    assert validate_task_update({"title": f"  {ZWNJ}عنوان تازه "}).values == {"title": "عنوان تازه"}


def test_pbi08_ac2_only_sent_fields_are_returned():
    assert validate_task_update({"description": "فقط این"}).values == {"description": "فقط این"}
    assert validate_task_update({"status": "done"}).values == {"status": "done"}


def test_pbi08_ac3_empty_description_clears_it():
    for empty in (None, "", "  \n "):
        assert validate_task_update({"description": empty}).values == {"description": None}


@pytest.mark.parametrize(
    "title, code",
    [
        (None, "title_required"),
        ("", "title_required"),
        (ZWNJ * 3, "title_required"),
        ("a" * (TITLE_MAX_LENGTH + 1), "title_too_long"),
        ("یک\tدو", "title_invalid_chars"),
        (7, "invalid_type"),
    ],
)
def test_pbi08_ac4_invalid_new_title_rejected(title, code):
    assert update_codes({"title": title}) == {"title": code}


def test_pbi08_ac4_title_limit_inclusive():
    assert validate_task_update({"title": "a" * TITLE_MAX_LENGTH}).values["title"] == "a" * TITLE_MAX_LENGTH


def test_long_description_on_update_rejected():
    assert update_codes({"description": "x" * (DESCRIPTION_MAX_LENGTH + 1)}) == {
        "description": "description_too_long"
    }


@pytest.mark.parametrize("status", ["todo", "done"])
def test_pbi07_ac1_valid_status(status):
    assert validate_task_update({"status": status}).values == {"status": status}


@pytest.mark.parametrize("status", ["", "Done", "archived", None])
def test_pbi07_ac3_invalid_status_rejected(status):
    assert update_codes({"status": status}) == {"status": "status_invalid"}


def test_non_string_status_rejected():
    assert update_codes({"status": True}) == {"status": "invalid_type"}


def test_pbi08_ac7_empty_update_rejected():
    assert update_codes({}) == {"body": "no_changes"}


def test_unknown_field_rejected_for_direct_callers():
    assert update_codes({"created_at": "x"}) == {"created_at": "unknown_field"}


def test_all_update_errors_reported_together():
    assert update_codes({"title": "", "description": "x" * 1001, "status": "?"}) == {
        "title": "title_required",
        "description": "description_too_long",
        "status": "status_invalid",
    }


def test_cr1_ac2_new_task_priority_defaults_to_medium():
    assert validate_new_task("x").priority == "medium"


@pytest.mark.parametrize("value", ["low", "medium", "high"])
def test_cr1_ac1_allowed_priorities(value):
    assert validate_new_task("x", priority=value).priority == value
    assert validate_task_update({"priority": value}).values == {"priority": value}


def test_cr1_ac1_priority_cannot_be_cleared():
    assert update_codes({"priority": None}) == {"priority": "priority_invalid"}


def test_cr1_errors_of_all_fields_are_reported_together():
    with pytest.raises(TaskValidationError) as exc:
        validate_new_task("", priority="urgent")
    assert error_codes(exc) == {"title": "title_required", "priority": "priority_invalid"}
