"""
COPS-4 Dynamic Multi-Camera Trajectory, Architectural Floorplan & Threat Heatmap Engine.
Features:
1. Dynamically generates facility zones and architectural blueprint rooms for ANY number of connected cameras.
2. Supports Laptop webcams, Mobile phone cameras, USB external cams, and CCTV RTSP/IP streams seamlessly.
3. Automatically computes optimal room coordinates and corridor transit links, scaling from 1 to 12+ cameras.
4. Allows custom zone naming and custom camera placement (drag-and-drop coordinate persistence).
5. Chronologically reconstructs suspect movement trajectories and highlights real-time active threat sectors.
"""

import math
import time
import datetime
import uuid
from typing import List, Dict, Any, Optional
import database


def calculate_dynamic_layout(cams: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Dynamically generates architectural facility zones and room bounding boxes
    based on the actual cameras connected in the system.
    Scales smoothly from 1 camera up to 12+ cameras without rigid hardcoded rooms.
    """
    # Ensure primary/default camera is always present if camera list is empty
    active_cams = list(cams)
    if not any(c.get("id") == "cam_default" for c in active_cams):
        active_cams.insert(0, {
            "id": "cam_default",
            "name": "Laptop / Primary Webcam",
            "type": "webcam",
            "zone_name": "Main Entrance & Lobby",
            "stream_url": "",
            "device_id": ""
        })

    num_cams = len(active_cams)
    zones = []

    # Architectural Blueprint Canvas Boundaries (SVG viewport: 1000 x 600)
    canvas_x = 50
    canvas_y = 50
    canvas_w = 900
    canvas_h = 500

    # Determine Grid Columns and Rows based on camera count
    if num_cams == 1:
        cols, rows = 1, 1
    elif num_cams == 2:
        cols, rows = 2, 1
    elif num_cams <= 4:
        cols, rows = 2, 2
    elif num_cams <= 6:
        cols, rows = 3, 2
    elif num_cams <= 9:
        cols, rows = 3, 3
    else:
        cols = 4
        rows = math.ceil(num_cams / 4)

    gap_x = 24
    gap_y = 24
    room_w = (canvas_w - (cols - 1) * gap_x) / cols
    room_h = (canvas_h - (rows - 1) * gap_y) / rows

    for idx, cam in enumerate(active_cams):
        cid = str(cam.get("id"))
        cname = str(cam.get("name", f"Camera {idx + 1}"))
        ctype = str(cam.get("type", "webcam"))
        custom_zone = str(cam.get("zone_name", "")).strip()

        col_idx = idx % cols
        row_idx = idx // cols

        # Calculate Room SVG bounding box
        rx = canvas_x + col_idx * (room_w + gap_x)
        ry = canvas_y + row_idx * (room_h + gap_y)

        # Default center coordinates within room in percentage (0-100%)
        default_pct_x = ((rx + room_w / 2) / 1000.0) * 100.0
        default_pct_y = ((ry + room_h / 2 + 10) / 600.0) * 100.0

        # Use user-saved position if present, otherwise use auto-calculated grid center
        pct_x = float(cam["x"]) if cam.get("x") is not None else round(default_pct_x, 1)
        pct_y = float(cam["y"]) if cam.get("y") is not None else round(default_pct_y, 1)

        # Zone Display Title
        if custom_zone:
            zone_display_name = f"Zone {idx + 1}: {custom_zone}"
        else:
            # Descriptive default based on camera name
            zone_display_name = f"Zone {idx + 1}: {cname}"

        # Zone Code
        code = f"ZONE_{idx + 1:02d}"
        if "entrance" in cname.lower() or "lobby" in cname.lower() or "gate" in cname.lower():
            code = "ENTRANCE"
        elif "corridor" in cname.lower() or "hall" in cname.lower():
            code = "CORRIDOR"
        elif "vault" in cname.lower() or "server" in cname.lower():
            code = "SECURE_WING"
        elif "exit" in cname.lower() or "perimeter" in cname.lower():
            code = "PERIMETER"

        zones.append({
            "id": f"zone_{cid}",
            "zone_index": idx + 1,
            "name": zone_display_name,
            "code": code,
            "camera_id": cid,
            "camera_name": cname,
            "camera_type": ctype,
            "description": f"Real-time surveillance coverage by {cname}",
            "x": pct_x,
            "y": pct_y,
            "room_x": round(rx, 1),
            "room_y": round(ry, 1),
            "room_w": round(room_w, 1),
            "room_h": round(room_h, 1)
        })

    return zones


# Dynamic Zones Cache
def get_facility_zones() -> List[Dict[str, Any]]:
    """Returns dynamic facility zones generated from all connected cameras."""
    cams = database.get_cameras()
    return calculate_dynamic_layout(cams)


# Global property for backward compatibility with main.py imports
class _FacilityZonesProxy(list):
    def __iter__(self):
        return iter(get_facility_zones())
    def __len__(self):
        return len(get_facility_zones())
    def __getitem__(self, item):
        return get_facility_zones()[item]

FACILITY_ZONES = _FacilityZonesProxy()


def map_camera_to_zone(camera_id: str, camera_name: str = "") -> Dict[str, Any]:
    """Matches a camera to its dynamic facility zone."""
    zones = get_facility_zones()
    cid_str = str(camera_id).lower()

    # Exact camera ID match
    for z in zones:
        if z["camera_id"].lower() == cid_str:
            return z

    # Name-based match
    cname_lower = camera_name.lower()
    for z in zones:
        if z["camera_name"].lower() in cname_lower or cname_lower in z["camera_name"].lower():
            return z

    # Fallback to first zone (or create dynamic fallback)
    if zones:
        return zones[0]

    return {
        "id": f"zone_{camera_id}",
        "name": f"Zone: {camera_name or camera_id}",
        "code": "SECTOR",
        "camera_id": camera_id,
        "camera_name": camera_name,
        "x": 50,
        "y": 50,
        "room_x": 100,
        "room_y": 70,
        "room_w": 800,
        "room_h": 460
    }


def get_all_camera_nodes() -> List[Dict[str, Any]]:
    """Returns registered cameras mapped to floorplan blueprint coordinates."""
    zones = get_facility_zones()
    nodes = []

    for z in zones:
        nodes.append({
            "camera_id": z["camera_id"],
            "camera_name": z["camera_name"],
            "camera_type": z.get("camera_type", "webcam"),
            "zone_id": z["id"],
            "zone_name": z["name"],
            "zone_code": z["code"],
            "x": z["x"],
            "y": z["y"]
        })

    return nodes


def compute_suspect_trajectories(max_alerts: int = 100) -> Dict[str, Any]:
    """
    Analyzes alerts and watchlist history to construct chronological multi-camera
    trajectories for each identified suspect / armed individual across dynamic zones.
    """
    zones = get_facility_zones()
    zone_by_cam = {z["camera_id"]: z for z in zones}

    raw_alerts = database.get_alerts(limit=max_alerts)
    watchlist = database.get_watchlist()
    wl_by_id = {item.get("id"): item for item in watchlist if item.get("id")}

    suspect_groups: Dict[str, List[Dict[str, Any]]] = {}
    active_threat_zones: Dict[str, Dict[str, Any]] = {}

    chronological_alerts = list(reversed(raw_alerts))

    for alert in chronological_alerts:
        cid = alert.get("camera_id") or "cam_default"
        cname = alert.get("camera_name") or "Surveillance Feed"
        zone = zone_by_cam.get(cid) or map_camera_to_zone(cid, cname)

        pid = alert.get("player_id") or ""
        pname = alert.get("player_name") or ""
        atype = alert.get("alert_type") or "UNKNOWN"
        tlevel = alert.get("threat_level") or "NORMAL"
        timestamp = alert.get("timestamp") or ""
        snapshot = alert.get("snapshot") or ""
        confidence = alert.get("confidence") or 0.0

        if pid:
            group_key = pid
            display_name = pname
        elif "ARMED SUSPECT" in pname.upper() or "CROSS-CAM" in pname.upper():
            group_key = pname
            display_name = pname
        elif atype == "WEAPON_DETECTED":
            group_key = f"WEAPON_{cid}"
            display_name = pname or f"Armed Incident ({alert.get('weapon_type', 'Weapon')})"
        else:
            group_key = pname or "Unknown Actor"
            display_name = pname or "Unknown Actor"

        if not group_key:
            continue

        if group_key not in suspect_groups:
            suspect_groups[group_key] = []

        suspect_groups[group_key].append({
            "camera_id": cid,
            "camera_name": cname,
            "zone_id": zone["id"],
            "zone_name": zone["name"],
            "zone_code": zone["code"],
            "x": zone["x"],
            "y": zone["y"],
            "timestamp": timestamp,
            "alert_type": atype,
            "threat_level": tlevel,
            "confidence": confidence,
            "snapshot": snapshot,
            "player_id": pid,
            "player_name": display_name
        })

        if tlevel in ("CRITICAL", "HIGH", "ARMED_SUSPECT") or atype in ("WEAPON_DETECTED", "CROSS_CAMERA_ARMED_TRANSITION", "ARMED_SUSPECT_SIGHTING"):
            active_threat_zones[zone["id"]] = {
                "zone_id": zone["id"],
                "zone_name": zone["name"],
                "camera_id": cid,
                "camera_name": cname,
                "threat_level": tlevel,
                "last_alert_time": timestamp,
                "x": zone["x"],
                "y": zone["y"]
            }

    trajectories = []
    for gkey, sightings in suspect_groups.items():
        if not sightings:
            continue

        first_sighting = sightings[0]
        latest_sighting = sightings[-1]

        avatar = ""
        is_auto_enrolled = False
        threat_level = "HIGH"
        target_name = latest_sighting["player_name"]

        pid = latest_sighting.get("player_id")
        if pid and pid in wl_by_id:
            wl_item = wl_by_id[pid]
            avatar = wl_item.get("image", "")
            is_auto_enrolled = wl_item.get("auto_enrolled", False)
            threat_level = wl_item.get("threat_level", "HIGH")
        else:
            avatar = latest_sighting.get("snapshot", "")
            if "ARMED" in target_name.upper():
                threat_level = "CRITICAL"
                is_auto_enrolled = True

        waypoints = []
        last_cam = None
        step_num = 1

        for s in sightings:
            if s["camera_id"] != last_cam or len(waypoints) == 0:
                waypoints.append({
                    "step": step_num,
                    "camera_id": s["camera_id"],
                    "camera_name": s["camera_name"],
                    "zone_id": s["zone_id"],
                    "zone_name": s["zone_name"],
                    "zone_code": s["zone_code"],
                    "x": s["x"],
                    "y": s["y"],
                    "timestamp": s["timestamp"],
                    "alert_type": s["alert_type"],
                    "threat_level": s["threat_level"],
                    "confidence": s["confidence"],
                    "snapshot": s["snapshot"]
                })
                last_cam = s["camera_id"]
                step_num += 1

        is_cross_cam = len(waypoints) > 1

        transit_duration_str = "Immediate"
        if len(waypoints) >= 2:
            t1_str = waypoints[0]["timestamp"]
            t2_str = waypoints[-1]["timestamp"]
            try:
                dt1 = datetime.datetime.strptime(t1_str, "%Y-%m-%d %H:%M:%S")
                dt2 = datetime.datetime.strptime(t2_str, "%Y-%m-%d %H:%M:%S")
                diff_sec = int((dt2 - dt1).total_seconds())
                if diff_sec > 60:
                    transit_duration_str = f"{diff_sec // 60}m {diff_sec % 60}s"
                else:
                    transit_duration_str = f"{diff_sec}s"
            except Exception:
                transit_duration_str = "Active Transition"

        status_tag = "ACTIVE THREAT IN FACILITY" if threat_level == "CRITICAL" else ("TRANSITIONING" if is_cross_cam else "SIGHTED")

        trajectories.append({
            "suspect_id": gkey,
            "suspect_name": target_name,
            "threat_level": threat_level,
            "is_armed": "ARMED" in target_name.upper() or threat_level == "CRITICAL",
            "is_auto_enrolled": is_auto_enrolled,
            "avatar": avatar,
            "status": status_tag,
            "origin_camera": waypoints[0]["camera_name"],
            "origin_zone": waypoints[0]["zone_name"],
            "current_camera": waypoints[-1]["camera_name"],
            "current_zone": waypoints[-1]["zone_name"],
            "first_seen": waypoints[0]["timestamp"],
            "last_seen": waypoints[-1]["timestamp"],
            "transit_duration": transit_duration_str,
            "total_transitions": max(0, len(waypoints) - 1),
            "waypoints": waypoints
        })

    trajectories.sort(
        key=lambda t: (
            1 if t["threat_level"] == "CRITICAL" else 2,
            -len(t["waypoints"]),
            t["last_seen"]
        )
    )

    return {
        "status": "success",
        "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "total_active_trajectories": len(trajectories),
        "zones": zones,
        "camera_nodes": get_all_camera_nodes(),
        "active_threat_zones": list(active_threat_zones.values()),
        "trajectories": trajectories
    }


def simulate_cross_camera_trajectory_demo() -> Dict[str, Any]:
    """
    Simulates a multi-camera armed suspect pursuit scenario.
    Dynamically uses the cameras currently connected in the user's system!
    """
    zones = get_facility_zones()
    now = datetime.datetime.now()

    sim_id = f"sim_suspect_{str(uuid.uuid4())[:6]}"
    suspect_name = "🚨 ARMED SUSPECT (PISTOL)"

    # Pick up to 3 distinct camera zones to demonstrate pursuit
    target_zones = zones[:3]
    if len(target_zones) == 1:
        # Create virtual demo transition points if only 1 camera is connected
        target_zones.append({
            "camera_id": "mobile_demo_cam",
            "camera_name": "Mobile Surveillance Node",
            "name": "Zone 2: Transit Corridor"
        })
        target_zones.append({
            "camera_id": "cctv_vault_cam",
            "camera_name": "Perimeter CCTV Stream",
            "name": "Zone 3: Perimeter Sector"
        })
    elif len(target_zones) == 2:
        target_zones.append({
            "camera_id": "cctv_vault_cam",
            "camera_name": "Perimeter CCTV Stream",
            "name": "Zone 3: Perimeter Sector"
        })

    path_names = []
    for idx, tz in enumerate(target_zones):
        offset_minutes = (len(target_zones) - 1 - idx) * 2
        t_stamp = (now - datetime.timedelta(minutes=offset_minutes, seconds=10)).strftime("%Y-%m-%d %H:%M:%S")

        alert_type = "WEAPON_DETECTED" if idx == 0 else "CROSS_CAMERA_ARMED_TRANSITION"
        info_txt = (
            f"AUTO-CAPTURED: Armed suspect detected with pistol at {tz['name']}."
            if idx == 0 else
            f"CRITICAL: Armed suspect transitioning live across cameras -> arrived at {tz['name']}!"
        )

        database.generate_alert(
            player_id=sim_id,
            player_name=suspect_name if idx == 0 else f"🚨 CROSS-CAM ALERT: {suspect_name}",
            info=info_txt,
            confidence=round(0.95 + idx * 0.015, 3),
            snapshot="",
            camera_id=tz["camera_id"],
            camera_name=tz["camera_name"],
            alert_type=alert_type,
            threat_level="CRITICAL",
            origin_camera_id=target_zones[0]["camera_id"]
        )
        path_names.append(tz["name"])

    return {
        "status": "success",
        "message": f"Simulated cross-camera pursuit logged across {len(path_names)} active camera zones.",
        "simulated_suspect": suspect_name,
        "path": path_names
    }
