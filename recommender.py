# recommender.py
from pathlib import Path
import re
import numpy as np
import pandas as pd
import joblib

DATA_PATH = Path("data") / "wearable_health_devices_performance_upto_26june2025.csv"  # point to your CSV
MODEL_PATH = Path("models/model.pkl")
FX_RATE = 83.0  # USD -> INR

def normalize_headers(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.columns = (
        df.columns
          .str.strip()
          .str.lower()
          .str.replace(r"[^a-z0-9]+", "_", regex=True)
          .str.strip("_")
    )
    return df

def pick_series(df: pd.DataFrame, candidates, default=np.nan, dtype=None) -> pd.Series:
    for c in candidates:
        if c in df.columns:
            s = df[c]
            if dtype is not None:
                try:
                    s = s.astype(dtype)
                except Exception:
                    pass
            return s
    # return a Series of defaults
    s = pd.Series([default] * len(df))
    if dtype is not None:
        try: s = s.astype(dtype)
        except Exception: pass
    return s

def parse_water_rating(s: str):
    if s is None or (isinstance(s, float) and np.isnan(s)): 
        return 0, 0.0
    t = str(s).strip().upper()
    atm = re.findall(r"(\d+(?:\.\d+)?)\s*ATM", t)
    if atm:
        val = float(atm[0]); return (1 if val >= 3 else 0), val
    ip = re.findall(r"IPX?(\d+)", t)
    if ip:
        lvl = float(ip[0]); return (1 if lvl >= 7 else 0), lvl
    m = re.findall(r"(\d+(?:\.\d+)?)\s*M", t)
    if m:
        meters = float(m[0]); return (1 if meters >= 30 else 0), meters
    if t in {"NONE","NO","-","N/A"}: return 0, 0.0
    return 0, 0.0

def map_ecosystem(v):
    if v is None or (isinstance(v, float) and np.isnan(v)): return np.nan
    s = str(v).strip().lower()
    if re.fullmatch(r"\d+(\.\d+)?", s): return float(s)
    table = {"excellent":5,"strong":4,"good":4,"moderate":3,"average":3,"fair":2,"weak":2,"poor":1,"limited":1}
    return table.get(s, np.nan)

def features_from_connectivity(s):
    if s is None or (isinstance(s, float) and np.isnan(s)): return 0
    parts = re.split(r"[;,/|]+", str(s))
    return int(sum(1 for p in parts if p.strip()))

def transform_raw(raw: pd.DataFrame) -> pd.DataFrame:
    df = normalize_headers(raw)

    out = pd.DataFrame()
    out["name"]  = pick_series(df, ["device_name","model","product_name","title"], default="Unknown", dtype=str)
    out["brand"] = pick_series(df, ["brand","company","manufacturer"], default="unknown", dtype=str)

    # category must exist (even if 'unknown')
    out["category"] = pick_series(df, ["category"], default="unknown", dtype=str).fillna("unknown")

    # price -> INR
    price_usd = pd.to_numeric(pick_series(df, ["price_usd"], default=np.nan), errors="coerce")
    out["price_inr"] = price_usd * FX_RATE

    # battery -> days
    bat_h = pd.to_numeric(pick_series(df, ["battery_life_hours","battery_hours","battery_life"], default=np.nan), errors="coerce")
    out["battery_days"] = bat_h / 24.0

    # accuracies -> 0..10
    hr_p = pd.to_numeric(pick_series(df, ["heart_rate_accuracy_percent"], default=np.nan), errors="coerce")
    st_p = pd.to_numeric(pick_series(df, ["step_count_accuracy_percent"], default=np.nan), errors="coerce")
    sl_p = pd.to_numeric(pick_series(df, ["sleep_tracking_accuracy_percent"], default=np.nan), errors="coerce")
    out["hr_accuracy"]   = hr_p / 10.0
    out["step_accuracy"] = st_p / 10.0
    out["sleep_acc_10"]  = sl_p / 10.0
    out["sleep_tracking"] = (sl_p.fillna(0) > 0).astype(int)

    # water resistance
    wr = pick_series(df, ["water_resistance_rating","waterproof","ip_rating"], default=np.nan)
    wp_bool, wp_lvl = [], []
    for x in wr:
        b, l = parse_water_rating(x)
        wp_bool.append(b); wp_lvl.append(l)
    out["waterproof"] = np.array(wp_bool, dtype=int)
    out["water_level"] = np.array(wp_lvl, dtype=float)

    # GPS
    gps_m = pd.to_numeric(pick_series(df, ["gps_accuracy_meters","gps_accuracy"], default=np.nan), errors="coerce")
    out["gps"] = (~gps_m.isna()).astype(int)
    out["gps_accuracy_m"] = gps_m.fillna(gps_m.max())

    # connectivity / sensors
    out["conn_features_count"] = pick_series(df, ["connectivity_features"], default="").apply(features_from_connectivity).astype(int)
    out["sensors_count"] = pd.to_numeric(pick_series(df, ["health_sensors_count","sensors"], default=np.nan), errors="coerce")

    # ecosystem_score: NEVER drop; fill neutral if all NaN
    ecos = pick_series(df, ["app_ecosystem_support","ecosystem","app_support"], default=np.nan).apply(map_ecosystem)
    out["ecosystem_score"] = ecos
    if out["ecosystem_score"].isna().all():
        out["ecosystem_score"] = 3.0  # neutral default

    # target
    perf = pd.to_numeric(pick_series(df, ["performance_score"], default=np.nan), errors="coerce")
    if perf.notna().sum() > 0:
        rng = perf.max() - perf.min()
        out["expert_rating"] = np.clip(perf/10.0 if rng > 20 else perf, 0, 10)
    else:
        usr = pd.to_numeric(pick_series(df, ["user_satisfaction_rating","user_rating"], default=np.nan), errors="coerce")
        out["expert_rating"] = np.clip(usr, 0, 10)

    # final columns (category + ecosystem_score included)
    keep = ["name","brand","category","price_inr","battery_days","hr_accuracy","step_accuracy",
            "sleep_acc_10","sleep_tracking","waterproof","water_level","gps","gps_accuracy_m",
            "conn_features_count","sensors_count","ecosystem_score","expert_rating"]
    out = out[keep].copy()

    # numeric cleanup
    for c in ["price_inr","battery_days","hr_accuracy","step_accuracy","sleep_acc_10","water_level",
              "gps_accuracy_m","conn_features_count","sensors_count","ecosystem_score","expert_rating"]:
        out[c] = pd.to_numeric(out[c], errors="coerce")
    out = out.dropna(subset=["price_inr","battery_days","hr_accuracy","step_accuracy"])
    return out
# Only the SmartFitRecommender class below; keep your normalize_headers, pick_series, parse_water_rating, map_ecosystem, features_from_connectivity, transform_raw as we finalized earlier.

class SmartFitRecommender:
    def __init__(self, alpha: float = 0.5, data_path: Path = DATA_PATH, model_path: Path = MODEL_PATH):
        if not model_path.exists():
            raise FileNotFoundError(f"Model not found at {model_path}. Train first: python train_model.py")

        raw = pd.read_csv(data_path)
        self.df = transform_raw(raw)  # ensures category + ecosystem_score present
        self.pipe = joblib.load(model_path)
        self.alpha = float(np.clip(alpha, 0.0, 1.0))

        X = self.df.drop(columns=["expert_rating","name"])
        self.df["_ml_pred"] = self.pipe.predict(X)
        self.df["_ml_norm"] = self._minmax(self.df["_ml_pred"])

        # mins/maxs for normalization
        for c in ["hr_accuracy","step_accuracy","battery_days","sleep_acc_10","gps_accuracy_m","sensors_count","conn_features_count","ecosystem_score"]:
            if c in self.df.columns:
                setattr(self, f"min_{c}", float(self.df[c].min()))
                setattr(self, f"max_{c}", float(self.df[c].max()))

    @staticmethod
    def _minmax(s: pd.Series) -> pd.Series:
        s = s.astype(float); mn, mx = s.min(), s.max()
        if mx - mn < 1e-9: return pd.Series(np.ones_like(s), index=s.index)
        return (s - mn) / (mx - mn)

    def _norm(self, val, mn, mx):
        if mx - mn < 1e-9: return 0.5
        return (float(val) - mn) / (mx - mn)

    def _content_score(self, row, priorities, feature_prefs):
        # Base priorities (0..10)
        w_hr  = float(priorities.get("hr", 0))
        w_st  = float(priorities.get("steps", 0))
        w_bt  = float(priorities.get("battery", 0))
        w_sl  = float(priorities.get("sleep", 0))         # sleep accuracy importance
        w_gps = float(priorities.get("gps", 0))           # GPS quality importance
        w_ec  = float(priorities.get("ecosystem", 0))     # app ecosystem importance
        w_sn  = float(priorities.get("sensors", 0))       # sensors count importance
        w_cn  = float(priorities.get("connectivity", 0))  # connectivity features count importance

        # Normalize features across dataset
        hr_n = self._norm(row.get("hr_accuracy", 0), self.min_hr_accuracy, self.max_hr_accuracy)
        st_n = self._norm(row.get("step_accuracy", 0), self.min_step_accuracy, self.max_step_accuracy)
        bt_n = self._norm(row.get("battery_days", 0), self.min_battery_days, self.max_battery_days)

        sl_n = 0.0
        if hasattr(self, "min_sleep_acc_10"):
            sl_n = self._norm(row.get("sleep_acc_10", 0), self.min_sleep_acc_10, self.max_sleep_acc_10)

        # GPS: lower meters = better -> convert to quality [0..1]
        gps_q = 0.0
        if hasattr(self, "min_gps_accuracy_m"):
            gps_n = self._norm(row.get("gps_accuracy_m", getattr(self, "max_gps_accuracy_m", 1.0)),
                                self.min_gps_accuracy_m, self.max_gps_accuracy_m)
            gps_q = float(np.clip(1.0 - gps_n, 0, 1))

        ec_n = self._norm(row.get("ecosystem_score", 3.0),
                          getattr(self, "min_ecosystem_score", 0.0), getattr(self, "max_ecosystem_score", 10.0)) if hasattr(self, "min_ecosystem_score") else 0.5
        sn_n = self._norm(row.get("sensors_count", 0),
                          getattr(self, "min_sensors_count", 0.0), getattr(self, "max_sensors_count", 1.0)) if hasattr(self, "min_sensors_count") else 0.0
        cn_n = self._norm(row.get("conn_features_count", 0),
                          getattr(self, "min_conn_features_count", 0.0), getattr(self, "max_conn_features_count", 1.0)) if hasattr(self, "min_conn_features_count") else 0.0

        # Nice-to-have: waterproof bonus if preferred
        w_wp = 2.0 if feature_prefs.get("waterproof", False) else 0.0
        wp_bonus = w_wp * float(row.get("waterproof", 0))

        score = (
          w_hr*hr_n + w_st*st_n + w_bt*bt_n +
          w_sl*sl_n + w_gps*gps_q +
          w_ec*ec_n + w_sn*sn_n + w_cn*cn_n +
          wp_bonus
        )
        denom = (w_hr + w_st + w_bt + w_sl + w_gps + w_ec + w_sn + w_cn + w_wp)
        return score / (denom + 1e-9)

    def recommend(self, budget: int, priorities: dict, must_have: dict, feature_prefs: dict, filters: dict = None, top_k: int = 3, widen_pct: float = 0.15):
        df = self.df.copy()

        # Filters
        filters = filters or {}
        cat = (filters.get("category") or "").strip().lower()
        if cat:
            df = df[df["category"].astype(str).str.lower() == cat]
        brand = (filters.get("brand") or "").strip()
        if brand:
            df = df[df["brand"].astype(str).str.contains(brand, case=False, na=False)]

        # Must-haves
        for feat, required in (must_have or {}).items():
            if not required: continue
            if feat == "waterproof": df = df[df["waterproof"] == 1]
            elif feat == "sleep":   df = df[df["sleep_tracking"] == 1]
            elif feat == "gps":     df = df[df["gps"] == 1]

        # Budget in INR
        candidates = df[df["price_inr"] <= budget]
        if candidates.empty: candidates = df[df["price_inr"] <= budget * (1 + widen_pct)]
        if candidates.empty: candidates = df.nsmallest(12, "price_inr")

        content_scores = candidates.apply(lambda r: self._content_score(r, priorities, feature_prefs), axis=1)
        content_norm = self._minmax(content_scores)

        hybrid = self.alpha * candidates["_ml_norm"].reset_index(drop=True) + (1 - self.alpha) * content_norm.reset_index(drop=True)
        ranked = candidates.assign(content_score=content_scores.values, final_score=hybrid.values)\
                           .sort_values(["final_score", "expert_rating"], ascending=False)

        cols = ["name","brand","category","price_inr","hr_accuracy","step_accuracy","battery_days",
                "waterproof","sleep_tracking","gps","expert_rating","final_score","content_score","_ml_pred"]
        return ranked[cols].head(top_k).reset_index(drop=True)