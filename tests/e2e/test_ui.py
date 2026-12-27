from __future__ import annotations

import re

import pytest

playwright_api = pytest.importorskip("playwright.sync_api")
pytestmark = pytest.mark.e2e


expect = playwright_api.expect


def quick_add(page, title: str) -> None:
    page.fill("#quick-title", title)
    page.press("#quick-title", "Enter")


def compose(page, title: str, description: str = "") -> None:
    page.click("#new-btn")
    page.fill("#title", title)
    if description:
        page.fill("#description", description)
    page.click("#submit-btn")


def test_pbi04_ac3_empty_state_is_shown(page):
    expect(page.locator(".empty")).to_contain_text("No tasks yet")
    expect(page.locator("#task-count")).to_have_text("No tasks")


def test_pbi01_ac4_ac5_quick_add_puts_task_on_top_and_clears_input(page):
    for title in ["First task", "Second task"]:
        quick_add(page, title)
        expect(page.locator(".row").first.locator(".task-title")).to_have_text(title)

    expect(page.locator(".row")).to_have_count(2)
    expect(page.locator(".row").first.locator(".status-pill")).to_have_text("To do")
    expect(page.locator("#quick-title")).to_have_value("")
    expect(page.locator("#quick-title")).to_be_focused()
    expect(page.locator("#toast")).to_contain_text("Task added")
    expect(page.locator("#task-count")).to_have_text("2 tasks · 0 done")


def test_pbi01_ac4_ac5_composer_adds_task_with_description_and_resets(page):
    compose(page, "Prepare sprint review", "Demo script\nFeedback form")
    expect(page.locator("#composer")).not_to_be_visible()
    expect(page.locator(".row")).to_have_count(1)
    expect(page.locator(".row .has-desc")).to_be_visible()
    expect(page.locator("#toast")).to_contain_text("Task added")
    page.click("#new-btn")
    expect(page.locator("#title")).to_have_value("")
    expect(page.locator("#description")).to_have_value("")


def test_pbi02_ac7_empty_title_shows_error_and_is_not_saved(page, base_url):
    page.click("#new-btn")
    page.fill("#title", "     ")
    page.click("#submit-btn")
    expect(page.locator("#title-error")).to_have_text("Title can't be empty or only spaces.")
    expect(page.locator("#field-title")).to_have_class("field invalid")
    page.keyboard.press("Escape")
    quick_add(page, "   ")
    expect(page.locator("#quick-error")).to_contain_text("Title can't be empty")
    assert page.request.get(f"{base_url}/api/tasks").json() == []


def test_pbi02_ac3_counter_warns_over_limit(page):
    page.click("#new-btn")
    page.fill("#title", "x" * 101)
    expect(page.locator("#title-counter")).to_have_text("101 / 100")
    expect(page.locator("#title-counter")).to_have_class("counter over")
    page.click("#submit-btn")
    expect(page.locator("#title-error")).to_contain_text("at most 100 characters")


def test_pbi02_ac8_server_errors_shown_even_if_client_check_is_bypassed(page):
    page.route(
        "**/api/tasks",
        lambda route: (
            route.continue_(post_data='{"title": ""}')
            if route.request.method == "POST"
            else route.continue_()
        ),
    )
    compose(page, "A valid title in the form")
    expect(page.locator("#title-error")).to_contain_text("Title")
    expect(page.locator(".row")).to_have_count(0)


def test_pbi04_ac4_html_in_title_is_displayed_as_text(page):
    payload = '<img src=x onerror="window.__xss=1">'
    quick_add(page, payload)
    expect(page.locator(".task-title").first).to_have_text(payload)
    assert page.evaluate("window.__xss") is None


def test_pbi03_ac2_tasks_still_there_after_reload(page):
    compose(page, "Persistent task", "Line one\nLine two")
    expect(page.locator(".row")).to_have_count(1)
    page.reload()
    expect(page.locator(".task-title")).to_have_text("Persistent task")
    page.click(".row")
    expect(page.locator("#peek")).to_have_class(re.compile("open"))
    expect(page.locator("#peek-desc")).to_have_text("Line one\nLine two")


def test_pbi04_ac6_details_panel_shows_all_fields(page):
    quick_add(page, "Read chapter 3")
    page.click(".row")
    expect(page.locator("#peek-title")).to_have_text("Read chapter 3")
    expect(page.locator("#peek-status")).to_have_text("To do")
    expect(page.locator("#peek-id")).to_have_text("1")
    expect(page.locator("#peek-desc")).to_have_text("No description")
    page.keyboard.press("Escape")
    expect(page.locator("#peek")).not_to_have_class(re.compile("open"))


def test_pbi04_ac5_server_unreachable_shows_error_and_retry(page):
    page.route("**/api/tasks", lambda route: route.abort())
    page.reload()
    expect(page.locator(".load-error")).to_contain_text("Couldn't load your tasks")
    page.unroute("**/api/tasks")
    page.click(".load-error button")
    expect(page.locator(".empty")).to_be_visible()


def test_pbi04_ac1_time_is_relative_with_full_date_on_hover(page):
    quick_add(page, "Timing")
    time_el = page.locator(".task-time").first
    expect(time_el).to_have_text("Just now")
    full_date = time_el.get_attribute("title")
    assert re.search(r"[A-Z][a-z]+ \d{1,2}, \d{4}", full_date), full_date


def test_pbi04_ac7_mobile_layout_has_no_horizontal_scroll(page):
    page.set_viewport_size({"width": 390, "height": 800})
    quick_add(page, "A fairly long task title that should be truncated on small screens nicely")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")


def open_first(page) -> None:
    page.locator(".row .task-title").first.click()
    expect(page.locator("#peek")).to_have_class(re.compile("open"))


def test_pbi07_ac1_checkbox_marks_done_and_back(page):
    quick_add(page, "Buy milk")
    check = page.locator(".row .task-check")
    check.click()
    expect(page.locator(".row")).to_have_class(re.compile("is-done"))
    expect(page.locator(".row .status-pill")).to_have_text("Done")
    expect(page.locator("#task-count")).to_have_text("1 task · 1 done")
    expect(page.locator("#peek")).not_to_have_class(re.compile("open"))
    page.reload()
    expect(page.locator(".row .task-check")).to_be_checked()
    page.locator(".row .task-check").click()
    expect(page.locator(".row .status-pill")).to_have_text("To do")
    expect(page.locator("#task-count")).to_have_text("1 task · 0 done")


def test_pbi07_ac1_status_pill_in_details_panel_toggles(page):
    quick_add(page, "Read")
    open_first(page)
    page.click("#peek-status")
    expect(page.locator("#peek-status")).to_have_text("Done")
    expect(page.locator(".row .task-check")).to_be_checked()
    expect(page.locator("#peek-updated")).not_to_have_text("Not edited yet")


def test_pbi08_ac1_edit_title_and_description_in_details_panel(page):
    compose(page, "Old title", "Old description")
    open_first(page)
    expect(page.locator("#peek-updated")).to_have_text("Not edited yet")
    page.click("#peek-edit-btn")
    expect(page.locator("#edit-title")).to_have_value("Old title")
    expect(page.locator("#edit-description")).to_have_value("Old description")
    page.fill("#edit-title", "  New title  ")
    page.fill("#edit-description", "New\ndescription")
    page.click("#edit-save")
    expect(page.locator("#peek-title")).to_have_text("New title")
    expect(page.locator("#peek-desc")).to_have_text("New\ndescription")
    expect(page.locator(".row .task-title")).to_have_text("New title")
    expect(page.locator("#toast")).to_have_text("Changes saved")
    page.reload()
    expect(page.locator(".row .task-title")).to_have_text("New title")


def test_pbi08_ac3_description_can_be_cleared(page):
    compose(page, "Task", "Will be removed")
    open_first(page)
    page.click("#peek-edit-btn")
    page.fill("#edit-description", "")
    page.keyboard.press("Control+Enter")
    expect(page.locator("#peek-desc")).to_have_text("No description")
    expect(page.locator(".row .has-desc")).to_be_hidden()


def test_pbi08_ac4_invalid_new_title_shows_error_and_keeps_old(page, base_url):
    quick_add(page, "Keep me")
    open_first(page)
    page.click("#peek-edit-btn")
    page.fill("#edit-title", "   ")
    page.click("#edit-save")
    expect(page.locator("#edit-title-error")).to_have_text("Title can't be empty or only spaces.")
    expect(page.locator("#edit-title")).to_have_attribute("aria-invalid", "true")
    page.fill("#edit-title", "x" * 101)
    expect(page.locator("#edit-title-counter")).to_have_class(re.compile("over"))
    page.click("#edit-save")
    expect(page.locator("#edit-title-error")).to_contain_text("at most 100")
    page.keyboard.press("Escape")
    expect(page.locator("#peek-title")).to_have_text("Keep me")
    assert page.request.get(f"{base_url}/api/tasks/1").json()["title"] == "Keep me"


def test_pbi08_ac4_server_error_shown_even_if_client_check_is_bypassed(page):
    quick_add(page, "Task")
    open_first(page)
    page.click("#peek-edit-btn")
    page.evaluate("document.getElementById('edit-title').value = 'Line\\u0007bell'")
    page.evaluate("""() => {
        const realFetch = window.fetch;
        window.fetch = (url, opts) => realFetch(url, opts && opts.method === 'PATCH'
            ? { ...opts, body: JSON.stringify({ title: '' }) } : opts);
    }""")
    page.fill("#edit-title", "Valid on the client")
    page.click("#edit-save")
    expect(page.locator("#edit-title-error")).to_have_text("Title can't be empty or only spaces.")


def test_pbi09_ac1_delete_asks_first_then_removes(page, base_url):
    quick_add(page, "Stays")
    expect(page.locator(".row")).to_have_count(1)
    quick_add(page, "Goes")
    expect(page.locator(".row").first.locator(".task-title")).to_have_text("Goes")
    open_first(page)
    page.click("#peek-delete-btn")
    expect(page.locator("#peek-confirm")).to_be_visible()
    page.click("#delete-cancel")
    expect(page.locator("#peek-confirm")).to_be_hidden()
    expect(page.locator(".row")).to_have_count(2)

    page.click("#peek-delete-btn")
    page.click("#delete-confirm")
    expect(page.locator(".row")).to_have_count(1)
    expect(page.locator(".row .task-title")).to_have_text("Stays")
    expect(page.locator("#peek")).not_to_have_class(re.compile("open"))
    expect(page.locator("#toast")).to_have_text("Task deleted")
    assert page.request.get(f"{base_url}/api/tasks/2").status == 404
    page.reload()
    expect(page.locator(".row")).to_have_count(1)


def test_pbi09_ac1_deleting_last_task_shows_empty_state(page):
    quick_add(page, "Only one")
    open_first(page)
    page.click("#peek-delete-btn")
    page.click("#delete-confirm")
    expect(page.locator(".empty")).to_be_visible()
    expect(page.locator("#task-count")).to_have_text("No tasks")


def test_pbi19_ac1_editing_a_task_deleted_elsewhere_shows_message(page, base_url):
    quick_add(page, "Deleted in another tab")
    open_first(page)
    page.click("#peek-edit-btn")
    assert page.request.delete(f"{base_url}/api/tasks/1").status == 204
    page.fill("#edit-title", "Too late")
    page.click("#edit-save")
    expect(page.locator("#toast")).to_have_text("This task no longer exists. It may have been deleted.")
    expect(page.locator(".row")).to_have_count(0)
    expect(page.locator("#peek")).not_to_have_class(re.compile("open"))


def test_pbi19_ac1_toggling_a_task_deleted_elsewhere_shows_message(page, base_url):
    quick_add(page, "Gone")
    page.request.delete(f"{base_url}/api/tasks/1")
    page.locator(".row .task-check").click()
    expect(page.locator("#toast")).to_have_text("This task no longer exists. It may have been deleted.")
    expect(page.locator(".row")).to_have_count(0)


def test_pbi19_ac2_deleting_a_task_deleted_elsewhere_shows_message(page, base_url):
    quick_add(page, "Gone twice")
    open_first(page)
    page.request.delete(f"{base_url}/api/tasks/1")
    page.click("#peek-delete-btn")
    page.click("#delete-confirm")
    expect(page.locator("#toast")).to_have_text("This task no longer exists. It may have been deleted.")
    expect(page.locator(".row")).to_have_count(0)


def test_pbi20_ac3_keyboard_shortcuts_still_work(page):
    quick_add(page, "Keyboard")
    open_first(page)
    page.locator("#peek-close").focus()
    page.keyboard.press("e")
    expect(page.locator("#edit-title")).to_be_focused()
    page.keyboard.press("Escape")
    expect(page.locator("#peek-view")).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.locator("#peek")).not_to_have_class(re.compile("open"))
    page.keyboard.press("n")
    expect(page.locator("#composer")).to_be_visible()


def test_pbi20_ac3_mobile_details_panel_edit_has_no_horizontal_scroll(page):
    page.set_viewport_size({"width": 390, "height": 800})
    quick_add(page, "Mobile task")
    open_first(page)
    page.click("#peek-edit-btn")
    expect(page.locator("#edit-save")).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
