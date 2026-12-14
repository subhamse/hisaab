// Hisaab frontend: plain JavaScript, no build step. Talks to the API under /api.
"use strict";

const view = document.getElementById("view");
const money = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 2 });
const fmt = (paise) => money.format(paise / 100);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

let state = { group: null, tab: "expenses" };

// ---------- API ----------

async function api(path, options = {}) {
  const res = await fetch(path, {
    ...options,
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    body: options.body ? JSON.stringify(options.body) : undefined,
  });
  let data = null;
  try { data = await res.json(); } catch (_) { /* empty body */ }
  if (!res.ok) {
    const detail = data && data.detail;
    const msg = Array.isArray(detail) ? detail.map((d) => d.msg).join(", ") : detail;
    const err = new Error(msg || `Request failed (${res.status})`);
    err.status = res.status;
    err.requestId = res.headers.get("X-Request-ID");
    throw err;
  }
  return data;
}

// ---------- small helpers ----------

function toast(msg) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.hidden = false;
  clearTimeout(toast.t);
  toast.t = setTimeout(() => (el.hidden = true), 2500);
}

function showError(err) {
  const ref = err.requestId ? ` (ref ${err.requestId})` : "";
  toast(`${err.message}${ref}`);
}

function recentGroups() {
  try { return JSON.parse(localStorage.getItem("hisaab.recent") || "[]"); } catch (_) { return []; }
}

function rememberGroup(g) {
  try {
    const list = recentGroups().filter((x) => x.id !== g.id);
    list.unshift({ id: g.id, name: g.name });
    localStorage.setItem("hisaab.recent", JSON.stringify(list.slice(0, 10)));
  } catch (_) { /* storage blocked: fine */ }
}

function nameOf(id) {
  const m = state.group.members.find((x) => x.id === Number(id));
  return m ? m.name : "?";
}

function upiLink(member, paise) {
  const params = new URLSearchParams({ pa: member.upi_id, pn: member.name, am: (paise / 100).toFixed(2), cu: "INR", tn: `Hisaab ${state.group.name}` });
  return `upi://pay?${params.toString()}`;
}

// ---------- home ----------

function renderHome() {
  state.group = null;
  const recent = recentGroups();
  view.innerHTML = `
    <section class="card">
      <h1>Split trip expenses with friends</h1>
      <p class="muted">Make a group, share the link on WhatsApp, and everyone adds what they paid. Hisaab works out who pays whom. Add as many expenses as you like.</p>
      <form id="create-form">
        <label for="g-name">Group name</label>
        <input id="g-name" type="text" maxlength="80" placeholder="Goa trip" required>
        <label for="g-members">Who's in it? (names separated by commas)</label>
        <input id="g-members" type="text" placeholder="Subham, Rahul, Priya" required>
        <p class="error" id="create-error" hidden></p>
        <div class="row end"><button type="submit">Create group</button></div>
      </form>
    </section>
    ${recent.length ? `
    <section class="card">
      <h2>Your recent groups</h2>
      <ul class="list">${recent.map((g) => `<li><a href="#/g/${encodeURIComponent(g.id)}">${esc(g.name)}</a></li>`).join("")}</ul>
    </section>` : ""}`;

  document.getElementById("create-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = e.target.querySelector("button");
    const errEl = document.getElementById("create-error");
    const name = document.getElementById("g-name").value.trim();
    const members = document.getElementById("g-members").value.split(",").map((s) => s.trim()).filter(Boolean);
    errEl.hidden = true;
    if (!name) { errEl.textContent = "Give the group a name"; errEl.hidden = false; return; }
    if (members.length < 2) { errEl.textContent = "Add at least two names, separated by commas"; errEl.hidden = false; return; }
    btn.disabled = true;
    try {
      const g = await api("/api/groups", { method: "POST", body: { name, members } });
      rememberGroup(g);
      location.hash = `#/g/${g.id}`;
    } catch (err) {
      errEl.textContent = err.message; errEl.hidden = false;
    } finally { btn.disabled = false; }
  });
}

// ---------- group ----------

async function loadGroup(id) {
  view.innerHTML = `<p class="muted">Loading group…</p>`;
  try {
    state.group = await api(`/api/groups/${encodeURIComponent(id)}`);
    rememberGroup(state.group);
    renderGroup();
  } catch (err) {
    view.innerHTML = `<section class="card"><h1>Group not found</h1><p class="muted">${esc(err.message)}</p><p><a href="#/">Start a new group</a></p></section>`;
  }
}

function renderGroup() {
  const g = state.group;
  view.innerHTML = `
    <section>
      <h1>${esc(g.name)}</h1>
      <div class="row">
        <span class="pill">Total spent ${fmt(g.total_spent_paise)}</span>
        <span class="grow"></span>
        <button class="ghost small" id="share-btn" type="button">Share link</button>
      </div>
    </section>
    <nav class="tabs" role="tablist">
      ${["expenses", "balances", "members"].map((t) => `<button type="button" role="tab" data-tab="${t}" aria-selected="${state.tab === t}">${t[0].toUpperCase() + t.slice(1)}</button>`).join("")}
    </nav>
    <div id="tab-body"></div>`;
  document.querySelectorAll(".tabs button").forEach((b) => b.addEventListener("click", () => { state.tab = b.dataset.tab; renderGroup(); }));
  document.getElementById("share-btn").addEventListener("click", shareGroup);
  ({ expenses: renderExpenses, balances: renderBalances, members: renderMembers })[state.tab]();
}

async function shareGroup() {
  const url = location.href;
  const text = `Add our ${state.group.name} expenses on Hisaab: ${url}`;
  if (navigator.share) {
    try { await navigator.share({ title: "Hisaab", text, url }); return; } catch (_) { /* cancelled */ }
  }
  try { await navigator.clipboard.writeText(url); toast("Link copied. Paste it in your group chat."); }
  catch (_) { window.open(`https://wa.me/?text=${encodeURIComponent(text)}`, "_blank", "noopener"); }
}

function renderExpenses() {
  const g = state.group;
  const body = document.getElementById("tab-body");
  body.innerHTML = `
    <section class="card">
      <h2>Add an expense</h2>
      <form id="exp-form">
        <label for="e-desc">What was it?</label>
        <input id="e-desc" type="text" maxlength="120" placeholder="Dinner at Palolem" required>
        <div class="row">
          <div class="grow"><label for="e-amt">Amount (₹)</label><input id="e-amt" type="number" inputmode="decimal" min="0.01" step="0.01" required></div>
          <div class="grow"><label for="e-paid">Paid by</label>
            <select id="e-paid">${g.members.map((m) => `<option value="${m.id}">${esc(m.name)}</option>`).join("")}</select></div>
        </div>
        <label>Split equally between</label>
        <div class="checks">${g.members.map((m) => `<label><input type="checkbox" name="split" value="${m.id}" checked>${esc(m.name)}</label>`).join("")}</div>
        <p class="error" id="exp-error" hidden></p>
        <div class="row end"><button type="submit">Add expense</button></div>
      </form>
    </section>
    <section class="card">
      <h2>Expenses</h2>
      ${g.expenses.length ? `<ul class="list">${g.expenses.map((e) => `
        <li>
          <div><div>${esc(e.description)}</div><div class="muted">${esc(nameOf(e.paid_by))} paid · split ${Object.keys(e.shares).length} ways</div></div>
          <div class="row"><span class="amount">${fmt(e.amount_paise)}</span><button class="danger small" data-del="${e.id}" type="button" aria-label="Delete ${esc(e.description)}">Delete</button></div>
        </li>`).join("")}</ul>` : `<p class="muted">No expenses yet. Add the first one above.</p>`}
    </section>`;

  document.getElementById("exp-form").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const btn = ev.target.querySelector("button[type=submit]");
    const errEl = document.getElementById("exp-error");
    const split = [...document.querySelectorAll("input[name=split]:checked")].map((c) => Number(c.value));
    const amount = document.getElementById("e-amt").value;
    errEl.hidden = true;
    if (!split.length) { errEl.textContent = "Pick at least one person to split with"; errEl.hidden = false; return; }
    if (!(Number(amount) > 0)) { errEl.textContent = "Enter an amount above zero"; errEl.hidden = false; return; }
    btn.disabled = true;
    try {
      state.group = await api(`/api/groups/${g.id}/expenses`, {
        method: "POST",
        body: { description: document.getElementById("e-desc").value, amount, paid_by: Number(document.getElementById("e-paid").value), split_between: split },
      });
      toast("Expense added");
      renderGroup();
    } catch (err) { errEl.textContent = err.message; errEl.hidden = false; }
    finally { btn.disabled = false; }
  });

  body.querySelectorAll("[data-del]").forEach((b) => b.addEventListener("click", async () => {
    if (!confirm("Delete this expense for everyone in the group?")) return;
    try { state.group = await api(`/api/groups/${g.id}/expenses/${b.dataset.del}`, { method: "DELETE" }); renderGroup(); }
    catch (err) { showError(err); }
  }));
}

function renderBalances() {
  const g = state.group;
  const body = document.getElementById("tab-body");
  const byId = Object.fromEntries(g.members.map((m) => [m.id, m]));
  body.innerHTML = `
    <section class="card">
      <h2>Settle up</h2>
      ${g.settle_up.length ? `<ul class="list">${g.settle_up.map((t, i) => {
        const to = byId[t.to_member];
        return `<li>
          <div>${esc(nameOf(t.from_member))} pays ${esc(nameOf(t.to_member))}</div>
          <div class="row"><span class="amount">${fmt(t.amount_paise)}</span>
            ${to && to.upi_id ? `<a class="pill" href="${esc(upiLink(to, t.amount_paise))}">Pay via UPI</a>` : ""}
            <button class="ghost small" data-settle="${i}" type="button">Mark paid</button></div>
        </li>`;
      }).join("")}</ul>` : `<p class="muted">Everyone is settled up.</p>`}
    </section>
    <section class="card">
      <h2>Balances</h2>
      <ul class="list">${g.members.map((m) => {
        const v = g.balances[m.id] || 0;
        const cls = v > 0 ? "get" : v < 0 ? "owe" : "";
        const label = v > 0 ? "gets back" : v < 0 ? "owes" : "settled";
        return `<li><span>${esc(m.name)}</span><span class="amount ${cls}">${label} ${v ? fmt(Math.abs(v)) : ""}</span></li>`;
      }).join("")}</ul>
    </section>
    ${g.settlements.length ? `<section class="card"><h2>Payments recorded</h2><ul class="list">${g.settlements.map((s) =>
      `<li><span>${esc(nameOf(s.from_member))} paid ${esc(nameOf(s.to_member))}</span><span class="amount">${fmt(s.amount_paise)}</span></li>`).join("")}</ul></section>` : ""}`;

  body.querySelectorAll("[data-settle]").forEach((b) => b.addEventListener("click", async () => {
    const t = g.settle_up[Number(b.dataset.settle)];
    b.disabled = true;
    try {
      state.group = await api(`/api/groups/${g.id}/settlements`, {
        method: "POST",
        body: { from_member: t.from_member, to_member: t.to_member, amount: (t.amount_paise / 100).toFixed(2) },
      });
      toast("Payment recorded");
      renderGroup();
    } catch (err) { showError(err); b.disabled = false; }
  }));
}

function renderMembers() {
  const g = state.group;
  const body = document.getElementById("tab-body");
  body.innerHTML = `
    <section class="card">
      <h2>Members</h2>
      <p class="muted">Add a UPI ID so others get a one-tap "Pay via UPI" button when settling up.</p>
      <ul class="list">${g.members.map((m) => `
        <li><span>${esc(m.name)}</span>
          <form class="row upi-form" data-id="${m.id}">
            <input type="text" name="upi" maxlength="80" placeholder="name@upi" value="${esc(m.upi_id || "")}" aria-label="UPI ID for ${esc(m.name)}" style="width:170px">
            <button class="ghost small" type="submit">Save</button>
          </form></li>`).join("")}</ul>
    </section>
    <section class="card">
      <h2>Add someone</h2>
      <form id="member-form" class="row">
        <input class="grow" id="m-name" type="text" maxlength="40" placeholder="Name" required>
        <button type="submit">Add</button>
      </form>
    </section>`;

  body.querySelectorAll(".upi-form").forEach((f) => f.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await api(`/api/groups/${g.id}/members/${f.dataset.id}`, { method: "PUT", body: { upi_id: f.upi.value.trim() || null } });
      state.group = await api(`/api/groups/${g.id}`);
      toast("UPI ID saved");
      renderGroup();
    } catch (err) { showError(err); }
  }));

  document.getElementById("member-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await api(`/api/groups/${g.id}/members`, { method: "POST", body: { name: document.getElementById("m-name").value } });
      state.group = await api(`/api/groups/${g.id}`);
      toast("Added");
      renderGroup();
    } catch (err) { showError(err); }
  });
}

// ---------- feedback ----------

function setupFeedback() {
  const dialog = document.getElementById("feedback-dialog");
  const form = document.getElementById("feedback-form");
  const errEl = document.getElementById("feedback-error");
  document.getElementById("feedback-btn").addEventListener("click", () => { errEl.hidden = true; dialog.showModal(); });
  document.getElementById("feedback-cancel").addEventListener("click", () => dialog.close());
  form.message.addEventListener("input", () => (errEl.hidden = true));
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const message = form.message.value.trim();
    if (!message) { errEl.textContent = "Write a few words first"; errEl.hidden = false; return; }
    const rating = form.querySelector("input[name=rating]:checked");
    try {
      await api("/api/feedback", {
        method: "POST",
        body: { message, rating: rating ? Number(rating.value) : null, group_id: state.group ? state.group.id : null, page: state.group ? `group:${state.tab}` : "home" },
      });
      form.reset();
      dialog.close();
      toast("Thanks! Feedback sent.");
    } catch (err) { errEl.textContent = err.message; errEl.hidden = false; }
  });
}

// ---------- router ----------

function route() {
  const parts = location.hash.replace(/^#\/?/, "").split("/");
  if (parts[0] === "g" && parts[1]) {
    if (!state.group || state.group.id !== parts[1]) state.tab = "expenses";
    loadGroup(decodeURIComponent(parts[1]));
  } else {
    renderHome();
  }
}

window.addEventListener("hashchange", route);
setupFeedback();
route();
api("/api/version").then((v) => { document.getElementById("version").textContent = `version ${v.version} (${v.commit})`; }).catch(() => {});
