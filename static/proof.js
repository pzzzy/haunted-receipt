const proofState = {
  stream: null,
  photoDataUrl: "",
  intakeId: "",
  itemIndex: "",
};

const $ = (id) => document.getElementById(id);

document.addEventListener("DOMContentLoaded", async () => {
  const match = location.pathname.match(/\/proof\/([^/]+)\/(\d+)/);
  if (!match) {
    showResult(false, "Bad proof link.");
    return;
  }
  proofState.intakeId = match[1];
  proofState.itemIndex = match[2];
  $("proofStart").addEventListener("click", startCamera);
  $("proofCapture").addEventListener("click", capturePhoto);
  $("proofUpload").addEventListener("change", uploadPhoto);
  $("proofSubmit").addEventListener("click", submitProof);
  updateCameraReadiness();
  await loadTarget();
});

async function loadTarget() {
  const res = await fetch(`/api/proofs/${proofState.intakeId}/${proofState.itemIndex}`);
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || "Proof item not found");
  $("proofTitle").textContent = data.item_title;
  $("proofDescription").textContent = data.item_description;
  $("proofStatus").textContent = data.latest_status === "passed" ? "Passed" : "Ready";
  $("proofDot").classList.toggle("ok", data.latest_status === "passed");
}

async function startCamera() {
  if (proofState.stream) return;
  const blocked = cameraBlockedReason();
  if (blocked) {
    setCameraMessage("Secure camera URL needed", blocked);
    toast("Open the HTTPS camera URL");
    return;
  }
  try {
    setCameraMessage("Opening camera", "Choose Allow when your browser asks.");
    proofState.stream = await navigator.mediaDevices.getUserMedia({
      video: { facingMode: { ideal: "environment" }, width: { ideal: 1280 }, height: { ideal: 1280 } },
      audio: false,
    });
    $("proofCamera").srcObject = proofState.stream;
    await $("proofCamera").play().catch(() => {});
    document.querySelector(".camera-frame").classList.add("streaming");
    setCameraMessage("Camera active", "Photograph the selected object.");
    toast("Camera active");
  } catch (error) {
    const message = cameraErrorMessage(error);
    setCameraMessage("Camera unavailable", message);
    toast(message);
  }
}

function capturePhoto() {
  const video = $("proofCamera");
  if (!video.videoWidth) {
    toast("Start the camera or upload a photo first.");
    return;
  }
  const canvas = $("proofSnapshot");
  const ctx = canvas.getContext("2d");
  const side = Math.min(video.videoWidth, video.videoHeight);
  ctx.drawImage(video, (video.videoWidth - side) / 2, (video.videoHeight - side) / 2, side, side, 0, 0, canvas.width, canvas.height);
  proofState.photoDataUrl = canvas.toDataURL("image/jpeg", 0.9);
  document.querySelector(".camera-frame").classList.add("has-image");
  toast("Proof captured");
}

function uploadPhoto(event) {
  const file = event.target.files && event.target.files[0];
  if (!file) return;
  const reader = new FileReader();
  reader.onload = () => {
    const image = new Image();
    image.onload = () => {
      const canvas = $("proofSnapshot");
      const ctx = canvas.getContext("2d");
      const side = Math.min(image.width, image.height);
      ctx.drawImage(image, (image.width - side) / 2, (image.height - side) / 2, side, side, 0, 0, canvas.width, canvas.height);
      proofState.photoDataUrl = canvas.toDataURL("image/jpeg", 0.9);
      document.querySelector(".camera-frame").classList.add("has-image");
      toast("Proof loaded");
    };
    image.src = reader.result;
  };
  reader.readAsDataURL(file);
}

async function submitProof() {
  if (!proofState.photoDataUrl) capturePhoto();
  if (!proofState.photoDataUrl) return;
  $("proofSubmit").disabled = true;
  $("proofSubmit").textContent = "Checking...";
  try {
    const res = await fetch(`/api/proofs/${proofState.intakeId}/${proofState.itemIndex}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ photo_data_url: proofState.photoDataUrl }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Proof failed");
    showResult(data.passed, data.message, data.confidence);
  } catch (error) {
    showResult(false, error.message);
  } finally {
    $("proofSubmit").disabled = false;
    $("proofSubmit").textContent = "Submit Proof";
  }
}

function showResult(passed, message, confidence = 0) {
  $("proofResult").classList.remove("hidden");
  $("proofResult").classList.toggle("passed", passed);
  $("proofResult").innerHTML = `<strong>${passed ? "Passed" : "Try again"}</strong><span>${escapeHtml(message)} ${confidence ? `(${confidence}%)` : ""}</span>`;
  $("proofStatus").textContent = passed ? "Passed" : "Try again";
  $("proofDot").classList.toggle("ok", passed);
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
    const secureUrl = `https://${location.hostname}:8443${location.pathname}${location.search}`;
    return `Safari and Chrome require HTTPS. Open ${secureUrl}`;
  }
  if (!navigator.mediaDevices?.getUserMedia) {
    return "This browser does not expose camera access here. Use Upload.";
  }
  return "";
}

function setCameraMessage(message, hint) {
  $("proofCameraMessage").textContent = message;
  $("proofCameraHint").textContent = hint || "";
}

function cameraErrorMessage(error) {
  if (error?.name === "NotAllowedError") return "Camera permission was denied. Enable camera access in browser settings.";
  if (error?.name === "NotFoundError") return "No camera was found. Use Upload or check the tablet camera.";
  if (error?.name === "NotReadableError") return "Camera is busy in another app. Close it and try again.";
  return "Camera could not start. Use Upload or retry.";
}

function toast(message) {
  const box = $("toast");
  box.textContent = message;
  box.classList.remove("hidden");
  clearTimeout(window.toastTimer);
  window.toastTimer = setTimeout(() => box.classList.add("hidden"), 3200);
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
