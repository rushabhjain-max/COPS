"""
COPS-4 Armed Suspect Auto-Enrollment, Surveillance Snapshot & Cross-Camera Tracking Helper.
Features:
1. Associates detected weapons with human actors, bodies, and faces.
2. Generates high-resolution, context-rich surveillance snapshots (labeled suspect + weapon HUD).
3. Automatically enrolls the armed suspect into the MongoDB Atlas Watchlist with verified 128-D biometrics.
4. Enables cross-camera transition tracking when the armed suspect appears on any other CCTV feed.
"""

import cv2
import base64
import time
import datetime
from typing import List, Dict, Any, Optional, Tuple
import database


def find_associated_body_for_weapon(
    weapon_bbox: List[int],
    bodies: List[Dict[str, Any]]
) -> Optional[Dict[str, Any]]:
    """Finds the human body bounding box holding or closest to the weapon."""
    if not bodies:
        return None
    if len(bodies) == 1:
        return bodies[0]

    wx, wy, ww, wh = weapon_bbox
    w_cx, w_cy = wx + ww / 2.0, wy + wh / 2.0

    best_body = None
    best_dist = float("inf")
    for b in bodies:
        bx, by, bw, bh = b["bbox"]
        if (bx - 50 <= w_cx <= bx + bw + 50) and (by - 50 <= w_cy <= by + bh + 50):
            return b
        b_cx, b_cy = bx + bw / 2.0, by + bh / 2.0
        dist = ((b_cx - w_cx) ** 2 + (b_cy - w_cy) ** 2) ** 0.5
        if dist < best_dist:
            best_dist = dist
            best_body = b

    return best_body


def find_associated_face_for_weapon(
    weapon_bbox: List[int],
    faces: List[Dict[str, Any]],
    bodies: List[Dict[str, Any]],
    frame_shape: Tuple[int, int]
) -> Optional[Dict[str, Any]]:
    """
    Finds the face belonging to the person carrying the weapon.
    1. First checks if weapon is inside or nearby a detected body, matching face inside that body.
    2. If single face in frame, directly associates.
    3. Otherwise, finds nearest face within plausible reach.
    """
    if not faces:
        return None

    if len(faces) == 1:
        return faces[0]

    wx, wy, ww, wh = weapon_bbox
    w_cx, w_cy = wx + ww / 2.0, wy + wh / 2.0

    # 1. Match via human body bounding box
    for body in bodies:
        bx, by, bw, bh = body["bbox"]
        if (bx - 60 <= w_cx <= bx + bw + 60) and (by - 50 <= w_cy <= by + bh + 50):
            for f in faces:
                fx, fy, fw, fh = f["bbox"]
                f_cx, f_cy = fx + fw / 2.0, fy + fh / 2.0
                if (bx - 30 <= f_cx <= bx + bw + 30) and (by - 30 <= f_cy <= by + bh * 0.7):
                    return f

    # 2. Nearest face fallback
    best_dist = float("inf")
    best_face = None
    for f in faces:
        fx, fy, fw, fh = f["bbox"]
        f_cx, f_cy = fx + fw / 2.0, fy + fh / 2.0
        dist = ((f_cx - w_cx) ** 2 + (f_cy - w_cy) ** 2) ** 0.5
        if dist < best_dist:
            best_dist = dist
            best_face = f

    return best_face


def create_surveillance_threat_snapshot(
    frame_bgr,
    weapon_obj: Optional[Dict[str, Any]] = None,
    associated_body: Optional[Dict[str, Any]] = None,
    associated_face: Optional[Dict[str, Any]] = None,
    camera_name: str = "Surveillance Camera",
    title_text: Optional[str] = None
) -> str:
    """
    Generates a high-resolution, context-rich surveillance snapshot of the threat event.
    Crops around the suspect actor and weapon with ample context and draws professional HUD tags.
    Returns: JPEG base64 string
    """
    if frame_bgr is None or frame_bgr.size == 0:
        return ""

    fh, fw = frame_bgr.shape[:2]
    annotated = frame_bgr.copy()

    # Determine bounding ROI
    boxes_to_include = []
    if weapon_obj and "bbox" in weapon_obj:
        boxes_to_include.append(weapon_obj["bbox"])
    if associated_body and "bbox" in associated_body:
        boxes_to_include.append(associated_body["bbox"])
    if associated_face and "bbox" in associated_face:
        boxes_to_include.append(associated_face["bbox"])

    if not boxes_to_include:
        crop_x1, crop_y1, crop_x2, crop_y2 = 0, 0, fw, fh
    else:
        min_x = min(b[0] for b in boxes_to_include)
        min_y = min(b[1] for b in boxes_to_include)
        max_x = max(b[0] + b[2] for b in boxes_to_include)
        max_y = max(b[1] + b[3] for b in boxes_to_include)

        box_w = max_x - min_x
        box_h = max_y - min_y

        # Generous context padding (at least 35% on all sides)
        pad_x = max(int(box_w * 0.35), 45)
        pad_y = max(int(box_h * 0.35), 45)

        crop_x1 = max(0, min_x - pad_x)
        crop_y1 = max(0, min_y - pad_y)
        crop_x2 = min(fw, max_x + pad_x)
        crop_y2 = min(fh, max_y + pad_y)

        # Enforce minimum dimension of 380x280 so snapshot is never a tiny blurry icon
        cur_w = crop_x2 - crop_x1
        cur_h = crop_y2 - crop_y1
        if cur_w < 380:
            diff = 380 - cur_w
            crop_x1 = max(0, crop_x1 - diff // 2)
            crop_x2 = min(fw, crop_x2 + (diff - diff // 2))
        if cur_h < 280:
            diff = 280 - cur_h
            crop_y1 = max(0, crop_y1 - diff // 2)
            crop_y2 = min(fh, crop_y2 + (diff - diff // 2))

    # Draw HUD tags on the annotated frame
    if associated_body and "bbox" in associated_body:
        bx, by, bw, bh = associated_body["bbox"]
        cv2.rectangle(annotated, (bx, by), (bx + bw, by + bh), (255, 170, 0), 2)
        cv2.putText(annotated, "SUSPECT ACTOR", (bx, max(18, by - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 170, 0), 2)

    if associated_face and "bbox" in associated_face:
        fx, fy, fw_f, fh_f = associated_face["bbox"]
        cv2.rectangle(annotated, (fx, fy), (fx + fw_f, fy + fh_f), (0, 230, 255), 2)
        f_lbl = associated_face.get("name") if associated_face.get("is_match") else "FACE / OCULAR"
        if associated_face.get("is_masked"):
            f_lbl += " [MASKED]"
        cv2.putText(annotated, f_lbl, (fx, max(18, fy - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.50, (0, 230, 255), 2)

    if weapon_obj and "bbox" in weapon_obj:
        wx, wy, ww, wh = weapon_obj["bbox"]
        w_lbl = f"{weapon_obj.get('label', 'WEAPON').upper()} ({weapon_obj.get('confidence', 0)}%)"
        cv2.rectangle(annotated, (wx, wy), (wx + ww, wy + wh), (0, 0, 235), 2)
        text_size, _ = cv2.getTextSize(w_lbl, cv2.FONT_HERSHEY_SIMPLEX, 0.55, 2)
        cv2.rectangle(annotated, (wx, max(0, wy - text_size[1] - 8)), (wx + text_size[0] + 6, wy), (0, 0, 235), -1)
        cv2.putText(annotated, w_lbl, (wx + 3, max(12, wy - 4)), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 2)

    # Crop the context region
    threat_crop = annotated[crop_y1:crop_y2, crop_x1:crop_x2]
    if threat_crop.size == 0:
        threat_crop = annotated

    # HUD Banner stamp at top
    now_stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    hdr_text = f"THREAT EVENT | {camera_name} | {now_stamp}"
    th_h, th_w = threat_crop.shape[:2]
    cv2.rectangle(threat_crop, (0, 0), (th_w, 24), (20, 20, 25), -1)
    cv2.putText(threat_crop, hdr_text, (8, 17), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 215, 255), 1)

    # Scale if excessively large to keep storage light and fast
    if th_w > 640 or th_h > 480:
        scale = min(640 / th_w, 480 / th_h)
        threat_crop = cv2.resize(threat_crop, (int(th_w * scale), int(th_h * scale)), interpolation=cv2.INTER_AREA)

    _, buf = cv2.imencode(".jpg", threat_crop, [cv2.IMWRITE_JPEG_QUALITY, 90])
    return "data:image/jpeg;base64," + base64.b64encode(buf.tobytes()).decode("utf-8")


def auto_enroll_armed_suspect(
    frame_bgr,
    weapon_obj: Dict[str, Any],
    associated_face: Dict[str, Any],
    camera_id: str,
    camera_name: str,
    face_engine
) -> Optional[Dict[str, Any]]:
    """
    Enrolls the armed suspect's face and 128-D biometric embedding into MongoDB Atlas Watchlist.
    Ensures seamless cross-camera transition tracking across all CCTV streams.
    """
    if associated_face is None:
        return None

    # Check if face already matched an existing person in watchlist
    if associated_face.get("is_match") and associated_face.get("person_id"):
        return None

    # 1. Retrieve 128-D embedding:
    # First priority: embedding already computed in face_engine.process_frame()
    embedding = associated_face.get("embedding")

    fx, fy, fw, fh = associated_face["bbox"]
    h_img, w_img = frame_bgr.shape[:2]

    # Crop clean face photo with square aspect ratio to prevent stretching
    cx = fx + fw // 2
    cy = fy + fh // 2
    crop_size = int(max(fw, fh) * 1.55)
    x1 = max(0, cx - crop_size // 2)
    y1 = max(0, cy - crop_size // 2)
    x2 = min(w_img, cx + crop_size // 2)
    y2 = min(h_img, cy + crop_size // 2)

    face_crop = frame_bgr[y1:y2, x1:x2]
    if face_crop.size == 0 or face_crop.shape[0] < 15 or face_crop.shape[1] < 15:
        return None

    # If embedding wasn't attached, extract via face_engine fallback
    if not embedding or len(embedding) != 128:
        emb, _, _ = face_engine.extract_face_embedding(face_crop)
        if emb and len(emb) == 128:
            embedding = emb

    if not embedding or len(embedding) != 128:
        print("[AutoEnroll] Warning: Face detected but could not extract valid 128-D embedding.")
        return None

    # Standardize face crop avatar size for watchlist (180x180 square)
    avatar_crop = cv2.resize(face_crop, (180, 180), interpolation=cv2.INTER_AREA)
    _, buf = cv2.imencode(".jpg", avatar_crop, [cv2.IMWRITE_JPEG_QUALITY, 90])
    snap_b64 = "data:image/jpeg;base64," + base64.b64encode(buf.tobytes()).decode("utf-8")

    weapon_lbl = weapon_obj.get("label", "Weapon").upper()
    is_masked = associated_face.get("is_masked", False)
    mask_tag = " [MASKED]" if is_masked else ""
    suspect_tag = f"🚨 ARMED SUSPECT{mask_tag} ({weapon_lbl})"
    now_str = datetime.datetime.now().strftime("%H:%M:%S")
    info = (
        f"AUTO-CAPTURED: Armed with {weapon_obj.get('label')} ({weapon_obj.get('confidence')}%) "
        f"on camera '{camera_name}' at {now_str}. "
        f"Enrolled for cross-camera tracking."
    )

    # Prevent duplicate auto-enrollment if suspect is already enrolled (cosine similarity >= 0.36)
    existing_wl = database.get_watchlist()
    for item in existing_wl:
        emb = item.get("embedding")
        if emb and len(emb) == 128:
            sim = face_engine.compare_embeddings(embedding, emb)
            if sim >= 0.36:
                print(f"[AutoEnroll] Suspect already enrolled in watchlist as '{item.get('name')}' (sim: {round(sim, 3)}).")
                return item

    # Save to MongoDB Atlas Watchlist
    new_record = database.add_to_watchlist(
        name=suspect_tag,
        info=info,
        embedding=embedding,
        image_data=snap_b64,
        threat_level="ARMED_SUSPECT",
        origin_camera_id=camera_id,
        auto_enrolled=True
    )
    print(f"[AutoEnroll] SUCCESS: Enrolled armed suspect '{suspect_tag}' from camera '{camera_name}' into Watchlist (ID: {new_record.get('id')})!")
    return new_record
