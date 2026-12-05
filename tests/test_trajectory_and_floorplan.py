"""
Automated Verification for COPS-4 Feature 3:
Dynamic Multi-Camera Trajectory, Architectural Floorplan & Threat Heatmap.
"""

import sys
import os

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from fastapi.testclient import TestClient
from main import app
import trajectory_tracker
import database

client = TestClient(app)

print("=== 1. TESTING DYNAMIC /api/facility/layout ===")
res = client.get("/api/facility/layout")
assert res.status_code == 200, f"Facility layout error: {res.text}"
data = res.json()
assert "zones" in data, "Zones missing from facility layout"
assert "camera_nodes" in data, "Camera nodes missing from facility layout"
assert len(data["zones"]) >= 1, "Expected at least 1 dynamic zone"
print(f" Dynamic facility layout verified: {len(data['zones'])} active zones, {len(data['camera_nodes'])} camera nodes mapped.")

sample_zone = data["zones"][0]
print(f" Sample Zone: {sample_zone['name']} (ID: {sample_zone['id']})")
print(f"   Room Box: x={sample_zone.get('room_x')}, y={sample_zone.get('room_y')}, w={sample_zone.get('room_w')}, h={sample_zone.get('room_h')}")
print(f"   Camera Node: x={sample_zone.get('x')}%, y={sample_zone.get('y')}%")
assert "room_x" in sample_zone and "room_w" in sample_zone, "Zone missing architectural room boundaries"

print("\n=== 2. TESTING MULTI-CAMERA DYNAMIC SCALING ===")
# Add a second camera (Mobile Phone)
cam2_payload = {
    "id": "test_cam_mobile",
    "name": "Mobile Floor Patrol",
    "type": "mobile",
    "zone_name": "Central Hallway & Atrium",
    "stream_url": ""
}
add_res = client.post("/api/cameras", json=cam2_payload)
assert add_res.status_code == 200

# Add a third camera (CCTV Stream)
cam3_payload = {
    "id": "test_cam_cctv",
    "name": "Perimeter Gate CCTV",
    "type": "cctv_ip",
    "zone_name": "East Gate & Perimeter",
    "stream_url": "http://192.168.1.100:8080/video"
}
add_res3 = client.post("/api/cameras", json=cam3_payload)
assert add_res3.status_code == 200

# Fetch layout again -> should now dynamically have 3 zones!
layout_res = client.get("/api/facility/layout")
layout_data = layout_res.json()
assert len(layout_data["zones"]) >= 3, f"Expected 3+ dynamic zones, got {len(layout_data['zones'])}"
print(f" Scaled dynamically to {len(layout_data['zones'])} zones with connected cameras!")
for z in layout_data["zones"]:
    print(f"   -> [{z['camera_type'].upper()}] {z['name']} (Cam: {z['camera_name']}) at ({z['x']}%, {z['y']}%)")

print("\n=== 3. TESTING CAMERA DRAG-AND-DROP POSITION PERSISTENCE ===")
pos_payload = {
    "camera_id": "test_cam_mobile",
    "x": 35.5,
    "y": 62.0,
    "zone_name": "Custom Repositioned Corridor"
}
pos_res = client.post("/api/trajectories/camera-position", json=pos_payload)
assert pos_res.status_code == 200
pos_data = pos_res.json()
assert pos_data.get("success") is True

# Verify position saved
traj_check = client.get("/api/trajectories").json()
updated_cam = next((c for c in traj_check["camera_nodes"] if c["camera_id"] == "test_cam_mobile"), None)
assert updated_cam is not None
assert updated_cam["x"] == 35.5 and updated_cam["y"] == 62.0
print(f" Camera repositioning confirmed: {updated_cam['camera_name']} updated to ({updated_cam['x']}%, {updated_cam['y']}%)")

print("\n=== 4. TESTING AUTO-ARRANGE LAYOUT ===")
auto_res = client.post("/api/trajectories/auto-arrange")
assert auto_res.status_code == 200
auto_data = auto_res.json()
assert auto_data.get("success") is True
print(" Auto-arrange executed successfully.")

print("\n=== 5. TESTING MULTI-CAMERA PURSUIT SIMULATION ===")
sim_res = client.post("/api/trajectories/simulate_demo")
assert sim_res.status_code == 200, f"Simulation endpoint error: {sim_res.text}"
sim_data = sim_res.json()
assert sim_data.get("status") == "success"
print(f" Pursuit simulation OK: {sim_data.get('message')}")

print("\n=== 6. TESTING /api/trajectories RECONSTRUCTION ===")
traj_res = client.get("/api/trajectories")
assert traj_res.status_code == 200, f"Trajectory fetch error: {traj_res.text}"
traj_data = traj_res.json()

assert "trajectories" in traj_data, "Trajectories list missing"
assert traj_data["total_active_trajectories"] > 0, "No active trajectories reconstructed"

sim_traj = None
for t in traj_data["trajectories"]:
    if "ARMED SUSPECT" in t["suspect_name"].upper():
        sim_traj = t
        break

assert sim_traj is not None, "Could not locate armed suspect trajectory in response"
print(f" Armed Suspect: {sim_traj['suspect_name']}")
print(f" Threat Level: {sim_traj['threat_level']}")
print(f" Origin: {sim_traj['origin_camera']} ({sim_traj['origin_zone']})")
print(f" Current Location: {sim_traj['current_camera']} ({sim_traj['current_zone']})")
print(f" Total Waypoint Steps: {len(sim_traj['waypoints'])}")
print(f" Transit Duration: {sim_traj['transit_duration']}")

# Clean up test cameras
database.delete_camera("test_cam_mobile")
database.delete_camera("test_cam_cctv")

print("\n" + "=" * 60)
print(" DYNAMIC FLOORPLAN & MULTI-CAMERA TRAJECTORY TEST: 100% SUCCESS!")
print("=" * 60)
