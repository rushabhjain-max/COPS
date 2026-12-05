# COPS-4: Complete Setup & Deployment Guide

**Crime Optimization & Predictive Surveillance System (C.O.P.S. v4.0)**
*Department of Computer Engineering • Major Project*

---

## 🚀 Quick Start (Fastest 1-Click Setup)

### On Windows:
1. **Double-click `setup.bat`** (Automatically creates `.venv` and installs all dependencies).
2. **Double-click `start.bat`** (Launches the FastAPI server on `http://localhost:8000`).
3. Open your browser to **[http://localhost:8000](http://localhost:8000)**.

### On Linux / macOS:
```bash
chmod +x setup.sh start.sh
./setup.sh
./start.sh
```

---

## 🛠️ Manual Step-by-Step Setup

### Step 1: System Requirements & Python
- **Python Version:** Python 3.10, 3.11, or 3.12 (Recommended).
- **OS Supported:** Windows 10/11, Ubuntu 20.04+, macOS.
- **Hardware:** Modern dual-core CPU minimum (all models are CPU-optimized ONNX runtime; no dedicated GPU required).

### Step 2: Create a Virtual Environment (Recommended)
```bash
# Windows
python -m venv .venv
.venv\Scripts\activate

# Linux / macOS
python3 -m venv .venv
source .venv/bin/activate
```

### Step 3: Install Required Dependencies
```bash
pip install --upgrade pip
pip install -r requirements.txt
```

### Step 4: Verify Environment Configuration (`.env`)
The project includes a pre-configured `.env` file with live MongoDB Atlas connection and Mapbox GL JS credentials:
```env
# MongoDB Atlas Cloud Database
MONGODB_URI="mongodb+srv://cops_admin:cops12345@cluster0.sqtjclf.mongodb.net/cops_new?retryWrites=true&w=majority"
MONGODB_DB_NAME="cops_new"
USE_MOCK_DB=false
PORT=8000
HOST=0.0.0.0

# Mapbox GL JS 3D Crime Map Engine
MAPBOX_ACCESS_TOKEN="pk.eyJ1IjoicGFydGgtMTExMSIsImEiOiJjbXc4ZmRtZ24wbzlsMnhxdjRpbWlnZW1rIn0.EIvNB7k06bV1FxkKIN8-Ug"
MAP_CENTER_LAT=19.0760
MAP_CENTER_LNG=72.8777
MAP_CITY_NAME="Mumbai Metropolitan Area"
```
*(Note: If MongoDB Atlas cannot be reached due to firewall or no internet, the system automatically falls back to `local_db.json` without crashing).*

### Step 5: Start the Server
```bash
python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

---

## 🖥️ System Interfaces & URL Endpoints

| Component | URL | Description |
| :--- | :--- | :--- |
| **Surveillance Camera Wall** | `http://localhost:8000/` | Main multi-camera video feed grid (1x1, 2x2, 3x3), real-time face recognition, weapon alert modals, and target watchlist. |
| **Tactical 2D Floorplan** | `http://localhost:8000/#trajectory-section` | Dynamic multi-zone architectural layout, suspect breadcrumb trajectory vector paths, and drag-and-drop camera node repositioning. |
| **3D Mumbai Crime Danger Map** | `http://localhost:8000/crime-map` (or `/map`) | Mapbox GL JS v3 3D building extrusions, 15,000 real Mumbai crime records, magma heatmaps, Turf.js 0.5km scanner, and XGBoost tactical analysis. |
| **Mobile Phone HUD Camera** | `http://<your-ip>:8000/mobile` | Turns any smartphone (iOS/Android) into a wireless CCTV surveillance node with rear/front camera switching and live AI streaming. |
| **Interactive API Documentation** | `http://localhost:8000/docs` | Swagger UI documentation with full interactive OpenAPI specification. |

---

## 🧪 Verification & Automated Test Suites

To verify that all neural network models, database connections, and spatial profilers are operating properly, run the test suites:

```bash
# 1. Verify Weapon Detection, Confuser Filtering & 10-Minute Cooldown
python tests/test_cooldown_and_weapons.py

# 2. Verify 3D Mumbai Crime Map & XGBoost Spatio-Temporal Model
python tests/test_crime_map.py

# 3. Verify Dynamic Multi-Camera Floorplan & Suspect Trajectory Reconstruction
python tests/test_trajectory_and_floorplan.py
```
*All tests should pass with 100% success.*

---

## 📁 Project Architecture & Directory Structure

```
cops_v4/
├── main.py                     # FastAPI core backend application & API routing
├── body_detector.py            # YOLOv8n full-body human detector & confuser filtering
├── weapon_detector.py          # Dual-model ensemble (YOLOv11 + YOLOv8) weapon engine
├── weapon_tracker.py           # Multi-frame temporal confirmation tracker
├── face_engine.py              # YuNet ocular landmarks + SFace 128D biometrics
├── suspect_tracker.py          # Armed suspect auto-enrollment & cross-cam transitions
├── trajectory_tracker.py       # Dynamic architectural floorplan & trajectory vector generator
├── crime_map_service.py        # 15,000 Mumbai crime dataset profiler (cKDTree & XGBoost)
├── ip_camera.py                # RTSP & HTTP MJPEG IP stream manager
├── database.py                 # MongoDB Atlas cloud integration & local JSON fallback
├── .env                        # Live environment configuration with Mapbox token
├── .env.example                # Example environment template
├── requirements.txt            # Python package dependencies
├── setup.bat / setup.sh        # 1-click automated setup scripts
├── start.bat / start.sh        # 1-click server launch scripts
├── SETUP_GUIDE.md              # This setup and deployment guide
├── COPS_Major_Project_Review2_Report.docx # Academic project report document
│
├── models/                     # Trained Deep Learning Neural Network Models (ONNX & PKL)
│   ├── person_detection_yolov8.onnx   # YOLOv8n human body detector
│   ├── weapon_detection_yolov11.onnx  # Upgraded YOLO11 weapon engine (guns/knives)
│   ├── weapon_detection_yolov8.onnx   # YOLOv8 threat ensemble verifier
│   ├── weapon_detection_threat.onnx   # Threat classifier model
│   ├── face_detection_yunet.onnx      # OpenCV YuNet face detector
│   ├── face_recognition_sface.onnx    # SFace 128-D biometric recognition model
│   ├── crime_model.pkl                # Trained XGBoost Mumbai crime severity model
│   └── crime_risk_model.pkl           # Random Forest danger scoring model
│
├── data/                       # Real Geospatial Datasets
│   └── mumbai_crime_data.csv   # 15,000 real Mumbai crime records with GPS & IPC data
│
├── static/                     # Frontend Web Assets & Templates
│   ├── index.html              # Main Surveillance Camera Wall & 2D Floorplan
│   ├── crime_map.html          # Mapbox GL JS 3D Crime Danger Map & Tactical Advisor
│   ├── mobile.html             # Mobile Phone HUD Camera Interface
│   ├── app.js                  # Frontend client engine (webcam loop, overlays, HUD)
│   ├── style.css               # Futuristic glassmorphic tactical UI styling
│   └── samples/                # Verified test weapon and target sample images
│
├── tests/                      # Automated Verification Test Suites
│   ├── test_cooldown_and_weapons.py
│   ├── test_crime_map.py
│   └── test_trajectory_and_floorplan.py
│
└── training/                   # Model Training Scripts, Datasets & Export Pipelines
    ├── scripts/                # Training, evaluation & ONNX export scripts
    ├── configs/                # Hyperparameter configurations
    └── train_crime_risk_model.py
```

---

## ❓ Troubleshooting

1. **Port 8000 already in use:**
   ```bash
   # Windows: Find and kill process on port 8000
   netstat -ano | findstr :8000
   taskkill /PID <PID> /F
   ```
   Or change the port in `.env` or start command (`--port 8080`).

2. **Webcam not starting in browser:**
   - Make sure your browser has granted camera permission to `http://localhost:8000`.
   - In Chrome, click the camera icon in the URL bar and select "Always allow".

3. **Connecting a Mobile Phone on LAN:**
   - Ensure the mobile phone and computer are connected to the same Wi-Fi network.
   - Use the URL displayed in the terminal or on the QR code (e.g., `http://192.168.x.x:8000/mobile`).
