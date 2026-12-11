// Job Tracker front end: vanilla JavaScript, no framework.
// It talks to the Python server's JSON API with fetch(), then re-renders.

"use strict";

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok && !data.message) {
    throw new Error(data.error || `Request failed (${response.status})`);
  }
  return data;
}

function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text) node.textContent = text; // textContent = no HTML injection risk
  if (className) node.className = className;
  return node;
}

let STATUSES = [];

async function refresh() {
  const data = await api("/api/data");
  STATUSES = data.statuses;
  renderStatusOptions();
  renderPipeline(data.applications);
  renderDue(data.due_follow_ups);
  renderCalls(data.calls);
  renderFollowUps(data.follow_ups);
}

function renderStatusOptions() {
  const select = document.getElementById("status-select");
  select.replaceChildren(...STATUSES.map((s) => {
    const option = el("option", s);
    option.value = s;
    return option;
  }));
}

function renderPipeline(applications) {
  const pipeline = document.getElementById("pipeline");
  pipeline.replaceChildren(...STATUSES.map((status) => {
    const stage = el("div", null, "stage");
    const jobs = applications.filter((a) => a.status === status);
    stage.append(el("h3", `${status} (${jobs.length})`));
    if (!jobs.length) stage.append(el("p", "—", "empty"));
    for (const job of jobs) stage.append(jobCard(job));
    return stage;
  }));
}

function jobCard(job) {
  const card = el("div", null, "job");
  card.append(el("strong", job.company));
  if (job.role) card.append(el("span", job.role, "role"));

  const select = document.createElement("select");
  select.setAttribute("aria-label", `Status for ${job.company}`);
  for (const status of STATUSES) {
    const option = el("option", status);
    option.value = status;
    option.selected = status === job.status;
    select.append(option);
  }
  select.addEventListener("change", async () => {
    await api(`/api/applications/${job.id}/status`, {
      method: "POST",
      body: JSON.stringify({ status: select.value }),
    });
    refresh();
  });
  card.append(select);

  const remove = el("button", "Delete", "small danger");
  remove.addEventListener("click", async () => {
    await api(`/api/applications/${job.id}`, { method: "DELETE" });
    refresh();
  });
  card.append(remove);
  return card;
}

function renderDue(due) {
  const list = document.getElementById("due-list");
  if (!due.length) {
    list.replaceChildren(el("li", "Nothing due today.", "empty"));
    return;
  }
  list.replaceChildren(...due.map((f) =>
    el("li", `${f.company} — ${f.task} (due ${f.due_date})`)));
}

function renderCalls(calls) {
  const list = document.getElementById("call-list");
  if (!calls.length) {
    list.replaceChildren(el("li", "No calls logged yet.", "empty"));
    return;
  }
  list.replaceChildren(...calls.map((c) => {
    const when = new Date(c.called_at).toLocaleString();
    const who = c.caller ? `${c.caller} from ` : "";
    const about = c.notes ? ` — ${c.notes}` : "";
    return el("li", `${when}: ${who}${c.company}${about}`);
  }));
}

function renderFollowUps(followUps) {
  const list = document.getElementById("follow-up-list");
  if (!followUps.length) {
    list.replaceChildren(el("li", "No open follow-ups.", "empty"));
    return;
  }
  list.replaceChildren(...followUps.map((f) => {
    const item = el("li", `${f.company} — ${f.task} (due ${f.due_date})`);
    const done = el("button", "Done", "small");
    done.addEventListener("click", async () => {
      await api(`/api/follow-ups/${f.id}/complete`, { method: "POST", body: "{}" });
      refresh();
    });
    item.append(done);
    return item;
  }));
}

// --- forms -------------------------------------------------------------
document.getElementById("agent-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const input = document.getElementById("agent-input");
  const message = document.getElementById("agent-message");
  const result = await api("/api/agent", {
    method: "POST",
    body: JSON.stringify({ command: input.value }),
  });
  message.textContent = result.message;
  if (result.ok) input.value = "";
  refresh();
});

function formHandler(formId, path) {
  document.getElementById(formId).addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.target;
    await api(path, {
      method: "POST",
      body: JSON.stringify(Object.fromEntries(new FormData(form))),
    });
    form.reset();
    refresh();
  });
}
formHandler("application-form", "/api/applications");
formHandler("call-form", "/api/calls");

refresh().catch((error) => {
  document.getElementById("agent-message").textContent =
    `Could not load data: ${error.message}`;
});
