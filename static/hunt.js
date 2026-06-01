const huntState = {
  stream: null,
  photoDataUrl: "",
  intakeId: "",
  selectedIndex: 1,
  items: [],
};

const $ = (id) => document.getElementById(id);

document.addEventListener("DOMContentLoaded", async () => {
  const match = location.pathname.match(/\/hunt\/([^/]+)/);
  if (!match) {
    showResult(false, "Bad hunt link.");
    return;
  }
  huntState.intakeId = match[1];
  $("huntStart").addEventListener("click", startCamera);
  $("huntCapture").addEventListener("click", capturePhoto);
  $("huntUpload").addEventListener("change", uploadPhoto);
  $("huntSubmit").addEventListener("click", submitProof);
  updateCameraReadiness();
  await loadHunt();
});

async function loadHunt() {
  const res = await fetch(`/api/hunts/${huntState.intakeId}`);
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || "Hunt not found");
  huntState.items = data.items;
  $("huntPatron").textContent = data.patron;
  const passedCount = data.items.filter((item) => item.status === "passed").length;
  $("huntStatus").textContent = `${passedCount}/${data.items.length} passed`;
  $("huntDot").classList.toggle("ok", passedCount === data.items.length);
  $("huntItems").innerHTML = data.items.map((item) => `
    <button class="hunt-item ${item.status === "passed" ? "passed" : ""}" data-index="${item.index}" type="button">
      <strong>${item.index}. ${escapeHtml(item.title)}</strong>
      <span>${escapeHtml(item.status.replace("_", " "))}</span>
    </button>
  `).join("");
  document.querySelectorAll(".hunt-item").forEach((button) => {
    button.addEventListener("click", () => selectItem(Number(button.dataset.index)));
  });
  const firstOpen = data.items.find((item) => item.status !== "passed") || data.items[0];
  selectItem(firstOpen.index);
}

function selectItem(index) {
  huntState.selectedIndex = index;
  document.querySelectorAll(".hunt-item").forEach((button) => {
    button.classList.toggle("selected", Number(button.dataset.index) === index);
  });
  const item = huntState.items.find((candidate) => candidate.index === index);
  $("selectedItem").textContent = item ? item.description : "";
}

async function startCamera() {
  if (huntState.stream) return;
  const blocked = cameraBlockedReason();
  if (blocked) {
    setCameraMessage("Secure camera URL needed", blocked);
    toast("Open the HTTPS camera URL");
    return;
  }
  try {
    setCameraMessage("Opening camera", "Choose Allow when your browser asks.");
    huntState.stream = await navigator.mediaDevices.getUserMedia({
      video: { facingMode: { ideal: "environment" }, width: { ideal: 1280 }, height: { ideal: 1280 } },
      audio: false,
    });
    $("huntCamera").srcObject = huntState.stream;
    await $("huntCamera").play().catch(() => {});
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
  const video = $("huntCamera");
  if (!video.videoWidth) {
    toast("Start the camera or upload a photo first.");
    return;
  }
  const canvas = $("huntSnapshot");
  const ctx = canvas.getContext("2d");
  const side = Math.min(video.videoWidth, video.videoHeight);
  ctx.drawImage(video, (video.videoWidth - side) / 2, (video.videoHeight - side) / 2, side, side, 0, 0, canvas.width, canvas.height);
  huntState.photoDataUrl = canvas.toDataURL("image/jpeg", 0.9);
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
      const canvas = $("huntSnapshot");
      const ctx = canvas.getContext("2d");
      const side = Math.min(image.width, image.height);
      ctx.drawImage(image, (image.width - side) / 2, (image.height - side) / 2, side, side, 0, 0, canvas.width, canvas.height);
      huntState.photoDataUrl = canvas.toDataURL("image/jpeg", 0.9);
      document.querySelector(".camera-frame").classList.add("has-image");
      toast("Proof loaded");
    };
    image.src = reader.result;
  };
  reader.readAsDataURL(file);
}

async function submitProof() {
  if (!huntState.photoDataUrl) capturePhoto();
  if (!huntState.photoDataUrl) return;
  $("huntSubmit").disabled = true;
  $("huntSubmit").textContent = "Checking...";
  try {
    const res = await fetch(`/api/hunts/${huntState.intakeId}/proof`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ item_index: huntState.selectedIndex, photo_data_url: huntState.photoDataUrl }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Proof failed");
    showResult(data.passed, data.message, data.confidence);
    huntState.photoDataUrl = "";
    document.querySelector(".camera-frame").classList.remove("has-image");
    await loadHunt();
  } catch (error) {
    showResult(false, error.message);
  } finally {
    $("huntSubmit").disabled = false;
    $("huntSubmit").textContent = "Submit Proof";
  }
}

function showResult(passed, message, confidence = 0) {
  $("huntResult").classList.remove("hidden");
  $("huntResult").classList.toggle("passed", passed);
  $("huntResult").innerHTML = `<strong>${passed ? "Passed" : "Try again"}</strong><span>${escapeHtml(message)} ${confidence ? `(${confidence}%)` : ""}</span>`;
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
  $("huntCameraMessage").textContent = message;
  $("huntCameraHint").textContent = hint || "";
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
