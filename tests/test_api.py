from __future__ import annotations

from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from app.database import SCHEMA_VERSION
from app.main import create_app


def codes(response) -> dict[str, str]:
    return {e["field"]: e["code"] for e in response.json()["errors"]}


def test_pbi01_ac1_create_returns_201_with_full_task(client: TestClient):
    res = client.post("/api/tasks", json={"title": "  Write the report  ", "description": "Review section"})
    assert res.status_code == 201
    body = res.json()
    assert body["id"] == 1
    assert body["title"] == "Write the report"
    assert body["description"] == "Review section"
    assert body["status"] == "todo"
    assert datetime.fromisoformat(body["created_at"]).tzinfo is not None
    assert res.headers["Location"] == "/api/tasks/1"


def test_pbi01_ac2_description_is_optional(client: TestClient):
    assert client.post("/api/tasks", json={"title": "فقط عنوان"}).json()["description"] is None
    assert client.post("/api/tasks", json={"title": "خالی", "description": ""}).json()["description"] is None
    assert client.post("/api/tasks", json={"title": "تهی", "description": None}).json()["description"] is None


def test_pbi01_ac3_client_cannot_set_status_or_id(client: TestClient):
    for extra in ({"status": "done"}, {"id": 42}, {"created_at": "2000-01-01T00:00:00+00:00"}):
        res = client.post("/api/tasks", json={"title": "کار", **extra})
        assert res.status_code == 422
        field = next(iter(extra))
        assert codes(res) == {field: "unknown_field"}
    assert client.get("/api/tasks").json() == []


def test_pbi02_ac1_empty_and_whitespace_title_rejected(client: TestClient):
    for title in ["", "   ", "‌", None]:
        res = client.post("/api/tasks", json={"title": title})
        assert res.status_code == 422, title
        assert codes(res) == {"title": "title_required"}
        assert res.json()["errors"][0]["message"]


def test_pbi02_ac1_missing_title_rejected(client: TestClient):
    res = client.post("/api/tasks", json={"description": "بدون عنوان"})
    assert res.status_code == 422
    assert codes(res) == {"title": "title_required"}


def test_pbi02_ac3_long_title_rejected(client: TestClient):
    assert client.post("/api/tasks", json={"title": "a" * 100}).status_code == 201
    res = client.post("/api/tasks", json={"title": "a" * 101})
    assert res.status_code == 422
    assert codes(res) == {"title": "title_too_long"}


def test_pbi02_ac4_multiline_title_rejected(client: TestClient):
    res = client.post("/api/tasks", json={"title": "خط\nدوم"})
    assert codes(res) == {"title": "title_invalid_chars"}


def test_pbi02_ac5_long_description_rejected(client: TestClient):
    res = client.post("/api/tasks", json={"title": "کار", "description": "x" * 1001})
    assert codes(res) == {"description": "description_too_long"}


def test_wrong_types_rejected(client: TestClient):
    res = client.post("/api/tasks", json={"title": 123, "description": ["a"]})
    assert res.status_code == 422
    assert codes(res) == {"title": "invalid_type", "description": "invalid_type"}


def test_invalid_json_rejected(client: TestClient):
    res = client.post("/api/tasks", content=b"{not json", headers={"Content-Type": "application/json"})
    assert res.status_code == 422
    assert codes(res) == {"body": "invalid_json"}


def test_non_object_body_rejected(client: TestClient):
    res = client.post("/api/tasks", json=["title"])
    assert res.status_code == 422
    assert codes(res) == {"body": "invalid_body"}


def test_missing_body_rejected(client: TestClient):
    res = client.post("/api/tasks")
    assert res.status_code == 422
    assert codes(res) == {"body": "body_required"}


def test_pbi02_ac6_nothing_is_stored_when_rejected(client: TestClient):
    for bad in [{"title": ""}, {"title": "a" * 101}, {"title": "x", "status": "done"}]:
        client.post("/api/tasks", json=bad)
    assert client.get("/api/tasks").json() == []


def test_pbi04_ac3_empty_list(client: TestClient):
    res = client.get("/api/tasks")
    assert res.status_code == 200
    assert res.json() == []


def test_pbi04_ac1_ac2_list_returns_all_fields_newest_first(client: TestClient):
    for title in ["اول", "دوم", "سوم"]:
        client.post("/api/tasks", json={"title": title})
    tasks = client.get("/api/tasks").json()
    assert [t["title"] for t in tasks] == ["سوم", "دوم", "اول"]
    assert set(tasks[0]) == {"id", "title", "description", "status", "priority", "created_at", "updated_at"}
    assert tasks[0]["updated_at"] is None
    assert all(t["status"] == "todo" for t in tasks)


def test_pbi04_ac4_html_is_returned_as_plain_text(client: TestClient):
    payload = '<img src=x onerror="alert(1)">'
    client.post("/api/tasks", json={"title": payload})
    assert client.get("/api/tasks").json()[0]["title"] == payload


def test_get_single_task_and_404(client: TestClient):
    created = client.post("/api/tasks", json={"title": "یکی"}).json()
    assert client.get(f"/api/tasks/{created['id']}").json() == created

    missing = client.get("/api/tasks/9999")
    assert missing.status_code == 404
    assert missing.json()["detail"] == "No task with this ID was found."

    bad_id = client.get("/api/tasks/abc")
    assert bad_id.status_code == 422
    assert codes(bad_id) == {"task_id": "invalid_type"}


def test_pbi03_ac2_tasks_survive_app_restart(db_path):
    with TestClient(create_app(db_path)) as first_run:
        first_run.post("/api/tasks", json={"title": "ماندگار", "description": "باید بماند"})

    with TestClient(create_app(db_path)) as second_run:
        tasks = second_run.get("/api/tasks").json()
    assert [(t["title"], t["description"]) for t in tasks] == [("ماندگار", "باید بماند")]


def test_pbi03_ac5_db_path_from_environment(tmp_path, monkeypatch):
    path = tmp_path / "from-env.db"
    monkeypatch.setenv("TODO_DB_PATH", str(path))
    with TestClient(create_app()) as c:
        c.post("/api/tasks", json={"title": "env"})
    assert path.exists()


def test_health(client: TestClient):
    body = client.get("/api/health").json()
    assert body["status"] == "ok"
    assert body["schema_version"] == SCHEMA_VERSION == 3


def test_frontend_is_served_with_security_headers(client: TestClient):
    res = client.get("/")
    assert res.status_code == 200
    assert '<html lang="en">' in res.text
    assert "default-src 'self'" in res.headers["Content-Security-Policy"]
    assert res.headers["X-Content-Type-Options"] == "nosniff"
    for asset in ["/app.js", "/style.css", "/favicon.svg"]:
        assert client.get(asset).status_code == 200


def test_unknown_api_route_returns_json_404(client: TestClient):
    res = client.get("/api/nope")
    assert res.status_code == 404
    assert res.json()["detail"]


def add(client: TestClient, title: str = "کار", description: str | None = None) -> dict:
    res = client.post("/api/tasks", json={"title": title, "description": description})
    assert res.status_code == 201
    return res.json()


def test_pbi07_ac1_mark_done_and_back_to_todo(client: TestClient):
    task = add(client)
    done = client.patch(f"/api/tasks/{task['id']}", json={"status": "done"})
    assert done.status_code == 200
    assert done.json()["status"] == "done"
    assert client.get(f"/api/tasks/{task['id']}").json()["status"] == "done"

    back = client.patch(f"/api/tasks/{task['id']}", json={"status": "todo"})
    assert back.json()["status"] == "todo"


def test_pbi07_ac2_status_change_keeps_other_fields(client: TestClient):
    task = add(client, "عنوان ثابت", "توضیح ثابت")
    body = client.patch(f"/api/tasks/{task['id']}", json={"status": "done"}).json()
    for key in ("id", "title", "description", "created_at"):
        assert body[key] == task[key]
    assert body["updated_at"] is not None


def test_pbi07_ac3_invalid_status_rejected(client: TestClient):
    task = add(client)
    for bad in ["finished", "DONE", "", None]:
        res = client.patch(f"/api/tasks/{task['id']}", json={"status": bad})
        assert res.status_code == 422, bad
        assert codes(res) == {"status": "status_invalid"}
    res = client.patch(f"/api/tasks/{task['id']}", json={"status": 1})
    assert codes(res) == {"status": "invalid_type"}
    assert client.get(f"/api/tasks/{task['id']}").json()["status"] == "todo"


def test_pbi07_ac4_list_reflects_status_and_keeps_order(client: TestClient):
    first, second = add(client, "اول"), add(client, "دوم")
    client.patch(f"/api/tasks/{first['id']}", json={"status": "done"})
    tasks = client.get("/api/tasks").json()
    assert [(t["title"], t["status"]) for t in tasks] == [("دوم", "todo"), ("اول", "done")]
    assert second["id"] == tasks[0]["id"]


def test_pbi08_ac1_edit_title_and_description(client: TestClient):
    task = add(client, "عنوان قدیم", "توضیح قدیم")
    res = client.patch(
        f"/api/tasks/{task['id']}", json={"title": "  عنوان جدید  ", "description": "توضیح جدید"}
    )
    assert res.status_code == 200
    body = res.json()
    assert (body["title"], body["description"]) == ("عنوان جدید", "توضیح جدید")
    assert body["status"] == "todo"
    assert body["created_at"] == task["created_at"]
    assert datetime.fromisoformat(body["updated_at"]).tzinfo is not None


def test_pbi08_ac2_only_sent_fields_change(client: TestClient):
    task = add(client, "عنوان", "توضیح")
    url = f"/api/tasks/{task['id']}"
    assert client.patch(url, json={"title": "فقط عنوان"}).json()["description"] == "توضیح"
    assert client.patch(url, json={"description": "فقط توضیح"}).json()["title"] == "فقط عنوان"


def test_pbi08_ac3_description_can_be_cleared(client: TestClient):
    task = add(client, "عنوان", "توضیح")
    for empty in [None, "", "   "]:
        client.patch(f"/api/tasks/{task['id']}", json={"description": "x"})
        res = client.patch(f"/api/tasks/{task['id']}", json={"description": empty})
        assert res.json()["description"] is None, empty


def test_pbi08_ac4_new_title_validated_like_create(client: TestClient):
    task = add(client, "سالم")
    cases = {
        "": "title_required",
        "   ": "title_required",
        "‌": "title_required",
        None: "title_required",
        "a" * 101: "title_too_long",
        "خط\nدوم": "title_invalid_chars",
    }
    for title, code in cases.items():
        res = client.patch(f"/api/tasks/{task['id']}", json={"title": title})
        assert res.status_code == 422, title
        assert codes(res) == {"title": code}
        assert res.json()["errors"][0]["message"]
    assert client.patch(f"/api/tasks/{task['id']}", json={"title": "a" * 100}).status_code == 200


def test_pbi08_ac5_rejected_edit_changes_nothing(client: TestClient):
    task = add(client, "اصلی", "توضیح اصلی")
    client.patch(f"/api/tasks/{task['id']}", json={"title": "", "description": "تغییر نباید بماند"})
    client.patch(f"/api/tasks/{task['id']}", json={"title": "معتبر", "status": "nope"})
    assert client.get(f"/api/tasks/{task['id']}").json() == task


def test_pbi08_ac6_server_fields_cannot_be_edited(client: TestClient):
    task = add(client)
    server_fields = ({"id": 9}, {"created_at": "2000-01-01"}, {"updated_at": "x"}, {"color": "red"})
    for extra in server_fields:
        res = client.patch(f"/api/tasks/{task['id']}", json=extra)
        assert res.status_code == 422
        assert codes(res) == {next(iter(extra)): "unknown_field"}


def test_pbi08_ac7_empty_patch_rejected(client: TestClient):
    task = add(client)
    res = client.patch(f"/api/tasks/{task['id']}", json={})
    assert res.status_code == 422
    assert codes(res) == {"body": "no_changes"}


def test_pbi09_ac1_delete_returns_204_and_task_is_gone(client: TestClient):
    keep, gone = add(client, "بماند"), add(client, "برود")
    res = client.delete(f"/api/tasks/{gone['id']}")
    assert res.status_code == 204
    assert res.content == b""
    assert client.get(f"/api/tasks/{gone['id']}").status_code == 404
    assert [t["id"] for t in client.get("/api/tasks").json()] == [keep["id"]]


def test_pbi09_ac2_ids_are_not_reused_after_delete(client: TestClient):
    first = add(client)
    client.delete(f"/api/tasks/{first['id']}")
    assert add(client)["id"] == first["id"] + 1


def test_pbi19_ac1_edit_or_status_of_missing_task_is_404(client: TestClient):
    for body in ({"title": "جدید"}, {"status": "done"}):
        res = client.patch("/api/tasks/9999", json=body)
        assert res.status_code == 404
        assert res.json() == {"detail": "No task with this ID was found.", "errors": []}


def test_pbi19_ac2_delete_missing_task_is_404(client: TestClient):
    task = add(client)
    assert client.delete(f"/api/tasks/{task['id']}").status_code == 204
    again = client.delete(f"/api/tasks/{task['id']}")
    assert again.status_code == 404
    assert again.json()["detail"] == "No task with this ID was found."
    assert client.patch(f"/api/tasks/{task['id']}", json={"status": "done"}).status_code == 404


def test_pbi19_ac3_non_numeric_id_rejected(client: TestClient):
    for res in (client.patch("/api/tasks/abc", json={"status": "done"}), client.delete("/api/tasks/abc")):
        assert res.status_code == 422
        assert codes(res) == {"task_id": "invalid_type"}


def test_pbi19_ac4_bad_body_on_edit_rejected(client: TestClient):
    task = add(client)
    url = f"/api/tasks/{task['id']}"
    bad_json = client.patch(url, content=b"{oops", headers={"Content-Type": "application/json"})
    assert codes(bad_json) == {"body": "invalid_json"}
    assert codes(client.patch(url, json=["status"])) == {"body": "invalid_body"}
    assert codes(client.patch(url, json={"title": 5})) == {"title": "invalid_type"}


def test_pbi19_ac5_invalid_title_on_missing_task_reports_title_error(client: TestClient):
    res = client.patch("/api/tasks/9999", json={"title": ""})
    assert res.status_code == 422
    assert codes(res) == {"title": "title_required"}


def test_pbi20_ac1_edits_status_and_deletes_survive_restart(db_path):
    with TestClient(create_app(db_path)) as run1:
        edited = add(run1, "قبل از ویرایش")
        done = add(run1, "انجام می‌شود")
        removed = add(run1, "حذف می‌شود")
        run1.patch(f"/api/tasks/{edited['id']}", json={"title": "بعد از ویرایش", "description": "جدید"})
        run1.patch(f"/api/tasks/{done['id']}", json={"status": "done"})
        run1.delete(f"/api/tasks/{removed['id']}")

    with TestClient(create_app(db_path)) as run2:
        tasks = {t["id"]: t for t in run2.get("/api/tasks").json()}
    assert set(tasks) == {edited["id"], done["id"]}
    assert (tasks[edited["id"]]["title"], tasks[edited["id"]]["description"]) == ("بعد از ویرایش", "جدید")
    assert tasks[done["id"]]["status"] == "done"


def test_pbi20_ac3_new_tasks_still_start_as_todo(client: TestClient):
    task = add(client)
    client.patch(f"/api/tasks/{task['id']}", json={"status": "done"})
    assert add(client, "تازه")["status"] == "todo"


@pytest.mark.parametrize("priority", ["low", "medium", "high"])
def test_cr1_ac1_create_with_each_priority(client: TestClient, priority):
    res = client.post("/api/tasks", json={"title": "x", "priority": priority})
    assert res.status_code == 201
    assert res.json()["priority"] == priority
    assert client.get("/api/tasks").json()[0]["priority"] == priority


@pytest.mark.parametrize("extra", [{}, {"priority": None}])
def test_cr1_ac2_priority_defaults_to_medium(client: TestClient, extra):
    res = client.post("/api/tasks", json={"title": "x", **extra})
    assert res.status_code == 201
    assert res.json()["priority"] == "medium"


@pytest.mark.parametrize("bad", ["urgent", "High", " low", ""])
def test_cr1_ac1_invalid_priority_is_rejected(client: TestClient, bad):
    created = client.post("/api/tasks", json={"title": "x", "priority": bad})
    assert created.status_code == 422
    assert codes(created) == {"priority": "priority_invalid"}
    assert client.get("/api/tasks").json() == []

    task = client.post("/api/tasks", json={"title": "x"}).json()
    edited = client.patch(f"/api/tasks/{task['id']}", json={"priority": bad})
    assert edited.status_code == 422
    assert codes(edited) == {"priority": "priority_invalid"}
    assert client.get(f"/api/tasks/{task['id']}").json() == task


@pytest.mark.parametrize("bad", [1, True, ["high"]])
def test_cr1_ac1_non_text_priority_is_rejected(client: TestClient, bad):
    res = client.post("/api/tasks", json={"title": "x", "priority": bad})
    assert res.status_code == 422
    assert codes(res) == {"priority": "invalid_type"}


def test_cr1_ac4_changing_priority_keeps_the_other_fields(client: TestClient):
    task = client.post("/api/tasks", json={"title": "x", "description": "y"}).json()
    client.patch(f"/api/tasks/{task['id']}", json={"status": "done"})
    res = client.patch(f"/api/tasks/{task['id']}", json={"priority": "high"})
    assert res.status_code == 200
    body = res.json()
    assert body["priority"] == "high"
    assert {k: body[k] for k in ("id", "title", "description", "status", "created_at")} == {
        "id": task["id"],
        "title": "x",
        "description": "y",
        "status": "done",
        "created_at": task["created_at"],
    }


def test_cr1_ac6_priority_survives_app_restart(db_path):
    with TestClient(create_app(db_path)) as first_run:
        task = first_run.post("/api/tasks", json={"title": "x", "priority": "low"}).json()
        first_run.patch(f"/api/tasks/{task['id']}", json={"priority": "high"})
    with TestClient(create_app(db_path)) as second_run:
        assert second_run.get("/api/tasks").json()[0]["priority"] == "high"
