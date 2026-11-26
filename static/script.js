// script.js - talks to the Flask backend with fetch() and draws the results
const CATS = ["Network", "Printer", "Software", "Server", "Account", "Other"];
const $ = id => document.getElementById(id);
const esc = s => String(s).replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
let current = null;   // last analysis result

async function post(url, body) {
  const res = await fetch(url, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body || {})});
  return {ok: res.ok, data: await res.json()};
}

function setMode() {                       // UI / NON-UI toggle
  const ui = $("modeUI").checked;
  $("uiView").classList.toggle("d-none", !ui || !current);
  $("consoleView").classList.toggle("d-none", ui || !current);
}

async function analyze() {
  const ticket = $("ticket").value.trim();
  if (!ticket) { alert("Please type a ticket first."); return; }
  $("analyzeBtn").disabled = true;
  const {ok, data} = await post("/analyze", {ticket});
  $("analyzeBtn").disabled = false;
  if (!ok) { alert(data.error); return; }
  current = data;
  renderUI(data);
  renderConsole(data);
  $("placeholder").classList.add("d-none");
  $("correctBox").classList.remove("d-none");
  $("correctForm").classList.add("d-none");
  $("correctMsg").textContent = "";
  $("correctSelect").innerHTML = CATS.filter(c => c !== data.category).map(c => `<option>${c}</option>`).join("");
  setMode();
  loadFeedback();
}

function renderUI(r) {
  const bars = CATS.map(c => {
    const p = r.scores[c], top = c === r.category;
    return `<div class="mb-2"><div class="d-flex justify-content-between small"><span>${c}${top ? " ✅" : ""}</span><span>${p}%</span></div>
      <div class="progress"><div class="progress-bar ${top ? "bg-primary" : "bg-secondary"}" style="width:${p}%"></div></div></div>`;
  }).join("");
  const chips = r.keywords.map(k => `<span class="chip">${esc(k.term)} <small>${k.tfidf}</small></span>`).join("") || "<span class='text-muted'>No keywords found.</span>";
  const steps = r.steps.map(s => `<li class="list-group-item"><b>${esc(s[0])}</b> <span class="text-muted">– ${esc(s[1])}</span> ✔️</li>`).join("");
  const privacyClass = Object.keys(r.pii_found).length ? "bg-danger" : "bg-success";

  $("uiView").innerHTML = `
    <div class="row g-2 mb-3">
      <div class="col-6 col-md-3"><div class="card card-body"><div class="stat-label">Category</div><div class="stat-value">${r.category}</div></div></div>
      <div class="col-6 col-md-3"><div class="card card-body"><div class="stat-label">Confidence</div><div class="stat-value">${r.confidence}%</div></div></div>
      <div class="col-6 col-md-3"><div class="card card-body"><div class="stat-label">Priority</div><div class="stat-value"><span class="badge prio-${r.priority}">${r.priority}</span></div></div></div>
      <div class="col-6 col-md-3"><div class="card card-body"><div class="stat-label">Assigned team</div><div class="fw-bold small mt-1">${r.team}</div></div></div>
    </div>
    <div class="card shadow-sm mb-3"><div class="card-body"><h6>Probability scores</h6>${bars}</div></div>
    <div class="card shadow-sm mb-3"><div class="card-body"><h6>Explainability – important words (TF-IDF score)</h6>${chips}
      <div class="small text-muted mt-2">Priority rule matched: "${esc(r.priority_reason)}"</div></div></div>
    <div class="card shadow-sm mb-3"><div class="card-body"><h6>Privacy check <span class="badge ${privacyClass}">${r.privacy_status}</span></h6>
      <div class="pii-box mb-2"><b>Original:</b> ${esc(r.original)}</div>
      <div class="pii-box"><b>Sanitized (used for AI):</b> ${esc(r.sanitized)}</div></div></div>
    <div class="card shadow-sm"><div class="card-body"><h6>Processing steps</h6><ul class="list-group list-group-flush">${steps}</ul></div></div>`;
}

function renderConsole(r) {
  const bar = p => "#".repeat(Math.round(p / 5)).padEnd(20, ".");
  const probs = CATS.map(c => `  ${c.padEnd(9)} [${bar(r.scores[c])}] ${r.scores[c]}%`).join("\n");
  const words = r.keywords.map(k => `${k.term} (${k.tfidf})`).join(", ") || "none";
  $("consoleView").textContent =
`$ analyze_ticket --id ${r.id}

[PRIVACY]  ${r.privacy_status}
  original  : ${r.original}
  sanitized : ${r.sanitized}

[CLASSIFY] category   : ${r.category}
           confidence : ${r.confidence}%
${probs}

[EXPLAIN]  ${words}

[PRIORITY] ${r.priority}   (rule: "${r.priority_reason}")
[TEAM]     ${r.team}

[STEPS]
${r.steps.map(s => "  " + s[0] + " -> " + s[1]).join("\n")}`;
}

async function saveCorrection() {      // Human-in-the-Loop
  const category = $("correctSelect").value;
  const {ok, data} = await post("/correct", {id: current.id, category});
  if (!ok) { alert(data.error); return; }
  $("correctMsg").textContent = `Saved: AI predicted ${current.category}, corrected to ${category}.`;
  $("correctForm").classList.add("d-none");
  loadFeedback();
}

async function loadFeedback() {
  const body = $("feedbackBody");
  if (!body) return;
  const history = await (await fetch("/api/history")).json();
  const rows = history.filter(h => h.correction);
  body.innerHTML = rows.length
    ? rows.map(h => `<tr><td>${h.id}</td><td>${esc(h.ticket)}</td><td>${h.category}</td><td><b>${h.correction}</b></td></tr>`).join("")
    : '<tr><td colspan="4" class="text-muted">No corrections yet.</td></tr>';
}

document.addEventListener("DOMContentLoaded", () => {
  if ($("ticket")) {                    // dashboard page
    $("analyzeBtn").onclick = analyze;
    $("clearBtn").onclick = () => {
      $("ticket").value = ""; current = null;
      $("uiView").classList.add("d-none"); $("consoleView").classList.add("d-none");
      $("correctBox").classList.add("d-none"); $("placeholder").classList.remove("d-none");
    };
    document.querySelectorAll(".example").forEach(b => b.onclick = () => { $("ticket").value = b.dataset.text; analyze(); });
    $("modeUI").onchange = setMode; $("modeConsole").onchange = setMode;
    $("correctToggle").onclick = () => $("correctForm").classList.toggle("d-none");
    $("correctSave").onclick = saveCorrection;
    loadFeedback();
  }
  if ($("clearHistoryBtn")) {           // dashboard + history page
    $("clearHistoryBtn").onclick = async () => {
      if (!confirm("Clear all ticket history?")) return;
      await post("/clear_history");
      if ($("ticket")) { $("correctBox").classList.add("d-none"); loadFeedback(); } else location.reload();
    };
  }
});
