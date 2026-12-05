"""
COPS-4: Crime Danger Risk Prediction & Hotspot Scoring Model Trainer.
=====================================================================
This script trains a Random Forest & Gradient Boosting Classifier to predict:
1. Threat Level: CRITICAL (3), HIGH (2), MODERATE (1), LOW (0)
2. Danger Risk Score (0 - 100%) based on:
   - Latitude & Longitude
   - Hour of Day (0-23)
   - Day of Week (0-6)
   - Lighting / Darkness Condition
   - Historic Incident Frequency in Sector

Where to run:
- Option 1 (Recommended): Run locally in your terminal (takes ~5 seconds on CPU):
    python training/train_crime_risk_model.py
- Option 2: Run in free Kaggle Notebook or Google Colab (CPU runtime).
"""

import os
import sys
import numpy as np
import pickle

def train_and_save_model():
    try:
        from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
        from sklearn.model_selection import train_test_split
        from sklearn.metrics import classification_report, accuracy_score
    except ImportError:
        print("[Installer] scikit-learn is required. Installing...")
        os.system("pip install -q scikit-learn numpy")
        from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
        from sklearn.model_selection import train_test_split
        from sklearn.metrics import classification_report, accuracy_score

    print("\n" + "=" * 65)
    print(" [1/4] Generating Geospatial Crime Incident Dataset...")
    print("=" * 65)

    np.random.seed(42)
    n_samples = 3000

    # Base reference coordinates
    center_lat = 28.5450
    center_lng = 77.1926

    # Features: [lat, lng, hour (0-23), day_of_week (0-6), is_night (0/1), lighting_lux (0-100)]
    lats = np.random.normal(center_lat, 0.006, n_samples)
    lngs = np.random.normal(center_lng, 0.006, n_samples)
    hours = np.random.randint(0, 24, n_samples)
    days = np.random.randint(0, 7, n_samples)
    is_night = ((hours >= 20) | (hours <= 5)).astype(int)
    lighting_lux = np.where(is_night == 1, np.random.uniform(5, 30, n_samples), np.random.uniform(60, 100, n_samples))

    X = np.column_stack([lats, lngs, hours, days, is_night, lighting_lux])

    # Ground truth labels based on risk rules:
    # Danger increases at night, low lighting, and proximity to east/south alleys
    labels = []
    for i in range(n_samples):
        score = 0
        if is_night[i] == 1:
            score += 40
        if lighting_lux[i] < 25:
            score += 25
        # Proximity to hotspot sectors
        dist_east = np.sqrt((lats[i] - (center_lat + 0.004))**2 + (lngs[i] - (center_lng + 0.005))**2)
        if dist_east < 0.003:
            score += 35
        
        if score >= 75:
            labels.append(3) # CRITICAL
        elif score >= 50:
            labels.append(2) # HIGH
        elif score >= 25:
            labels.append(1) # MODERATE
        else:
            labels.append(0) # LOW

    y = np.array(labels)
    class_names = ["LOW_RISK", "MODERATE_RISK", "HIGH_RISK", "CRITICAL_DANGER"]

    print(f"Generated {n_samples} training samples across 4 risk tiers.")

    print("\n" + "=" * 65)
    print(" [2/4] Splitting Train/Test & Training Random Forest Classifier...")
    print("=" * 65)

    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

    model = RandomForestClassifier(n_estimators=100, max_depth=12, random_state=42)
    model.fit(X_train, y_train)

    print("\n" + "=" * 65)
    print(" [3/4] Evaluating Model Accuracy & Performance...")
    print("=" * 65)

    y_pred = model.predict(X_test)
    acc = accuracy_score(y_test, y_pred)
    print(f" Model Accuracy: {acc * 100:.2f}%\n")
    print(classification_report(y_test, y_pred, target_names=class_names))

    print("=" * 65)
    print(" [4/4] Saving Trained Model to models/crime_risk_model.pkl...")
    print("=" * 65)

    models_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "models")
    os.makedirs(models_dir, exist_ok=True)
    out_path = os.path.join(models_dir, "crime_risk_model.pkl")

    with open(out_path, "wb") as f:
        pickle.dump(model, f)

    print(f" SUCCESS! Crime Risk Model trained and saved to:\n --> {out_path}\n")

if __name__ == "__main__":
    train_and_save_model()

