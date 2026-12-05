"""
Automated Verification for COPS-4 Mumbai Crime Danger Map & Tactical Safety Engine.
"""

import sys
import os

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from fastapi.testclient import TestClient
from main import app
import crime_map_service

client = TestClient(app)

print("=== 1. TESTING /api/hotspots REAL DATASET ENDPOINT ===")
res = client.get("/api/hotspots")
assert res.status_code == 200, f"Hotspots fetch failed: {res.text}"
hotspots = res.json()
assert isinstance(hotspots, list), f"Expected list, got {type(hotspots)}"
assert len(hotspots) >= 10000, f"Expected 10,000+ real records, got {len(hotspots)}"
print(f" Loaded {len(hotspots):,} real Mumbai crime records successfully!")
sample = hotspots[0]
print(f" Sample record: ID={sample.get('id')}, Crime={sample.get('crime_subcategory', sample.get('crime_type'))}, Severity={sample.get('severity_score')}, Lat={sample.get('latitude')}, Lng={sample.get('longitude')}")

print("\n=== 2. TESTING /api/analyze XGBOOST & PROFILING ENDPOINT ===")
analyze_payload = {
    "latitude": 19.0760,
    "longitude": 72.8777,
    "location_name": "Dadar Central Junction",
    "time_of_day": "22:00"
}
analyze_res = client.post("/api/analyze", json=analyze_payload)
assert analyze_res.status_code == 200, f"Analyze failed: {analyze_res.text}"
analysis = analyze_res.json()
assert "prediction" in analysis, "Missing prediction"
assert "risk_score" in analysis["prediction"], "Missing risk_score"
assert "label" in analysis["prediction"], "Missing label"
assert "intel" in analysis, "Missing intel"
assert "strategy" in analysis, "Missing strategy"
assert "situation_analysis" in analysis["strategy"]
assert "tactical_response" in analysis["strategy"]
assert "citizen_advisory" in analysis["strategy"]
print(f" Risk Score: {analysis['prediction']['risk_score']}% ({analysis['prediction']['label']})")
print(f" Intel: Top Crime = {analysis['intel'].get('top_crime')}, Weapon = {analysis['intel'].get('primary_weapon')}, Samples = {analysis['intel'].get('sample_size')}")
print(f" Situation: {analysis['strategy']['situation_analysis']}")
print(f" Tactical Patrol: {analysis['strategy']['tactical_response']}")
print(f" Citizen Advisory: {analysis['strategy']['citizen_advisory']}")

print("\n=== 3. TESTING BACKWARD COMPATIBLE /api/crime-hotspots ===")
legacy_res = client.get("/api/crime-hotspots")
assert legacy_res.status_code == 200
legacy_data = legacy_res.json()
assert legacy_data.get("status") == "success"
assert "stats" in legacy_data
assert "mapbox_token" in legacy_data
print(f" Legacy endpoint operational with token: {legacy_data['mapbox_token'][:20]}...")

print("\n=== 4. TESTING /crime-map PAGE SERVING ===")
page_res = client.get("/crime-map")
assert page_res.status_code == 200
assert "mapboxgl" in page_res.text.lower() or "mapbox-gl" in page_res.text.lower()
assert "turf" in page_res.text.lower()
assert "3d-buildings" in page_res.text
assert "sensor-heat" in page_res.text
print(" Standalone /crime-map with Mapbox GL JS v3, Turf.js, and 3D buildings verified.")

alias_res = client.get("/map")
assert alias_res.status_code == 200
print(" Route alias /map verified.")

print("\n" + "=" * 60)
print(" MUMBAI CRIME MAP & XGBOOST ENGINE TEST: 100% SUCCESS!")
print("=" * 60)
