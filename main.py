import os
import io
import time
import base64
import socket
import cv2
import numpy as np
from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from pydantic import BaseModel
from typing import Optional, List

import database
from face_engine import FaceEngine
from weapon_detector import weapon_detector
from body_detector import BodyDetector
from ip_camera import stream_manager
from suspect_tracker import (
    find_associated_face_for_weapon,
    find_associated_body_for_weapon,
    auto_enroll_armed_suspect,
    create_surveillance_threat_snapshot
)

app = FastAPI(title="COPS Camera Wall & Face Recognition System", version="3.0.0")

@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    return Response(status_code=204)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

face_engine = FaceEngine()
body_detector = BodyDetector()

# Throttle alerts per player/camera and weapon/camera
# Configurable 10-Minute Alert Cooldown (600 seconds) to prevent spamming duplicate alerts
ALERT_COOLDOWN_SECONDS = 600.0

_last_alert_times = {}
_last_weapon_alert_times = {}
_last_suspect_auto_enroll = {}  # camera_id -> timestamp to prevent duplicate rapid auto-enrolls

STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
os.makedirs(STATIC_DIR, exist_ok=True)


class DetectRequest(BaseModel):
    image: str
    force_recognition: bool = False
    camera_id: Optional[str] = "cam_main"
    camera_name: Optional[str] = "Main Camera"
    weapon_threshold: Optional[float] = 0.42


class MobileFrameRequest(BaseModel):
    camera_id: str
    camera_name: Optional[str] = "Mobile Phone Camera"
    image: str
    force_recognition: bool = True
    weapon_threshold: Optional[float] = 0.42


class CameraConfigRequest(BaseModel):
    id: str
    name: str
    type: str  # 'webcam', 'mobile', 'cctv_ip'
    stream_url: Optional[str] = ""
    device_id: Optional[str] = ""
    zone_name: Optional[str] = ""
    x: Optional[float] = None
    y: Optional[float] = None


class CameraPositionRequest(BaseModel):
    camera_id: str
    x: float
    y: float
    zone_name: Optional[str] = None


def get_local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('8.8.8.8', 80))
        ip = s.getsockname()[0]
    except Exception:
        ip = '127.0.0.1'
    finally:
        s.close()
    return ip


# Re-initialize any persisted CCTV streams on startup
def _restore_cctv_streams():
    cams = database.get_cameras()
    for cam in cams:
        if cam.get("type") == "cctv_ip" and cam.get("stream_url"):
            stream_manager.add_cctv_stream(cam["id"], cam["stream_url"])

_restore_cctv_streams()


@app.get("/api/status")
def get_status():
    db_status = database.get_db_status()
    watchlist = database.get_watchlist()
    alerts = database.get_alerts(limit=5)
    cameras = database.get_cameras()
    return {
        "status": "online",
        "database": db_status,
        "database_name": db_status.get("db_name", "cops_new"),
        "watchlist_table": "watchlist",
        "alerts_table": "alerts",
        "cameras_table": "cameras",
        "watchlist_count": len(watchlist),
        "recent_alerts_count": len(alerts),
        "camera_count": len(cameras),
        "network_ip": get_local_ip(),
        "models_loaded": {
            "face_detector": "OpenCV YuNet ONNX (0.35 threshold, 5-pt Ocular/Cornea Landmarks)",
            "face_recognizer": "OpenCV SFace ONNX (Periocular Biometrics & Mask-Aware Matching)",
            "body_detector": "YOLOv8n Full Body Human Detector (person_detection_yolov8)",
            "weapon_detector": "Dual-Model YOLOv8 Ensemble (Letterbox Preprocessed, Guns, Pistols, Knives, Blades)",
            "motion_detector": "Frame Differencing & Contour Area"
        }
    }


@app.get("/api/network-ip")
def get_network_ip_endpoint():
    ip = get_local_ip()
    port = int(os.getenv("PORT", 8000))
    return {
        "ip": ip,
        "port": port,
        "mobile_url": f"http://{ip}:{port}/mobile"
    }


# ---------------- CAMERA MANAGEMENT (CAMERA WALL) ----------------
@app.get("/api/cameras")
def list_cameras():
    return database.get_cameras()


@app.post("/api/cameras")
def add_camera_endpoint(req: CameraConfigRequest):
    cam = database.save_camera(
        cam_id=req.id,
        name=req.name,
        cam_type=req.type,
        stream_url=req.stream_url,
        device_id=req.device_id,
        zone_name=req.zone_name,
        x=req.x,
        y=req.y
    )
    if req.type == "cctv_ip" and req.stream_url:
        stream_manager.add_cctv_stream(req.id, req.stream_url)

    return {"success": True, "camera": cam}


@app.delete("/api/cameras/{camera_id}")
def delete_camera_endpoint(camera_id: str):
    stream_manager.remove_stream(camera_id)
    success = database.delete_camera(camera_id)
    return {"success": success}


@app.get("/api/stream/{camera_id}")
def stream_camera(camera_id: str):
    """Streams live MJPEG frames for CCTV / IP cameras."""
    return StreamingResponse(
        stream_manager.generate_mjpeg_stream(camera_id),
        media_type="multipart/x-mixed-replace; boundary=frame"
    )


# ---------------- MOBILE CAMERA STREAM ----------------
@app.post("/api/mobile/frame")
def mobile_frame_endpoint(req: MobileFrameRequest):
    img_data = req.image
    if not img_data:
        raise HTTPException(status_code=400, detail="No image provided")

    if "," in img_data:
        img_data = img_data.split(",", 1)[1]

    try:
        raw_bytes = base64.b64decode(img_data)
        nparr = np.frombuffer(raw_bytes, np.uint8)
        frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid image: {e}")

    if frame is None:
        raise HTTPException(status_code=400, detail="Could not decode frame")

    # Store frame in StreamManager so the camera wall tile can display it
    stream_manager.set_mobile_frame(req.camera_id, frame)

    # Process recognition on frame
    watchlist_players = database.get_watchlist()
    result = face_engine.process_frame(
        frame_bgr=frame,
        known_persons=watchlist_players,
        force_recognition=req.force_recognition
    )

    # Process full-body human detection (head to toe)
    bodies = body_detector.detect_bodies(frame, conf_thresh=0.35)
    result["bodies"] = bodies
    result["has_body"] = len(bodies) > 0
    confusers = body_detector.get_last_confusers()

    # Process weapon scanning (knives, guns/pistols) with actor presence & everyday object gating
    weapons = weapon_detector.detect_weapons(
        frame,
        custom_conf=req.weapon_threshold,
        camera_id=req.camera_id,
        has_actor=len(bodies) > 0 or len(result.get("faces", [])) > 0,
        bodies=bodies,
        faces=result.get("faces", []),
        confusers=confusers
    )
    result["weapons"] = weapons
    result["has_weapon"] = len(weapons) > 0

    now = time.time()
    generated_alerts = []
    auto_enrolled_obj = None

    # Process weapon emergency alerts with temporal tracking verification
    for w_obj in weapons:
        w_cls = w_obj["class"]
        w_tid = w_obj.get("track_id", "")
        # Require confirmation before firing emergency alert
        is_confirmed = w_obj.get("is_confirmed", True)
        if not is_confirmed:
            continue

        assoc_body = find_associated_body_for_weapon(w_obj["bbox"], bodies)
        assoc_face = find_associated_face_for_weapon(
            weapon_bbox=w_obj["bbox"],
            faces=result.get("faces", []),
            bodies=bodies,
            frame_shape=frame.shape[:2]
        )

        # 10-Minute Cooldown keyed by camera and weapon class (prevents track ID jitter from spamming)
        w_key = f"weapon_{req.camera_id}_{w_cls}"
        last_w_alert = _last_weapon_alert_times.get(w_key, 0)
        if now - last_w_alert > ALERT_COOLDOWN_SECONDS:
            _last_weapon_alert_times[w_key] = now

            # High-resolution contextual surveillance snapshot (suspect actor + weapon with HUD)
            snap_b64 = create_surveillance_threat_snapshot(
                frame_bgr=frame,
                weapon_obj=w_obj,
                associated_body=assoc_body,
                associated_face=assoc_face,
                camera_name=req.camera_name or "Mobile Phone Camera",
                title_text=f"ARMED THREAT: {w_obj['label'].upper()}"
            )

            w_alert = database.generate_weapon_alert(
                weapon_class=w_cls,
                label=w_obj["label"],
                confidence=w_obj["confidence"],
                snapshot=snap_b64,
                camera_id=req.camera_id,
                camera_name=req.camera_name or "Mobile Phone Camera",
                track_id=w_tid
            )
            generated_alerts.append(w_alert)

        # --- AUTO-ENROLL ARMED SUSPECT FOR CROSS-CAMERA DETECTION ---
        # Cooldown check: only applies if a suspect was successfully auto-enrolled on this camera recently
        last_enroll = _last_suspect_auto_enroll.get(req.camera_id, 0)
        if now - last_enroll > 5.0 and assoc_face is not None:
            enrolled = auto_enroll_armed_suspect(
                frame_bgr=frame,
                weapon_obj=w_obj,
                associated_face=assoc_face,
                camera_id=req.camera_id,
                camera_name=req.camera_name or "Mobile Phone Camera",
                face_engine=face_engine
            )
            if enrolled:
                _last_suspect_auto_enroll[req.camera_id] = now
                auto_enrolled_obj = enrolled
                watchlist_players = database.get_watchlist()
                players_by_id = {p["id"]: p for p in watchlist_players}

    # Process watchlist target alerts (including masked suspects matched by ocular biometrics)
    players_by_id = {p["id"]: p for p in watchlist_players}
    for face in result.get("faces", []):
        if face.get("is_match") and face.get("person_id"):
            pid = face["person_id"]
            player_obj = players_by_id.get(pid, {})
            # 10-Minute Cooldown keyed by camera and suspect ID
            key = f"face_{req.camera_id}_{pid}"
            last_alert = _last_alert_times.get(key, 0)
            if now - last_alert > ALERT_COOLDOWN_SECONDS:
                _last_alert_times[key] = now
                is_masked = face.get("is_masked", False)

                # Check if this person was an auto-enrolled armed suspect from another camera
                p_origin = player_obj.get("origin_camera_id", "")
                is_armed_suspect = (
                    player_obj.get("threat_level") == "ARMED_SUSPECT" or
                    player_obj.get("auto_enrolled") or
                    "ARMED SUSPECT" in str(face["name"]).upper()
                )
                is_cross_camera = is_armed_suspect and (p_origin and p_origin != (req.camera_id or "cam_main"))

                if is_cross_camera:
                    p_name = f"🚨 CROSS-CAM ALERT: {face['name']}"
                    info_text = (
                        f"CRITICAL: Armed suspect first seen on camera '{p_origin}' "
                        f"has now transitioned and was detected on '{req.camera_name or req.camera_id}'!"
                    )
                    alert_type = "CROSS_CAMERA_ARMED_TRANSITION"
                    threat_level = "CRITICAL"
                elif is_armed_suspect:
                    p_name = f"🚨 {face['name']}"
                    info_text = face.get("info", "") or "Auto-Enrolled Armed Suspect Detected"
                    alert_type = "ARMED_SUSPECT_SIGHTING"
                    threat_level = "HIGH"
                else:
                    p_name = f"{face['name']} [😷 MASKED SUSPECT]" if is_masked else face["name"]
                    info_text = f"👁️ Ocular / Cornea Match ({face['confidence']}%) - Mask Detected" if is_masked else (face.get("info", "") or "Facial Recognition Match")
                    alert_type = "PLAYER_WATCHLIST_MATCH"
                    threat_level = "MEDIUM"

                snap_b64 = create_surveillance_threat_snapshot(
                    frame_bgr=frame,
                    associated_face=face,
                    camera_name=req.camera_name or "Mobile Phone Camera",
                    title_text="CROSS-CAM SIGHTING" if is_cross_camera else ("ARMED SUSPECT" if is_armed_suspect else "WATCHLIST MATCH")
                )
                face["snapshot"] = snap_b64

                alert_record = database.generate_alert(
                    player_id=pid,
                    player_name=p_name,
                    info=info_text,
                    confidence=face["confidence"] / 100.0,
                    snapshot=snap_b64,
                    camera_id=req.camera_id,
                    camera_name=req.camera_name or "Mobile Phone Camera",
                    alert_type=alert_type,
                    threat_level=threat_level,
                    origin_camera_id=p_origin
                )
                generated_alerts.append(alert_record)

    result["alerts_generated"] = generated_alerts
    result["has_alert"] = len(generated_alerts) > 0
    result["has_auto_enroll"] = auto_enrolled_obj is not None
    result["auto_enrolled"] = auto_enrolled_obj
    return result


# Standby image buffer for mobile cameras when waiting for phone connection
_standby_img = np.full((360, 480, 3), (16, 21, 28), dtype=np.uint8)
cv2.circle(_standby_img, (240, 130), 45, (40, 50, 65), -1)
cv2.putText(_standby_img, "MOBILE CAMERA STANDBY", (95, 220), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (88, 166, 255), 2)
cv2.putText(_standby_img, "Waiting for phone stream to connect...", (75, 260), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (139, 148, 158), 1)
_, _sbuf = cv2.imencode(".jpg", _standby_img, [cv2.IMWRITE_JPEG_QUALITY, 80])
_STANDBY_BYTES = _sbuf.tobytes()

@app.get("/api/mobile/frame/{camera_id}")
def get_mobile_frame_preview(camera_id: str):
    """Returns the latest snapshot of a mobile camera for wall rendering."""
    frame = stream_manager.get_latest_frame(camera_id)
    if frame is None:
        return Response(content=_STANDBY_BYTES, media_type="image/jpeg", status_code=200)
    _, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
    return Response(content=buf.tobytes(), media_type="image/jpeg")


# ---------------- WATCHLIST ENDPOINTS ----------------
@app.get("/api/watchlist")
def list_watchlist():
    items = database.get_watchlist()
    cleaned = []
    for p in items:
        cleaned.append({
            "id": p.get("id"),
            "name": p.get("name"),
            "info": p.get("info", p.get("details", "")),
            "image": p.get("image"),
            "status": p.get("status", "WATCHED"),
            "threat_level": p.get("threat_level", "WATCHED"),
            "origin_camera_id": p.get("origin_camera_id", ""),
            "auto_enrolled": p.get("auto_enrolled", False),
            "created_at": p.get("created_at"),
            "has_embedding": bool(p.get("embedding"))
        })
    return cleaned


@app.get("/api/persons")
def list_persons_alias():
    return list_watchlist()


@app.post("/api/watchlist")
async def add_watchlist_endpoint(
    name: str = Form(...),
    info: str = Form(""),
    file: UploadFile = File(...)
):
    if not name.strip():
        raise HTTPException(status_code=400, detail="Player name is required")

    contents = await file.read()
    if len(contents) == 0:
        raise HTTPException(status_code=400, detail="Uploaded photo is empty")

    embedding, bbox, err = face_engine.extract_face_embedding(contents)
    if err or embedding is None:
        raise HTTPException(status_code=400, detail=err or "Face extraction failed")

    img_b64 = "data:image/jpeg;base64," + base64.b64encode(contents).decode("utf-8")

    record = database.add_to_watchlist(
        name=name.strip(),
        info=info.strip(),
        embedding=embedding,
        image_data=img_b64
    )

    return {
        "success": True,
        "message": f"Player '{name}' added to watchlist table successfully in database 'cops_new'",
        "player": {
            "id": record["id"],
            "name": record["name"],
            "info": record["info"],
            "created_at": record["created_at"]
        }
    }


@app.post("/api/persons")
async def add_persons_alias(name: str = Form(...), details: str = Form(""), file: UploadFile = File(...)):
    return await add_watchlist_endpoint(name=name, info=details, file=file)


@app.delete("/api/watchlist/{item_id}")
def delete_watchlist_endpoint(item_id: str):
    success = database.delete_from_watchlist(item_id)
    return {"success": success, "message": "Player removed from watchlist table"}


@app.delete("/api/persons/{person_id}")
def delete_persons_alias(person_id: str):
    return delete_watchlist_endpoint(person_id)


# ---------------- DETECTION & ALERT GENERATION ----------------
@app.post("/api/detect")
def detect_endpoint(req: DetectRequest):
    img_data = req.image
    if not img_data:
        raise HTTPException(status_code=400, detail="No image provided")

    if "," in img_data:
        img_data = img_data.split(",", 1)[1]

    try:
        raw_bytes = base64.b64decode(img_data)
        nparr = np.frombuffer(raw_bytes, np.uint8)
        frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid image format: {e}")

    if frame is None:
        raise HTTPException(status_code=400, detail="Could not decode frame")

    watchlist_players = database.get_watchlist()
    players_by_id = {p["id"]: p for p in watchlist_players}

    result = face_engine.process_frame(
        frame_bgr=frame,
        known_persons=watchlist_players,
        force_recognition=req.force_recognition
    )

    # Process full-body human detection (head to toe)
    bodies = body_detector.detect_bodies(frame, conf_thresh=0.35)
    result["bodies"] = bodies
    result["has_body"] = len(bodies) > 0
    confusers = body_detector.get_last_confusers()

    # Process weapon scanning (knives, guns/pistols) with actor presence & everyday object gating
    weapons = weapon_detector.detect_weapons(
        frame,
        custom_conf=req.weapon_threshold,
        camera_id=req.camera_id or "cam_main",
        has_actor=len(bodies) > 0 or len(result.get("faces", [])) > 0,
        bodies=bodies,
        faces=result.get("faces", []),
        confusers=confusers
    )
    result["weapons"] = weapons
    result["has_weapon"] = len(weapons) > 0

    now = time.time()
    generated_alerts = []
    auto_enrolled_obj = None

    cam_id = req.camera_id or "cam_main"
    cam_name = req.camera_name or "Main Surveillance"

    # Process weapon emergency alerts with temporal tracking verification
    for w_obj in weapons:
        w_cls = w_obj["class"]
        w_tid = w_obj.get("track_id", "")
        is_confirmed = w_obj.get("is_confirmed", True)
        if not is_confirmed:
            continue

        assoc_body = find_associated_body_for_weapon(w_obj["bbox"], bodies)
        assoc_face = find_associated_face_for_weapon(
            weapon_bbox=w_obj["bbox"],
            faces=result.get("faces", []),
            bodies=bodies,
            frame_shape=frame.shape[:2]
        )

        # 10-Minute Cooldown keyed by camera and weapon class (prevents track ID jitter from spamming)
        w_key = f"weapon_{cam_id}_{w_cls}"
        last_w_alert = _last_weapon_alert_times.get(w_key, 0)
        if now - last_w_alert > ALERT_COOLDOWN_SECONDS:
            _last_weapon_alert_times[w_key] = now

            # High-resolution contextual surveillance snapshot (suspect actor + weapon with HUD)
            snap_b64 = create_surveillance_threat_snapshot(
                frame_bgr=frame,
                weapon_obj=w_obj,
                associated_body=assoc_body,
                associated_face=assoc_face,
                camera_name=cam_name,
                title_text=f"ARMED THREAT: {w_obj['label'].upper()}"
            )

            w_alert = database.generate_weapon_alert(
                weapon_class=w_cls,
                label=w_obj["label"],
                confidence=w_obj["confidence"],
                snapshot=snap_b64,
                camera_id=cam_id,
                camera_name=cam_name,
                track_id=w_tid
            )
            generated_alerts.append(w_alert)

        # --- AUTO-ENROLL ARMED SUSPECT FOR CROSS-CAMERA DETECTION ---
        # Cooldown check: only applies if a suspect was successfully auto-enrolled on this camera recently
        last_enroll = _last_suspect_auto_enroll.get(cam_id, 0)
        if now - last_enroll > 5.0 and assoc_face is not None:
            enrolled = auto_enroll_armed_suspect(
                frame_bgr=frame,
                weapon_obj=w_obj,
                associated_face=assoc_face,
                camera_id=cam_id,
                camera_name=cam_name,
                face_engine=face_engine
            )
            if enrolled:
                _last_suspect_auto_enroll[cam_id] = now
                auto_enrolled_obj = enrolled
                watchlist_players = database.get_watchlist()
                players_by_id = {p["id"]: p for p in watchlist_players}

    # Process watchlist target alerts (including masked suspects matched by ocular biometrics)
    players_by_id = {p["id"]: p for p in watchlist_players}
    for face in result.get("faces", []):
        if face.get("is_match") and face.get("person_id"):
            pid = face["person_id"]
            player_obj = players_by_id.get(pid, {})
            face["registered_image"] = player_obj.get("image", "")

            # 10-Minute Cooldown keyed by camera and suspect ID
            key = f"face_{cam_id}_{pid}"
            last_alert = _last_alert_times.get(key, 0)
            if now - last_alert > ALERT_COOLDOWN_SECONDS:
                _last_alert_times[key] = now
                is_masked = face.get("is_masked", False)

                # Check if this person was an auto-enrolled armed suspect from another camera
                p_origin = player_obj.get("origin_camera_id", "")
                is_armed_suspect = (
                    player_obj.get("threat_level") == "ARMED_SUSPECT" or
                    player_obj.get("auto_enrolled") or
                    "ARMED SUSPECT" in str(face["name"]).upper()
                )
                is_cross_camera = is_armed_suspect and (p_origin and p_origin != cam_id)

                if is_cross_camera:
                    p_name = f"🚨 CROSS-CAM ALERT: {face['name']}"
                    info_text = (
                        f"CRITICAL: Armed suspect first seen on camera '{p_origin}' "
                        f"has now transitioned and was detected on '{cam_name}'!"
                    )
                    alert_type = "CROSS_CAMERA_ARMED_TRANSITION"
                    threat_level = "CRITICAL"
                elif is_armed_suspect:
                    p_name = f"🚨 {face['name']}"
                    info_text = face.get("info", "") or "Auto-Enrolled Armed Suspect Detected"
                    alert_type = "ARMED_SUSPECT_SIGHTING"
                    threat_level = "HIGH"
                else:
                    p_name = f"{face['name']} [😷 MASKED SUSPECT]" if is_masked else face["name"]
                    info_text = f"👁️ Ocular / Cornea Match ({face['confidence']}%) - Mask Detected" if is_masked else (face.get("info", face.get("details", "")) or "Facial Recognition Match")
                    alert_type = "PLAYER_WATCHLIST_MATCH"
                    threat_level = "MEDIUM"

                snap_b64 = create_surveillance_threat_snapshot(
                    frame_bgr=frame,
                    associated_face=face,
                    camera_name=cam_name,
                    title_text="CROSS-CAM SIGHTING" if is_cross_camera else ("ARMED SUSPECT" if is_armed_suspect else "WATCHLIST MATCH")
                )
                face["snapshot"] = snap_b64

                alert_record = database.generate_alert(
                    player_id=pid,
                    player_name=p_name,
                    info=info_text,
                    confidence=face["confidence"] / 100.0,
                    snapshot=snap_b64,
                    camera_id=cam_id,
                    camera_name=cam_name,
                    alert_type=alert_type,
                    threat_level=threat_level,
                    origin_camera_id=p_origin
                )
                generated_alerts.append(alert_record)

    result["alerts_generated"] = generated_alerts
    result["has_alert"] = len(generated_alerts) > 0
    result["has_auto_enroll"] = auto_enrolled_obj is not None
    result["auto_enrolled"] = auto_enrolled_obj
    return result


@app.post("/api/alerts/reset_cooldown")
def reset_alert_cooldown():
    """Resets all 10-minute alert suppression cooldown timers."""
    _last_alert_times.clear()
    _last_weapon_alert_times.clear()
    _last_suspect_auto_enroll.clear()
    return {"status": "success", "message": "All alert cooldown timers have been reset."}


# ---------------- ALERTS ENDPOINTS ----------------
@app.get("/api/alerts")
def get_alerts_endpoint(limit: int = Query(25, ge=1, le=100)):
    return database.get_alerts(limit=limit)


@app.get("/api/detections")
def get_detections_alias(limit: int = Query(25, ge=1, le=100)):
    return database.get_alerts(limit=limit)


@app.delete("/api/alerts")
def clear_alerts_endpoint():
    database.clear_alerts()
    return {"success": True, "message": "Alerts cleared"}


# ---------------- TRAJECTORY & 2D FLOORPLAN ENDPOINTS ----------------
@app.get("/api/trajectories")
def get_trajectories_endpoint(limit: int = Query(50, ge=1, le=200)):
    """Computes multi-camera suspect movement trajectories & active threat zones."""
    import trajectory_tracker
    return trajectory_tracker.compute_suspect_trajectories(max_alerts=limit)


@app.post("/api/trajectories/simulate_demo")
def simulate_trajectory_demo():
    """Simulates a multi-camera armed suspect pursuit scenario for viva/demo testing."""
    import trajectory_tracker
    return trajectory_tracker.simulate_cross_camera_trajectory_demo()


@app.post("/api/trajectories/camera-position")
def update_camera_position_endpoint(req: CameraPositionRequest):
    """Saves user-customized camera blueprint position (x, y) or physical zone label."""
    success = database.update_camera_position(
        cam_id=req.camera_id,
        x=req.x,
        y=req.y,
        zone_name=req.zone_name
    )
    return {"success": success, "camera_id": req.camera_id, "x": req.x, "y": req.y}


@app.post("/api/trajectories/auto-arrange")
def auto_arrange_layout_endpoint():
    """Resets coordinates so the dynamic floorplan engine auto-spaces all connected cameras."""
    database.reset_camera_positions()
    import trajectory_tracker
    return {
        "success": True,
        "message": "Camera floorplan positions auto-arranged successfully.",
        "zones": trajectory_tracker.get_facility_zones(),
        "camera_nodes": trajectory_tracker.get_all_camera_nodes()
    }


@app.get("/api/facility/layout")
def get_facility_layout():
    """Returns dynamic facility zones and physical CCTV node blueprint placements."""
    import trajectory_tracker
    return {
        "zones": trajectory_tracker.get_facility_zones(),
        "camera_nodes": trajectory_tracker.get_all_camera_nodes()
    }


# ---------------- CRIME DANGER MAP & SAFETY ADVISORY ENDPOINTS ----------------
class AnalyzeSectorRequest(BaseModel):
    latitude: float
    longitude: float
    location_name: str = "Scanning Sector..."
    time_of_day: str = "12:00"


@app.get("/api/hotspots")
def get_hotspots_endpoint():
    """Returns real Mumbai crime hotspots dataset for Mapbox GL JS map."""
    import crime_map_service
    return crime_map_service.get_hotspots_service()


@app.post("/api/analyze")
def analyze_sector_endpoint(req: AnalyzeSectorRequest):
    """Spatial-temporal risk prediction & tactical profiling for selected location."""
    import crime_map_service
    return crime_map_service.analyze_sector_service(
        lat=req.latitude,
        lon=req.longitude,
        location_name=req.location_name,
        time_of_day=req.time_of_day
    )


@app.get("/api/crime-hotspots")
def get_crime_hotspots_endpoint():
    """Returns all geospatial crime danger locations, threat scores, and precautions."""
    import crime_map_service
    return crime_map_service.get_all_crime_hotspots()


@app.get("/api/crime-hotspots/assess")
def assess_location_risk_endpoint(
    lat: float = Query(..., description="Latitude"),
    lng: float = Query(..., description="Longitude")
):
    """Computes real-time danger score & precautions for given coordinates."""
    import crime_map_service
    return crime_map_service.assess_location_risk(lat, lng)


# Mount static assets
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/crime-map")
@app.get("/map")
def serve_crime_map_page():
    """Serves the standalone Public & Officer Crime Danger Hotspot Map page."""
    map_file = os.path.join(STATIC_DIR, "crime_map.html")
    if os.path.exists(map_file):
        return FileResponse(map_file)
    return JSONResponse({"message": "Crime Map page not found"})


@app.get("/mobile")
def serve_mobile_page():
    mobile_file = os.path.join(STATIC_DIR, "mobile.html")
    if os.path.exists(mobile_file):
        return FileResponse(mobile_file)
    return JSONResponse({"message": "Mobile streaming page not found"})


@app.get("/")
def serve_home():
    """Home / landing page. Falls back to the dashboard if home.html is missing."""
    home_file = os.path.join(STATIC_DIR, "home.html")
    if os.path.exists(home_file):
        return FileResponse(home_file)
    return serve_index()


@app.get("/dashboard")
def serve_index():
    index_file = os.path.join(STATIC_DIR, "index.html")
    if os.path.exists(index_file):
        return FileResponse(index_file)
    return JSONResponse({"message": "Frontend not ready yet"})
