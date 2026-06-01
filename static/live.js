const $ = (id) => document.getElementById(id);

document.addEventListener("DOMContentLoaded", () => {
  loadLive();
  window.setInterval(loadLive, 5000);
});

async function loadLive() {
  const res = await fetch("/api/ops/live");
  const data = await res.json();
  if (!res.ok) return;
  $("liveClock").textContent = new Date(data.time).toLocaleTimeString();
  $("liveCounts").innerHTML = [
    countCard("Inside", data.counts.active),
    countCard("Waiting", data.counts.waiting),
    countCard("Exited", data.counts.exited),
    countCard("Prize Ready", data.counts.prize_ready),
  ].join("");
  $("activeList").innerHTML = data.active.length ? data.active.map(activeCard).join("") : `<p class="muted-line">No patrons currently scanned in.</p>`;
  $("leaderboard").innerHTML = data.leaderboard.length ? data.leaderboard.map((row, index) => leaderCard(row, index)).join("") : `<p class="muted-line">No leaderboard yet.</p>`;
  $("prizeQueue").innerHTML = data.prize_ready.length ? data.prize_ready.map(prizeCard).join("") : `<p class="muted-line">No completed youth hunts waiting for prizes.</p>`;
}

function countCard(label, value) {
  return `<div class="live-count"><span>${label}</span><strong>${value}</strong></div>`;
}

function activeCard(row) {
  const progress = row.hunt_total ? Math.round((row.hunt_passed / row.hunt_total) * 100) : 0;
  return `
    <article class="patron-card">
      <div>
        <strong>${escapeHtml(row.name)}</strong>
        <span>${escapeHtml(row.scare_level)} · ${formatDuration(row.time_inside_seconds)} · age ${row.age}</span>
      </div>
      <div class="progress"><span style="width:${progress}%"></span></div>
      <em>${row.hunt_passed}/${row.hunt_total}</em>
    </article>
  `;
}

function leaderCard(row, index) {
  return `
    <article class="leader-card">
      <b>${index + 1}</b>
      <div>
        <strong>${escapeHtml(row.name)}</strong>
        <span>${row.hunt_passed}/${row.hunt_total} · ${formatDuration(row.time_inside_seconds)}</span>
      </div>
      ${row.prize_eligible && row.hunt_total && row.hunt_passed >= row.hunt_total ? "<em>Prize Ready</em>" : ""}
    </article>
  `;
}

function prizeCard(row) {
  return `
    <article class="leader-card prize-card">
      <b>★</b>
      <div>
        <strong>${escapeHtml(row.name)}</strong>
        <span>Age ${row.age} · ${row.hunt_passed}/${row.hunt_total} · ${escapeHtml(row.house_status)}</span>
      </div>
      <em>${escapeHtml(row.ticket_code)}</em>
    </article>
  `;
}

function formatDuration(seconds) {
  if (seconds === null || seconds === undefined) return "-";
  const minutes = Math.floor(seconds / 60);
  const hours = Math.floor(minutes / 60);
  const mins = minutes % 60;
  return hours ? `${hours}h ${mins}m` : `${mins}m`;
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
