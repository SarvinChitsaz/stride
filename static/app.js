"use strict";

const LIMITS = { title: 100, description: 1000 };
const API = "/api/tasks";
const THEME_KEY = "stride-theme";

const EDGE_INVISIBLE = /^[\s\p{Z}\p{Cc}\p{Cf}]+|[\s\p{Z}\p{Cc}\p{Cf}]+$/gu;
const TITLE_FORBIDDEN = /[\p{Cc}\p{Cs}\u2028\u2029]/u;
const DESCRIPTION_FORBIDDEN = /[^\P{Cc}\n\r\t]|\p{Cs}/u;

const fullDate = new Intl.DateTimeFormat("en-US", { dateStyle: "long", timeStyle: "short" });
const shortDate = new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric", year: "numeric" });
const relative = new Intl.RelativeTimeFormat("en", { numeric: "auto" });
const STATUS_LABEL = { todo: "To do", done: "Done" };
const PRIORITY_LABEL = { low: "Low", medium: "Medium", high: "High" };

const $ = (id) => document.getElementById(id);
const els = {
  composer: $("composer"),
  form: $("task-form"),
  title: $("title"),
  description: $("description"),
  priority: $("priority"),
  titleCounter: $("title-counter"),
  descriptionCounter: $("description-counter"),
  submit: $("submit-btn"),
  formError: $("form-error"),
  quickForm: $("quick-form"),
  quickTitle: $("quick-title"),
  quickError: $("quick-error"),
  list: $("task-list"),
  listStatus: $("list-status"),
  count: $("task-count"),
  sideCount: $("side-count"),
  template: $("task-row-template"),
  peek: $("peek"),
  toast: $("toast"),
  sidebar: $("sidebar"),
  scrim: $("scrim"),
  themeBtn: $("theme-btn"),
  peekView: $("peek-view"),
  peekStatus: $("peek-status"),
  editForm: $("peek-edit"),
  "edit-title": $("edit-title"),
  "edit-description": $("edit-description"),
  editPriority: $("edit-priority"),
  editSave: $("edit-save"),
  editFormError: $("edit-form-error"),
  confirm: $("peek-confirm"),
  deleteConfirm: $("delete-confirm"),
  deleteCancel: $("delete-cancel"),
};
const TASK_GONE = "This task no longer exists. It may have been deleted.";

const ICON_MOON = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9z"/></svg>';
const ICON_SUN = '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>';

const tasks = new Map();
let selectedId = null;


const charLength = (s) => [...s].length;
const clean = (s) => s.normalize("NFC").replace(EDGE_INVISIBLE, "");
const formatNumber = (n) => n.toLocaleString("en-US");

function validate(rawTitle, rawDescription = "") {
  const errors = {};
  const title = clean(rawTitle);
  const description = clean(rawDescription);

  if (!title) errors.title = "Title can't be empty or only spaces.";
  else if (TITLE_FORBIDDEN.test(title)) errors.title = "Title must be a single line without control characters.";
  else if (charLength(title) > LIMITS.title) errors.title = `Title can be at most ${LIMITS.title} characters.`;

  if (DESCRIPTION_FORBIDDEN.test(description)) errors.description = "Description contains characters that aren't allowed.";
  else if (charLength(description) > LIMITS.description)
    errors.description = `Description can be at most ${formatNumber(LIMITS.description)} characters.`;

  return { errors, payload: { title, description: description || null } };
}

function setFieldError(name, message) {
  $(`${name}-error`).textContent = message || "";
  $(`field-${name}`).classList.toggle("invalid", Boolean(message));
  els[name].setAttribute("aria-invalid", message ? "true" : "false");
}

function clearErrors() {
  setFieldError("title", "");
  setFieldError("description", "");
  els.formError.textContent = "";
}

function setQuickError(message) {
  els.quickError.textContent = message || "";
  els.quickForm.classList.toggle("invalid", Boolean(message));
  els.quickTitle.setAttribute("aria-invalid", message ? "true" : "false");
}

function updateCounter(name, counter = els[`${name}Counter`], limit = LIMITS[name]) {
  const length = charLength(clean(els[name].value));
  counter.textContent = `${formatNumber(length)} / ${formatNumber(limit)}`;
  counter.classList.toggle("over", length > limit);
}

function updateEditCounter(field) {
  updateCounter(`edit-${field}`, $(`edit-${field}-counter`), LIMITS[field]);
}

function relativeTime(date) {
  const seconds = Math.round((date.getTime() - Date.now()) / 1000);
  if (Math.abs(seconds) < 45) return "Just now";
  const steps = [["second", 60], ["minute", 60], ["hour", 24], ["day", 7]];
  let value = seconds;
  for (const [unit, size] of steps) {
    if (Math.abs(value) < size) {
      const text = relative.format(value, unit);
      return text.charAt(0).toUpperCase() + text.slice(1);
    }
    value = Math.round(value / size);
  }
  return shortDate.format(date);
}

let toastTimer;
function showToast(message) {
  els.toast.textContent = message;
  els.toast.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => els.toast.classList.remove("show"), 2400);
}

function updateCount() {
  const n = tasks.size;
  let done = 0;
  for (const t of tasks.values()) if (t.status === "done") done += 1;
  els.count.textContent = n === 0
    ? "No tasks"
    : `${formatNumber(n)} ${n === 1 ? "task" : "tasks"} · ${formatNumber(done)} done`;
  els.sideCount.textContent = n ? formatNumber(n) : "";
}

const statusLabel = (status) => STATUS_LABEL[status] ?? status;

function paintStatus(pill, status) {
  pill.textContent = statusLabel(status);
  pill.classList.toggle("is-done", status === "done");
}

const priorityLabel = (priority) => PRIORITY_LABEL[priority] ?? priority;

function paintPriority(pill, priority) {
  pill.textContent = priorityLabel(priority);
  pill.dataset.priority = priority;
}


function currentTheme() {
  const forced = document.documentElement.dataset.theme;
  if (forced) return forced;
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

function applyTheme(theme) {
  if (theme) document.documentElement.dataset.theme = theme;
  const dark = currentTheme() === "dark";
  els.themeBtn.innerHTML = dark ? ICON_SUN : ICON_MOON;
  els.themeBtn.setAttribute("aria-label", dark ? "Switch to light mode" : "Switch to dark mode");
}

function toggleTheme() {
  const next = currentTheme() === "dark" ? "light" : "dark";
  try { localStorage.setItem(THEME_KEY, next); } catch {}
  applyTheme(next);
}


function renderRow(task, { isNew = false } = {}) {
  const row = els.template.content.firstElementChild.cloneNode(true);
  const created = new Date(task.created_at);

  const done = task.status === "done";

  row.dataset.id = String(task.id);
  row.classList.toggle("is-done", done);
  row.querySelector(".task-title").textContent = task.title;
  row.querySelector(".has-desc").hidden = !task.description;
  paintStatus(row.querySelector(".status-pill"), task.status);
  paintPriority(row.querySelector(".priority-pill"), task.priority);
  row.querySelector(".task-id").textContent = String(task.id);
  row.setAttribute("aria-label", `${task.title}, ${statusLabel(task.status)}, ${priorityLabel(task.priority)} priority. Open details`);

  const check = row.querySelector(".task-check");
  check.checked = done;
  check.setAttribute("aria-label", done ? `Mark "${task.title}" as not done` : `Mark "${task.title}" as done`);
  check.title = done ? "Mark as not done" : "Mark as done";

  const time = row.querySelector(".task-time");
  time.dateTime = task.created_at;
  time.textContent = relativeTime(created);
  time.title = fullDate.format(created);

  if (isNew) row.classList.add("is-new");
  return row;
}

function renderEmpty() {
  els.listStatus.replaceChildren();
  const box = document.createElement("div");
  box.className = "empty";
  box.innerHTML =
    '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5M9 13h6M9 17h4"/></svg>';
  const strong = document.createElement("strong");
  strong.textContent = "No tasks yet";
  const hint = document.createElement("span");
  hint.textContent = "Type a task in the row below, or press New to add one with a description.";
  box.append(strong, hint);
  els.listStatus.append(box);
}

function renderLoadError() {
  els.listStatus.replaceChildren();
  const box = document.createElement("div");
  box.className = "load-error";
  box.setAttribute("role", "alert");
  const text = document.createElement("p");
  text.textContent = "Couldn't load your tasks. Check that the server is running.";
  const retry = document.createElement("button");
  retry.type = "button";
  retry.className = "btn-ghost";
  retry.textContent = "Try again";
  retry.addEventListener("click", loadTasks);
  box.append(text, retry);
  els.listStatus.append(box);
}

function addToList(task) {
  tasks.set(task.id, task);
  els.listStatus.replaceChildren();
  els.list.prepend(renderRow(task, { isNew: true }));
  updateCount();
}

const rowFor = (id) => els.list.querySelector(`.row[data-id="${id}"]`);

function applyTask(task) {
  tasks.set(task.id, task);
  const old = rowFor(task.id);
  if (old) {
    const row = renderRow(task);
    row.classList.toggle("selected", old.classList.contains("selected"));
    const hadFocus = old.contains(document.activeElement);
    const focusCheck = document.activeElement?.classList.contains("task-check");
    old.replaceWith(row);
    if (hadFocus) (focusCheck ? row.querySelector(".task-check") : row).focus({ preventScroll: true });
  }
  if (selectedId === task.id) fillPeek(task);
  updateCount();
}

function removeFromList(id) {
  tasks.delete(id);
  const row = rowFor(id);
  if (selectedId === id) closePeek({ restoreFocus: false });
  if (row) row.remove();
  updateCount();
  if (tasks.size === 0) renderEmpty();
}

function handleMissing(id) {
  removeFromList(id);
  showToast(TASK_GONE);
}


function fillPeek(task) {
  const created = new Date(task.created_at);
  $("peek-title").textContent = task.title;
  paintStatus(els.peekStatus, task.status);
  els.peekStatus.setAttribute(
    "aria-label", `Status: ${statusLabel(task.status)}. Click to mark as ${task.status === "done" ? "not done" : "done"}`,
  );
  paintPriority($("peek-priority"), task.priority);
  const time = $("peek-created");
  time.dateTime = task.created_at;
  time.textContent = fullDate.format(created);
  const updated = $("peek-updated");
  if (task.updated_at) {
    updated.dateTime = task.updated_at;
    updated.textContent = fullDate.format(new Date(task.updated_at));
  } else {
    updated.removeAttribute("datetime");
    updated.textContent = "Not edited yet";
  }
  $("peek-id").textContent = String(task.id);
  const desc = $("peek-desc");
  desc.textContent = task.description || "No description";
  desc.classList.toggle("empty-desc", !task.description);
}

const isEditing = () => !els.editForm.hidden;
const isConfirming = () => !els.confirm.hidden;

function openPeek(id) {
  const task = tasks.get(id);
  if (!task) return;
  selectedId = id;
  showView();
  hideConfirm();
  fillPeek(task);

  for (const row of els.list.children) row.classList.toggle("selected", row.dataset.id === String(id));
  els.peek.classList.add("open");
  els.peek.setAttribute("aria-hidden", "false");
  $("peek-close").focus({ preventScroll: true });
}

function closePeek({ restoreFocus = true } = {}) {
  if (selectedId === null) return;
  const row = rowFor(selectedId);
  selectedId = null;
  showView();
  hideConfirm();
  els.peek.classList.remove("open");
  els.peek.setAttribute("aria-hidden", "true");
  for (const r of els.list.children) r.classList.remove("selected");
  if (restoreFocus && row) row.focus({ preventScroll: true });
}

function showView() {
  els.editForm.hidden = true;
  els.peekView.hidden = false;
}

function clearEditErrors() {
  setFieldError("edit-title", "");
  setFieldError("edit-description", "");
  els.editFormError.textContent = "";
}

function startEdit() {
  const task = tasks.get(selectedId);
  if (!task) return;
  hideConfirm();
  clearEditErrors();
  els["edit-title"].value = task.title;
  els["edit-description"].value = task.description ?? "";
  els.editPriority.value = task.priority;
  updateEditCounter("title");
  updateEditCounter("description");
  els.peekView.hidden = true;
  els.editForm.hidden = false;
  els["edit-title"].focus();
}

function cancelEdit() {
  showView();
  $("peek-edit-btn").focus({ preventScroll: true });
}

async function saveEdit(event) {
  event.preventDefault();
  const id = selectedId;
  const task = tasks.get(id);
  if (!task) return;
  clearEditErrors();

  const { errors, payload } = validate(els["edit-title"].value, els["edit-description"].value);
  if (Object.keys(errors).length) {
    for (const [name, message] of Object.entries(errors)) setFieldError(`edit-${name}`, message);
    els[errors.title ? "edit-title" : "edit-description"].focus();
    return;
  }

  const changes = {};
  if (payload.title !== task.title) changes.title = payload.title;
  if (payload.description !== (task.description ?? null)) changes.description = payload.description;
  if (els.editPriority.value !== task.priority) changes.priority = els.editPriority.value;
  if (Object.keys(changes).length === 0) {
    cancelEdit();
    return;
  }

  els.editSave.disabled = true;
  const result = await patchTask(id, changes);
  els.editSave.disabled = false;

  if (result.ok) {
    applyTask(result.task);
    if (selectedId === id) cancelEdit();
    showToast("Changes saved");
  } else if (result.status === 404) {
    handleMissing(id);
  } else {
    const names = Object.keys(result.fieldErrors);
    for (const name of names) setFieldError(`edit-${name}`, result.fieldErrors[name]);
    if (names.length) els[`edit-${names[0]}`].focus();
    else els.editFormError.textContent = result.message;
  }
}

async function toggleStatus(id, control) {
  const task = tasks.get(id);
  if (!task) return;
  const next = task.status === "done" ? "todo" : "done";
  const hadFocus = control !== undefined && control === document.activeElement;
  if (control) control.disabled = true;
  const result = await patchTask(id, { status: next });
  if (control) control.disabled = false;

  if (result.ok) {
    applyTask(result.task);
    if (hadFocus) {
      const target = control.type === "checkbox" ? rowFor(id)?.querySelector(".task-check") : control;
      target?.focus({ preventScroll: true });
    }
    showToast(next === "done" ? "Marked as done" : "Marked as to do");
  } else if (result.status === 404) {
    handleMissing(id);
  } else {
    if (control && control.type === "checkbox") control.checked = task.status === "done";
    if (hadFocus) control.focus({ preventScroll: true });
    showToast(result.message);
  }
}

function showConfirm() {
  if (isEditing()) showView();
  els.confirm.hidden = false;
  els.deleteCancel.focus();
}

function hideConfirm() {
  els.confirm.hidden = true;
}

async function confirmDelete() {
  const id = selectedId;
  if (id === null) return;
  els.deleteConfirm.disabled = true;
  const result = await deleteTask(id);
  els.deleteConfirm.disabled = false;

  if (result.ok) {
    removeFromList(id);
    showToast("Task deleted");
    $("new-btn").focus({ preventScroll: true });
  } else if (result.status === 404) {
    handleMissing(id);
  } else {
    hideConfirm();
    showToast(result.message);
  }
}


async function loadTasks() {
  els.listStatus.innerHTML = '<p class="muted loading">Loading tasks…</p>';
  try {
    const res = await fetch(API, { headers: { Accept: "application/json" } });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const list = await res.json();
    tasks.clear();
    for (const t of list) tasks.set(t.id, t);
    els.list.replaceChildren(...list.map((t) => renderRow(t)));
    updateCount();
    if (list.length === 0) renderEmpty();
    else els.listStatus.replaceChildren();
  } catch (err) {
    console.error(err);
    els.count.textContent = "—";
    renderLoadError();
  }
}

async function createTask(payload) {
  try {
    const res = await fetch(API, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify(payload),
    });
    const body = await res.json().catch(() => ({}));
    if (res.status === 201) return { ok: true, task: body };
    const fieldErrors = {};
    if (res.status === 422 && Array.isArray(body.errors)) {
      for (const e of body.errors) {
        if (e.field === "title" || e.field === "description") fieldErrors[e.field] = e.message;
      }
    }
    return { ok: false, fieldErrors, message: body.detail || `Server error (${res.status}). Please try again.` };
  } catch (err) {
    console.error(err);
    return { ok: false, fieldErrors: {}, message: "Couldn't reach the server. Check the connection and try again." };
  }
}

async function request(url, options) {
  try {
    const res = await fetch(url, options);
    const body = res.status === 204 ? {} : await res.json().catch(() => ({}));
    return { res, body };
  } catch (err) {
    console.error(err);
    return { res: null, body: {} };
  }
}

function failure(res, body) {
  if (!res) {
    return { ok: false, status: 0, fieldErrors: {}, message: "Couldn't reach the server. Check the connection and try again." };
  }
  const fieldErrors = {};
  if (res.status === 422 && Array.isArray(body.errors)) {
    for (const e of body.errors) {
      if ((e.field === "title" || e.field === "description") && !fieldErrors[e.field]) fieldErrors[e.field] = e.message;
    }
  }
  const message = res.status === 404 ? TASK_GONE : body.detail || `Server error (${res.status}). Please try again.`;
  return { ok: false, status: res.status, fieldErrors, message };
}

async function patchTask(id, changes) {
  const { res, body } = await request(`${API}/${id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json", Accept: "application/json" },
    body: JSON.stringify(changes),
  });
  if (res && res.status === 200) return { ok: true, task: body };
  return failure(res, body);
}

async function deleteTask(id) {
  const { res, body } = await request(`${API}/${id}`, { method: "DELETE", headers: { Accept: "application/json" } });
  if (res && res.status === 204) return { ok: true };
  return failure(res, body);
}


async function submitQuick(event) {
  event.preventDefault();
  setQuickError("");
  const { errors, payload } = validate(els.quickTitle.value);
  if (errors.title) {
    setQuickError(errors.title);
    return;
  }
  els.quickTitle.disabled = true;
  const result = await createTask(payload);
  els.quickTitle.disabled = false;
  if (result.ok) {
    addToList(result.task);
    els.quickTitle.value = "";
    showToast("Task added");
  } else {
    setQuickError(result.fieldErrors.title || result.message);
  }
  els.quickTitle.focus();
}


function openComposer() {
  clearErrors();
  closePeek();
  els.composer.showModal();
  els.title.focus();
}

function closeComposer() {
  if (els.composer.open) els.composer.close();
}

async function submitTask(event) {
  event.preventDefault();
  clearErrors();

  const { errors, payload } = validate(els.title.value, els.description.value);
  if (Object.keys(errors).length) {
    for (const [name, message] of Object.entries(errors)) setFieldError(name, message);
    (errors.title ? els.title : els.description).focus();
    return;
  }

  els.submit.disabled = true;
  const result = await createTask({ ...payload, priority: els.priority.value });
  els.submit.disabled = false;

  if (result.ok) {
    addToList(result.task);
    els.form.reset();
    updateCounter("title");
    updateCounter("description");
    closeComposer();
    showToast("Task added");
    $("new-btn").focus();
    return;
  }
  const names = Object.keys(result.fieldErrors);
  for (const name of names) setFieldError(name, result.fieldErrors[name]);
  if (names.length) els[names[0]].focus();
  else els.formError.textContent = result.message;
}


els.form.addEventListener("submit", submitTask);
els.form.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) els.form.requestSubmit();
});
for (const name of ["title", "description"]) {
  els[name].addEventListener("input", () => {
    updateCounter(name);
    if ($(`field-${name}`).classList.contains("invalid")) setFieldError(name, "");
  });
}
$("new-btn").addEventListener("click", openComposer);
$("composer-close").addEventListener("click", closeComposer);
$("cancel-btn").addEventListener("click", closeComposer);
els.composer.addEventListener("click", (e) => { if (e.target === els.composer) closeComposer(); });

els.quickForm.addEventListener("submit", submitQuick);
els.quickTitle.addEventListener("input", () => { if (els.quickError.textContent) setQuickError(""); });

els.list.addEventListener("click", (e) => {
  const row = e.target.closest(".row");
  if (!row) return;
  if (e.target.classList.contains("task-check")) {
    toggleStatus(Number(row.dataset.id), e.target);
    return;
  }
  openPeek(Number(row.dataset.id));
});
els.list.addEventListener("keydown", (e) => {
  const row = e.target.closest(".row");
  if (!row || e.target.classList.contains("task-check")) return;
  if (e.key === "Enter" || e.key === " ") {
    e.preventDefault();
    openPeek(Number(row.dataset.id));
  }
});
$("peek-close").addEventListener("click", () => closePeek());
els.peekStatus.addEventListener("click", () => toggleStatus(selectedId, els.peekStatus));
$("peek-edit-btn").addEventListener("click", startEdit);
$("peek-delete-btn").addEventListener("click", showConfirm);
els.deleteCancel.addEventListener("click", () => {
  hideConfirm();
  $("peek-delete-btn").focus({ preventScroll: true });
});
els.deleteConfirm.addEventListener("click", confirmDelete);

els.editForm.addEventListener("submit", saveEdit);
els.editForm.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) els.editForm.requestSubmit();
});
$("edit-cancel").addEventListener("click", cancelEdit);
for (const field of ["title", "description"]) {
  const name = `edit-${field}`;
  els[name].addEventListener("input", () => {
    updateEditCounter(field);
    if ($(`field-${name}`).classList.contains("invalid")) setFieldError(name, "");
  });
}

const TEXT_FIELD = "textarea, select, input:not([type=checkbox]):not([type=radio]):not([type=button]):not([type=submit])";
const isTextField = (el) => Boolean(el && (el.isContentEditable || el.matches?.(TEXT_FIELD)));

document.addEventListener("keydown", (e) => {
  if (els.composer.open) return;
  const typing = isTextField(document.activeElement);
  const plain = !e.ctrlKey && !e.metaKey && !e.altKey;
  if (e.key === "Escape") {
    if (isConfirming()) {
      hideConfirm();
      $("peek-delete-btn").focus({ preventScroll: true });
    } else if (isEditing()) cancelEdit();
    else closePeek();
  } else if (!typing && plain && (e.key === "n" || e.key === "N")) {
    e.preventDefault();
    openComposer();
  } else if (!typing && plain && (e.key === "e" || e.key === "E") && selectedId !== null && !isEditing()) {
    e.preventDefault();
    startEdit();
  }
});

$("menu-btn").addEventListener("click", () => {
  els.sidebar.classList.add("open");
  els.scrim.classList.add("show");
});
const closeSidebar = () => {
  els.sidebar.classList.remove("open");
  els.scrim.classList.remove("show");
};
els.scrim.addEventListener("click", closeSidebar);
els.sidebar.addEventListener("click", (e) => { if (e.target.closest(".side-item")) closeSidebar(); });

els.themeBtn.addEventListener("click", toggleTheme);
window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => applyTheme());

let savedTheme = null;
try { savedTheme = localStorage.getItem(THEME_KEY); } catch {}
applyTheme(savedTheme === "dark" || savedTheme === "light" ? savedTheme : null);

updateCounter("title");
updateCounter("description");
loadTasks();
