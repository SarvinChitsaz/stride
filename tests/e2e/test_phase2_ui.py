from __future__ import annotations

import re

import pytest

playwright_api = pytest.importorskip("playwright.sync_api")
expect = playwright_api.expect

pytestmark = [pytest.mark.e2e, pytest.mark.phase2]


def test_tc19_full_task_lifecycle_in_the_browser(page):
    page.fill("#quick-title", "Write test plan")
    page.press("#quick-title", "Enter")
    page.click("#new-btn")
    page.fill("#title", "Run regression")
    page.fill("#description", "After every fix")
    page.click("#submit-btn")

    rows = page.locator(".row")
    expect(rows).to_have_count(2)
    expect(rows.first.locator(".task-title")).to_have_text("Run regression")
    expect(page.locator("#task-count")).to_have_text("2 tasks · 0 done")

    rows.nth(1).locator(".task-check").click()
    expect(page.locator("#task-count")).to_have_text("2 tasks · 1 done")

    rows.first.locator(".task-title").click()
    page.click("#peek-edit-btn")
    page.fill("#edit-title", "Run full regression")
    page.click("#edit-save")
    expect(page.locator("#peek-title")).to_have_text("Run full regression")

    page.reload()
    expect(page.locator(".row .task-title")).to_have_text(["Run full regression", "Write test plan"])
    expect(page.locator(".row").nth(1).locator(".task-check")).to_be_checked()

    page.locator(".row .task-title").first.click()
    page.click("#peek-delete-btn")
    page.click("#delete-confirm")
    expect(page.locator(".row")).to_have_count(1)
    page.reload()
    expect(page.locator(".row .task-title")).to_have_text(["Write test plan"])


def test_tc20_keyboard_only_status_change_and_new_task_shortcut(page):
    page.fill("#quick-title", "Focus test")
    page.press("#quick-title", "n")
    expect(page.locator("#composer")).not_to_be_visible()
    expect(page.locator("#quick-title")).to_have_value("Focus testn")
    page.fill("#quick-title", "Focus test")
    page.press("#quick-title", "Enter")
    expect(page.locator(".row")).to_have_count(1)

    page.locator(".row").focus()
    page.keyboard.press("Tab")
    check = page.locator(".row .task-check")
    expect(check).to_be_focused()
    page.keyboard.press("Space")
    expect(page.locator(".row")).to_have_class(re.compile("is-done"))
    expect(page.locator(".row .task-check")).to_be_focused()

    page.keyboard.press("n")
    expect(page.locator("#composer")).to_be_visible()
    expect(page.locator(".row")).to_have_class(re.compile("is-done"))
