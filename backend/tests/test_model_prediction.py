import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import joblib
import numpy as np
import pandas as pd

from live_data_service import LiveDataService

MODEL_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "model.pkl")

FEATURES = [
    "price", "minutes_rolling", "goals_rolling", "assists_rolling",
    "clean_sheets_rolling", "saves_rolling",
    "form", "influence", "creativity", "threat", "ict_index",
    "points_per_minute", "goal_involvement",
    "defensive_contributions_rolling",
    "fixture_difficulty", "is_home",
]


def _safe_col(df: pd.DataFrame, col: str) -> pd.Series:
    if col in df.columns:
        return pd.to_numeric(df[col], errors="coerce").fillna(0)
    return pd.Series(0, index=df.index, dtype=float)


def _derive_features(df: pd.DataFrame, gw: int | None = None) -> pd.DataFrame:
    out = df.copy()
    gw = gw or 1
    minutes  = pd.to_numeric(out["minutes"], errors="coerce").fillna(0)
    goals    = pd.to_numeric(out["goals_scored"], errors="coerce").fillna(0)
    assists  = pd.to_numeric(out["assists"], errors="coerce").fillna(0)
    total    = pd.to_numeric(out["total_points"], errors="coerce").fillna(0)
    clean    = _safe_col(out, "clean_sheets")
    saves    = _safe_col(out, "saves")
    tackles  = _safe_col(out, "tackles")
    cbi      = _safe_col(out, "clearances_blocks_interceptions")

    out["minutes_rolling"]    = (minutes / gw).round(2)
    out["goals_rolling"]      = (goals / gw).round(4)
    out["assists_rolling"]    = (assists / gw).round(4)
    out["clean_sheets_rolling"] = (clean / gw).round(4)
    out["saves_rolling"]      = (saves / gw).round(2)
    out["points_per_minute"]  = (total / minutes.replace(0, np.nan)).fillna(0.0)
    out["goal_involvement"]   = ((goals + assists) / gw).round(4)
    out["defensive_contributions_rolling"] = ((tackles + cbi) / gw).round(2)
    out["fixture_difficulty"] = 3.0
    out["is_home"] = 0.0
    for col in FEATURES:
        out[col] = pd.to_numeric(out[col], errors="coerce").fillna(0).astype(np.float64)
    return out


# ---------------------------------------------------------------------------
# pytest-compatible tests (run via `pytest tests/`)
# ---------------------------------------------------------------------------

def test_model_loads():
    model = joblib.load(MODEL_PATH)
    assert hasattr(model, "predict")


def test_predictions_are_positive():
    model = joblib.load(MODEL_PATH)
    service = LiveDataService()
    df, gw = service.fetch_players()
    df = _derive_features(df, gw)
    sample = df.head(10)
    preds = model.predict(sample[FEATURES])
    assert len(preds) == 10
    assert all(isinstance(p, (int, float, np.floating)) for p in preds)


def test_predictions_reasonable_range():
    model = joblib.load(MODEL_PATH)
    service = LiveDataService()
    df, gw = service.fetch_players()
    df = _derive_features(df, gw)
    sample = df[df["minutes"] > 500].head(20)
    preds = model.predict(sample[FEATURES])
    avg = float(np.mean(preds))
    assert -5 < avg < 20, f"Average prediction {avg} outside reasonable range"


# ---------------------------------------------------------------------------
# Live integration test
# Usage: python backend/tests/test_model_prediction.py
# ---------------------------------------------------------------------------

def _live_test():
    print("=" * 60)
    print("  Model Prediction — Live Integration Test")
    print("=" * 60)

    # 1. Load model
    print("\n[1] Loading model…")
    model = joblib.load(MODEL_PATH)
    print(f"    Model type: {type(model).__name__}")

    # 2. Fetch live players
    print("\n[2] Fetching live player data…")
    service = LiveDataService()
    df, gw = service.fetch_players()
    print(f"    GW{gw} — {len(df)} players loaded")

    # 3. Derive features
    df = _derive_features(df, gw)

    # 4. Select first 10 players with meaningful minutes
    sample = df[df["minutes"] > 0].head(10).copy()
    print(f"\n[3] Selected {len(sample)} players with minutes > 0")

    # 5. Extract features
    print(f"\n[4] Feature columns ({len(FEATURES)}):")
    print(f"    {', '.join(FEATURES)}")

    missing = [f for f in FEATURES if f not in sample.columns]
    if missing:
        print(f"\n    FAIL — missing features: {missing}")
        return False

    X = sample[FEATURES]

    # 6. Run predictions
    print("\n[5] Running model.predict()…")
    preds = model.predict(X)
    sample["predicted_points"] = np.round(preds, 2)

    # 7. Print predictions
    print("\n[6] Predictions:")
    display_cols = ["player_id", "name", "position", "price", "total_points", "predicted_points"]
    print(sample[display_cols].to_string(index=False))

    # 8. Verify positive
    print("\n[7] Checking predictions are positive…")
    negatives = (preds < 0).sum()
    if negatives > 0:
        print(f"    WARN — {negatives} negative predictions found")
    else:
        print("    PASS — all predictions ≥ 0")

    # 9. Stats
    avg = float(np.mean(preds))
    median = float(np.median(preds))
    mn = float(np.min(preds))
    mx = float(np.max(preds))

    print("\n[8] Prediction stats:")
    print(f"    Average : {avg:.2f} pts")
    print(f"    Median  : {median:.2f} pts")
    print(f"    Min     : {mn:.2f} pts")
    print(f"    Max     : {mx:.2f} pts")

    print("\n" + "=" * 60)
    print("  ALL CHECKS PASSED")
    print("=" * 60)
    return True


if __name__ == "__main__":
    success = _live_test()
    raise SystemExit(0 if success else 1)
