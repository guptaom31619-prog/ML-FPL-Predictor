import os

import joblib
import pandas as pd
import requests
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from decision_engine import FPLDecisionEngine
from incremental_trainer import IncrementalTrainer
from validation import VALID_CHIPS, validate_squad

FIXTURES_API_URL = "https://fantasy.premierleague.com/api/fixtures/"

MODEL_PATH = "model.pkl"

FEATURES = [
    "price", "minutes", "goals_scored", "assists",
    "form", "influence", "creativity", "threat", "ict_index",
    "points_per_minute", "goal_involvement",
    "fixture_difficulty", "games_in_next_gw", "is_home",
]

app = FastAPI(title="FPL AI Predictor API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:5173,http://localhost:5174,http://127.0.0.1:5173,http://127.0.0.1:5174").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)

model = None
if os.path.exists(MODEL_PATH):
    model = joblib.load(MODEL_PATH)

trainer = IncrementalTrainer()
engine  = FPLDecisionEngine(model_path=MODEL_PATH)
engine.data_service._trainer = trainer


class TeamRequest(BaseModel):
    starting_xi: list[int]
    bench: list[int]
    chip: str | None = None


def _lookup_players(ids: list[int]) -> pd.DataFrame:
    players_df = engine.data_service.get_players()
    if players_df is None:
        raise HTTPException(status_code=503, detail="Player data not yet available. Retry shortly.")
    df = players_df[players_df["player_id"].isin(ids)].copy()
    missing = set(ids) - set(df["player_id"].tolist())
    if missing:
        raise HTTPException(
            status_code=404,
            detail=f"Player IDs not found: {sorted(missing)}",
        )
    return df


def apply_chip(
    xi: pd.DataFrame,
    bench: pd.DataFrame,
    chip: str | None,
    captain_pts: float,
) -> float:
    xi_total = float(xi["predicted_points"].sum())

    if chip == "triple_captain":
        return round(xi_total + captain_pts * 2, 2)

    if chip == "bench_boost":
        return round(xi_total + float(bench["predicted_points"].sum()), 2)

    return round(xi_total + captain_pts, 2)


@app.get("/health")
def health_check() -> dict:
    return {"status": "ok"}


@app.get("/status")
def get_status() -> dict:
    ds = engine.data_service
    gw = ds.get_current_gameweek()
    events = ds.get_events()
    teams_map = ds.get_teams_map()

    deadline_time: str | None = None
    next_gameweek: int | None = None
    for ev in events:
        if ev.get("is_next"):
            next_gameweek = ev["id"]
            deadline_time = ev.get("deadline_time")
            break

    next_fixtures: list[dict] = []
    if next_gameweek is not None:
        try:
            resp = requests.get(FIXTURES_API_URL, timeout=10)
            resp.raise_for_status()
            for f in resp.json():
                if f.get("event") == next_gameweek:
                    h_id, a_id = f["team_h"], f["team_a"]
                    next_fixtures.append({
                        "home_team": h_id,
                        "away_team": a_id,
                        "home_team_short": teams_map.get(h_id, {}).get("short_name", ""),
                        "away_team_short": teams_map.get(a_id, {}).get("short_name", ""),
                        "home_difficulty": f.get("team_h_difficulty", 3),
                        "away_difficulty": f.get("team_a_difficulty", 3),
                        "kickoff_time": f.get("kickoff_time"),
                    })
        except requests.RequestException:
            pass

    return {
        "current_gameweek": gw,
        "next_gameweek": next_gameweek,
        "deadline_time": deadline_time,
        "teams": {tid: info for tid, info in teams_map.items()},
        "fixtures": next_fixtures,
    }


class AnalyzeSquadRequest(BaseModel):
    squad: list[int]
    itb: float = 0.0
    free_transfers: int = 1
    chips_available: list[str] = []


@app.post("/analyze-squad")
def analyze_squad(req: AnalyzeSquadRequest) -> dict:
    if len(req.squad) != 15:
        raise HTTPException(status_code=422, detail=f"Squad must have exactly 15 players, got {len(req.squad)}.")

    events = engine.data_service.get_events()
    next_ev = next((e for e in events if e.get("is_next")), None)
    gw = next_ev["id"] if next_ev else (engine.data_service.get_current_gameweek() or 1) + 1

    xi_result = engine.optimize_starting_xi(req.squad)
    if "error" in xi_result:
        raise HTTPException(status_code=422, detail=xi_result["error"])

    xi_ids = xi_result["xi_ids"]
    bench_ids = xi_result["bench_ids"]

    context = {
        "current_gameweek": gw,
        "bank_money": req.itb,
        "free_transfers": req.free_transfers,
        "chips_available": req.chips_available,
        "starting_xi": xi_ids,
        "bench": bench_ids,
    }

    result = engine.optimize_team(context)
    result["current_gameweek"] = gw
    result["formation"] = xi_result.get("formation", "4-4-2")
    return result


@app.get("/players")
def get_players() -> list[dict]:
    players_df = engine.data_service.get_players()
    if players_df is None:
        raise HTTPException(status_code=503, detail="Player data not yet available. Retry shortly.")

    cols = [
        "player_id", "name", "team", "team_short", "position", "price",
        "code", "photo", "total_points", "form",
        "status", "chance_of_playing_next_round", "news",
        "minutes", "goals_scored", "assists", "cost_change_event",
    ]
    available_cols = [c for c in cols if c in players_df.columns]
    return players_df[available_cols].to_dict(orient="records")


@app.post("/predict-team")
def predict_team(request: TeamRequest) -> dict:
    if request.chip not in VALID_CHIPS:
        return {"error": f"Invalid chip '{request.chip}'. Valid options: {sorted(c for c in VALID_CHIPS if c)}."}

    overlap = set(request.starting_xi) & set(request.bench)
    if overlap:
        return {"error": f"Players cannot appear in both starting XI and bench: {sorted(overlap)}."}

    xi_df = _lookup_players(request.starting_xi)
    bench_df = _lookup_players(request.bench)
    squad_df = pd.concat([xi_df, bench_df], ignore_index=True)

    error = validate_squad(squad_df, xi_df)
    if error:
        return {"error": error}

    missing_features = [f for f in FEATURES if squad_df[f].isna().any()]
    if missing_features:
        raise HTTPException(
            status_code=422,
            detail=f"Missing feature data: {missing_features}",
        )

    if model is None:
        raise HTTPException(status_code=503, detail="Model not trained yet. Run train_model.py first.")
    squad_df["predicted_points"] = model.predict(squad_df[FEATURES]).round(2)
    xi_df = squad_df[squad_df["player_id"].isin(request.starting_xi)].copy()
    bench_df = squad_df[squad_df["player_id"].isin(request.bench)].copy()

    captain_row = xi_df.loc[xi_df["predicted_points"].idxmax()]
    captain_pts = float(captain_row["predicted_points"])

    expected_points = apply_chip(xi_df, bench_df, request.chip, captain_pts)

    player_predictions = (
        squad_df[["player_id", "name", "position", "team", "price", "predicted_points"]]
        .assign(role=lambda df: df["player_id"].apply(
            lambda pid: "bench" if pid in request.bench else "starting"
        ))
        .sort_values("predicted_points", ascending=False)
        .to_dict(orient="records")
    )

    return {
        "expected_points": expected_points,
        "recommended_captain": captain_row["name"],
        "chip_used": request.chip,
        "player_predictions": player_predictions,
    }


class AutoSelectRequest(BaseModel):
    squad: list[int]


@app.post("/auto-select-xi")
def auto_select_xi(req: AutoSelectRequest) -> dict:
    return engine.optimize_starting_xi(req.squad)


class OptimizeRequest(BaseModel):
    current_gameweek: int
    bank_money: float
    free_transfers: int
    chips_available: list[str]
    starting_xi: list[int]
    bench: list[int]


@app.post("/optimize-team")
def optimize_team(req: OptimizeRequest) -> dict:
    context = {
        "current_gameweek": req.current_gameweek,
        "bank_money": req.bank_money,
        "free_transfers": req.free_transfers,
        "chips_available": req.chips_available,
        "starting_xi": req.starting_xi,
        "bench": req.bench,
    }
    return engine.optimize_team(context)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("api:app", host="0.0.0.0", port=8000, reload=True)
