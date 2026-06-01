const $ = (id) => document.getElementById(id);

let currentTicket = "";

document.addEventListener("DOMContentLoaded", () => {
  $("refreshAdmin").addEventListener("click", loadAdmin);
  $("checkpointForm").addEventListener("submit", lookupTicket);
  checkHealth();
  loadAdmin();
  window.setInterval(loadAdmin, 10000);
});

async function checkHealth() {
  try {
    const res = await fetch("/api/health");
    const data = await res.json();
    $("healthDot").classList.toggle("ok", data.ok);
    $("healthText").textContent = data.dry_run_print ? "Dry-run" : "Ready";
  } catch {
    $("healthDot").classList.remove("ok");
    $("healthText").textContent = "Offline";
  }
}

async function loadAdmin() {
  try {
    const [statsRes, intakesRes, logsRes] = await Promise.all([
      fetch("/api/stats"),
      fetch("/api/intakes?limit=160"),
      fetch("/api/logs"),
    ]);
    if (!statsRes.ok || !intakesRes.ok || !logsRes.ok) throw new Error("Admin data unavailable");
    const stats = await statsRes.json();
    const intakes = await intakesRes.json();
    const logs = await logsRes.text();

    $("stats").innerHTML = [
      statBlock("Total", stats.total),
      statBlock("Avg age", stats.average_age),
      statBlock("Youngest", stats.youngest ?? "-"),
      statBlock("Oldest", stats.oldest ?? "-"),
    ].join("");
    $("intakeRows").innerHTML = intakes.map(rowTemplate).join("");
    bindTableButtons();
    $("logs").textContent = logs;
  } catch (error) {
    toast(error.message);
  }
}

async function lookupTicket(event) {
  event.preventDefault();
  await loadPatron($("ticketCode").value.trim());
}

async function loadPatron(ticketCode) {
  if (!ticketCode) return;
  try {
    const res = await fetch(`/api/staff/${encodeURIComponent(ticketCode)}`);
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Ticket not found");
    currentTicket = data.ticket_code;
    $("ticketCode").value = data.ticket_code;
    $("checkpointMessage").textContent = `${data.name} is ${data.house_status}.`;
    renderDetail(data);
  } catch (error) {
    $("checkpointMessage").textContent = error.message;
    toast(error.message);
  }
}

function renderDetail(patron) {
  const prizeReady = patron.prize_eligible && patron.hunt_total > 0 && patron.hunt_passed >= patron.hunt_total;
  $("patronDetail").classList.remove("hidden");
  $("patronDetail").innerHTML = `
    <div class="detail-main">
      <div>
        <p class="eyebrow">${escapeHtml(patron.ticket_code)}</p>
        <h2>${escapeHtml(patron.name)} <span class="muted-inline">${escapeHtml(patron.haunt_title)}</span></h2>
        <p class="detail-meta">
          Age ${patron.age} · ${escapeHtml(patron.email)} · ${escapeHtml(patron.zip_code)} · ${escapeHtml(patron.favorite_costume)}
        </p>
      </div>
      <div class="detail-actions">
        <button class="button primary" data-action="check-in" type="button">Check In</button>
        <button class="button secondary" data-action="check-out" type="button">Check Out</button>
        <button class="button secondary" data-action="print" type="button">Print</button>
      </div>
    </div>
    <div class="detail-stats">
      ${statBlock("House", patron.house_status)}
      ${statBlock("Inside", formatDuration(patron.time_inside_seconds))}
      ${statBlock("Hunt", `${patron.hunt_passed}/${patron.hunt_total}`)}
      ${statBlock("Prize", prizeReady ? (patron.prize_awarded_at ? "Awarded" : "Ready") : patron.prize_eligible ? "Eligible" : "N/A")}
    </div>
    <div class="detail-grid">
      <label class="field">
        <span>Scare Level</span>
        <select id="detailScare">
          ${["NO SCARES", "Light", "Medium", "High", "INSANE"].map((level) => `<option value="${level}" ${level === patron.scare_level ? "selected" : ""}>${level}</option>`).join("")}
        </select>
      </label>
      <label class="field notes-field">
        <span>Staff Notes</span>
        <textarea id="detailNotes" rows="4">${escapeHtml(patron.staff_notes || "")}</textarea>
      </label>
      <label class="checkline">
        <input id="detailPrize" type="checkbox" ${patron.prize_awarded_at ? "checked" : ""} ${!patron.prize_eligible ? "disabled" : ""}>
        <span>Prize awarded</span>
      </label>
      <button class="button primary" data-action="save" type="button">Save Changes</button>
    </div>
    <div class="hunt detail-hunt">
      <h3>Scavenger Hunt</h3>
      <ol>
        ${patron.hunt_items.map((item) => `
          <li>
            <strong>${escapeHtml(item.title)}</strong>
            <span>${escapeHtml(item.status)}${item.confidence ? ` · ${item.confidence}%` : ""}</span>
          </li>
        `).join("")}
      </ol>
    </div>
  `;
  document.querySelectorAll("[data-action]").forEach((button) => {
    button.addEventListener("click", () => runPatronAction(button.dataset.action));
  });
}

async function runPatronAction(action) {
  if (!currentTicket) return;
  try {
    let res;
    if (action === "print") {
      res = await fetch(`/api/checkpoint/${encodeURIComponent(currentTicket)}/print`, { method: "POST" });
    } else if (action === "save") {
      res = await fetch(`/api/staff/${encodeURIComponent(currentTicket)}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          scare_level: $("detailScare").value,
          staff_notes: $("detailNotes").value,
          prize_awarded: $("detailPrize").checked,
        }),
      });
    } else {
      res = await fetch(`/api/staff/${encodeURIComponent(currentTicket)}/${action}`, { method: "POST" });
    }
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Action failed");
    toast(data.print_message || "Updated");
    await loadPatron(currentTicket);
    await loadAdmin();
  } catch (error) {
    toast(error.message);
  }
}

function bindTableButtons() {
  document.querySelectorAll("[data-print-ticket]").forEach((button) => {
    button.addEventListener("click", () => runTableAction(button.dataset.printTicket, "print"));
  });
  document.querySelectorAll("[data-open-ticket]").forEach((button) => {
    button.addEventListener("click", () => loadPatron(button.dataset.openTicket));
  });
}

async function runTableAction(ticketCode, action) {
  currentTicket = ticketCode;
  await runPatronAction(action);
}

function rowTemplate(row) {
  const ready = row.print_status !== "pending" && row.ai_status !== "pending";
  return `
    <tr>
      <td>${new Date(row.created_at).toLocaleTimeString()}</td>
      <td>${escapeHtml(row.source)}</td>
      <td><button class="link-button" type="button" data-open-ticket="${escapeHtml(row.ticket_code)}">${escapeHtml(row.name)}</button></td>
      <td>${row.age}</td>
      <td>${escapeHtml(row.email)}</td>
      <td>${escapeHtml(row.zip_code)}</td>
      <td>${escapeHtml(row.scare_level)}</td>
      <td>${formatDuration(row.time_inside_seconds)}</td>
      <td>${row.hunt_passed}/${row.hunt_total}</td>
      <td>${escapeHtml(row.ai_status)}</td>
      <td>${escapeHtml(row.print_status)}</td>
      <td>${escapeHtml(row.house_status)}</td>
      <td>${ready ? `<button class="button secondary table-button" type="button" data-print-ticket="${escapeHtml(row.ticket_code)}">Print</button>` : `<span class="muted-line">Processing</span>`}</td>
    </tr>
  `;
}

function statBlock(label, value) {
  return `<div class="stat"><span>${label}</span><strong>${escapeHtml(value ?? "-")}</strong></div>`;
}

function formatDuration(seconds) {
  if (seconds === null || seconds === undefined) return "-";
  const minutes = Math.floor(seconds / 60);
  const hours = Math.floor(minutes / 60);
  const mins = minutes % 60;
  if (hours) return `${hours}h ${mins}m`;
  return `${mins}m`;
}

function toast(message) {
  const box = $("toast");
  box.textContent = message;
  box.classList.remove("hidden");
  clearTimeout(window.toastTimer);
  window.toastTimer = setTimeout(() => box.classList.add("hidden"), 4200);
}

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, (char) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#039;",
  }[char]));
}
