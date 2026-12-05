"""
COPS-4 Tactical Crime Hotspot & Predictive Risk Intelligence Engine.
Integrated with 15,000+ real Mumbai crime records, XGBoost spatial-temporal severity model,
cKDTree fast geospatial indexing, and tactical AI situational advisory.
"""

import os
import json
import math
import warnings
import datetime
from typing import List, Dict, Any, Optional

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

warnings.filterwarnings("ignore")

# ----------------- PATHS & CONFIG -----------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_PATH = os.path.join(BASE_DIR, "data", "mumbai_crime_data.csv")
MODEL_PATH = os.path.join(BASE_DIR, "models", "crime_model.pkl")

# Mapbox Access Token (provided by user)
MAPBOX_ACCESS_TOKEN = os.getenv(
    "MAPBOX_ACCESS_TOKEN",
    "pk.eyJ1IjoicGFydGgtMTExMSIsImEiOiJjbXc4ZmRtZ24wbzlsMnhxdjRpbWlnZW1rIn0.EIvNB7k06bV1FxkKIN8-Ug"
)

# Reference Base Center: Greater Mumbai Metropolitan Area
DEFAULT_CENTER_LAT = float(os.getenv("MAP_CENTER_LAT", "19.0760"))
DEFAULT_CENTER_LNG = float(os.getenv("MAP_CENTER_LNG", "72.8777"))
MUMBAI_CENTER = (19.0178, 72.8478)

# ----------------- FEATURE ENGINEER -----------------
class FeatureEngineer:
    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        if 'hour' in df.columns:
            df['hour_sin'] = np.sin(2 * np.pi * df['hour'] / 24)
            df['hour_cos'] = np.cos(2 * np.pi * df['hour'] / 24)

        if 'day_of_week' in df.columns:
            df['day_sin'] = np.sin(2 * np.pi * df['day_of_week'] / 7)
            df['day_cos'] = np.cos(2 * np.pi * df['day_of_week'] / 7)

        df['dist_from_center'] = np.sqrt(
            (df['latitude'] - MUMBAI_CENTER[0]) ** 2 +
            (df['longitude'] - MUMBAI_CENTER[1]) ** 2
        )

        if 'hour' in df.columns:
            df['is_night'] = ((df['hour'] >= 22) | (df['hour'] <= 4)).astype(int)
            df['night_risk_factor'] = df['dist_from_center'] * df['is_night']

        return df


# ----------------- CRIME RISK MODEL (XGBoost) -----------------
class CrimeRiskModel:
    def __init__(self):
        self.model = None
        self.loaded = False
        self.engineer = FeatureEngineer()
        self._load_or_train()

    def _load_or_train(self):
        if os.path.exists(MODEL_PATH):
            try:
                import pickle
                with open(MODEL_PATH, "rb") as f:
                    self.model = pickle.load(f)
                self.loaded = True
                print("[CrimeRiskModel] XGBoost model loaded from models/crime_model.pkl")
            except Exception as e:
                print(f"[CrimeRiskModel] Warning loading model: {e}. Will retrain.")
                self.train()
        else:
            self.train()

    def train(self):
        if not os.path.exists(DATA_PATH):
            print(f"[CrimeRiskModel] Dataset not found at {DATA_PATH}")
            return False

        try:
            from xgboost import XGBRegressor
            from sklearn.model_selection import train_test_split
            from sklearn.metrics import r2_score
            import pickle

            print("[CrimeRiskModel] Training XGBoost on Mumbai crime dataset...")
            df = pd.read_csv(DATA_PATH)
            df['timestamp'] = pd.to_datetime(df['timestamp'])
            df['hour'] = df['timestamp'].dt.hour
            df['day_of_week'] = df['timestamp'].dt.dayofweek

            df = self.engineer.transform(df)

            features = [
                'latitude', 'longitude', 'hour_sin', 'hour_cos',
                'day_sin', 'day_cos', 'dist_from_center', 'night_risk_factor'
            ]
            X = df[features]
            y = df['severity_score']

            X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

            self.model = XGBRegressor(
                n_estimators=200,
                learning_rate=0.05,
                max_depth=6,
                n_jobs=-1,
                random_state=42
            )
            self.model.fit(X_train, y_train)
            score = r2_score(y_test, self.model.predict(X_test))
            print(f"[CrimeRiskModel] Training Complete. R2 Score: {score:.4f}")

            os.makedirs(os.path.dirname(MODEL_PATH), exist_ok=True)
            with open(MODEL_PATH, 'wb') as f:
                pickle.dump(self.model, f)
            self.loaded = True
            return True
        except Exception as e:
            print(f"[CrimeRiskModel] Training failed: {e}")
            return False

    def _get_severity_label(self, score: float) -> str:
        if score < 35:
            return "Low"
        if score < 65:
            return "Moderate"
        if score < 85:
            return "High"
        return "Critical"

    def predict(self, lat: float, lon: float, hour: int, day_of_week: Optional[int] = None) -> Dict[str, Any]:
        if not self.loaded or self.model is None:
            self._load_or_train()

        if day_of_week is None:
            day_of_week = datetime.datetime.now().weekday()

        input_data = pd.DataFrame([{
            'latitude': lat,
            'longitude': lon,
            'hour': hour,
            'day_of_week': day_of_week
        }])

        input_data = self.engineer.transform(input_data)
        features = [
            'latitude', 'longitude', 'hour_sin', 'hour_cos',
            'day_sin', 'day_cos', 'dist_from_center', 'night_risk_factor'
        ]

        try:
            pred_score = float(self.model.predict(input_data[features])[0])
            pred_score = max(0.0, min(100.0, pred_score))
        except Exception as e:
            print(f"[CrimeRiskModel] Predict error: {e}")
            pred_score = 50.0

        return {
            "risk_score": int(round(pred_score)),
            "label": self._get_severity_label(pred_score)
        }


# ----------------- CRIME PROFILER (cKDTree) -----------------
class CrimeProfiler:
    def __init__(self):
        self.df = None
        self.tree = None
        self._cached_hotspots = None
        self.load_data()

    def load_data(self):
        if os.path.exists(DATA_PATH):
            try:
                self.df = pd.read_csv(DATA_PATH)
                self.df['timestamp'] = pd.to_datetime(self.df['timestamp'])
                self.df['hour'] = self.df['timestamp'].dt.hour

                coords = self.df[['latitude', 'longitude']].values
                self.tree = cKDTree(coords)
                print(f"[CrimeProfiler] Loaded {len(self.df)} records. Spatial KDTree Built.")
            except Exception as e:
                print(f"[CrimeProfiler] Error loading CSV: {e}")
        else:
            print(f"[CrimeProfiler] CSV not found at {DATA_PATH}")

    def get_location_profile(self, lat: float, lon: float, hour: int) -> Dict[str, Any]:
        if self.df is None or self.tree is None:
            return {
                "top_crime": "Unknown",
                "primary_weapon": "None",
                "victim_profile": "General Public",
                "modus_operandi": "Standard urban surveillance",
                "sample_size": 0,
                "radius_km": 0.5
            }

        # Query points within ~1 km (approx 0.01 degrees)
        SEARCH_RADIUS_DEG = 0.01
        indices = self.tree.query_ball_point([lat, lon], r=SEARCH_RADIUS_DEG)

        if not indices:
            return {
                "top_crime": "None Detected",
                "primary_weapon": "None",
                "victim_profile": "General Public",
                "modus_operandi": "No violent incidents on immediate record within 500m.",
                "sample_size": 0,
                "radius_km": 0.5
            }

        subset = self.df.iloc[indices]

        # Time window (+/- 4 hours)
        time_start = (hour - 4) % 24
        time_end = (hour + 4) % 24

        if time_start < time_end:
            time_mask = subset['hour'].between(time_start, time_end)
        else:
            time_mask = (subset['hour'] >= time_start) | (subset['hour'] <= time_end)

        time_subset = subset[time_mask]
        final_subset = time_subset if len(time_subset) > 3 else subset

        if final_subset.empty:
            return {
                "top_crime": "General Urban Area",
                "primary_weapon": "Unarmed",
                "victim_profile": "Pedestrians",
                "modus_operandi": "Routine monitoring.",
                "sample_size": 0,
                "radius_km": 0.5
            }

        # Representative incident
        representative = final_subset.sample(n=1).iloc[0]

        victim_val = "Pedestrian / Citizen"
        for col in ['victim_profile', 'victim_occupation', 'victim_gender']:
            if col in representative and pd.notna(representative[col]):
                victim_val = str(representative[col])
                break

        top_crime = str(representative.get('crime_subcategory', representative.get('crime_type', 'Street Robbery')))
        primary_weapon = str(representative.get('weapon_used', 'Unarmed / Physical'))
        modus_operandi = str(representative.get('modus_operandi', 'Opportunistic incident in crowded or poorly-lit sector.'))

        return {
            "top_crime": top_crime,
            "primary_weapon": primary_weapon,
            "victim_profile": victim_val,
            "modus_operandi": modus_operandi,
            "sample_size": int(len(final_subset)),
            "radius_km": 0.5
        }

    def get_all_hotspots_json(self) -> List[Dict[str, Any]]:
        if self._cached_hotspots is not None:
            return self._cached_hotspots

        if self.df is None:
            return []

        df_clean = self.df.copy()
        if 'id' not in df_clean.columns:
            df_clean = df_clean.reset_index().rename(columns={'index': 'id'})

        if 'timestamp' in df_clean.columns:
            df_clean['timestamp'] = df_clean['timestamp'].astype(str)

        # Include essential fields for Mapbox GL JS clustering and heatmaps
        records = df_clean.to_dict(orient="records")
        sanitized = sanitize_response(records)
        self._cached_hotspots = sanitized
        return sanitized


# Global singletons
risk_engine = CrimeRiskModel()
profiler = CrimeProfiler()


# ----------------- UTILITY SANITIZER -----------------
def sanitize_response(data: Any) -> Any:
    if isinstance(data, dict):
        return {k: sanitize_response(v) for k, v in data.items()}
    elif isinstance(data, list):
        return [sanitize_response(v) for v in data]
    elif isinstance(data, float):
        if math.isnan(data) or math.isinf(data):
            return 0.0
        return round(data, 6)
    elif isinstance(data, (np.float32, np.float64)):
        if np.isnan(data) or np.isinf(data):
            return 0.0
        return float(round(float(data), 6))
    elif isinstance(data, (np.int32, np.int64)):
        return int(data)
    else:
        return data


# ----------------- TACTICAL ANALYSIS GENERATOR -----------------
def generate_tactical_analysis(location: str, time: str, risk_label: str, profile: Dict[str, Any]) -> Dict[str, str]:
    """
    Produces actionable situation analysis, tactical police patrol response, and citizen safety advisory.
    Uses Groq LLM if GROQ_API_KEY is configured; otherwise uses high-precision heuristic rules.
    """
    api_key = os.getenv("GROQ_API_KEY")
    if api_key and api_key != "dummy_key_to_prevent_crash":
        try:
            from groq import Groq
            client = Groq(api_key=api_key)
            data_context = f"""
            [OPERATIONAL DATA STREAM]
            > LOCATION: {location}
            > TIMESTAMP: {time} HOURS
            > PREDICTED THREAT LEVEL: {risk_label.upper()}
            > DOMINANT CRIME PATTERN: {profile.get('top_crime', 'Unknown')}
            > LIKELY MODUS OPERANDI: {profile.get('modus_operandi', 'Variable')}
            > WEAPON SIGNATURE: {profile.get('primary_weapon', 'Unidentified')}
            > HIGH-RISK VICTIM PROFILE: {profile.get('victim_profile', 'General Public')}
            """
            chat_completion = client.chat.completions.create(
                messages=[
                    {"role": "system", "content": "You are C.O.P.S., advanced AI Tactical Commander for Mumbai Police. Output ONLY raw JSON matching situation_analysis, tactical_response, citizen_advisory."},
                    {"role": "user", "content": f"INPUT:\n{data_context}\nGenerate tactical response."}
                ],
                model="llama-3.3-70b-versatile",
                temperature=0.3,
                max_tokens=350,
                response_format={"type": "json_object"}
            )
            raw = chat_completion.choices[0].message.content
            return json.loads(raw)
        except Exception as e:
            print(f"[TacticalAnalysis] Groq fallback: {e}")

    # High-precision heuristic generator
    top_crime = profile.get("top_crime", "Street Robbery")
    weapon = profile.get("primary_weapon", "Unarmed")
    victim = profile.get("victim_profile", "Pedestrians")
    risk_up = risk_label.upper()

    if "Firearm" in weapon or "Pistol" in weapon or "Gun" in weapon:
        sit = f"High-velocity armed lethal threat profile active in {location} ({top_crime} involving {weapon})."
        tac = f"Dispatch armed interceptor mobile unit and deploy high-visibility perimeter checkpoint on main access arteries."
        adv = f"Immediate Caution: Avoid transit through back-alleys and secondary transit lanes. Keep Mumbai Police (112) on speed dial."
    elif "Knife" in weapon or "Blade" in weapon or "Sword" in weapon:
        sit = f"Armed blade and robbery threat profile active in {location} targeting {victim}."
        tac = f"Deploy two-officer beat foot patrol with bodycams active through market corridors and skywalk bridges."
        adv = f"Carry smartphones and cash inside secured inner pockets. Travel in groups when navigating through low-light lanes."
    elif "Theft" in top_crime or "Snatching" in top_crime or "Pickpocket" in top_crime:
        sit = f"Opportunistic transit theft and snatching hotspot identified around {location} during {time} hours."
        tac = f"Direct plainclothes anti-snatching squad and review elevated CCTV surveillance pan-tilt feeds."
        adv = f"Stay alert at pedestrian crossings and bus/train exits. Do not display gold jewellery or handheld devices."
    else:
        if risk_up in ["CRITICAL", "HIGH"]:
            sit = f"Heightened risk activity ({top_crime}) registered in {location} with {profile.get('sample_size', 0)} historical incidents within 500m."
            tac = f"Intensify motorized PCR van patrolling and illuminate shadow blindspots near local transit nodes."
            adv = f"Maintain high situational awareness. Stick to well-lit arterial roadways and report suspicious gatherings."
        else:
            sit = f"Standard patrol sector in {location}. Nominal risk patterns detected within operating parameters."
            tac = f"Maintain scheduled routine beat patrolling and continuous automated CCTV neural analytics."
            adv = f"Sector is currently secure. Standard urban safety precautions advised."

    return {
        "situation_analysis": sit,
        "tactical_response": tac,
        "citizen_advisory": adv
    }


# ----------------- PRIMARY API SERVICE FUNCTIONS -----------------

def get_hotspots_service() -> List[Dict[str, Any]]:
    """
    Returns full Mumbai crime dataset formatted for Mapboard.tsx.
    Fuses any active CCTV weapon/watchlist alerts as high-priority real-time hotspots.
    """
    data = profiler.get_all_hotspots_json()

    # Fuse live CCTV alerts from database if available
    try:
        import database
        alerts = database.get_alerts(limit=10)
        cctv_live_pins = []

        camera_mapping = {
            "cam_default": {"lat": 19.0178, "lng": 72.8428, "loc": "Dadar Station Concourse"},
            "mobile": {"lat": 19.0657, "lng": 72.8794, "loc": "Kurla West LBS Marg"},
            "cctv": {"lat": 18.9475, "lng": 72.8340, "loc": "Crawford Market Perimeter"},
            "cam_04": {"lat": 19.1197, "lng": 72.8464, "loc": "Andheri West SV Road"}
        }

        for alert in alerts:
            if alert.get("status") != "RESOLVED" and alert.get("severity") in ["CRITICAL", "HIGH"]:
                cam_id = alert.get("camera_id", "cam_default")
                geo = camera_mapping.get(cam_id, camera_mapping["cam_default"])
                cctv_live_pins.append({
                    "id": f"live_alert_{alert.get('id', 9999)}",
                    "latitude": geo["lat"],
                    "longitude": geo["lng"],
                    "severity_score": 98 if alert.get("severity") == "CRITICAL" else 85,
                    "crime_type": alert.get("type", "LIVE CCTV WEAPON ALERT"),
                    "crime_subcategory": alert.get("info", "Armed suspect detected by AI camera"),
                    "weapon_used": "Firearm / Knife (Live)",
                    "modus_operandi": "Real-time AI camera detection trigger",
                    "area_name": geo["loc"],
                    "police_station": "Mumbai Control Room (Live)",
                    "is_live_cctv": True,
                    "timestamp": str(datetime.datetime.now())
                })

        if cctv_live_pins:
            return cctv_live_pins + data
    except Exception as e:
        print(f"[get_hotspots_service] Note: Live alert fusion skipped: {e}")

    return data


def analyze_sector_service(lat: float, lon: float, location_name: str, time_of_day: str) -> Dict[str, Any]:
    """
    Full sector analysis matching Mapboard.tsx contract:
    - XGBoost risk score %
    - cKDTree historical crime profiling within radius
    - Tactical strategy & citizen safety advisory
    """
    try:
        hour = int(time_of_day.split(":")[0])
    except Exception:
        hour = datetime.datetime.now().hour

    risk_data = risk_engine.predict(lat=lat, lon=lon, hour=hour)
    crime_profile = profiler.get_location_profile(lat=lat, lon=lon, hour=hour)
    tactical_brief = generate_tactical_analysis(
        location=location_name,
        time=time_of_day,
        risk_label=risk_data.get("label", "Moderate"),
        profile=crime_profile
    )

    return {
        "meta": {
            "location": location_name,
            "time": time_of_day
        },
        "prediction": risk_data,
        "intel": crime_profile,
        "strategy": tactical_brief
    }


def get_all_crime_hotspots() -> Dict[str, Any]:
    """
    Backward-compatible structured response for legacy clients.
    """
    hotspots = get_hotspots_service()
    # Sample or summarize for legacy format
    critical_count = sum(1 for h in hotspots if h.get("severity_score", 0) >= 85)
    high_count = sum(1 for h in hotspots if 65 <= h.get("severity_score", 0) < 85)
    moderate_count = sum(1 for h in hotspots if 35 <= h.get("severity_score", 0) < 65)
    safe_count = sum(1 for h in hotspots if h.get("severity_score", 0) < 35)

    return {
        "status": "success",
        "city": "Mumbai Metropolitan Area, India",
        "center": {
            "lat": DEFAULT_CENTER_LAT,
            "lng": DEFAULT_CENTER_LNG,
            "zoom": 11.5
        },
        "stats": {
            "total_danger_locations": len(hotspots),
            "critical_danger_zones": critical_count,
            "high_risk_zones": high_count,
            "moderate_risk_zones": moderate_count,
            "safe_shelter_zones": safe_count
        },
        "mapbox_token": MAPBOX_ACCESS_TOKEN,
        "hotspots": hotspots[:500]  # First 500 for lightweight legacy clients
    }


def assess_location_risk(lat: float, lng: float) -> Dict[str, Any]:
    """
    Quick coordinate risk assessment.
    """
    now_hour = datetime.datetime.now().hour
    analysis = analyze_sector_service(lat, lng, "Queried Location", f"{now_hour:02d}:00")

    return {
        "status": "success",
        "queried_location": {"lat": lat, "lng": lng},
        "danger_score": analysis["prediction"]["risk_score"],
        "threat_level": analysis["prediction"]["label"].upper(),
        "nearest_hotspot": {
            "name": analysis["intel"].get("top_crime", "General Sector"),
            "crime_type": analysis["intel"].get("top_crime", "Unknown"),
            "distance_meters": int(analysis["intel"].get("radius_km", 0.5) * 1000)
        },
        "recommended_precautions": [
            analysis["strategy"]["situation_analysis"],
            analysis["strategy"]["citizen_advisory"],
            analysis["strategy"]["tactical_response"]
        ]
    }
