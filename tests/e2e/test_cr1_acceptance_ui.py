from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

playwright_api = pytest.importorskip("playwright.sync_api")
pytestmark = pytest.mark.e2e

expect = playwright_api.expect


def stored_priorities(tmp_path: Path) -> list[tuple[str, str]]:
    with closing(sqlite3.connect(tmp_path / "e2e.db")) as conn:
        return conn.execute("SELECT title, priority FROM tasks").fetchall()


def add_without_touching_priority(page, title: str) -> None:
    page.click("#new-btn")
    expect(page.locator("#priority")).to_have_value("medium")
    page.fill("#title", title)
    page.click("#submit-btn")
    expect(page.locator(".row .priority-pill")).to_have_text("Medium")


def test_cr1_tc21_new_task_with_untouched_priority_is_stored_as_medium(page, tmp_path):
    add_without_touching_priority(page, "Read chapter 5")
    assert stored_priorities(tmp_path) == [("Read chapter 5", "medium")]


def test_cr1_tc22_medium_task_changed_to_high_is_stored_and_listed_as_high(page, tmp_path):
    add_without_touching_priority(page, "Read chapter 5")
    page.locator(".row").click()
    page.click("#peek-edit-btn")
    page.select_option("#edit-priority", "high")
    page.click("#edit-save")
    expect(page.locator(".row .priority-pill")).to_have_text("High")
    assert stored_priorities(tmp_path) == [("Read chapter 5", "high")]
    page.reload()
    expect(page.locator(".row .priority-pill")).to_have_text("High")
