from __future__ import annotations

import pytest

playwright_api = pytest.importorskip("playwright.sync_api")
pytestmark = pytest.mark.e2e

expect = playwright_api.expect


def add_with_priority(page, title: str, priority: str) -> None:
    page.click("#new-btn")
    page.fill("#title", title)
    page.select_option("#priority", priority)
    page.click("#submit-btn")
    expect(page.locator("#composer")).not_to_be_visible()


def pill(page, title: str):
    return page.locator(".row", has_text=title).locator(".priority-pill")


def test_cr1_ac3_ac5_priority_is_chosen_in_the_form_and_shown_in_the_list(page):
    for priority, label in [("low", "Low"), ("medium", "Medium"), ("high", "High")]:
        add_with_priority(page, f"{label} task", priority)
        expect(pill(page, f"{label} task")).to_have_text(label)


def test_cr1_ac2_form_and_quick_add_default_to_medium(page):
    add_with_priority(page, "First", "high")
    page.click("#new-btn")
    expect(page.locator("#priority")).to_have_value("medium")
    page.keyboard.press("Escape")
    page.fill("#quick-title", "Quick")
    page.press("#quick-title", "Enter")
    expect(pill(page, "Quick")).to_have_text("Medium")


def test_cr1_ac4_ac6_priority_is_edited_and_kept_after_reload(page):
    add_with_priority(page, "Report", "low")
    page.locator(".row").click()
    expect(page.locator("#peek-priority")).to_have_text("Low")
    page.click("#peek-edit-btn")
    expect(page.locator("#edit-priority")).to_have_value("low")
    page.select_option("#edit-priority", "high")
    page.click("#edit-save")
    expect(page.locator("#toast")).to_contain_text("Changes saved")
    expect(page.locator("#peek-priority")).to_have_text("High")
    expect(page.locator("#peek-title")).to_have_text("Report")
    page.reload()
    expect(pill(page, "Report")).to_have_text("High")


def test_cr1_cancelled_edit_keeps_the_old_priority(page):
    add_with_priority(page, "Report", "low")
    page.locator(".row").click()
    page.click("#peek-edit-btn")
    page.select_option("#edit-priority", "high")
    page.click("#edit-cancel")
    expect(page.locator("#peek-priority")).to_have_text("Low")
    page.click("#peek-edit-btn")
    expect(page.locator("#edit-priority")).to_have_value("low")


def test_cr1_shortcuts_do_not_fire_while_the_priority_list_has_focus(page):
    add_with_priority(page, "Report", "low")
    page.locator(".row").click()
    page.click("#peek-edit-btn")
    page.fill("#edit-title", "Unsaved title")
    page.focus("#edit-priority")
    page.keyboard.press("n")
    expect(page.locator("#composer")).not_to_be_visible()
    expect(page.locator("#edit-title")).to_have_value("Unsaved title")


def test_cr1_ac5_priority_is_visible_on_a_phone_screen(page):
    page.set_viewport_size({"width": 375, "height": 740})
    add_with_priority(page, "Report", "high")
    expect(pill(page, "Report")).to_be_in_viewport(ratio=1)


def test_cr1_task_names_stay_readable_next_to_the_open_details_panel(page):
    page.set_viewport_size({"width": 1200, "height": 740})
    add_with_priority(page, "Report", "high")
    page.locator(".row").click()
    page.wait_for_timeout(400)
    expect(pill(page, "Report")).to_be_in_viewport(ratio=1)
    assert page.locator(".row .col-name").bounding_box()["width"] >= 120
