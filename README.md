# Stride

A web task manager. Software Engineering course project: Phase 1 (build, two Scrum sprints), Phase 2 (quality evaluation and testing) and Phase 3 (configuration, change and release management).
FastAPI + SQLite + plain JavaScript (no build step, works offline).

Team: Sarvin Chitsaz (Scrum Master, developer) and Ilia Aghajanzadeh (Product Owner, developer)

## Features (v1.1.0)

Phase 1, Sprint 1 (v0.1.0):

- Add a task with a title and an optional description: quick-add row (Enter) or the **New** form (Ctrl+Enter).
- View all tasks in a table (Name, Status, Created, ID), newest first, with a details panel.
- Input validation in the browser, on the server and in the database.
- Tasks are stored in SQLite and remain after a restart.

Phase 1, Sprint 2 (v0.2.0):

- Mark a task as done with the checkbox next to it (or click the status in the details panel).
- Edit a task's title and description in the details panel (pencil button or E). The title is checked like a new one.
- Delete a task from the details panel. It asks before deleting.
- If a task was already deleted (for example in another tab), a message is shown and the row is removed.
- A `data/todo.db` from Sprint 1 is upgraded automatically the first time you run this version.

Phase 2 (v1.0.0, 9–20 Azar 1405): quality evaluation, code review and testing. Bugs found and fixed:

- BUG-01: a task id larger than 2^63-1 in the URL gave HTTP 500; now 404 like any other missing task.
- BUG-02: text with an unpaired surrogate (e.g. `\ud800`) gave HTTP 500; now 422 with a clear message.
- BUG-03: a title could contain the Unicode line/paragraph separators U+2028/U+2029; now rejected (a title is one line).
- BUG-04: the N shortcut did nothing while a row checkbox had keyboard focus; now it opens the new-task form.
- BUG-05: after changing a status with the checkbox, keyboard focus was lost; now it stays on the checkbox.
- Unexpected server errors now return JSON (`{"detail", "errors"}`) without internal details, and are logged.

Phase 3 (v1.1.0), change request CR-1:

- Every task has a priority: Low, Medium or High. The default is Medium.
- Choose the priority in the **New** form and change it while editing a task. The quick-add row uses Medium.
- The priority is shown in the task list and in the details panel.
- A `data/todo.db` from v1.0.0 or older is upgraded automatically on the first run. Existing tasks are kept and get Medium.
  Copy `data/todo.db` somewhere safe before upgrading.

Shortcuts: N = new task, E = edit the open task, Ctrl+Enter = save, Esc = cancel or close the panel.

## Requirements

- Python 3.10 or newer (`python --version`). On Windows, tick **Add python.exe to PATH** while installing.
- A modern browser (Chrome, Firefox or Edge).

## Install and run

**Windows (PowerShell or CMD)**

```bat
cd Source
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m app
```

**macOS / Linux**

```bash
cd Source
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m app
```

Open **http://127.0.0.1:8000**. Stop the server with `Ctrl+C`. Next time, only `activate` and `python -m app` are needed.
Tasks are stored in `data/todo.db`.

> If PowerShell says "running scripts is disabled", run once: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

## API

| Method | Path | Result |
|---|---|---|
| GET | `/api/tasks` | All tasks, newest first |
| POST | `/api/tasks` | Create (201) from `title` and optional `description` and `priority` (`low`, `medium`, `high`; default `medium`); invalid input gives 422 |
| GET | `/api/tasks/{id}` | One task; 404 if it doesn't exist |
| PATCH | `/api/tasks/{id}` | Change any of `title`, `description`, `status`, `priority` (200); 422 for invalid input, 404 if the task doesn't exist |
| DELETE | `/api/tasks/{id}` | Delete (204); 404 if the task doesn't exist |
| GET | `/api/health` | Server and database check |


## Tests

Install the test tools once (inside the activated virtual environment):

```bash
pip install -r requirements-dev.txt
```

| What | Command |
|---|---|
| All tests (unit, API, regression; browser tests too if Playwright is installed) | `pytest` |
| All tests with code coverage | `pytest --cov` |
| Only the 20 Phase 2 test cases TC-01..TC-20 | `pytest -m phase2 -v` |
| One test case, e.g. TC-13 | `pytest -k tc13 -v` |
| Regression tests for the Phase 2 bugs | `pytest tests/test_bug_regressions.py -v` |
| Only the tests of change request CR-1 (priority) | `pytest -k cr1 -v` |
| The two CR-1 acceptance test cases TC-21 and TC-22 | `pytest -k "tc21 or tc22" -v` |
| Only the browser (end-to-end) tests | `pytest -m e2e` |
| Lint | `ruff check .` |
| Random-input robustness check (3,000 seeded requests) | `python -m scripts.fuzz_api` |

Browser tests need Playwright and Chromium (otherwise they are skipped, not failed):

```bash
pip install playwright==1.63.0
python -m playwright install chromium
```

Where the tests are:

```
tests/test_validation.py        input rules (unit tests)
tests/test_repository.py        database layer
tests/test_api.py               HTTP API (Sprint 1 and 2 acceptance criteria)
tests/test_phase2_cases.py      Phase 2 test cases TC-01..TC-18 (EP and BVA)
tests/test_bug_regressions.py   one regression test per Phase 2 bug / review finding
tests/test_cr1_acceptance.py    CR-1 test cases TC-21 and TC-22 (API and database)
tests/e2e/test_cr1_acceptance_ui.py  the same two cases in the browser
tests/e2e/test_ui.py            browser tests (Sprint 1 and 2)
tests/e2e/test_phase2_ui.py     Phase 2 browser test cases TC-19, TC-20
tests/e2e/test_priority.py      browser tests for task priority (CR-1)
tests/e2e/conftest.py           live server + browser fixtures
```

Test names start with the case id (`test_tc07_...`) or the backlog item (`test_pbi08_ac4_...`), so a failure
points straight to the document row it belongs to. The saved results of the Phase 2 runs are in
`test-reports/` (run 1 = before the fixes, run 2 = after the fixes, full suite). The results for v1.1.0 are in the files that start with `cr1-`.

## Project layout

```
app/           server: API, validation, database
static/        user interface
tests/         automated tests
scripts/       fuzz_api.py robustness check
test-reports/  saved test results of Phase 2 and CR-1
docs/          project documents of all phases
```
