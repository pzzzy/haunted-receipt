const $ = (id) => document.getElementById(id);
let currentTicket = "";
let scannerStream = null;
let scannerTimer = 0;
let barcodeDetector = null;
let zxingReader = null;
let zxingControls = null;
let lastScan = "";

document.addEventListener("DOMContentLoaded", () => {
  $("scanForm").addEventListener("submit", (event) => {
    event.preventDefault();
    loadPatron($("scanCode").value.trim());
  });
  $("startScanner").addEventListener("click", startScanner);
  $("stopScanner").addEventListener("click", stopScanner);
  const params = new URLSearchParams(location.search);
  const ticket = params.get("ticket");
  if (ticket) loadPatron(ticket);
  $("scanCode").focus();
  setupDetector();
});

function setupDetector() {
  if (!("BarcodeDetector" in window)) {
    if (window.ZXingBrowser?.BrowserMultiFormatReader) {
      zxingReader = new ZXingBrowser.BrowserMultiFormatReader();
      setScannerMessage("Tap Start Scanner");
      return;
    }
    setScannerMessage("Camera barcode detection is not available in this browser. Type the ticket code.");
    return;
  }
  try {
    barcodeDetector = new BarcodeDetector({ formats: ["code_39", "code_128"] });
    setScannerMessage("Tap Start Scanner");
  } catch {
    if (window.ZXingBrowser?.BrowserMultiFormatReader) {
      zxingReader = new ZXingBrowser.BrowserMultiFormatReader();
      setScannerMessage("Tap Start Scanner");
      return;
    }
    setScannerMessage("Barcode detection is not available here. Type the ticket code.");
  }
}

async function startScanner() {
  if (scannerStream || zxingControls) return;
  if (!barcodeDetector && !zxingReader) {
    setScannerMessage("Barcode detection unavailable. Type the ticket code.");
    return;
  }
  if (!window.isSecureContext && !["localhost", "127.0.0.1", "::1"].includes(location.hostname)) {
    setScannerMessage("Open this page over HTTPS so the phone can use its camera.");
    return;
  }
  if (zxingReader && !barcodeDetector) {
    await startZxingScanner();
    return;
  }
  try {
    scannerStream = await navigator.mediaDevices.getUserMedia({
      video: {
        facingMode: { ideal: "environment" },
        width: { ideal: 1280 },
        height: { ideal: 720 },
      },
      audio: false,
    });
    $("scannerVideo").srcObject = scannerStream;
    await $("scannerVideo").play().catch(() => {});
    document.querySelector(".scanner-box").classList.add("active");
    setScannerMessage("Aim at the linear barcode on the receipt.");
    scanLoop();
  } catch (error) {
    setScannerMessage(cameraErrorMessage(error));
  }
}

function stopScanner() {
  window.clearTimeout(scannerTimer);
  scannerTimer = 0;
  if (zxingControls) {
    zxingControls.stop();
    zxingControls = null;
  }
  if (scannerStream) {
    scannerStream.getTracks().forEach((track) => track.stop());
    scannerStream = null;
  }
  if ($("scannerVideo").srcObject) {
    $("scannerVideo").srcObject.getTracks().forEach((track) => track.stop());
  }
  $("scannerVideo").srcObject = null;
  document.querySelector(".scanner-box").classList.remove("active");
  setScannerMessage("Scanner stopped");
}

async function startZxingScanner() {
  try {
    document.querySelector(".scanner-box").classList.add("active");
    setScannerMessage("Aim at the linear barcode on the receipt.");
    zxingControls = await zxingReader.decodeFromConstraints(
      {
        video: {
          facingMode: { ideal: "environment" },
          width: { ideal: 1280 },
          height: { ideal: 720 },
        },
        audio: false,
      },
      $("scannerVideo"),
      async (result) => {
        const raw = typeof result?.getText === "function" ? result.getText() : result?.text;
        const code = normalizeTicket((raw || "").trim());
        if (code && code !== lastScan) {
          lastScan = code;
          $("scanCode").value = code;
          setScannerMessage(`Scanned ${code}`);
          await loadPatron(code);
          window.setTimeout(() => {
            lastScan = "";
          }, 2500);
        }
      },
    );
  } catch (error) {
    document.querySelector(".scanner-box").classList.remove("active");
    setScannerMessage(cameraErrorMessage(error));
  }
}

async function scanLoop() {
  if (!scannerStream || !barcodeDetector) return;
  try {
    const results = await barcodeDetector.detect($("scannerVideo"));
    const code = normalizeTicket((results[0]?.rawValue || "").trim());
    if (code && code !== lastScan) {
      lastScan = code;
      $("scanCode").value = code;
      setScannerMessage(`Scanned ${code}`);
      await loadPatron(code);
      window.setTimeout(() => {
        lastScan = "";
      }, 2500);
    }
  } catch {
    setScannerMessage("Hold steady and fill the scan box with the barcode.");
  } finally {
    scannerTimer = window.setTimeout(scanLoop, 300);
  }
}

function normalizeTicket(value) {
  const upper = value.toUpperCase();
  const match = upper.match(/HH-\d{6,}-\d{3}/);
  if (match) return match[0];
  const compact = upper.replace(/[^A-Z0-9-]/g, "");
  return compact.startsWith("HH-") ? compact : "";
}

async function loadPatron(ticketCode) {
  ticketCode = normalizeTicket(ticketCode) || ticketCode.toUpperCase();
  if (!ticketCode) return;
  try {
    const res = await fetch(`/api/staff/${encodeURIComponent(ticketCode)}`);
    const patron = await res.json();
    if (!res.ok) throw new Error(patron.detail || "Ticket not found");
    currentTicket = patron.ticket_code;
    $("scanCode").value = patron.ticket_code;
    renderPatron(patron);
  } catch (error) {
    toast(error.message);
  }
}

function renderPatron(patron) {
  const prizeReady = patron.prize_eligible && patron.hunt_total > 0 && patron.hunt_passed >= patron.hunt_total;
  const primaryAction = patron.house_status === "inside" ? "check-out" : "check-in";
  const primaryLabel = patron.house_status === "inside" ? "Check Out" : "Check In";
  $("scanResult").classList.remove("hidden");
  $("scanResult").innerHTML = `
    <div class="scan-hero ${patron.house_status}">
      <p class="eyebrow">${escapeHtml(patron.ticket_code)}</p>
      <h2>${escapeHtml(patron.name)}</h2>
      <strong>${escapeHtml(patron.house_status.toUpperCase())}</strong>
      <span>${formatDuration(patron.time_inside_seconds)} inside · hunt ${patron.hunt_passed}/${patron.hunt_total}</span>
    </div>
    <div class="detail-stats">
      ${statBlock("Age", patron.age)}
      ${statBlock("Scare", patron.scare_level)}
      ${statBlock("Prize", prizeReady ? (patron.prize_awarded_at ? "Awarded" : "Ready") : patron.prize_eligible ? "Eligible" : "N/A")}
      ${statBlock("Print", patron.print_status)}
    </div>
    <div class="detail-actions staff-actions">
      <button class="button primary" data-action="${primaryAction}" type="button">${primaryLabel}</button>
      <button class="button secondary" data-action="${primaryAction === "check-in" ? "check-out" : "check-in"}" type="button">${primaryAction === "check-in" ? "Check Out" : "Check In"}</button>
      <button class="button secondary" data-action="print" type="button">Print</button>
      <button class="button secondary" data-action="prize" type="button" ${!patron.prize_eligible ? "disabled" : ""}>${prizeReady ? "Award Prize" : "Prize Override"}</button>
    </div>
    <p class="proof-description">${escapeHtml(patron.staff_notes || "No staff notes.")}</p>
    <div class="hunt detail-hunt">
      <h3>Hunt Progress</h3>
      <ol>${patron.hunt_items.map((item) => `<li><strong>${escapeHtml(item.title)}</strong><span>${escapeHtml(item.status)}</span></li>`).join("")}</ol>
    </div>
  `;
  document.querySelectorAll("[data-action]").forEach((button) => {
    button.addEventListener("click", () => runAction(button.dataset.action));
  });
}

async function runAction(action) {
  if (!currentTicket) return;
  try {
    let res;
    if (action === "print") {
      res = await fetch(`/api/checkpoint/${encodeURIComponent(currentTicket)}/print`, { method: "POST" });
    } else if (action === "prize") {
      res = await fetch(`/api/staff/${encodeURIComponent(currentTicket)}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ prize_awarded: true }),
      });
    } else {
      res = await fetch(`/api/staff/${encodeURIComponent(currentTicket)}/${action}`, { method: "POST" });
    }
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Action failed");
    toast(data.print_message || "Updated");
    await loadPatron(currentTicket);
  } catch (error) {
    toast(error.message);
  }
}

function setScannerMessage(message) {
  $("scannerMessage").textContent = message;
}

function cameraErrorMessage(error) {
  if (error?.name === "NotAllowedError") return "Camera permission was denied.";
  if (error?.name === "NotFoundError") return "No rear camera was found.";
  return "Camera could not start.";
}

function statBlock(label, value) {
  return `<div class="stat"><span>${label}</span><strong>${escapeHtml(value ?? "-")}</strong></div>`;
}

function formatDuration(seconds) {
  if (seconds === null || seconds === undefined) return "-";
  const minutes = Math.floor(seconds / 60);
  const hours = Math.floor(minutes / 60);
  const mins = minutes % 60;
  return hours ? `${hours}h ${mins}m` : `${mins}m`;
}

function toast(message) {
  const box = $("toast");
  box.textContent = message;
  box.classList.remove("hidden");
  clearTimeout(window.toastTimer);
  window.toastTimer = setTimeout(() => box.classList.add("hidden"), 3600);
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
