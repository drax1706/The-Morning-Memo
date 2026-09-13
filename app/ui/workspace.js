const ROUTES = {
  "/workspace": { view: "overview", kicker: "Daily briefing", title: "Operations overview", documentTitle: "Overview · The Morning Memo" },
  "/workspace/team-note": { view: "team-note", kicker: "Configuration", title: "Team note", documentTitle: "Team note · The Morning Memo" },
  "/workspace/updates": { view: "updates", kicker: "Launch operations", title: "Submit update", documentTitle: "Submit update · The Morning Memo" },
  "/workspace/memo": { view: "memo", kicker: "Public briefing", title: "Morning memo", documentTitle: "Morning memo · The Morning Memo" },
};

const state = { account: null, memo: null, noteLoaded: false, lastSavedNote: "" };

const elements = {
  body: document.body,
  authGate: document.querySelector("#authGate"),
  sidebarBackdrop: document.querySelector("#sidebarBackdrop"),
  menuButton: document.querySelector("#menuButton"),
  sidebarClose: document.querySelector("#sidebarClose"),
  pageKicker: document.querySelector("#pageKicker"),
  pageTitle: document.querySelector("#pageTitle"),
  editionLabel: document.querySelector("#editionLabel"),
  editionCardDate: document.querySelector("#editionCardDate"),
  memoEditionDate: document.querySelector("#memoEditionDate"),
  deskTime: document.querySelector("#deskTime"),
  accountName: document.querySelector("#accountName"),
  headerAccountName: document.querySelector("#headerAccountName"),
  welcomeName: document.querySelector("#welcomeName"),
  operatorAvatar: document.querySelector("#operatorAvatar"),
  headerAvatar: document.querySelector("#headerAvatar"),
  logoutButton: document.querySelector("#logoutButton"),
  noteStatus: document.querySelector("#noteStatus"),
  overviewMemoStatus: document.querySelector("#overviewMemoStatus"),
  memoNavBadge: document.querySelector("#memoNavBadge"),
  teamNote: document.querySelector("#teamNote"),
  noteCount: document.querySelector("#noteCount"),
  noteSaveState: document.querySelector("#noteSaveState"),
  reloadNoteButton: document.querySelector("#reloadNoteButton"),
  saveNoteButton: document.querySelector("#saveNoteButton"),
  updateForm: document.querySelector("#updateForm"),
  selectedEventLabel: document.querySelector("#selectedEventLabel"),
  requestPreview: document.querySelector("#requestPreview"),
  submitUpdateButton: document.querySelector("#submitUpdateButton"),
  memoPaper: document.querySelector("#memoPaper"),
  memoEmpty: document.querySelector("#memoEmpty"),
  memoContent: document.querySelector("#memoContent"),
  memoTimestamp: document.querySelector("#memoTimestamp"),
  memoStatus: document.querySelector("#memoStatus"),
  memoTitle: document.querySelector("#memoTitle"),
  memoSummary: document.querySelector("#memoSummary"),
  memoUpdate: document.querySelector("#memoUpdate"),
  memoVerification: document.querySelector("#memoVerification"),
  refreshMemoButton: document.querySelector("#refreshMemoButton"),
  copyVerificationButton: document.querySelector("#copyVerificationButton"),
  toastRegion: document.querySelector("#toastRegion"),
};

class ApiError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

async function request(path, options = {}) {
  const headers = { ...(options.headers || {}) };
  if (options.body) headers["Content-Type"] = "application/json";
  const response = await fetch(path, { credentials: "include", ...options, headers });
  const contentType = response.headers.get("content-type") || "";
  const body = contentType.includes("application/json") ? await response.json() : await response.text();
  if (!response.ok) {
    const message = typeof body === "object" && body.detail ? body.detail : response.statusText || "Request failed";
    throw new ApiError(response.status, message);
  }
  return body;
}

function setButtonBusy(button, isBusy, busyLabel, idleLabel) {
  button.disabled = isBusy;
  button.setAttribute("aria-busy", String(isBusy));
  const labelNode = button.querySelector("span") || button;
  labelNode.textContent = isBusy ? busyLabel : idleLabel;
}

function showToast(message, tone = "success") {
  const toast = document.createElement("div");
  toast.className = "toast";
  toast.dataset.tone = tone;
  const dot = document.createElement("span");
  dot.setAttribute("aria-hidden", "true");
  const text = document.createElement("p");
  text.textContent = message;
  const close = document.createElement("button");
  close.type = "button";
  close.setAttribute("aria-label", "Dismiss notification");
  close.textContent = "×";
  close.addEventListener("click", () => toast.remove());
  toast.append(dot, text, close);
  elements.toastRegion.append(toast);
  window.setTimeout(() => toast.remove(), 4200);
}

function currentRoute() {
  return ROUTES[window.location.pathname] || ROUTES["/workspace"];
}

function closeSidebar() {
  elements.body.classList.remove("nav-open");
}

function renderRoute() {
  const route = currentRoute();
  document.title = route.documentTitle;
  elements.pageKicker.textContent = route.kicker;
  elements.pageTitle.textContent = route.title;

  document.querySelectorAll("[data-view]").forEach((view) => {
    view.hidden = view.dataset.view !== route.view;
  });
  document.querySelectorAll("[data-nav]").forEach((link) => {
    const isActive = link.dataset.nav === route.view;
    link.classList.toggle("is-active", isActive);
    if (isActive) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  });

  closeSidebar();
  window.scrollTo({ top: 0, behavior: "instant" });
  if (state.account && route.view === "team-note" && !state.noteLoaded) loadTeamNote();
  if (state.account && route.view === "memo") refreshMemo({ announce: false });
}

function navigate(path) {
  if (window.location.pathname !== path) window.history.pushState({}, "", path);
  renderRoute();
}

document.addEventListener("click", (event) => {
  const link = event.target.closest("a[data-nav]");
  if (!link) return;
  event.preventDefault();
  navigate(link.getAttribute("href"));
});

window.addEventListener("popstate", renderRoute);
elements.menuButton.addEventListener("click", () => elements.body.classList.add("nav-open"));
elements.sidebarClose.addEventListener("click", closeSidebar);
elements.sidebarBackdrop.addEventListener("click", closeSidebar);

function applyAccount(account) {
  const displayName = account.charAt(0).toUpperCase() + account.slice(1);
  const initial = displayName.charAt(0);
  state.account = account;
  elements.accountName.textContent = account;
  elements.headerAccountName.textContent = account;
  elements.welcomeName.textContent = displayName;
  elements.operatorAvatar.textContent = initial;
  elements.headerAvatar.textContent = initial;
}

function formatDates() {
  const now = new Date();
  const shortDate = new Intl.DateTimeFormat("en", { month: "short", day: "numeric" }).format(now);
  const longDate = new Intl.DateTimeFormat("en", { weekday: "long", month: "long", day: "numeric" }).format(now);
  elements.editionLabel.textContent = shortDate;
  elements.editionCardDate.textContent = longDate;
  elements.memoEditionDate.textContent = longDate;
  elements.deskTime.textContent = new Intl.DateTimeFormat("en", { hour: "2-digit", minute: "2-digit" }).format(now);
}

function renderNoteState() {
  const count = elements.teamNote.value.length;
  elements.noteCount.textContent = `${count.toLocaleString()} / 2,000`;
  const isDirty = state.noteLoaded && elements.teamNote.value !== state.lastSavedNote;
  elements.noteSaveState.textContent = isDirty ? "Unsaved changes" : "No unsaved changes";
  elements.noteSaveState.classList.toggle("is-dirty", isDirty);
}

async function loadTeamNote({ announce = true } = {}) {
  elements.reloadNoteButton.disabled = true;
  try {
    const config = await request("/api/config?profile=user&name=memo");
    elements.teamNote.value = config.team_note;
    state.lastSavedNote = config.team_note;
    state.noteLoaded = true;
    elements.noteStatus.textContent = `${config.team_note.length} characters loaded`;
    renderNoteState();
    if (announce) showToast("Team Note reloaded from your profile.");
  } catch (error) {
    if (error.status === 401) {
      window.location.replace("/?expired=1");
      return;
    }
    elements.noteStatus.textContent = "Unable to load note";
    if (announce) showToast(`Could not load Team Note: ${error.message}`, "error");
  } finally {
    elements.reloadNoteButton.disabled = false;
  }
}

elements.teamNote.addEventListener("input", renderNoteState);
elements.reloadNoteButton.addEventListener("click", () => loadTeamNote());
elements.saveNoteButton.addEventListener("click", async () => {
  const note = elements.teamNote.value.trim();
  if (!note) {
    showToast("Team Note cannot be empty.", "error");
    elements.teamNote.focus();
    return;
  }

  setButtonBusy(elements.saveNoteButton, true, "Saving…", "Save team note");
  try {
    const result = await request("/settings/team-note", { method: "POST", body: JSON.stringify({ team_note: note }) });
    elements.teamNote.value = result.team_note;
    state.lastSavedNote = result.team_note;
    elements.noteStatus.textContent = `${result.team_note.length} characters saved`;
    renderNoteState();
    showToast("Team Note saved to your profile.");
  } catch (error) {
    if (error.status === 401) {
      window.location.replace("/?expired=1");
      return;
    }
    showToast(`Could not save Team Note: ${error.message}`, "error");
  } finally {
    setButtonBusy(elements.saveNoteButton, false, "Saving…", "Save team note");
  }
});

function updateEventPreview() {
  const selected = elements.updateForm.elements.event.value;
  const selectedLabel = elements.updateForm.querySelector(`input[value="${selected}"]`).closest("label").querySelector(".event-copy strong").textContent;
  elements.selectedEventLabel.textContent = selectedLabel;
  elements.requestPreview.textContent = JSON.stringify({ project: "launch", event: selected }, null, 2);
}

elements.updateForm.addEventListener("change", updateEventPreview);
elements.updateForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const selectedEvent = elements.updateForm.elements.event.value;
  setButtonBusy(elements.submitUpdateButton, true, "Publishing…", "Publish update");
  try {
    await request("/updates", { method: "POST", body: JSON.stringify({ project: "launch", event: selectedEvent }) });
    await refreshMemo({ announce: false });
    elements.memoNavBadge.hidden = false;
    showToast("Update published. The latest memo is ready.");
    navigate("/workspace/memo");
  } catch (error) {
    if (error.status === 401) {
      window.location.replace("/?expired=1");
      return;
    }
    showToast(`Update failed: ${error.message}`, "error");
  } finally {
    setButtonBusy(elements.submitUpdateButton, false, "Publishing…", "Publish update");
  }
});

function renderMemo(memo) {
  state.memo = memo;
  elements.memoEmpty.hidden = true;
  elements.memoContent.hidden = false;
  elements.memoTitle.textContent = memo.title;
  elements.memoStatus.textContent = memo.status;
  elements.memoSummary.textContent = memo.summary;
  elements.memoUpdate.textContent = memo.update;
  elements.memoVerification.textContent = memo.verification;
  elements.memoTimestamp.textContent = "Latest published edition";
  elements.memoPaper.classList.toggle("has-flag", memo.verification.includes("BKSEC{"));
  elements.overviewMemoStatus.textContent = `${memo.status} · Memo available`;
  elements.memoNavBadge.hidden = false;
}

function renderEmptyMemo() {
  state.memo = null;
  elements.memoEmpty.hidden = false;
  elements.memoContent.hidden = true;
  elements.memoTimestamp.textContent = "No memo has been published yet";
  elements.overviewMemoStatus.textContent = "No memo published yet";
  elements.memoNavBadge.hidden = true;
}

async function refreshMemo({ announce = true } = {}) {
  elements.refreshMemoButton.disabled = true;
  try {
    const memo = await request("/morning-memo");
    renderMemo(memo);
    if (announce) showToast("Morning Memo refreshed.");
  } catch (error) {
    if (error.status === 404) {
      renderEmptyMemo();
      if (announce) showToast("No Morning Memo has been published yet.", "neutral");
      return;
    }
    showToast(`Could not refresh the memo: ${error.message}`, "error");
  } finally {
    elements.refreshMemoButton.disabled = false;
  }
}

elements.refreshMemoButton.addEventListener("click", () => refreshMemo());
elements.copyVerificationButton.addEventListener("click", async () => {
  if (!state.memo) return;
  try {
    await navigator.clipboard.writeText(state.memo.verification);
    showToast("Verification value copied.");
  } catch (_error) {
    showToast("Clipboard access is unavailable. Select the value manually.", "neutral");
  }
});

elements.logoutButton.addEventListener("click", async () => {
  elements.logoutButton.disabled = true;
  try {
    await request("/logout", { method: "POST" });
  } finally {
    window.location.replace("/");
  }
});

async function initializeWorkspace() {
  formatDates();
  renderRoute();
  try {
    const session = await request("/session");
    applyAccount(session.account);
    elements.body.classList.remove("is-authenticating");
    elements.authGate.hidden = true;
    await Promise.all([loadTeamNote({ announce: false }), refreshMemo({ announce: false })]);
  } catch (_error) {
    window.location.replace("/?expired=1");
  }
}

initializeWorkspace();
