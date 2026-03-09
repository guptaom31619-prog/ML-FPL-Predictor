"""
train_model.py — Build a next-gameweek point prediction model.

Target:  next_gw_points  (points a player scores in the *upcoming* gameweek)
Features: rolling / cumulative stats from *prior* gameweeks + fixture context.

Data source: /api/element-summary/{id}/ → history[] per player.
For each GW entry (from GW 3 onward) we build one training row:
  features = rolling averages over the previous ROLLING_WINDOW gameweeks
  target   = total_points the player actually scored in that GW
"""

import time

import joblib
import numpy as np
import pandas as pd
import requests
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error
from sklearn.model_selection import train_test_split
from xgboost import XGBRegressor

# ── Config ────────────────────────────────────────────────────────────────────

FPL_API       = "https://fantasy.premierleague.com/api/bootstrap-static/"
SUMMARY_API   = "https://fantasy.premierleague.com/api/element-summary/{}/"
DATASET_PATH  = "next_gw_dataset.csv"
MODEL_PATH    = "model.pkl"
ROLLING_WINDOW = 5
MIN_MINUTES    = 200
BATCH_PAUSE    = 0.05

FEATURES = [
    "price", "minutes_rolling", "goals_rolling", "assists_rolling",
    "clean_sheets_rolling", "saves_rolling",
    "form", "influence", "creativity", "threat", "ict_index",
    "points_per_minute", "goal_involvement",
    "defensive_contributions_rolling",
    "fixture_difficulty", "is_home",
]
TARGET = "next_gw_points"

MODELS = {
    "LinearRegression": LinearRegression(),
    "RandomForest":     RandomForestRegressor(n_estimators=150, random_state=42, n_jobs=-1),
    "XGBoost":          XGBRegressor(n_estimators=200, learning_rate=0.08, max_depth=5,
                                     random_state=42, verbosity=0),
}


# ── Step 1: Fetch player list ─────────────────────────────────────────────────

def fetch_player_ids() -> list[dict]:
    resp = requests.get(FPL_API, timeout=15)
    resp.raise_for_status()
    data = resp.json()

    elements = data["elements"]
    teams = {t["id"]: t["short_name"] for t in data["teams"]}
    positions = {1: "GK", 2: "DEF", 3: "MID", 4: "FWD"}

    players = []
    for e in elements:
        if e["minutes"] < MIN_MINUTES:
            continue
        players.append({
            "player_id": e["id"],
            "name":      e["web_name"],
            "team":      teams.get(e["team"], e["team"]),
            "position":  positions.get(e["element_type"], "?"),
        })

    return players


# ── Step 2: Build shifted training rows from player history ───────────────────

def _rolling_mean(window: list[dict], key: str) -> float:
    return float(np.mean([float(h.get(key, 0) or 0) for h in window]))


def _defensive_contrib(h: dict) -> int:
    return int(h.get("tackles", 0)) + int(h.get("clearances_blocks_interceptions", 0))


def build_training_rows(player: dict) -> list[dict]:
    """
    Fetch a player's GW-by-GW history and build rows where:
      features = rolling stats from the ROLLING_WINDOW GWs *before* GW N
      target   = points scored in GW N
    """
    url = SUMMARY_API.format(player["player_id"])
    try:
        resp = requests.get(url, timeout=10)
        resp.raise_for_status()
    except requests.RequestException:
        return []

    history = resp.json().get("history", [])
    if len(history) < 3:
        return []

    rows = []
    for i in range(2, len(history)):
        current_gw = history[i]
        window = history[max(0, i - ROLLING_WINDOW):i]

        total_min = sum(h["minutes"] for h in window)
        total_pts = sum(h["total_points"] for h in window)
        ppm = total_pts / total_min if total_min > 0 else 0.0

        goals_avg   = _rolling_mean(window, "goals_scored")
        assists_avg = _rolling_mean(window, "assists")
        dc_avg      = float(np.mean([_defensive_contrib(h) for h in window]))

        rows.append({
            "player_id":          player["player_id"],
            "name":               player["name"],
            "position":           player["position"],
            "gameweek":           current_gw["round"],
            "price":              current_gw.get("value", 50) / 10,
            "minutes_rolling":    round(_rolling_mean(window, "minutes"), 2),
            "goals_rolling":      round(goals_avg, 4),
            "assists_rolling":    round(assists_avg, 4),
            "clean_sheets_rolling": round(_rolling_mean(window, "clean_sheets"), 4),
            "saves_rolling":      round(_rolling_mean(window, "saves"), 2),
            "form":               round(_rolling_mean(window, "total_points"), 2),
            "influence":          round(_rolling_mean(window, "influence"), 2),
            "creativity":         round(_rolling_mean(window, "creativity"), 2),
            "threat":             round(_rolling_mean(window, "threat"), 2),
            "ict_index":          round(_rolling_mean(window, "ict_index"), 2),
            "points_per_minute":  round(ppm, 4),
            "goal_involvement":   round(goals_avg + assists_avg, 4),
            "defensive_contributions_rolling": round(dc_avg, 2),
            "fixture_difficulty": current_gw.get("difficulty", 3),
            "is_home":            1 if current_gw.get("was_home", False) else 0,
            TARGET:               current_gw["total_points"],
        })

    return rows


# ── Step 3: Build full dataset ────────────────────────────────────────────────

def build_dataset() -> pd.DataFrame:
    print("Fetching player list…")
    players = fetch_player_ids()
    print(f"  {len(players)} players with ≥{MIN_MINUTES} minutes")

    all_rows: list[dict] = []
    total = len(players)
    for idx, player in enumerate(players, 1):
        rows = build_training_rows(player)
        all_rows.extend(rows)

        if idx % 50 == 0 or idx == total:
            print(f"  [{idx}/{total}] {len(all_rows)} rows so far…")

        time.sleep(BATCH_PAUSE)

    df = pd.DataFrame(all_rows)
    print(f"\nDataset built: {df.shape[0]} rows × {df.shape[1]} columns")
    return df


# ── Step 4: Train & evaluate ──────────────────────────────────────────────────

def evaluate(name: str, model, X_test: pd.DataFrame, y_test: pd.Series) -> dict:
    preds = model.predict(X_test)
    mae  = mean_absolute_error(y_test, preds)
    rmse = np.sqrt(mean_squared_error(y_test, preds))
    print(f"\n  Model: {name}")
    print(f"    MAE:  {mae:.2f}")
    print(f"    RMSE: {rmse:.2f}")
    return {"name": name, "model": model, "mae": mae, "rmse": rmse}


def train(df: pd.DataFrame) -> None:
    for col in FEATURES:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0).astype(np.float64)
    df[TARGET] = pd.to_numeric(df[TARGET], errors="coerce").fillna(0).astype(np.float64)

    df = df.dropna(subset=FEATURES + [TARGET])
    print(f"Training samples after cleaning: {len(df)}")

    X = df[FEATURES]
    y = df[TARGET]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42
    )
    print(f"Train: {len(X_train)}  Test: {len(X_test)}")

    results = []
    for name, model in MODELS.items():
        print(f"\n  Training {name}…")
        model.fit(X_train, y_train)
        results.append(evaluate(name, model, X_test, y_test))

    best = min(results, key=lambda r: r["rmse"])
    print(f"\n{'='*50}")
    print(f"Best model: {best['name']} (RMSE: {best['rmse']:.2f}, MAE: {best['mae']:.2f})")

    joblib.dump(best["model"], MODEL_PATH)
    print(f"Model saved to {MODEL_PATH}")


# ── Main ──────────────────────────────────────────────────────────────────────

def main() -> None:
    print("=" * 60)
    print("  Next-GW Point Prediction — Training Pipeline")
    print("=" * 60)

    df = build_dataset()
    df.to_csv(DATASET_PATH, index=False)
    print(f"Dataset saved to {DATASET_PATH}")

    print(f"\nTarget: {TARGET}")
    print(f"  Mean  : {df[TARGET].mean():.2f}")
    print(f"  Median: {df[TARGET].median():.2f}")
    print(f"  Std   : {df[TARGET].std():.2f}")

    print(f"\nFeatures ({len(FEATURES)}): {FEATURES}")
    train(df)


if __name__ == "__main__":
    main()
