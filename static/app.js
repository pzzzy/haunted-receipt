const state = {
  stream: null,
  photoDataUrl: "",
  lastIntakeId: "",
  publicBaseUrl: "",
  station: localStorage.getItem("hauntedStation") || `station-${Math.random().toString(16).slice(2, 6)}`,
};

localStorage.setItem("hauntedStation", state.station);

const $ = (id) => document.getElementById(id);

document.addEventListener("DOMContentLoaded", () => {
  $("startCamera").addEventListener("click", startCamera);
  $("capturePhoto").addEventListener("click", capturePhoto);
  $("photoUpload").addEventListener("change", uploadPhoto);
  $("intakeForm").addEventListener("submit", (event) => submitIntake(event, false));
  $("mockBtn").addEventListener("click", (event) => submitIntake(event, true));
  $("resetBtn").addEventListener("click", resetForm);
  updateCameraReadiness();
  checkHealth();
  setInterval(checkHealth, 15000);
});

async function checkHealth() {
  try {
    const res = await fetch("/api/health");
    const data = await res.json();
    $("healthDot").classList.toggle("ok", data.ok);
    $("healthText").textContent = data.dry_run_print ? "Dry-run" : "Ready";
    state.publicBaseUrl = data.public_base_url || "";
    updateCameraReadiness();
  } catch {
    $("healthDot").classList.remove("ok");
    $("healthText").textContent = "Offline";
  }
}

async function startCamera() {
  if (state.stream) return;
  const blocked = cameraBlockedReason();
  if (blocked) {
    setCameraMessage("Secure camera URL needed", blocked);
    toast("Open the HTTPS camera URL");
    return;
  }
  try {
    setCameraMessage("Opening camera", "Choose Allow when your browser asks.");
    state.stream = await navigator.mediaDevices.getUserMedia({
      video: {
        facingMode: "user",
        width: { ideal: 1280 },
        height: { ideal: 1280 },
      },
      audio: false,
    });
    $("camera").srcObject = state.stream;
    await $("camera").play().catch(() => {});
    document.querySelector(".camera-frame").classList.add("streaming");
    setCameraMessage("Camera active", "Line up the patron and capture.");
    toast("Camera active");
  } catch (error) {
    const message = cameraErrorMessage(error);
    setCameraMessage("Camera unavailable", message);
    toast(message);
  }
}

function capturePhoto() {
  const video = $("camera");
  if (!video.videoWidth) {
    toast("Start the camera or upload a photo first.");
    return;
  }
  const canvas = $("snapshot");
  const ctx = canvas.getContext("2d");
  const side = Math.min(video.videoWidth, video.videoHeight);
  const sx = (video.videoWidth - side) / 2;
  const sy = (video.videoHeight - side) / 2;
  ctx.drawImage(video, sx, sy, side, side, 0, 0, canvas.width, canvas.height);
  state.photoDataUrl = canvas.toDataURL("image/jpeg", 0.88);
  document.querySelector(".camera-frame").classList.add("has-image");
  restoreLiveCameraSoon();
  toast("Photo captured");
}

function uploadPhoto(event) {
  const file = event.target.files && event.target.files[0];
  if (!file) return;
  const reader = new FileReader();
  reader.onload = () => {
    const image = new Image();
    image.onload = () => {
      const canvas = $("snapshot");
      const ctx = canvas.getContext("2d");
      const side = Math.min(image.width, image.height);
      const sx = (image.width - side) / 2;
      const sy = (image.height - side) / 2;
      ctx.drawImage(image, sx, sy, side, side, 0, 0, canvas.width, canvas.height);
      state.photoDataUrl = canvas.toDataURL("image/jpeg", 0.88);
      document.querySelector(".camera-frame").classList.add("has-image");
      toast("Photo loaded");
    };
    image.src = reader.result;
  };
  reader.readAsDataURL(file);
}

async function submitIntake(event, forceMock) {
  event.preventDefault();
  if (!state.photoDataUrl) {
    capturePhoto();
  }
  if (!state.photoDataUrl) return;

  const form = $("intakeForm");
  if (!form.reportValidity()) return;
  const button = forceMock ? $("mockBtn") : $("submitBtn");
  setBusy(true);
  button.textContent = forceMock ? "Testing..." : "Creating...";

  const payload = {
    name: $("name").value.trim(),
    age: Number($("age").value),
    email: $("email").value.trim(),
    zip_code: $("zip").value.trim(),
    favorite_costume: $("costume").value.trim(),
    scare_level: $("scareLevel").value,
    marketing_consent: $("marketing").checked,
    photo_data_url: state.photoDataUrl,
    station: state.station,
    print_receipt: true,
    force_mock_ai: forceMock,
  };

  try {
    const res = await fetch("/api/intakes", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) {
      throw new Error(data.detail || "Receipt creation failed");
    }
    showResult(data);
    toast(`${data.ticket_code} queued`);
    pollIntake(data.id);
  } catch (error) {
    toast(error.message);
  } finally {
    setBusy(false);
    $("submitBtn").textContent = "Create Receipt";
    $("mockBtn").textContent = "Mock Test";
  }
}

function showResult(data) {
  state.lastIntakeId = data.id;
  $("latestTitle").textContent = data.haunt_title;
  $("resultState").classList.add("hidden");
  $("result").classList.remove("hidden");
  $("processingNote").classList.toggle("hidden", data.processing_complete);
  $("receiptPreview").classList.toggle("hidden", !data.processing_complete);
  if (data.processing_complete) {
    $("receiptPreview").src = `${data.receipt_url}?t=${Date.now()}`;
  }
  $("downloadReceipt").href = data.receipt_url;
  $("huntLevel").textContent = `${data.scare_level.toUpperCase()} Scavenger Hunt`;
  $("huntList").innerHTML = data.hunt_items.map((item) => `<li><strong>${escapeHtml(item.title)}</strong><span>${escapeHtml(item.description)}</span></li>`).join("");
}

async function pollIntake(intakeId) {
  for (let attempt = 0; attempt < 120; attempt += 1) {
    await delay(1500);
    try {
      const res = await fetch(`/api/intakes/${intakeId}/status`);
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Status check failed");
      showResult(data);
      if (data.processing_complete || ["error", "fallback"].includes(data.ai_status) && data.processing_complete) {
        toast(data.print_message || data.print_status || "Receipt ready");
        return;
      }
    } catch (error) {
      toast(error.message);
      return;
    }
  }
  toast("Still processing. Check Admin from another device.");
}

function resetForm() {
  $("intakeForm").reset();
  $("marketing").checked = true;
  state.photoDataUrl = "";
  state.lastIntakeId = "";
  document.querySelector(".camera-frame").classList.remove("has-image");
  updateCameraReadiness();
  $("result").classList.add("hidden");
  $("resultState").classList.remove("hidden");
  $("processingNote").classList.add("hidden");
  $("receiptPreview").classList.add("hidden");
  $("latestTitle").textContent = "Awaiting entry";
  $("name").focus();
}

function updateCameraReadiness() {
  const blocked = cameraBlockedReason();
  if (blocked) {
    setCameraMessage("Secure camera URL needed", blocked);
    return;
  }
  if (!navigator.mediaDevices?.getUserMedia) {
    setCameraMessage("Camera unsupported", "Use Upload on this browser.");
    return;
  }
  setCameraMessage("Tap Start Camera", "Camera permission opens after a tap.");
}

function cameraBlockedReason() {
  const localHost = ["localhost", "127.0.0.1", "::1"].includes(location.hostname);
  if (!window.isSecureContext && !localHost) {
    const secureUrl = state.publicBaseUrl?.startsWith("https://")
      ? `${state.publicBaseUrl}${location.pathname}${location.search}`
      : `https://${location.hostname}:8443${location.pathname}${location.search}`;
    return `Safari and Chrome require HTTPS. Open ${secureUrl}`;
  }
  if (!navigator.mediaDevices?.getUserMedia) {
    return "This browser does not expose camera access here. Use Upload.";
  }
  return "";
}

function setCameraMessage(message, hint) {
  $("cameraMessage").textContent = message;
  $("cameraHint").textContent = hint || "";
}

function cameraErrorMessage(error) {
  if (error?.name === "NotAllowedError") return "Camera permission was denied. Enable camera access in browser settings.";
  if (error?.name === "NotFoundError") return "No camera was found. Use Upload or check the tablet camera.";
  if (error?.name === "NotReadableError") return "Camera is busy in another app. Close it and try again.";
  return "Camera could not start. Use Upload or retry.";
}

function setBusy(isBusy) {
  ["submitBtn", "mockBtn"].forEach((id) => {
    $(id).disabled = isBusy;
  });
}

function restoreLiveCameraSoon() {
  if (!state.stream) return;
  window.clearTimeout(window.liveCameraTimer);
  window.liveCameraTimer = window.setTimeout(() => {
    document.querySelector(".camera-frame").classList.remove("has-image");
    setCameraMessage("Camera active", "Photo saved. Ready for another capture.");
  }, 900);
}

function delay(ms) {
  return new Promise((resolve) => window.setTimeout(resolve, ms));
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
