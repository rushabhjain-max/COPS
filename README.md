# C.O.P.S. v4.0 — Crime Optimization & Predictive Surveillance System

An enterprise-grade, real-time multi-camera AI surveillance wall, facial/periocular biometrics engine, automated weapon detection, dynamic 2D floorplan trajectory tracking, and 3D geospatial crime danger prediction platform.

Built with **FastAPI**, **YOLOv11 + YOLOv8 Deep Learning Ensembles**, **OpenCV YuNet + SFace Biometrics**, **XGBoost Spatio-Temporal Severity Regression**, **Mapbox GL JS v3**, and **MongoDB Atlas**.

---

## 🚀 Quick Start in 1 Click

### Windows:
1. Double-click **`setup.bat`** (Automated environment setup & dependency installer).
2. Double-click **`start.bat`** (Starts the server on `http://localhost:8000`).
3. Open **`http://localhost:8000`** in your browser.

### Linux / macOS:
```bash
chmod +x setup.sh start.sh
./setup.sh
./start.sh
```

For complete instructions, please read **[SETUP_GUIDE.md](SETUP_GUIDE.md)**.

---

## 🌟 Key Capabilities & Architecture

1. **Multi-Camera Surveillance Wall (`/`)**:
   - Simultaneous multi-feed monitoring (1x1 Focus, 2x2 Grid, 3x3 Grid).
   - Supports laptop/USB webcams, wireless mobile phone cameras via QR code (`/mobile`), and CCTV RTSP/HTTP streams.
   - Independent facial recognition and motion tracking per camera.

2. **Dual-Model Weapon Detection (Guns & Knives)**:
   - YOLOv11 + YOLOv8 ensemble running CPU-optimized ONNX runtime.
   - Everyday confuser disambiguation (filters out cell phones, remotes, cups, bottles).
   - 10-minute alert cooldown & deduplication to prevent alert fatigue.

3. **Facial & Masked Biometric Watchlist Matching**:
   - OpenCV YuNet face detector + SFace 128-D biometrics.
   - Dual-threshold matching (`0.363` for unmasked faces, `0.310` for masked/covered ocular biometrics).
   - Automatic watchlist auto-enrollment of detected armed suspects.

4. **Dynamic 2D Architectural Floorplan & Trajectory Vectors**:
   - Dynamically scales to any number of connected cameras (1 to 12+ cameras).
   - Renders SVG architectural rooms, hallway corridors, and pulsing threat radar rings.
   - Interactive drag-and-drop node placement (`✥ Drag Nodes`) and 1-click auto-arrange (`📐 Auto-Arrange`).
   - Cross-camera breadcrumb transit vectors with transit time calculation.

5. **3D Geospatial Mumbai Crime Danger Map (`/crime-map`)**:
   - Native Mapbox GL JS v3 with 3D extruded building heights (pitch 50°).
   - 15,000 real Mumbai crime records with GPS coordinates, IPC sections, and weapons.
   - Magma heatmap density layer & severity clustering.
   - Turf.js 0.5 km scanning radius on click with instant XGBoost severity prediction and citizen safety advisories.

---

## 📁 Repository Contents

- `.env` — Live configuration with MongoDB Atlas and Mapbox access token.
- `models/` — Pre-trained neural network models (`.onnx` and `.pkl`).
- `data/` — 15,000 real Mumbai crime incident records (`mumbai_crime_data.csv`).
- `static/` — Frontend web applications (`index.html`, `crime_map.html`, `mobile.html`, `app.js`, `style.css`).
- `tests/` — Automated verification test suites.
- `training/` — Model training scripts and pipelines.
- `COPS_Major_Project_Review2_Report.docx` — Academic project report document.
- `setup.bat` / `start.bat` / `setup.sh` / `start.sh` — 1-click launchers.
- `SETUP_GUIDE.md` — Detailed step-by-step setup and troubleshooting guide.
