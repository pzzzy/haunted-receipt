const state = { stream: null, photoDataUrl: "", intakeId: "", publicBaseUrl: "" };
const $ = (id) => document.getElementById(id);

document.addEventListener("DOMContentLoaded", () => {
  $("startCamera").addEventListener("click", startCamera);
  $("capturePhoto").addEventListener("click", capturePhoto);
  $("photoUpload").addEventListener("change", uploadPhoto);
  $("intakeForm").addEventListener("submit", submitSelf);
  checkHealth();
  updateCameraReadiness();
});

async function checkHealth() {
  try {
    const res = await fetch("/api/health");
    const data = await res.json();
    $("healthDot").classList.toggle("ok", data.ok);
    $("healthText").textContent = "Ready";
    state.publicBaseUrl = data.public_base_url || "";
    updateCameraReadiness();
  } catch {
    $("healthText").textContent = "Offline";
  }
}

async function startCamera() {
  const blocked = cameraBlockedReason();
  if (blocked) {
    setCameraMessage("Secure camera URL needed", blocked);
    return;
  }
  try {
    setCameraMessage("Opening camera", "Choose Allow when your browser asks.");
    state.stream = await navigator.mediaDevices.getUserMedia({
      video: { facingMode: "user", width: { ideal: 1280 }, height: { ideal: 1280 } },
      audio: false,
    });
    $("camera").srcObject = state.stream;
    await $("camera").play().catch(() => {});
    document.querySelector(".camera-frame").classList.add("streaming");
    setCameraMessage("Camera active", "Line up your face and capture.");
  } catch (error) {
    setCameraMessage("Camera unavailable", cameraErrorMessage(error));
  }
}

function capturePhoto() {
  const video = $("camera");
  if (!video.videoWidth) {
    toast("Start the camera or upload a photo first.");
    return;
  }
  const canvas = $("snapshot");
  const side = Math.min(video.videoWidth, video.videoHeight);
  const sx = (video.videoWidth - side) / 2;
  const sy = (video.videoHeight - side) / 2;
  canvas.getContext("2d").drawImage(video, sx, sy, side, side, 0, 0, canvas.width, canvas.height);
  state.photoDataUrl = canvas.toDataURL("image/jpeg", 0.88);
  document.querySelector(".camera-frame").classList.add("has-image");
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
      const side = Math.min(image.width, image.height);
      const sx = (image.width - side) / 2;
      const sy = (image.height - side) / 2;
      canvas.getContext("2d").drawImage(image, sx, sy, side, side, 0, 0, canvas.width, canvas.height);
      state.photoDataUrl = canvas.toDataURL("image/jpeg", 0.88);
      document.querySelector(".camera-frame").classList.add("has-image");
      toast("Photo loaded");
    };
    image.src = reader.result;
  };
  reader.readAsDataURL(file);
}

async function submitSelf(event) {
  event.preventDefault();
  if (!state.photoDataUrl) capturePhoto();
  if (!state.photoDataUrl || !$("intakeForm").reportValidity()) return;
  $("submitBtn").disabled = true;
  $("submitBtn").textContent = "Submitting...";
  try {
    const payload = {
      name: $("name").value.trim(),
      age: Number($("age").value),
      email: $("email").value.trim(),
      zip_code: $("zip").value.trim(),
      favorite_costume: $("costume").value.trim(),
      scare_level: $("scareLevel").value,
      marketing_consent: $("marketing").checked,
      photo_data_url: state.photoDataUrl,
      source: "self",
      print_receipt: false,
    };
    const res = await fetch("/api/intakes", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Check-in failed");
    state.intakeId = data.id;
    showTicket(data);
    pollStatus(data.id);
  } catch (error) {
    toast(error.message);
    $("submitBtn").disabled = false;
    $("submitBtn").textContent = "Submit Check-In";
  }
}

function showTicket(data) {
  $("selfFormView").classList.add("hidden");
  $("ticketView").classList.remove("hidden");
  $("ticketTitle").textContent = data.haunt_title;
  $("ticketCode").textContent = data.ticket_code;
}

async function pollStatus(intakeId) {
  for (let attempt = 0; attempt < 120; attempt += 1) {
    await delay(1500);
    const res = await fetch(`/api/intakes/${intakeId}/status`);
    const data = await res.json();
    if (res.ok && data.processing_complete) {
      $("ticketMessage").textContent = "Your receipt is ready for checkpoint printing. Show this code to the host.";
      return;
    }
  }
}

function updateCameraReadiness() {
  const blocked = cameraBlockedReason();
  if (blocked) setCameraMessage("Secure camera URL needed", blocked);
  else setCameraMessage("Tap Start Camera", "Camera permission opens after a tap.");
}

function cameraBlockedReason() {
  const localHost = ["localhost", "127.0.0.1", "::1"].includes(location.hostname);
  if (!window.isSecureContext && !localHost) {
    const secureUrl = state.publicBaseUrl?.startsWith("https://")
      ? `${state.publicBaseUrl}${location.pathname}${location.search}`
      : `https://${location.hostname}:8443${location.pathname}${location.search}`;
    return `Safari and Chrome require HTTPS. Open ${secureUrl}`;
  }
  if (!navigator.mediaDevices?.getUserMedia) return "This browser does not expose camera access here. Use Upload.";
  return "";
}

function setCameraMessage(message, hint) {
  $("cameraMessage").textContent = message;
  $("cameraHint").textContent = hint || "";
}

function cameraErrorMessage(error) {
  if (error?.name === "NotAllowedError") return "Camera permission was denied. Enable camera access in browser settings.";
  if (error?.name === "NotFoundError") return "No camera was found. Use Upload.";
  return "Camera could not start. Use Upload or retry.";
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
