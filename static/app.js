// Surveillance Wall State
let activeCameras = {}; // camera_id -> camera object
let currentFocusCam = null;
let currentGridLayout = "2x2";
let networkIp = "127.0.0.1";
let serverPort = 8000;
let currentWeaponThreshold = 0.42;

// 10-Minute Alert Suppression Cooldown (600,000 ms) for Modal Popups and Audible Alarms
const FRONTEND_ALERT_COOLDOWN_MS = 10 * 60 * 1000;
const _lastFrontendModalAlertTimes = {};

// DOM Elements
const cameraWallGrid = document.getElementById("camera-wall-grid");
const activeCamsCount = document.getElementById("active-cams-count");
const gridBtns = document.querySelectorAll(".grid-btn");

const matchAlertBox = document.getElementById("match-alert-box");
const matchName = document.getElementById("match-name");
const matchCamName = document.getElementById("match-cam-name");
const matchInfo = document.getElementById("match-info");
const matchConfidence = document.getElementById("match-confidence");

const dbStatusBadge = document.getElementById("db-status-badge");
const dbStatusText = document.getElementById("db-status-text");
const dbWarningBanner = document.getElementById("db-warning-banner");
const dbWarningText = document.getElementById("db-warning-text");
const btnDismissDbBanner = document.getElementById("btn-dismiss-db-banner");

// Modals
const alertModal = document.getElementById("alert-modal");
const btnModalClose = document.getElementById("btn-modal-close");
const btnModalResume = document.getElementById("btn-modal-resume");
const modalLiveImg = document.getElementById("modal-live-img");
const modalRegisteredImg = document.getElementById("modal-registered-img");
const modalPersonName = document.getElementById("modal-person-name");
const modalCameraName = document.getElementById("modal-camera-name");
const modalConfidence = document.getElementById("modal-confidence");
const modalDetails = document.getElementById("modal-details");

// Weapon Alert Modal
const weaponAlertModal = document.getElementById("weapon-alert-modal");
const modalWeaponImg = document.getElementById("modal-weapon-img");
const modalWeaponType = document.getElementById("modal-weapon-type");
const modalWeaponConfidence = document.getElementById("modal-weapon-confidence");
const modalWeaponCam = document.getElementById("modal-weapon-cam");
const btnCloseWeaponModal = document.getElementById("btn-close-weapon-modal");
const btnResumeWeapon = document.getElementById("btn-resume-weapon");

const addCameraModal = document.getElementById("add-camera-modal");
const btnOpenAddCamera = document.getElementById("btn-open-add-camera");
const btnCloseAddCamera = document.getElementById("btn-close-add-camera");
const tabBtns = document.querySelectorAll(".tab-btn");
const tabContents = document.querySelectorAll(".tab-content");

const inputMobileUrl = document.getElementById("input-mobile-url");
const mobileQrCode = document.getElementById("mobile-qr-code");
const mobileCamNameInput = document.getElementById("mobile-cam-name");
const cctvNameInput = document.getElementById("cctv-name");
const cctvUrlInput = document.getElementById("cctv-url");
const selectWebcamDevice = document.getElementById("select-webcam-device");
const webcamCamNameInput = document.getElementById("webcam-cam-name");

// Watchlist Form
const uploadForm = document.getElementById("upload-form");
const personName = document.getElementById("person-name");
const personDetails = document.getElementById("person-details");
const personFile = document.getElementById("person-file");
const dropzoneContent = document.getElementById("dropzone-content");
const imagePreview = document.getElementById("image-preview");
const btnSubmitText = document.getElementById("btn-submit-text");
const personsCount = document.getElementById("persons-count");
const personsTbody = document.getElementById("persons-tbody");
const btnRefreshPersons = document.getElementById("btn-refresh-persons");

// Logs Table
const logsTbody = document.getElementById("logs-tbody");
const btnRefreshAlerts = document.getElementById("btn-refresh-alerts");
const btnClearLogs = document.getElementById("btn-clear-logs");

// ---------------- INITIALIZATION ----------------
function setupEventListeners() {
  // Global event listeners hook
}

async function initApp() {
  await fetchNetworkInfo();
  await checkStatus();
  await loadWatchlist();
  await loadAlerts();
  await loadTrajectories();
  await enumerateWebcams();
  await loadSavedCameras();
  setupEventListeners();
  setupTrajectoryControls();
  setInterval(checkStatus, 15000);
  setInterval(loadWatchlist, 8000); // Live sync for auto-enrolled armed suspects
  setInterval(loadAlerts, 8000);    // Live sync for emergency alerts
  setInterval(loadTrajectories, 8000); // Live sync for 2D floorplan trajectory
}

// Fetch network IP for mobile connections
async function fetchNetworkInfo() {
  try {
    const res = await fetch("/api/network-ip");
    const data = await res.json();
    networkIp = data.ip;
    serverPort = data.port;
    updateMobileLink();
  } catch (e) {
    console.warn("Could not fetch network IP:", e);
  }
}

function updateMobileLink() {
  const camId = "mobile_" + Math.random().toString(36).substring(2, 7);
  const mobileUrl = `http://${networkIp}:${serverPort}/mobile?cam_id=${camId}&name=Mobile+Phone+Camera`;
  inputMobileUrl.value = mobileUrl;
  inputMobileUrl.dataset.camId = camId;

  // Render QR Code using Google Chart QR API
  mobileQrCode.innerHTML = `<img src="https://api.qrserver.com/v1/create-qr-code/?size=100x100&data=${encodeURIComponent(mobileUrl)}" alt="Mobile QR Code">`;
}

function copyMobileUrl() {
  inputMobileUrl.select();
  navigator.clipboard.writeText(inputMobileUrl.value);
  alert("Mobile stream link copied! Open it on your phone browser.");
}

// Check Database Status
async function checkStatus() {
  try {
    const res = await fetch("/api/status");
    const data = await res.json();
    const db = data.database;

    const currentDbName = document.getElementById("current-db-name");
    if (currentDbName) {
      currentDbName.textContent = data.database_name || "cops_new";
    }

    if (db.connected && db.provider.includes("MongoDB Atlas")) {
      dbStatusBadge.className = "status-pill status-connected";
      dbStatusText.textContent = `MongoDB Atlas (${data.database_name})`;
      dbWarningBanner.classList.add("hidden");
    } else {
      dbStatusBadge.className = "status-pill status-connected";
      dbStatusText.textContent = `Active: ${data.database_name}.watchlist`;
      if (sessionStorage.getItem("dismissed_db_banner") !== "true") {
        dbWarningBanner.classList.remove("hidden");
        dbWarningText.innerHTML = `<strong>Local Storage Active:</strong> Table <code>${data.database_name}.watchlist</code> is active.`;
      } else {
        dbWarningBanner.classList.add("hidden");
      }
    }
  } catch (err) {
    dbStatusBadge.className = "status-pill status-warning";
    dbStatusText.textContent = "Server Offline";
  }
}

// ---------------- CAMERA WALL MANAGEMENT ----------------

// Setup Grid Layout buttons
gridBtns.forEach(btn => {
  btn.addEventListener("click", () => {
    gridBtns.forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    setGridLayout(btn.dataset.grid);
  });
});

function setGridLayout(layout) {
  currentGridLayout = layout;
  cameraWallGrid.className = `camera-wall-grid grid-${layout}`;
  if (layout !== "1x1" && currentFocusCam) {
    const tile = document.getElementById(`tile-${currentFocusCam}`);
    if (tile) tile.classList.remove("tile-focused");
    currentFocusCam = null;
  }
}

function toggleFocusCamera(camId) {
  const tile = document.getElementById(`tile-${camId}`);
  if (!tile) return;

  if (currentFocusCam === camId) {
    tile.classList.remove("tile-focused");
    currentFocusCam = null;
    setGridLayout(currentGridLayout);
  } else {
    document.querySelectorAll(".camera-tile").forEach(t => t.classList.remove("tile-focused"));
    tile.classList.add("tile-focused");
    currentFocusCam = camId;
  }
}

// Load saved cameras from backend
async function loadSavedCameras() {
  try {
    const res = await fetch("/api/cameras");
    const cams = await res.json();
    for (const cam of cams) {
      if (cam.id !== "cam_default") {
        createCameraTile(cam);
      }
    }
    updateCameraCount();
  } catch (e) {
    console.warn("Could not load cameras:", e);
  }
}

function updateCameraCount() {
  const count = document.querySelectorAll(".camera-tile").length;
  activeCamsCount.textContent = `${count} Active Feed${count > 1 ? "s" : ""}`;
}

// ---------------- PRIMARY WEBCAM LOGIC ----------------
let primaryStream = null;
let primaryInterval = null;
let primaryProcessing = false;

async function startPrimaryWebcam() {
  const video = document.getElementById("webcam-cam_default");
  const overlay = document.getElementById("overlay-cam_default");
  const placeholder = document.getElementById("placeholder-cam_default");
  const btnToggle = document.getElementById("btn-toggle-cam_default");

  try {
    primaryStream = await navigator.mediaDevices.getUserMedia({
      video: { width: { ideal: 640 }, height: { ideal: 480 } },
      audio: false
    });
    video.srcObject = primaryStream;
    placeholder.style.display = "none";
    btnToggle.textContent = "Stop Webcam";

    video.onloadedmetadata = () => {
      overlay.width = video.videoWidth;
      overlay.height = video.videoHeight;
      startWebcamLoop("cam_default", "Laptop / Primary Webcam", video, overlay);
    };
  } catch (err) {
    alert("Could not access primary webcam: " + err.message);
  }
}

function stopPrimaryWebcam() {
  if (primaryStream) {
    primaryStream.getTracks().forEach(t => t.stop());
    primaryStream = null;
  }
  if (primaryInterval) {
    clearInterval(primaryInterval);
    primaryInterval = null;
  }
  const video = document.getElementById("webcam-cam_default");
  const placeholder = document.getElementById("placeholder-cam_default");
  const btnToggle = document.getElementById("btn-toggle-cam_default");
  const overlay = document.getElementById("overlay-cam_default");
  const ctx = overlay.getContext("2d");

  video.srcObject = null;
  placeholder.style.display = "flex";
  btnToggle.textContent = "Start Webcam";
  ctx.clearRect(0, 0, overlay.width, overlay.height);
}

function togglePrimaryWebcam() {
  if (primaryStream) stopPrimaryWebcam();
  else startPrimaryWebcam();
}

function startWebcamLoop(camId, camName, videoEl, overlayEl) {
  if (primaryInterval) clearInterval(primaryInterval);
  const off = document.createElement("canvas");
  const offCtx = off.getContext("2d");
  const ctx = overlayEl.getContext("2d");

  primaryInterval = setInterval(async () => {
    const tile = document.getElementById(`tile-${camId}`);
    if (!primaryStream || primaryProcessing || tile.dataset.paused === "true" || !videoEl.videoWidth) return;

    primaryProcessing = true;
    try {
      off.width = videoEl.videoWidth;
      off.height = videoEl.videoHeight;
      offCtx.drawImage(videoEl, 0, 0, off.width, off.height);
      const dataUrl = off.toDataURL("image/jpeg", 0.75);

      const res = await fetch("/api/detect", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          image: dataUrl,
          camera_id: camId,
          camera_name: camName,
          force_recognition: true,
          weapon_threshold: currentWeaponThreshold
        })
      });

      if (res.ok) {
        const result = await res.json();
        handleDetectionResult(camId, camName, result, dataUrl, overlayEl, ctx);
      }
    } catch (e) {
      console.warn("Webcam loop error:", e);
    } finally {
      primaryProcessing = false;
    }
  }, 250);
}

// Synthesized Threat Tone (No external audio file required)
function playThreatTone() {
  try {
    const AudioContextClass = window.AudioContext || window.webkitAudioContext;
    if (!AudioContextClass) return;
    const audioCtx = new AudioContextClass();
    const osc = audioCtx.createOscillator();
    const gain = audioCtx.createGain();
    osc.type = "sawtooth";
    osc.frequency.setValueAtTime(880, audioCtx.currentTime); // High pitch alarm
    osc.frequency.exponentialRampToValueAtTime(440, audioCtx.currentTime + 0.28);
    gain.gain.setValueAtTime(0.25, audioCtx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.01, audioCtx.currentTime + 0.28);
    osc.connect(gain);
    gain.connect(audioCtx.destination);
    osc.start();
    osc.stop(audioCtx.currentTime + 0.29);
  } catch (e) {
    // Browser may require user interaction first
  }
}

// ---------------- GENERIC DETECTION RENDERER ----------------
function handleDetectionResult(camId, camName, data, capturedDataUrl, overlayEl, ctx) {
  const motionBadge = document.getElementById(`motion-badge-${camId}`);
  const statEl = document.getElementById(`stat-${camId}`);
  const holdBanner = document.getElementById(`hold-banner-${camId}`);
  const btnResume = document.getElementById(`btn-resume-${camId}`);
  const tile = document.getElementById(`tile-${camId}`);
  const isVideoFeed = tile && tile.querySelector("video") !== null;

  // Motion Pill
  if (motionBadge) {
    if (data.motion_detected) {
      motionBadge.className = "motion-pill motion-active";
      motionBadge.querySelector(".motion-text").textContent = "Motion";
    } else {
      motionBadge.className = "motion-pill motion-idle";
      motionBadge.querySelector(".motion-text").textContent = "Waiting";
    }
  }

  if (statEl) {
    statEl.textContent = Math.round(data.motion_score || 0) + " px motion";
  }

  ctx.clearRect(0, 0, overlayEl.width, overlayEl.height);

  let identifiedTarget = null;
  let identifiedWeapon = null;

  // 0. Draw Full Body Humans (Head to Toe)
  if (data.bodies && data.bodies.length > 0) {
    for (const body of data.bodies) {
      const [bx, by, bw, bh] = body.bbox;
      const boxX = isVideoFeed ? (overlayEl.width - bx - bw) : bx;

      ctx.save();
      ctx.lineWidth = 2.5;
      ctx.strokeStyle = "#388bfd";
      ctx.fillStyle = "rgba(56, 139, 253, 0.08)";
      ctx.fillRect(boxX, by, bw, bh);
      ctx.strokeRect(boxX, by, bw, bh);

      // Tactical corner brackets
      const corner = Math.min(16, bw * 0.2, bh * 0.2);
      ctx.lineWidth = 3.5;
      ctx.strokeStyle = "#58a6ff";
      ctx.beginPath();
      ctx.moveTo(boxX, by + corner); ctx.lineTo(boxX, by); ctx.lineTo(boxX + corner, by);
      ctx.moveTo(boxX + bw - corner, by); ctx.lineTo(boxX + bw, by); ctx.lineTo(boxX + bw, by + corner);
      ctx.moveTo(boxX, by + bh - corner); ctx.lineTo(boxX, by + bh); ctx.lineTo(boxX + corner, by + bh);
      ctx.moveTo(boxX + bw - corner, by + bh); ctx.lineTo(boxX + bw, by + bh); ctx.lineTo(boxX + bw, by + bh - corner);
      ctx.stroke();

      const bLabel = `👤 PERSON (${body.confidence}%) - ${body.posture}`;
      ctx.font = "bold 11px Inter, sans-serif";
      const tagY = by + bh + 16 < overlayEl.height ? by + bh + 4 : (by > 22 ? by - 22 : by + 2);
      ctx.fillStyle = "#1f6feb";
      ctx.fillRect(boxX, tagY, ctx.measureText(bLabel).width + 12, 18);
      ctx.fillStyle = "#ffffff";
      ctx.fillText(bLabel, boxX + 6, tagY + 13);
      ctx.restore();
    }
  }

  // 1. Draw Faces & Cornea/Ocular Biometrics
  if (data.faces && data.faces.length > 0) {
    for (const face of data.faces) {
      const [x, y, w, h] = face.bbox;
      const isMatch = face.is_match;
      const isMasked = face.is_masked;
      const boxX = isVideoFeed ? (overlayEl.width - x - w) : x;

      ctx.save();
      ctx.lineWidth = 3;
      if (isMatch) {
        ctx.strokeStyle = "#f85149";
        ctx.fillStyle = "#da3633";
      } else if (isMasked) {
        ctx.strokeStyle = "#b388ff";
        ctx.fillStyle = "#7c4dff";
      } else {
        ctx.strokeStyle = "#d29922";
        ctx.fillStyle = "#d29922";
      }
      ctx.strokeRect(boxX, y, w, h);

      let labelText = "Unrecognized";
      if (isMatch) {
        labelText = isMasked
          ? `🚨 IDENTIFIED (MASKED): ${face.name} (${face.confidence}%)`
          : `IDENTIFIED: ${face.name} (${face.confidence}%)`;
      } else if (isMasked) {
        labelText = `😷 MASK DETECTED (Ocular Active)`;
      }

      ctx.font = "bold 12px Inter, sans-serif";
      const textWidth = ctx.measureText(labelText).width;
      const tagY = y > 24 ? y - 24 : y;
      ctx.fillRect(boxX, tagY, textWidth + 14, 22);
      ctx.fillStyle = "#ffffff";
      ctx.fillText(labelText, boxX + 6, tagY + 15);

      // Draw Cornea / Retinal Eye Tracking Reticles
      if (face.ocular) {
        const eyes = [
          { name: "R", pt: face.ocular.right_eye },
          { name: "L", pt: face.ocular.left_eye }
        ];
        for (const eye of eyes) {
          const ex = isVideoFeed ? (overlayEl.width - eye.pt[0]) : eye.pt[0];
          const ey = eye.pt[1];
          const r = Math.max(5, (face.ocular.iod || 30) * 0.16);

          // Outer targeting ring
          ctx.lineWidth = 1.5;
          ctx.strokeStyle = isMatch ? "#00e676" : "#00e5ff";
          ctx.beginPath();
          ctx.arc(ex, ey, r, 0, 2 * Math.PI);
          ctx.stroke();

          // Cornea center dot
          ctx.fillStyle = isMatch ? "#00e676" : "#00e5ff";
          ctx.beginPath();
          ctx.arc(ex, ey, 2.2, 0, 2 * Math.PI);
          ctx.fill();

          // Reticle crosshairs
          ctx.beginPath();
          ctx.moveTo(ex - r - 2, ey); ctx.lineTo(ex - r + 3, ey);
          ctx.moveTo(ex + r - 3, ey); ctx.lineTo(ex + r + 2, ey);
          ctx.moveTo(ex, ey - r - 2); ctx.lineTo(ex, ey - r + 3);
          ctx.moveTo(ex, ey + r - 3); ctx.lineTo(ex, ey + r + 2);
          ctx.stroke();
        }
      }
      ctx.restore();

      if (isMatch) identifiedTarget = face;
    }
  }

  // 2. Draw Weapons (Knives, Firearms / Pistols)
  if (data.weapons && data.weapons.length > 0) {
    for (const weapon of data.weapons) {
      const isConfirmed = weapon.is_confirmed !== false;
      const [x, y, w, h] = weapon.bbox;
      const boxX = isVideoFeed ? (overlayEl.width - x - w) : x;

      ctx.save();
      if (isConfirmed) {
        // Glowing Neon Crimson Threat Box
        ctx.shadowColor = "#ff0055";
        ctx.shadowBlur = 12;
        ctx.lineWidth = 3.5;
        ctx.strokeStyle = "#ff1744";
        ctx.strokeRect(boxX, y, w, h);

        // Tech HUD corner brackets
        const corner = Math.min(18, w * 0.25, h * 0.25);
        ctx.lineWidth = 4;
        ctx.strokeStyle = "#ffffff";
        ctx.beginPath();
        // top-left
        ctx.moveTo(boxX, y + corner); ctx.lineTo(boxX, y); ctx.lineTo(boxX + corner, y);
        // top-right
        ctx.moveTo(boxX + w - corner, y); ctx.lineTo(boxX + w, y); ctx.lineTo(boxX + w, y + corner);
        // bottom-left
        ctx.moveTo(boxX, y + h - corner); ctx.lineTo(boxX, y + h); ctx.lineTo(boxX + corner, y + h);
        // bottom-right
        ctx.moveTo(boxX + w - corner, y + h); ctx.lineTo(boxX + w, y + h); ctx.lineTo(boxX + w, y + h - corner);
        ctx.stroke();

        // Weapon Label Tag
        const icon = weapon.class === "knife" ? "🔪" : "🔫";
        const tagText = `${icon} ARMED: ${weapon.label.toUpperCase()} (${weapon.confidence}%)`;

        ctx.font = "bold 13px Inter, sans-serif";
        const textWidth = ctx.measureText(tagText).width;
        const tagY = y > 26 ? y - 26 : y;

        ctx.fillStyle = "#d50000";
        ctx.fillRect(boxX, tagY, textWidth + 18, 24);

        ctx.fillStyle = "#ffffff";
        ctx.fillText(tagText, boxX + 8, tagY + 17);

        // Only confirmed weapons trigger emergency modal & sirens
        identifiedWeapon = weapon;
      } else {
        // Transient candidate undergoing multi-frame temporal verification
        ctx.setLineDash([4, 4]);
        ctx.lineWidth = 2;
        ctx.strokeStyle = "#e3b341";
        ctx.strokeRect(boxX, y, w, h);
        ctx.setLineDash([]);

        const hits = weapon.consecutive_hits || 1;
        const tagText = `⚠️ ANALYZING THREAT (${hits}/3)`;
        ctx.font = "11px Inter, sans-serif";
        const textWidth = ctx.measureText(tagText).width;
        const tagY = y > 20 ? y - 20 : y;

        ctx.fillStyle = "rgba(227, 179, 65, 0.85)";
        ctx.fillRect(boxX, tagY, textWidth + 10, 18);

        ctx.fillStyle = "#000";
        ctx.fillText(tagText, boxX + 5, tagY + 13);
      }
      ctx.restore();
    }
  }

  // Trigger Immediate Weapon Threat Alert (Guarded by 10-Minute Cooldown)
  if (identifiedWeapon) {
    const weaponModalKey = `weapon_${camId}_${identifiedWeapon.class}`;
    const lastModalTime = _lastFrontendModalAlertTimes[weaponModalKey] || 0;
    const now = Date.now();

    // Only popup modal, play siren tone, and pause camera once per 10-minute interval
    if (now - lastModalTime >= FRONTEND_ALERT_COOLDOWN_MS) {
      _lastFrontendModalAlertTimes[weaponModalKey] = now;
      playThreatTone();
      const icon = identifiedWeapon.class === "knife" ? "🔪" : "🔫";

      // Pause this camera feed so the threat is held on screen
      tile.dataset.paused = "true";
      if (holdBanner) {
        holdBanner.innerHTML = `<span>🚨 ARMED THREAT: ${icon} ${identifiedWeapon.label.toUpperCase()}</span>`;
        holdBanner.classList.remove("hidden");
      }
      if (btnResume) btnResume.classList.remove("hidden");

      // Open the Critical Weapon Alert Modal with High-Res Threat Snapshot
      const wAlert = (data.alerts_generated || []).find(a => a.player_name && a.player_name.includes("CRITICAL"));
      const wSnap = (wAlert && wAlert.snapshot) ? wAlert.snapshot : "";
      if (modalWeaponImg) modalWeaponImg.src = wSnap || capturedDataUrl;
      if (modalWeaponType) modalWeaponType.textContent = `${icon} ${identifiedWeapon.label.toUpperCase()}`;
      if (modalWeaponConfidence) modalWeaponConfidence.textContent = `${identifiedWeapon.confidence}% Visual Match`;
      if (modalWeaponCam) modalWeaponCam.textContent = camName;
      if (weaponAlertModal) weaponAlertModal.classList.remove("hidden");

      // Update bottom match alert box
      matchName.innerHTML = `<span style="color: #ff1744; font-weight: 800;">${icon} CRITICAL WEAPON DETECTED: ${identifiedWeapon.label.toUpperCase()}</span>`;
      matchCamName.textContent = camName;
      matchInfo.textContent = `Armed Threat: Visual Weapon Detection confirmed at ${identifiedWeapon.confidence}% confidence`;
      matchConfidence.textContent = identifiedWeapon.confidence + "%";
      matchAlertBox.classList.remove("hidden");

      loadAlerts();
      loadTrajectories();
      if (data.has_auto_enroll || data.auto_enrolled) {
        loadWatchlist();
      }
    }
  }

  // Trigger Watchlist Player Target Alert (Guarded by 10-Minute Cooldown)
  if (identifiedTarget) {
    const targetModalKey = `target_${camId}_${identifiedTarget.person_id || identifiedTarget.name}`;
    const lastModalTime = _lastFrontendModalAlertTimes[targetModalKey] || 0;
    const now = Date.now();

    // Only popup modal, play siren tone, and pause camera once per 10-minute interval
    if (now - lastModalTime >= FRONTEND_ALERT_COOLDOWN_MS) {
      _lastFrontendModalAlertTimes[targetModalKey] = now;
      playThreatTone();
      // Pause only this camera feed and hold view
      tile.dataset.paused = "true";
      if (holdBanner) holdBanner.classList.remove("hidden");
      if (btnResume) btnResume.classList.remove("hidden");

      // Show Popup Modal with Camera Source
      modalLiveImg.src = identifiedTarget.snapshot || capturedDataUrl;
      modalRegisteredImg.src = identifiedTarget.registered_image || "/static/placeholder.png";
      const isMaskedTarget = identifiedTarget.is_masked;
      modalPersonName.textContent = isMaskedTarget ? `${identifiedTarget.name} [😷 MASKED]` : identifiedTarget.name;
      modalCameraName.textContent = camName;
      modalConfidence.textContent = isMaskedTarget
        ? `${identifiedTarget.confidence}% Ocular / Cornea Match`
        : `${identifiedTarget.confidence}% Facial Similarity`;
      modalDetails.textContent = isMaskedTarget
        ? `👁️ Periocular Biometrics Match: Suspect identified while wearing facial covering/mask.`
        : (identifiedTarget.info || identifiedTarget.details || "Watchlist Target");
      alertModal.classList.remove("hidden");

      // Update bottom match alert box
      matchName.innerHTML = isMaskedTarget
        ? `<span style="color: #ff7b72;">🚨 ${identifiedTarget.name} [😷 MASKED SUSPECT]</span>`
        : identifiedTarget.name;
      matchCamName.textContent = camName;
      matchInfo.textContent = isMaskedTarget
        ? `Cornea & Ocular Biometric Match (${identifiedTarget.confidence}%) - Face Occlusion / Mask Detected`
        : (identifiedTarget.info || "Similar Face Structure Matched");
      matchConfidence.textContent = identifiedTarget.confidence + "%";
      matchAlertBox.classList.remove("hidden");

      loadAlerts();
      loadTrajectories();
      if (data.has_auto_enroll || data.auto_enrolled) {
        loadWatchlist();
      }
    }
  }
}

function resumeCameraScan(camId) {
  const tile = document.getElementById(`tile-${camId}`);
  if (!tile) return;
  tile.dataset.paused = "false";

  const holdBanner = document.getElementById(`hold-banner-${camId}`);
  const btnResume = document.getElementById(`btn-resume-${camId}`);
  const overlay = document.getElementById(`overlay-${camId}`);

  if (holdBanner) holdBanner.classList.add("hidden");
  if (btnResume) btnResume.classList.add("hidden");
  if (overlay) {
    const ctx = overlay.getContext("2d");
    ctx.clearRect(0, 0, overlay.width, overlay.height);
  }
}

btnModalResume.addEventListener("click", () => {
  alertModal.classList.add("hidden");
  // Resume all paused cameras
  document.querySelectorAll(".camera-tile").forEach(t => {
    resumeCameraScan(t.dataset.camId);
  });
  matchAlertBox.classList.add("hidden");
});

btnModalClose.addEventListener("click", () => {
  alertModal.classList.add("hidden");
});

if (btnResumeWeapon) {
  btnResumeWeapon.addEventListener("click", () => {
    weaponAlertModal.classList.add("hidden");
    document.querySelectorAll(".camera-tile").forEach(t => {
      resumeCameraScan(t.dataset.camId);
    });
    matchAlertBox.classList.add("hidden");
  });
}

if (btnCloseWeaponModal) {
  btnCloseWeaponModal.addEventListener("click", () => {
    weaponAlertModal.classList.add("hidden");
  });
}

// ---------------- ADD NEW CAMERA TILE (DYNAMIC) ----------------

function createCameraTile(cam) {
  const existing = document.getElementById(`tile-${cam.id}`);
  if (existing) return;

  const tile = document.createElement("div");
  tile.className = "camera-tile";
  tile.id = `tile-${cam.id}`;
  tile.dataset.camId = cam.id;
  tile.dataset.camType = cam.type;

  let icon = "📹";
  if (cam.type === "mobile") icon = "📱";
  if (cam.type === "webcam") icon = "💻";

  let mediaHtml = "";
  if (cam.type === "cctv_ip") {
    mediaHtml = `<img id="stream-${cam.id}" src="/api/stream/${cam.id}" alt="${cam.name}">`;
  } else if (cam.type === "mobile") {
    mediaHtml = `
      <img id="mobile-stream-${cam.id}" src="/api/mobile/frame/${cam.id}" alt="${escapeHtml(cam.name)}">
      <div id="mobile-notice-${cam.id}" class="camera-placeholder" style="display: none;">
        <span>📱 Waiting for mobile stream...</span>
      </div>
    `;
  } else {
    mediaHtml = `<video id="video-${cam.id}" autoplay playsinline muted></video>`;
  }

  tile.innerHTML = `
    <div class="tile-header">
      <div class="tile-title">
        <span class="tile-icon">${icon}</span>
        <span class="tile-name">${escapeHtml(cam.name)}</span>
      </div>
      <div class="tile-badges">
        <div class="motion-pill motion-idle" id="motion-badge-${cam.id}">
          <span class="motion-dot"></span>
          <span class="motion-text">Live</span>
        </div>
        <button class="btn-tile-focus" title="Fullscreen Focus" onclick="toggleFocusCamera('${cam.id}')">⛶</button>
        <button class="btn-tile-remove" title="Remove Feed" onclick="removeCameraFeed('${cam.id}')">&times;</button>
      </div>
    </div>

    <div class="tile-video-wrapper">
      ${mediaHtml}
      <canvas id="overlay-${cam.id}"></canvas>
      <div id="hold-banner-${cam.id}" class="scan-hold-banner hidden">
        <span>🎯 TARGET IDENTIFIED ON THIS FEED</span>
      </div>
    </div>

    <div class="tile-footer">
      <span style="font-size: 11px; color: var(--text-secondary); text-transform: uppercase;">${cam.type}</span>
      <button class="btn btn-sm btn-primary hidden" id="btn-resume-${cam.id}" onclick="resumeCameraScan('${cam.id}')">Resume Scan</button>
      <span class="tile-stat" id="stat-${cam.id}">Monitoring</span>
    </div>
  `;

  cameraWallGrid.appendChild(tile);
  updateCameraCount();

  // Setup stream loop for Mobile / CCTV
  if (cam.type === "mobile") {
    startMobileTileWatcher(cam.id, cam.name);
  } else if (cam.type === "cctv_ip") {
    startCctvTileWatcher(cam.id, cam.name);
  } else if (cam.type === "webcam" && cam.device_id) {
    startAdditionalWebcam(cam.id, cam.name, cam.device_id);
  }
}

// Watch mobile frame updates on tile
function startMobileTileWatcher(camId, camName) {
  const imgEl = document.getElementById(`mobile-stream-${camId}`);
  const overlay = document.getElementById(`overlay-${camId}`);
  if (!imgEl || !overlay) return;

  const interval = setInterval(() => {
    const tile = document.getElementById(`tile-${camId}`);
    if (!tile) {
      clearInterval(interval);
      return;
    }
    // Update image src timestamp to fetch latest frame
    imgEl.src = `/api/mobile/frame/${camId}?t=` + Date.now();
  }, 250);
}

// Watch CCTV stream for face detection
function startCctvTileWatcher(camId, camName) {
  const overlay = document.getElementById(`overlay-${camId}`);
  if (!overlay) return;

  const canvas = document.createElement("canvas");
  const ctx = canvas.getContext("2d");

  const interval = setInterval(async () => {
    const tile = document.getElementById(`tile-${camId}`);
    if (!tile) {
      clearInterval(interval);
      return;
    }
    if (tile.dataset.paused === "true") return;

    // Fetch snapshot of CCTV frame for AI recognition
    try {
      const res = await fetch(`/api/mobile/frame/${camId}`);
      if (res.ok) {
        const blob = await res.blob();
        const reader = new FileReader();
        reader.onload = async (e) => {
          const dataUrl = e.target.result;
          const detRes = await fetch("/api/detect", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              image: dataUrl,
              camera_id: camId,
              camera_name: camName,
              force_recognition: true,
              weapon_threshold: currentWeaponThreshold
            })
          });
          if (detRes.ok) {
            const data = await detRes.json();
            handleDetectionResult(camId, camName, data, dataUrl, overlay, overlay.getContext("2d"));
          }
        };
        reader.readAsDataURL(blob);
      }
    } catch (e) {}
  }, 400);
}

// Additional USB webcam
async function startAdditionalWebcam(camId, camName, deviceId) {
  const video = document.getElementById(`video-${camId}`);
  const overlay = document.getElementById(`overlay-${camId}`);
  if (!video || !overlay) return;

  try {
    const stream = await navigator.mediaDevices.getUserMedia({
      video: { deviceId: { exact: deviceId }, width: { ideal: 640 }, height: { ideal: 480 } }
    });
    video.srcObject = stream;
    video.onloadedmetadata = () => {
      overlay.width = video.videoWidth;
      overlay.height = video.videoHeight;
      startWebcamLoop(camId, camName, video, overlay);
    };
  } catch (e) {
    console.warn("Failed to open USB camera:", e);
  }
}

// Remove camera feed
async function removeCameraFeed(camId) {
  if (!confirm("Remove this camera feed from the wall?")) return;
  const tile = document.getElementById(`tile-${camId}`);
  if (tile) tile.remove();
  updateCameraCount();
  try {
    await fetch(`/api/cameras/${camId}`, { method: "DELETE" });
  } catch (e) {}
}

// ---------------- ADD CAMERA MODAL CONTROLS ----------------
btnOpenAddCamera.addEventListener("click", () => {
  updateMobileLink();
  addCameraModal.classList.remove("hidden");
});

btnCloseAddCamera.addEventListener("click", () => {
  addCameraModal.classList.add("hidden");
});

// Tab Switching
tabBtns.forEach(btn => {
  btn.addEventListener("click", () => {
    tabBtns.forEach(b => b.classList.remove("active"));
    tabContents.forEach(c => c.classList.remove("active"));
    btn.classList.add("active");
    document.getElementById(btn.dataset.tab).classList.add("active");
  });
});

// Add Mobile Feed
async function addMobileCameraFeed() {
  const camId = inputMobileUrl.dataset.camId || ("mobile_" + Date.now());
  const name = mobileCamNameInput.value.trim() || "Mobile Phone Camera";
  const zoneName = document.getElementById("mobile-cam-zone")?.value.trim() || "";

  const camObj = { id: camId, name: name, type: "mobile", zone_name: zoneName };
  createCameraTile(camObj);

  await fetch("/api/cameras", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(camObj)
  });

  addCameraModal.classList.add("hidden");
  loadTrajectories();
  alert(`Mobile feed tile '${name}' added! Open the link on your phone to start streaming.`);
}

// Add CCTV Stream
async function addCctvCameraFeed() {
  const name = cctvNameInput.value.trim();
  const url = cctvUrlInput.value.trim();
  const zoneName = document.getElementById("cctv-zone")?.value.trim() || "";

  if (!name || !url) {
    alert("Please provide both camera name and RTSP/HTTP stream URL.");
    return;
  }

  const camId = "cctv_" + Date.now();
  const camObj = { id: camId, name: name, type: "cctv_ip", stream_url: url, zone_name: zoneName };
  createCameraTile(camObj);

  await fetch("/api/cameras", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(camObj)
  });

  addCameraModal.classList.add("hidden");
  cctvNameInput.value = "";
  cctvUrlInput.value = "";
  loadTrajectories();
}

// Enumerate connected webcams
async function enumerateWebcams() {
  try {
    const devices = await navigator.mediaDevices.enumerateDevices();
    const videoDevices = devices.filter(d => d.kind === "videoinput");
    selectWebcamDevice.innerHTML = videoDevices.map((d, i) =>
      `<option value="${d.deviceId}">${d.label || `Camera ${i + 1}`}</option>`
    ).join("");
  } catch (e) {
    console.warn("Could not list video devices:", e);
  }
}

// Add USB Webcam Feed
async function addUsbWebcamFeed() {
  const deviceId = selectWebcamDevice.value;
  const name = webcamCamNameInput.value.trim() || selectWebcamDevice.options[selectWebcamDevice.selectedIndex]?.text || "USB Webcam";
  const zoneName = document.getElementById("webcam-cam-zone")?.value.trim() || "";

  const camId = "usb_" + Date.now();
  const camObj = { id: camId, name: name, type: "webcam", device_id: deviceId, zone_name: zoneName };
  createCameraTile(camObj);

  await fetch("/api/cameras", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(camObj)
  });

  addCameraModal.classList.add("hidden");
  loadTrajectories();
}

// ---------------- WATCHLIST MANAGEMENT ----------------
uploadForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const name = personName.value.trim();
  const info = personDetails.value.trim();
  const file = personFile.files[0];

  if (!name || !file) {
    alert("Please provide both player name and a clear photo.");
    return;
  }

  btnSubmitText.textContent = "Analyzing biometrics & adding to watchlist...";
  uploadForm.querySelector("button[type='submit']").disabled = true;

  const formData = new FormData();
  formData.append("name", name);
  formData.append("info", info);
  formData.append("file", file);

  try {
    const res = await fetch("/api/watchlist", { method: "POST", body: formData });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Failed to add player to watchlist");

    alert(`Player '${name}' added to cops_new.watchlist in MongoDB Atlas!`);
    uploadForm.reset();
    imagePreview.classList.add("hidden");
    dropzoneContent.style.display = "block";
    loadWatchlist();
  } catch (err) {
    alert("Error: " + err.message);
  } finally {
    btnSubmitText.textContent = "Add Player to Watchlist Table";
    uploadForm.querySelector("button[type='submit']").disabled = false;
  }
});

personFile.addEventListener("change", (e) => {
  const file = e.target.files[0];
  if (file) {
    const reader = new FileReader();
    reader.onload = (event) => {
      imagePreview.src = event.target.result;
      imagePreview.classList.remove("hidden");
      dropzoneContent.style.display = "none";
    };
    reader.readAsDataURL(file);
  }
});

async function loadWatchlist() {
  try {
    const res = await fetch("/api/watchlist");
    const players = await res.json();
    personsCount.textContent = players.length;

    if (!players || players.length === 0) {
      personsTbody.innerHTML = `<tr><td colspan="5" class="table-empty">No players on watchlist yet. Add someone above.</td></tr>`;
      return;
    }

    personsTbody.innerHTML = players.map(p => {
      const isAutoArmed = p.threat_level === "ARMED_SUSPECT" || p.auto_enrolled;
      const badgeStyle = isAutoArmed ? "background: rgba(255, 23, 68, 0.2); color: #ff1744; border: 1px solid #ff1744;" : "";
      const badgeText = isAutoArmed ? "🚨 ARMED SUSPECT" : "WATCHED";

      return `
      <tr style="${isAutoArmed ? 'background: rgba(255, 23, 68, 0.05);' : ''}">
        <td><img src="${p.image || '/static/placeholder.png'}" class="table-thumb" alt="${escapeHtml(p.name)}"></td>
        <td class="name-cell" style="${isAutoArmed ? 'color: #ff1744; font-weight: 700;' : ''}">${escapeHtml(p.name)}</td>
        <td class="details-cell">${escapeHtml(p.info || '--')}</td>
        <td><span class="badge-watched" style="${badgeStyle}">${badgeText}</span></td>
        <td><button class="btn btn-danger" onclick="deleteFromWatchlist('${p.id}')">Remove</button></td>
      </tr>
      `;
    }).join("");
  } catch (err) {
    console.error("Failed to load watchlist:", err);
  }
}

window.deleteFromWatchlist = async function(id) {
  if (!confirm("Are you sure you want to remove this player from the watchlist table?")) return;
  try {
    const res = await fetch(`/api/watchlist/${id}`, { method: "DELETE" });
    if (res.ok) loadWatchlist();
  } catch (err) {
    alert("Error: " + err.message);
  }
};

// ---------------- ALERTS TABLE ----------------
async function loadAlerts() {
  try {
    const res = await fetch("/api/alerts?limit=25");
    const alerts = await res.json();

    if (!alerts || alerts.length === 0) {
      logsTbody.innerHTML = `<tr><td colspan="7" class="table-empty">No alerts triggered yet. Movement + watched player detection will generate alerts here.</td></tr>`;
      return;
    }

    logsTbody.innerHTML = alerts.map(a => {
      const isWeapon = a.alert_type === "WEAPON_DETECTED";
      const isCrossCam = a.alert_type === "CROSS_CAMERA_ARMED_TRANSITION";
      const isArmedSighting = a.alert_type === "ARMED_SUSPECT_SIGHTING";
      const icon = a.weapon_type === "knife" ? "🔪" : "🔫";

      let badgeClass = "badge-alert";
      let badgeText = "WATCHLIST MATCH";
      let nameColor = "#ff7b72";
      let rowClass = "";

      if (isCrossCam) {
        badgeClass = "badge-weapon-alert";
        badgeText = "🚨 CROSS-CAM SIGHTING";
        nameColor = "#ff0055";
        rowClass = "row-weapon-threat";
      } else if (isArmedSighting) {
        badgeClass = "badge-weapon-alert";
        badgeText = "⚠️ ARMED SUSPECT";
        nameColor = "#ff5722";
        rowClass = "row-weapon-threat";
      } else if (isWeapon) {
        badgeClass = "badge-weapon-alert";
        badgeText = `${icon} ARMED WEAPON`;
        nameColor = "#ff1744";
        rowClass = "row-weapon-threat";
      }

      return `
      <tr class="${rowClass}">
        <td class="time-cell">${escapeHtml(a.timestamp)}</td>
        <td>${a.snapshot ? `<img src="${a.snapshot}" class="table-thumb" alt="snap">` : '--'}</td>
        <td><span style="font-weight: 600; color: #58a6ff;">${escapeHtml(a.camera_name || 'Main Camera')}</span></td>
        <td class="name-cell" style="color: ${nameColor}; font-weight: 700;">${isWeapon ? icon : (isCrossCam ? '🚨' : '⚠️')} ${escapeHtml(a.player_name)}</td>
        <td><span class="badge-confidence" style="${(isWeapon || isCrossCam) ? 'background: rgba(255, 23, 68, 0.2); color: #ff1744; border-color: #ff1744;' : ''}">${a.confidence}%</span></td>
        <td class="details-cell">${escapeHtml(a.info || '--')}</td>
        <td><span class="${badgeClass}">${badgeText}</span></td>
      </tr>
      `;
    }).join("");
  } catch (err) {
    console.error("Failed to load alerts:", err);
  }
}

btnClearLogs.addEventListener("click", async () => {
  if (!confirm("Clear all generated alerts from table?")) return;
  try {
    await fetch("/api/alerts", { method: "DELETE" });
    loadAlerts();
    loadTrajectories();
  } catch (e) {
    alert("Error clearing alerts: " + e.message);
  }
});

btnRefreshPersons.addEventListener("click", loadWatchlist);
btnRefreshAlerts.addEventListener("click", () => {
  loadAlerts();
  loadTrajectories();
});

if (btnDismissDbBanner) {
  btnDismissDbBanner.addEventListener("click", () => {
    dbWarningBanner.classList.add("hidden");
    sessionStorage.setItem("dismissed_db_banner", "true");
  });
}

function escapeHtml(str) {
  if (!str) return "";
  return String(str).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#039;");
}

// ---------------- WEAPON SENSITIVITY & VERIFICATION TEST MODAL ----------------
const selectWeaponSensitivity = document.getElementById("select-weapon-sensitivity");
const weaponTestModal = document.getElementById("weapon-test-modal");
const btnOpenWeaponTest = document.getElementById("btn-open-weapon-test");
const btnCloseWeaponTest = document.getElementById("btn-close-weapon-test");
const inputTestWeaponFile = document.getElementById("input-test-weapon-file");
const weaponTestImg = document.getElementById("weapon-test-img");
const weaponTestCanvas = document.getElementById("weapon-test-canvas");
const weaponTestPlaceholder = document.getElementById("weapon-test-placeholder");
const weaponTestSummary = document.getElementById("weapon-test-summary");

if (selectWeaponSensitivity) {
  selectWeaponSensitivity.addEventListener("change", (e) => {
    currentWeaponThreshold = parseFloat(e.target.value) || 0.28;
    console.log("Weapon detection threshold updated to:", currentWeaponThreshold);
  });
}

if (btnOpenWeaponTest) {
  btnOpenWeaponTest.addEventListener("click", () => {
    weaponTestModal.classList.remove("hidden");
  });
}

if (btnCloseWeaponTest) {
  btnCloseWeaponTest.addEventListener("click", () => {
    weaponTestModal.classList.add("hidden");
  });
}

window.testSampleWeapon = async function(sampleUrl) {
  weaponTestPlaceholder.textContent = "Loading real weapon sample & running AI detection...";
  weaponTestPlaceholder.style.display = "block";
  weaponTestImg.style.display = "none";
  weaponTestSummary.textContent = "";

  try {
    const res = await fetch(sampleUrl);
    const blob = await res.blob();
    const reader = new FileReader();
    reader.onload = async (e) => {
      const dataUrl = e.target.result;
      await runWeaponVerification(dataUrl);
    };
    reader.readAsDataURL(blob);
  } catch (err) {
    weaponTestSummary.textContent = "Error loading sample: " + err.message;
  }
};

if (inputTestWeaponFile) {
  inputTestWeaponFile.addEventListener("change", (e) => {
    const file = e.target.files[0];
    if (file) {
      const reader = new FileReader();
      reader.onload = async (ev) => {
        await runWeaponVerification(ev.target.result);
      };
      reader.readAsDataURL(file);
    }
  });
}

async function runWeaponVerification(dataUrl) {
  weaponTestPlaceholder.textContent = "Running Dual-Model YOLOv8 Threat Ensemble...";
  weaponTestPlaceholder.style.display = "block";
  weaponTestImg.style.display = "none";

  try {
    const res = await fetch("/api/detect", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        image: dataUrl,
        camera_id: "test_verification",
        camera_name: "Real Weapon Image Test",
        force_recognition: false,
        weapon_threshold: currentWeaponThreshold
      })
    });

    const data = await res.json();
    weaponTestPlaceholder.style.display = "none";
    weaponTestImg.src = dataUrl;
    weaponTestImg.style.display = "block";

    weaponTestImg.onload = () => {
      weaponTestCanvas.width = weaponTestImg.clientWidth || 400;
      weaponTestCanvas.height = weaponTestImg.clientHeight || 300;
      const ctx = weaponTestCanvas.getContext("2d");
      ctx.clearRect(0, 0, weaponTestCanvas.width, weaponTestCanvas.height);

      const scaleX = weaponTestCanvas.width / weaponTestImg.naturalWidth;
      const scaleY = weaponTestCanvas.height / weaponTestImg.naturalHeight;

      if (data.weapons && data.weapons.length > 0) {
        for (const w of data.weapons) {
          const [bx, by, bw, bh] = w.bbox;
          const sx = bx * scaleX;
          const sy = by * scaleY;
          const sw = bw * scaleX;
          const sh = bh * scaleY;

          ctx.save();
          ctx.shadowColor = "#ff0055";
          ctx.shadowBlur = 10;
          ctx.lineWidth = 3.5;
          ctx.strokeStyle = "#ff1744";
          ctx.strokeRect(sx, sy, sw, sh);

          const icon = w.class === "knife" ? "🔪" : "🔫";
          const tag = `${icon} ${w.label.toUpperCase()} (${w.confidence}%)`;
          ctx.fillStyle = "#d50000";
          ctx.font = "bold 13px Inter, sans-serif";
          ctx.fillRect(sx, sy > 26 ? sy - 26 : sy, ctx.measureText(tag).width + 16, 24);
          ctx.fillStyle = "#fff";
          ctx.fillText(tag, sx + 8, sy > 26 ? sy - 9 : sy + 17);
          ctx.restore();
        }

        const weaponSummaryText = data.weapons.map(w => `${w.label} (${w.confidence}%)`).join(", ");
        weaponTestSummary.innerHTML = `<span style="color: #ff1744;">🚨 DETECTED: ${weaponSummaryText}</span> (Logged in Atlas alerts)`;
        loadAlerts();
        loadTrajectories();
        if (data.has_auto_enroll || data.auto_enrolled) {
          loadWatchlist();
        }
      } else {
        weaponTestSummary.innerHTML = `<span style="color: #e3b341;">ℹ️ No weapon detected above ${Math.round(currentWeaponThreshold * 100)}% threshold. Try switching Sensitivity to High (22%).</span>`;
      }
    };
  } catch (err) {
    weaponTestSummary.textContent = "Test error: " + err.message;
  }
}

// ==========================================================================
// TACTICAL 2D FLOORPLAN & SUSPECT TRAJECTORY HEATMAP LOGIC (DYNAMIC ENGINE)
// ==========================================================================
let currentTrajectoriesData = null;
let currentSelectedSuspectId = "auto";
let isReplayingTrajectory = false;
let isDragEditMode = false;
let draggedCameraId = null;

function setupTrajectoryControls() {
  const selectSuspect = document.getElementById("select-suspect-track");
  const btnReplay = document.getElementById("btn-replay-trajectory");
  const btnSimulate = document.getElementById("btn-simulate-trajectory");
  const btnRefresh = document.getElementById("btn-refresh-trajectory");
  const btnAutoArrange = document.getElementById("btn-auto-arrange-floorplan");
  const btnEditLayout = document.getElementById("btn-edit-floorplan");
  const btnAddQuick = document.getElementById("btn-add-camera-quick");

  if (selectSuspect) {
    selectSuspect.addEventListener("change", (e) => {
      currentSelectedSuspectId = e.target.value;
      renderCurrentTrajectoryView();
    });
  }

  if (btnReplay) {
    btnReplay.addEventListener("click", () => {
      const activeTrajectory = getActiveSelectedTrajectory();
      if (activeTrajectory && activeTrajectory.waypoints && activeTrajectory.waypoints.length >= 2) {
        animateTrajectoryReplay(activeTrajectory);
      } else {
        alert("Select a suspect track with at least 2 camera sightings to replay trajectory.");
      }
    });
  }

  if (btnSimulate) {
    btnSimulate.addEventListener("click", async () => {
      btnSimulate.disabled = true;
      btnSimulate.textContent = "⚡ Simulating...";
      try {
        const res = await fetch("/api/trajectories/simulate_demo", { method: "POST" });
        const data = await res.json();
        await loadAlerts();
        await loadTrajectories();
        const activeTrajectory = getActiveSelectedTrajectory();
        if (activeTrajectory) {
          animateTrajectoryReplay(activeTrajectory);
        }
      } catch (err) {
        console.error("Simulation error:", err);
      } finally {
        btnSimulate.disabled = false;
        btnSimulate.textContent = "⚡ Demo Pursuit";
      }
    });
  }

  if (btnRefresh) {
    btnRefresh.addEventListener("click", loadTrajectories);
  }

  if (btnAutoArrange) {
    btnAutoArrange.addEventListener("click", async () => {
      btnAutoArrange.disabled = true;
      btnAutoArrange.textContent = "⏳ Arranging...";
      try {
        await fetch("/api/trajectories/auto-arrange", { method: "POST" });
        await loadTrajectories();
      } catch (err) {
        console.error("Auto-arrange error:", err);
      } finally {
        btnAutoArrange.disabled = false;
        btnAutoArrange.textContent = "📐 Auto-Arrange";
      }
    });
  }

  if (btnEditLayout) {
    btnEditLayout.addEventListener("click", () => {
      isDragEditMode = !isDragEditMode;
      if (isDragEditMode) {
        btnEditLayout.style.background = "#238636";
        btnEditLayout.style.color = "#ffffff";
        btnEditLayout.textContent = "✔ Done Editing";
        alert("Drag Mode Enabled: Click and drag any camera node on the blueprint to place it anywhere!");
      } else {
        btnEditLayout.style.background = "";
        btnEditLayout.style.color = "";
        btnEditLayout.textContent = "✥ Drag Nodes";
      }
      renderCurrentTrajectoryView();
    });
  }

  if (btnAddQuick) {
    btnAddQuick.addEventListener("click", () => {
      if (addCameraModal) addCameraModal.classList.remove("hidden");
    });
  }
}

async function loadTrajectories() {
  try {
    const res = await fetch("/api/trajectories");
    if (!res.ok) return;
    const data = await res.json();
    currentTrajectoriesData = data;

    updateSuspectDropdown(data.trajectories || []);
    renderCurrentTrajectoryView();
  } catch (err) {
    console.warn("Could not load trajectories:", err);
  }
}

function updateSuspectDropdown(trajectories) {
  const selectSuspect = document.getElementById("select-suspect-track");
  if (!selectSuspect) return;

  const prevValue = selectSuspect.value;
  selectSuspect.innerHTML = '<option value="auto">🔥 Auto-Follow Latest Active Threat</option>';

  trajectories.forEach((t) => {
    const opt = document.createElement("option");
    opt.value = t.suspect_id;
    const isThreat = t.threat_level === "CRITICAL" || t.is_armed;
    const tag = isThreat ? "🚨 [ARMED] " : "👤 ";
    const transitTag = t.waypoints.length > 1 ? ` (${t.waypoints.length} Cams)` : "";
    opt.textContent = `${tag}${t.suspect_name}${transitTag}`;
    selectSuspect.appendChild(opt);
  });

  if (prevValue && selectSuspect.querySelector(`option[value="${prevValue}"]`)) {
    selectSuspect.value = prevValue;
  }
}

function getActiveSelectedTrajectory() {
  if (!currentTrajectoriesData || !currentTrajectoriesData.trajectories || currentTrajectoriesData.trajectories.length === 0) {
    return null;
  }
  const trajectories = currentTrajectoriesData.trajectories;
  if (currentSelectedSuspectId === "auto" || !currentSelectedSuspectId) {
    return trajectories[0];
  }
  const match = trajectories.find(t => t.suspect_id === currentSelectedSuspectId);
  return match || trajectories[0];
}

function renderCurrentTrajectoryView() {
  if (!currentTrajectoriesData) return;

  const activeTrajectory = getActiveSelectedTrajectory();
  renderBlueprintMap(currentTrajectoriesData, activeTrajectory);
  renderIntelDossier(activeTrajectory);
}

function renderBlueprintMap(data, activeTrajectory) {
  const svg = document.getElementById("blueprint-svg");
  const layerRooms = document.getElementById("layer-dynamic-rooms");
  const layerCorridors = document.getElementById("layer-corridors");
  const layerPaths = document.getElementById("layer-trajectory-paths");
  const layerCameras = document.getElementById("layer-camera-nodes");
  const layerWaypoints = document.getElementById("layer-trajectory-waypoints");
  const hudActiveThreat = document.getElementById("hud-active-threat-zone");
  const hudZones = document.getElementById("hud-zones-count");

  if (!layerRooms || !layerPaths || !layerCameras || !layerWaypoints) return;

  // Clear existing layers
  layerRooms.innerHTML = "";
  if (layerCorridors) layerCorridors.innerHTML = "";
  layerPaths.innerHTML = "";
  layerCameras.innerHTML = "";
  layerWaypoints.innerHTML = "";

  const activeThreatZones = data.active_threat_zones || [];
  const zones = data.zones || [];

  // Update HUD Statistics
  if (activeThreatZones.length > 0) {
    const topThreat = activeThreatZones[0];
    if (hudActiveThreat) {
      hudActiveThreat.textContent = `⚠️ ${topThreat.zone_name.toUpperCase()} (THREAT CONFIRMED)`;
      hudActiveThreat.classList.add("active-threat");
    }
  } else {
    if (hudActiveThreat) {
      hudActiveThreat.textContent = "ALL ZONES SECURE";
      hudActiveThreat.classList.remove("active-threat");
    }
  }

  if (hudZones) {
    hudZones.textContent = `${zones.length} ${zones.length === 1 ? 'ZONE' : 'ZONES'} ACTIVE`;
  }

  // 1. DYNAMICALLY RENDER ARCHITECTURAL ROOMS FOR CONNECTED CAMERAS
  zones.forEach((zone, idx) => {
    const isThreatZone = activeThreatZones.some(tz => tz.zone_id === zone.id || tz.camera_id === zone.camera_id);

    const gRoom = document.createElementNS("http://www.w3.org/2000/svg", "g");
    gRoom.setAttribute("class", "blueprint-room-group");
    gRoom.id = `group-${zone.id}`;

    // Room Box
    const rect = document.createElementNS("http://www.w3.org/2000/svg", "rect");
    rect.setAttribute("id", `rect-${zone.id}`);
    rect.setAttribute("class", `blueprint-zone-box ${isThreatZone ? 'zone-threat-active' : ''}`);
    rect.setAttribute("x", zone.room_x);
    rect.setAttribute("y", zone.room_y);
    rect.setAttribute("width", zone.room_w);
    rect.setAttribute("height", zone.room_h);
    rect.setAttribute("rx", "6");
    rect.setAttribute("fill", isThreatZone ? "rgba(255, 23, 68, 0.18)" : "rgba(21, 32, 50, 0.55)");
    rect.setAttribute("stroke", isThreatZone ? "#ff1744" : "#263e60");
    rect.setAttribute("stroke-width", isThreatZone ? "2.5" : "1.8");
    gRoom.appendChild(rect);

    // Architectural Corner Tick Marks
    const cornerSize = 10;
    const corners = [
      `M ${zone.room_x} ${zone.room_y + cornerSize} L ${zone.room_x} ${zone.room_y} L ${zone.room_x + cornerSize} ${zone.room_y}`,
      `M ${zone.room_x + zone.room_w - cornerSize} ${zone.room_y} L ${zone.room_x + zone.room_w} ${zone.room_y} L ${zone.room_x + zone.room_w} ${zone.room_y + cornerSize}`,
      `M ${zone.room_x} ${zone.room_y + zone.room_h - cornerSize} L ${zone.room_x} ${zone.room_y + zone.room_h} L ${zone.room_x + cornerSize} ${zone.room_y + zone.room_h}`,
      `M ${zone.room_x + zone.room_w - cornerSize} ${zone.room_y + zone.room_h} L ${zone.room_x + zone.room_w} ${zone.room_y + zone.room_h} L ${zone.room_x + zone.room_w} ${zone.room_y + zone.room_h - cornerSize}`
    ];
    corners.forEach(d => {
      const p = document.createElementNS("http://www.w3.org/2000/svg", "path");
      p.setAttribute("d", d);
      p.setAttribute("stroke", isThreatZone ? "#ff5252" : "#38bdf8");
      p.setAttribute("stroke-width", "1.5");
      p.setAttribute("fill", "none");
      gRoom.appendChild(p);
    });

    // Room Title Text
    const title = document.createElementNS("http://www.w3.org/2000/svg", "text");
    title.setAttribute("x", zone.room_x + 14);
    title.setAttribute("y", zone.room_y + 24);
    title.setAttribute("class", "blueprint-zone-title");
    title.setAttribute("font-size", "11px");
    title.setAttribute("font-weight", "700");
    title.setAttribute("fill", isThreatZone ? "#ff80ab" : "#8b9eb5");
    title.textContent = (zone.name || `ZONE ${idx + 1}`).toUpperCase();
    gRoom.appendChild(title);

    // Camera Label / Subtext
    const sub = document.createElementNS("http://www.w3.org/2000/svg", "text");
    sub.setAttribute("x", zone.room_x + 14);
    sub.setAttribute("y", zone.room_y + 40);
    sub.setAttribute("class", "blueprint-zone-sub");
    sub.setAttribute("font-size", "9px");
    sub.setAttribute("fill", isThreatZone ? "#ff5252" : "#58a6ff");

    const camIcon = zone.camera_type === "mobile" ? "📱" : (zone.camera_type === "cctv_ip" ? "📹" : "💻");
    sub.textContent = `${camIcon} ${zone.camera_name} • ${zone.code || 'ACTIVE'}`;
    gRoom.appendChild(sub);

    // Threat Alert Badge if active
    if (isThreatZone) {
      const alertBadge = document.createElementNS("http://www.w3.org/2000/svg", "text");
      alertBadge.setAttribute("x", zone.room_x + zone.room_w - 14);
      alertBadge.setAttribute("y", zone.room_y + 24);
      alertBadge.setAttribute("text-anchor", "end");
      alertBadge.setAttribute("font-size", "9px");
      alertBadge.setAttribute("font-weight", "800");
      alertBadge.setAttribute("font-family", "Inter, sans-serif");
      alertBadge.setAttribute("fill", "#ff1744");
      alertBadge.textContent = "🚨 ARMED THREAT DETECTED";
      gRoom.appendChild(alertBadge);
    }

    layerRooms.appendChild(gRoom);
  });

  // 2. DYNAMICALLY DRAW CORRIDORS BETWEEN ADJACENT ROOMS
  if (layerCorridors && zones.length >= 2) {
    for (let i = 0; i < zones.length - 1; i++) {
      const z1 = zones[i];
      const z2 = zones[i + 1];

      const c1x = (z1.x / 100) * 1000;
      const c1y = (z1.y / 100) * 600;
      const c2x = (z2.x / 100) * 1000;
      const c2y = (z2.y / 100) * 600;

      const corridor = document.createElementNS("http://www.w3.org/2000/svg", "line");
      corridor.setAttribute("x1", c1x);
      corridor.setAttribute("y1", c1y);
      corridor.setAttribute("x2", c2x);
      corridor.setAttribute("y2", c2y);
      corridor.setAttribute("stroke", "rgba(56, 189, 248, 0.18)");
      corridor.setAttribute("stroke-width", "2");
      corridor.setAttribute("stroke-dasharray", "6,6");
      layerCorridors.appendChild(corridor);
    }
  }

  // 3. RENDER CAMERA NODES WITH INTERACTIVE DRAG-AND-DROP & HOVER PREVIEW
  const cameraNodes = data.camera_nodes || [];
  cameraNodes.forEach(cam => {
    const cx = (cam.x / 100) * 1000;
    const cy = (cam.y / 100) * 600;

    const isThreatCam = activeThreatZones.some(tz => tz.camera_id === cam.camera_id || tz.zone_id === cam.zone_id);

    const gCam = document.createElementNS("http://www.w3.org/2000/svg", "g");
    gCam.setAttribute("class", `camera-node-group ${isDragEditMode ? 'draggable' : ''}`);
    gCam.dataset.camId = cam.camera_id;
    gCam.style.cursor = isDragEditMode ? "grab" : "pointer";

    if (!isDragEditMode) {
      gCam.onclick = () => {
        const tile = document.getElementById(`tile-${cam.camera_id}`);
        if (tile) {
          tile.scrollIntoView({ behavior: "smooth", block: "center" });
          tile.style.boxShadow = "0 0 25px #38bdf8";
          setTimeout(() => tile.style.boxShadow = "", 2000);
        }
      };
    }

    // Threat Radar Ring
    if (isThreatCam) {
      const threatRing = document.createElementNS("http://www.w3.org/2000/svg", "circle");
      threatRing.setAttribute("cx", cx);
      threatRing.setAttribute("cy", cy);
      threatRing.setAttribute("r", "28");
      threatRing.setAttribute("fill", "none");
      threatRing.setAttribute("stroke", "#ff1744");
      threatRing.setAttribute("stroke-width", "2");
      threatRing.setAttribute("class", "trajectory-pulse-ring");
      gCam.appendChild(threatRing);
    }

    // Camera Base Node Circle
    const baseCircle = document.createElementNS("http://www.w3.org/2000/svg", "circle");
    baseCircle.setAttribute("cx", cx);
    baseCircle.setAttribute("cy", cy);
    baseCircle.setAttribute("r", isDragEditMode ? "18" : "15");
    baseCircle.setAttribute("fill", isThreatCam ? "#3d0b13" : (isDragEditMode ? "#1f487a" : "#0d1a2d"));
    baseCircle.setAttribute("stroke", isThreatCam ? "#ff1744" : (isDragEditMode ? "#00e5ff" : "#2f81f7"));
    baseCircle.setAttribute("stroke-width", isDragEditMode ? "2.5" : "2");
    gCam.appendChild(baseCircle);

    // Icon (Webcam / Mobile / CCTV)
    const iconText = document.createElementNS("http://www.w3.org/2000/svg", "text");
    iconText.setAttribute("x", cx);
    iconText.setAttribute("y", cy + 4);
    iconText.setAttribute("text-anchor", "middle");
    iconText.setAttribute("font-size", "11px");
    iconText.setAttribute("fill", "#ffffff");
    iconText.textContent = cam.camera_type === "mobile" ? "📱" : (cam.camera_type === "cctv_ip" ? "📹" : "💻");
    gCam.appendChild(iconText);

    // Camera Label Below Node
    const lbl = document.createElementNS("http://www.w3.org/2000/svg", "text");
    lbl.setAttribute("x", cx);
    lbl.setAttribute("y", cy + 28);
    lbl.setAttribute("text-anchor", "middle");
    lbl.setAttribute("font-size", "10px");
    lbl.setAttribute("font-weight", "600");
    lbl.setAttribute("font-family", "Inter, sans-serif");
    lbl.setAttribute("fill", isThreatCam ? "#ff80ab" : "#8b949e");
    lbl.textContent = cam.camera_name;
    gCam.appendChild(lbl);

    // Drag-and-drop listener when in Edit Mode
    if (isDragEditMode && svg) {
      gCam.onmousedown = (evt) => {
        evt.preventDefault();
        draggedCameraId = cam.camera_id;
        gCam.style.cursor = "grabbing";

        const onMouseMove = (moveEvt) => {
          if (!draggedCameraId) return;
          const rect = svg.getBoundingClientRect();
          const svgX = ((moveEvt.clientX - rect.left) / rect.width) * 1000;
          const svgY = ((moveEvt.clientY - rect.top) / rect.height) * 600;

          // Clamp within SVG boundary
          const clampedX = Math.max(60, Math.min(940, svgX));
          const clampedY = Math.max(60, Math.min(540, svgY));

          baseCircle.setAttribute("cx", clampedX);
          baseCircle.setAttribute("cy", clampedY);
          iconText.setAttribute("x", clampedX);
          iconText.setAttribute("y", clampedY + 4);
          lbl.setAttribute("x", clampedX);
          lbl.setAttribute("y", clampedY + 28);
        };

        const onMouseUp = async (upEvt) => {
          window.removeEventListener("mousemove", onMouseMove);
          window.removeEventListener("mouseup", onMouseUp);
          gCam.style.cursor = "grab";

          if (draggedCameraId) {
            const rect = svg.getBoundingClientRect();
            const finalSvgX = ((upEvt.clientX - rect.left) / rect.width) * 1000;
            const finalSvgY = ((upEvt.clientY - rect.top) / rect.height) * 600;
            const pctX = Math.round(Math.max(5, Math.min(95, (finalSvgX / 1000) * 100)));
            const pctY = Math.round(Math.max(5, Math.min(95, (finalSvgY / 600) * 100)));

            try {
              await fetch("/api/trajectories/camera-position", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ camera_id: draggedCameraId, x: pctX, y: pctY })
              });
              await loadTrajectories();
            } catch (err) {
              console.error("Save position error:", err);
            }
            draggedCameraId = null;
          }
        };

        window.addEventListener("mousemove", onMouseMove);
        window.addEventListener("mouseup", onMouseUp);
      };
    }

    layerCameras.appendChild(gCam);
  });

  // 4. RENDER TRAJECTORY VECTOR PATHS IF A SUSPECT IS ACTIVE
  if (activeTrajectory && activeTrajectory.waypoints && activeTrajectory.waypoints.length > 0) {
    const waypoints = activeTrajectory.waypoints;
    const isArmed = activeTrajectory.threat_level === "CRITICAL" || activeTrajectory.is_armed;
    const strokeGrad = isArmed ? "url(#pathGradientRed)" : "url(#pathGradientCyan)";
    const arrowMarker = isArmed ? "url(#arrow-red)" : "url(#arrow-cyan)";

    for (let i = 0; i < waypoints.length - 1; i++) {
      const wp1 = waypoints[i];
      const wp2 = waypoints[i + 1];

      const x1 = (wp1.x / 100) * 1000;
      const y1 = (wp1.y / 100) * 600;
      const x2 = (wp2.x / 100) * 1000;
      const y2 = (wp2.y / 100) * 600;

      const pathElem = document.createElementNS("http://www.w3.org/2000/svg", "path");
      const d = `M ${x1} ${y1} Q ${(x1 + x2) / 2} ${(y1 + y2) / 2 - 25} ${x2} ${y2}`;
      pathElem.setAttribute("d", d);
      pathElem.setAttribute("stroke", strokeGrad);
      pathElem.setAttribute("stroke-width", "3.5");
      pathElem.setAttribute("fill", "none");
      pathElem.setAttribute("class", "trajectory-path-line");
      pathElem.setAttribute("marker-end", arrowMarker);
      pathElem.setAttribute("filter", isArmed ? "url(#glow-red)" : "url(#glow-cyan)");
      pathElem.id = `trajectory-leg-${i}`;
      layerPaths.appendChild(pathElem);
    }

    // 5. DRAW WAYPOINT PINS
    waypoints.forEach((wp, idx) => {
      const wx = (wp.x / 100) * 1000;
      const wy = (wp.y / 100) * 600;
      const isLatest = idx === waypoints.length - 1;

      const gWp = document.createElementNS("http://www.w3.org/2000/svg", "g");
      gWp.setAttribute("class", "waypoint-pin-group");

      if (isLatest) {
        const pulse = document.createElementNS("http://www.w3.org/2000/svg", "circle");
        pulse.setAttribute("cx", wx);
        pulse.setAttribute("cy", wy);
        pulse.setAttribute("r", "20");
        pulse.setAttribute("fill", "none");
        pulse.setAttribute("stroke", isArmed ? "#ff1744" : "#00e5ff");
        pulse.setAttribute("stroke-width", "2");
        pulse.setAttribute("class", "trajectory-pulse-ring");
        gWp.appendChild(pulse);
      }

      const circ = document.createElementNS("http://www.w3.org/2000/svg", "circle");
      circ.setAttribute("cx", wx);
      circ.setAttribute("cy", wy);
      circ.setAttribute("r", isLatest ? "13" : "11");
      circ.setAttribute("fill", isLatest ? (isArmed ? "#d50000" : "#00b0ff") : "#161f2e");
      circ.setAttribute("stroke", isArmed ? "#ff5252" : "#58a6ff");
      circ.setAttribute("stroke-width", "2");
      gWp.appendChild(circ);

      const txt = document.createElementNS("http://www.w3.org/2000/svg", "text");
      txt.setAttribute("x", wx);
      txt.setAttribute("y", wy + 4);
      txt.setAttribute("text-anchor", "middle");
      txt.setAttribute("font-size", "10px");
      txt.setAttribute("font-weight", "800");
      txt.setAttribute("fill", "#ffffff");
      txt.textContent = wp.step;
      gWp.appendChild(txt);

      layerWaypoints.appendChild(gWp);
    });
  }
}

function renderIntelDossier(trajectory) {
  const avatarElem = document.getElementById("intel-suspect-avatar");
  const armedBadge = document.getElementById("intel-armed-badge");
  const nameElem = document.getElementById("intel-suspect-name");
  const originElem = document.getElementById("intel-origin-cam");
  const currentElem = document.getElementById("intel-current-cam");
  const transitElem = document.getElementById("intel-transit-time");
  const threatStatus = document.getElementById("intel-threat-status");
  const countElem = document.getElementById("waypoint-count");
  const timelineList = document.getElementById("waypoint-timeline-list");

  if (!trajectory) {
    if (avatarElem) avatarElem.src = "/static/placeholder.png";
    if (armedBadge) armedBadge.classList.add("hidden");
    if (nameElem) nameElem.textContent = "No Threat Track Selected";
    if (originElem) originElem.textContent = "--";
    if (currentElem) currentElem.textContent = "--";
    if (transitElem) transitElem.textContent = "--";
    if (threatStatus) {
      threatStatus.textContent = "NORMAL";
      threatStatus.className = "threat-status-tag";
    }
    if (countElem) countElem.textContent = "0";
    if (timelineList) {
      timelineList.innerHTML = '<div class="timeline-empty">Awaiting weapon detection or watchlist target sighting to plot multi-camera trajectory.</div>';
    }
    return;
  }

  const isArmed = trajectory.threat_level === "CRITICAL" || trajectory.is_armed;

  if (avatarElem) {
    avatarElem.src = trajectory.avatar || "/static/placeholder.png";
  }
  if (armedBadge) {
    if (isArmed) armedBadge.classList.remove("hidden");
    else armedBadge.classList.add("hidden");
  }
  if (nameElem) {
    nameElem.textContent = trajectory.suspect_name;
  }
  if (originElem) {
    originElem.textContent = `${trajectory.origin_camera} (${trajectory.origin_zone.split(':')[0]})`;
  }
  if (currentElem) {
    currentElem.textContent = `${trajectory.current_camera} (${trajectory.current_zone.split(':')[0]})`;
  }
  if (transitElem) {
    transitElem.textContent = trajectory.transit_duration || "Active";
  }
  if (threatStatus) {
    if (isArmed) {
      threatStatus.textContent = "CRITICAL ARMED THREAT";
      threatStatus.className = "threat-status-tag threat-critical";
    } else {
      threatStatus.textContent = "ACTIVE TRACKING";
      threatStatus.className = "threat-status-tag";
    }
  }

  // Render Waypoint Timeline Cards
  const waypoints = trajectory.waypoints || [];
  if (countElem) countElem.textContent = waypoints.length;

  if (timelineList) {
    timelineList.innerHTML = "";
    if (waypoints.length === 0) {
      timelineList.innerHTML = '<div class="timeline-empty">No sightings logged yet for this target.</div>';
    } else {
      waypoints.forEach((wp, idx) => {
        const isCurrent = idx === waypoints.length - 1;
        const card = document.createElement("div");
        card.className = `waypoint-card ${isCurrent ? 'is-current' : ''}`;

        const snapHtml = wp.snapshot ? `<img src="${wp.snapshot}" class="waypoint-thumb" alt="Snap" title="View Snapshot">` : "";

        card.innerHTML = `
          <div class="waypoint-badge-step">${wp.step}</div>
          <div class="waypoint-info">
            <div class="waypoint-zone-name">${wp.zone_name}</div>
            <div class="waypoint-meta">
              <span>📹 ${wp.camera_name}</span>
              <span>⏰ ${wp.timestamp ? wp.timestamp.split(' ')[1] : '--'}</span>
              <span style="color: ${isArmed ? '#ff5252' : '#58a6ff'}; font-weight: 600;">${Math.round(wp.confidence)}% Conf</span>
            </div>
          </div>
          ${snapHtml}
        `;

        if (wp.snapshot) {
          card.onclick = () => {
            // Open snapshot in preview modal
            modalWeaponImg.src = wp.snapshot;
            modalWeaponType.textContent = isArmed ? "Armed Suspect Sighting" : "Watchlist Biometric Sighting";
            modalWeaponConfidence.textContent = `${Math.round(wp.confidence)}% Match`;
            modalWeaponCam.textContent = `${wp.camera_name} - ${wp.zone_name}`;
            weaponAlertModal.classList.remove("hidden");
          };
        }

        timelineList.appendChild(card);
      });
    }
  }
}

function animateTrajectoryReplay(trajectory) {
  if (isReplayingTrajectory) return;
  const layerWaypoints = document.getElementById("layer-trajectory-waypoints");
  if (!layerWaypoints || !trajectory || !trajectory.waypoints || trajectory.waypoints.length < 2) return;

  isReplayingTrajectory = true;
  const waypoints = trajectory.waypoints;

  // Create Animated Drone/Suspect Radar Dot
  const drone = document.createElementNS("http://www.w3.org/2000/svg", "g");
  drone.id = "animated-replay-drone";

  const droneRing = document.createElementNS("http://www.w3.org/2000/svg", "circle");
  droneRing.setAttribute("r", "18");
  droneRing.setAttribute("fill", "rgba(255, 23, 68, 0.3)");
  droneRing.setAttribute("stroke", "#ff1744");
  droneRing.setAttribute("stroke-width", "2");

  const droneDot = document.createElementNS("http://www.w3.org/2000/svg", "circle");
  droneDot.setAttribute("r", "6");
  droneDot.setAttribute("fill", "#ffff00");

  drone.appendChild(droneRing);
  drone.appendChild(droneDot);
  layerWaypoints.appendChild(drone);

  let currentLeg = 0;
  let progress = 0;
  const totalLegs = waypoints.length - 1;

  function stepAnimation() {
    if (currentLeg >= totalLegs) {
      // Replay completed
      setTimeout(() => {
        if (drone.parentNode) drone.parentNode.removeChild(drone);
        isReplayingTrajectory = false;
      }, 1000);
      return;
    }

    const p1 = waypoints[currentLeg];
    const p2 = waypoints[currentLeg + 1];

    const x1 = (p1.x / 100) * 1000;
    const y1 = (p1.y / 100) * 600;
    const x2 = (p2.x / 100) * 1000;
    const y2 = (p2.y / 100) * 600;

    progress += 0.02;
    if (progress > 1) {
      progress = 0;
      currentLeg++;
    }

    const curX = x1 + (x2 - x1) * progress;
    const curY = y1 + (y2 - y1) * progress;
    drone.setAttribute("transform", `translate(${curX}, ${curY})`);

    requestAnimationFrame(stepAnimation);
  }

  requestAnimationFrame(stepAnimation);
}

// Boot app
initApp();
