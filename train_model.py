# train_model.py
from pathlib import Path
import re, json, numpy as np, pandas as pd, joblib

from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.impute import SimpleImputer
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import r2_score, mean_absolute_error

# 1) POINT THIS TO YOUR FILE
RAW_PATH = Path("data") / "wearable_health_devices_performance_upto_26june2025.csv"
MODELS_DIR  = Path("models")
MODEL_PATH  = MODELS_DIR / "model.pkl"
METRICS_PATH= MODELS_DIR / "metrics.json"

FX_RATE = 83.0  # USD -> INR (adjust if needed)
RANDOM_STATE = 42
TEST_SIZE = 0.2

def parse_water_rating(s: str):
    """
    Returns (is_waterproof:int, level:float)
    Accepts strings like 'IP68', '5 ATM', '50m', 'IPX7', 'None'
    """
    if s is None or (isinstance(s, float) and np.isnan(s)): 
        return 0, 0.0
    t = str(s).strip().upper()

    # ATM rating
    atm = re.findall(r"(\d+(?:\.\d+)?)\s*ATM", t)
    if atm:
        val = float(atm[0])
        return (1 if val >= 3 else 0), val  # 3 ATM ~ splash, 5 ATM swim

    # IP rating (e.g., IP67, IPX7)
    ip = re.findall(r"IPX?(\d+)", t)
    if ip:
        lvl = float(ip[0])
        return (1 if lvl >= 7 else 0), lvl  # IP67+ considered waterproof

    # meters (e.g., 50M, 30 m)
    m = re.findall(r"(\d+(?:\.\d+)?)\s*M", t)
    if m:
        meters = float(m[0])
        return (1 if meters >= 30 else 0), meters

    # None/No/-
    if t in {"NONE","NO","-","N/A"}:
        return 0, 0.0

    # unknown text -> not waterproof
    return 0, 0.0

def map_ecosystem(v):
    """
    Map text strength to ordinal. If numeric, return numeric.
    """
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return np.nan
    s = str(v).strip().lower()
    if re.fullmatch(r"\d+(\.\d+)?", s):
        return float(s)
    table = {
        "excellent": 5, "strong": 4, "good": 4, "moderate": 3,
        "average": 3, "fair": 2, "weak": 2, "poor": 1, "limited": 1
    }
    return table.get(s, np.nan)

def features_from_connectivity(s):
    """
    Returns count of comma/; separated items. If empty, 0.
    """
    if s is None or (isinstance(s, float) and np.isnan(s)): 
        return 0
    parts = re.split(r"[;,/|]+", str(s))
    cnt = sum(1 for p in parts if p.strip())
    return int(cnt)

def transform_raw(df: pd.DataFrame) -> pd.DataFrame:
    # Rename for convenience (snake-ish)
    cols = {c: c.strip().replace(" ", "_") for c in df.columns}
    df = df.rename(columns=cols)

    # Core identities
    df["name"]  = df.get("Device_Name", df.get("Model", "Unknown"))
    df["brand"] = df.get("Brand", "unknown").astype(str)

    # Price -> INR
    df["Price_USD"] = pd.to_numeric(df.get("Price_USD"), errors="coerce")
    df["price_inr"] = df["Price_USD"] * FX_RATE

    # Battery -> days
    df["Battery_Life_Hours"] = pd.to_numeric(df.get("Battery_Life_Hours"), errors="coerce")
    df["battery_days"] = df["Battery_Life_Hours"] / 24.0

    # Accuracies -> 0..10
    df["Heart_Rate_Accuracy_Percent"] = pd.to_numeric(df.get("Heart_Rate_Accuracy_Percent"), errors="coerce")
    df["Step_Count_Accuracy_Percent"] = pd.to_numeric(df.get("Step_Count_Accuracy_Percent"), errors="coerce")
    df["Sleep_Tracking_Accuracy_Percent"] = pd.to_numeric(df.get("Sleep_Tracking_Accuracy_Percent"), errors="coerce")

    df["hr_accuracy"]   = df["Heart_Rate_Accuracy_Percent"] / 10.0
    df["step_accuracy"] = df["Step_Count_Accuracy_Percent"] / 10.0
    df["sleep_acc_10"]  = df["Sleep_Tracking_Accuracy_Percent"] / 10.0
    df["sleep_tracking"] = (df["Sleep_Tracking_Accuracy_Percent"].fillna(0) > 0).astype(int)

    # Water resistance
    wr = df.get("Water_Resistance_Rating")
    wp_bool, wp_lvl = [], []
    for x in (wr.values if wr is not None else [None]*len(df)):
        b, l = parse_water_rating(x)
        wp_bool.append(b); wp_lvl.append(l)
    df["waterproof"] = np.array(wp_bool, dtype=int)
    df["water_level"] = np.array(wp_lvl, dtype=float)

    # GPS
    df["GPS_Accuracy_Meters"] = pd.to_numeric(df.get("GPS_Accuracy_Meters"), errors="coerce")
    df["gps"] = (~df["GPS_Accuracy_Meters"].isna()).astype(int)  # present if accuracy is provided
    df["gps_accuracy_m"] = df["GPS_Accuracy_Meters"].fillna(df["GPS_Accuracy_Meters"].max())

    # Connectivity + sensors + ecosystem
    df["conn_features_count"] = df.get("Connectivity_Features", "").apply(features_from_connectivity).astype(int)
    df["sensors_count"] = pd.to_numeric(df.get("Health_Sensors_Count"), errors="coerce")
    df["ecosystem_score"] = df.get("App_Ecosystem_Support").apply(map_ecosystem)

    # Category (optional categorical)
    if "Category" in df.columns:
        df["category"] = df["Category"].astype(str)
    else:
        df["category"] = "unknown"

    # Target -> expert_rating (0..10)
    perf = pd.to_numeric(df.get("Performance_Score"), errors="coerce")
    if perf.notna().sum() > 0:
        # if it looks 0..100, scale; otherwise keep as-is (then clip)
        rng = perf.max() - perf.min()
        if rng > 20:  # likely percent
            df["expert_rating"] = np.clip(perf / 10.0, 0, 10)
        else:
            df["expert_rating"] = np.clip(perf, 0, 10)
    else:
        usr = pd.to_numeric(df.get("User_Satisfaction_Rating"), errors="coerce")
        df["expert_rating"] = np.clip(usr, 0, 10)

    # Minimal columns to train + some helpful extras
    keep = [
        "name","brand","category","price_inr","battery_days","hr_accuracy","step_accuracy",
        "sleep_acc_10","sleep_tracking","waterproof","water_level","gps","gps_accuracy_m",
        "conn_features_count","sensors_count","ecosystem_score","expert_rating"
    ]
    out = df[keep].copy()
    # Basic cleaning
    num_cols = out.select_dtypes(include=["number"]).columns
    out[num_cols] = out[num_cols].replace([np.inf, -np.inf], np.nan)
    out = out.dropna(subset=["price_inr","battery_days","hr_accuracy","step_accuracy","expert_rating"])
    return out

def main():
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    raw = pd.read_csv(RAW_PATH)
    df = transform_raw(raw)

    target = "expert_rating"
    X = df.drop(columns=[target, "name"])
    y = df[target]

    # Auto-detect categoricals by dtype
    cat_cols = X.select_dtypes(include=["object","category"]).columns.tolist()
    num_cols = [c for c in X.columns if c not in cat_cols]

    preprocess = ColumnTransformer(
        transformers=[
            ("num", Pipeline(steps=[
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", StandardScaler()),
            ]), num_cols),
            ("cat", Pipeline(steps=[
                ("imputer", SimpleImputer(strategy="most_frequent")),
                ("ohe", OneHotEncoder(handle_unknown="ignore")),
            ]), cat_cols),
        ],
        remainder="drop"
    )

    model = RandomForestRegressor(n_estimators=500, random_state=RANDOM_STATE, n_jobs=-1, min_samples_leaf=1)
    pipe = Pipeline(steps=[("prep", preprocess), ("model", model)])

    X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=TEST_SIZE, random_state=RANDOM_STATE)
    pipe.fit(X_tr, y_tr)

    y_pred = pipe.predict(X_te)
    metrics = {"r2": float(r2_score(y_te, y_pred)), "mae": float(mean_absolute_error(y_te, y_pred))}
    joblib.dump(pipe, MODEL_PATH)
    METRICS_PATH.write_text(json.dumps(metrics, indent=2))

    print(f"Saved model -> {MODEL_PATH}")
    print("Metrics:", metrics)

if __name__ == "__main__":
    main()