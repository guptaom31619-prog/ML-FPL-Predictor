import logging
from pathlib import Path

import joblib
import pandas as pd

from live_data_service import LiveDataService
from monte_carlo import MonteCarloSimulator

FEATURES = [
    "price", "minutes_rolling", "goals_rolling", "assists_rolling",
    "clean_sheets_rolling", "saves_rolling",
    "form", "influence", "creativity", "threat", "ict_index",
    "points_per_minute", "goal_involvement",
    "defensive_contributions_rolling",
    "fixture_difficulty", "is_home",
]

ROLL_THRESHOLD = 2.0
HIT_THRESHOLD = 4.0
MAX_FREE_TRANSFERS = 5
BENCH_BOOST_THRESHOLD = 16.0
TRIPLE_CAPTAIN_THRESHOLD = 20.0
FREE_HIT_BLANK_THRESHOLD = 3
ROTATION_MINUTES_CUTOFF = 60

logger = logging.getLogger(__name__)


def evaluate_chip(
    *,
    blank_count: int,
    dgw_detected: bool,
    bench_total: float,
    captain_adjusted: float,
    captain_name: str,
    available: set[str],
) -> dict:
    """
    Pure-function chip recommendation.

    Priority: Free Hit → Triple Captain → Bench Boost → None.
    Each chip is only recommended when it is still in *available*.
    """
    if blank_count >= FREE_HIT_BLANK_THRESHOLD and "free_hit" in available:
        return {
            "recommended_chip": "free_hit",
            "reason": f"{blank_count} squad players have a blank GW. Free Hit maximises your score.",
        }

    if captain_adjusted > TRIPLE_CAPTAIN_THRESHOLD and "triple_captain" in available:
        return {
            "recommended_chip": "triple_captain",
            "reason": (
                f"{captain_name} has an adjusted score of {captain_adjusted:.1f} pts "
                f"(exceeds {TRIPLE_CAPTAIN_THRESHOLD}-pt threshold)."
            ),
        }

    if bench_total > BENCH_BOOST_THRESHOLD and dgw_detected and "bench_boost" in available:
        return {
            "recommended_chip": "bench_boost",
            "reason": (
                f"DGW detected. Bench adjusted total ({bench_total:.1f} pts) "
                f"exceeds {BENCH_BOOST_THRESHOLD}-pt threshold."
            ),
        }

    return {"recommended_chip": None, "reason": "No chip recommended this gameweek."}


class FPLDecisionEngine:
    def __init__(self, model_path: str = "model.pkl") -> None:
        self.data_service = LiveDataService()
        self.data_service.start_auto_refresh()
        self._model_path = model_path
        self.model = joblib.load(model_path) if Path(model_path).exists() else None
        self.simulator = MonteCarloSimulator(num_simulations=1000)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @property
    def players(self) -> pd.DataFrame:
        """Always return the latest cached live data."""
        df = self.data_service.get_players()
        if df is None:
            raise RuntimeError("LiveDataService has not fetched player data yet.")
        return df

    def _prepare_for_model(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Derive model features from live API data.

        The model was trained on **per-game rolling averages**.  The live API
        provides season totals, so we divide every cumulative stat by the
        number of gameweeks played to approximate the rolling window used
        during training.
        """
        import numpy as np

        out = df.copy()
        gw = max(self.data_service.get_current_gameweek() or 1, 1)

        def _col(name: str) -> pd.Series:
            if name in out.columns:
                return pd.to_numeric(out[name], errors="coerce").fillna(0)
            return pd.Series(0.0, index=out.index)

        minutes  = _col("minutes")
        goals    = _col("goals_scored")
        assists  = _col("assists")
        total    = _col("total_points")
        clean    = _col("clean_sheets")
        saves    = _col("saves")
        tackles  = _col("tackles")
        cbi      = _col("clearances_blocks_interceptions")

        out["minutes_rolling"]    = (minutes / gw).round(2)
        out["goals_rolling"]      = (goals / gw).round(4)
        out["assists_rolling"]    = (assists / gw).round(4)
        out["clean_sheets_rolling"] = (clean / gw).round(4)
        out["saves_rolling"]      = (saves / gw).round(2)
        out["points_per_minute"]  = (total / minutes.replace(0, np.nan)).fillna(0.0)
        out["goal_involvement"]   = ((goals + assists) / gw).round(4)
        out["defensive_contributions_rolling"] = ((tackles + cbi) / gw).round(2)

        out["influence"]  = (_col("influence") / gw).round(2)
        out["creativity"] = (_col("creativity") / gw).round(2)
        out["threat"]     = (_col("threat") / gw).round(2)
        out["ict_index"]  = (_col("ict_index") / gw).round(2)

        out["form"] = pd.to_numeric(out.get("form", 0), errors="coerce").fillna(0)

        fixtures = self.data_service.get_fixtures() or {}
        next_gw = (self.data_service.get_current_gameweek() or 1) + 1

        def _team_fixture(team_id):
            team_fix = fixtures.get(team_id, [])
            gw_fix = [f for f in team_fix if f.get("gameweek") == next_gw]
            if not gw_fix:
                gw_fix = [f for f in team_fix if f.get("gameweek", 0) >= next_gw]
            return gw_fix

        fdr_vals, home_vals, game_count_vals = [], [], []
        for _, row in out.iterrows():
            team_id = row.get("team")
            gw_fix = _team_fixture(team_id)
            if gw_fix:
                avg_diff = sum(f.get("difficulty", 3) for f in gw_fix) / len(gw_fix)
                is_h = 1 if any(f.get("is_home", False) for f in gw_fix) else 0
                fdr_vals.append(round(avg_diff, 1))
                home_vals.append(is_h)
                game_count_vals.append(len(gw_fix))
            else:
                fdr_vals.append(3.0)
                home_vals.append(0)
                game_count_vals.append(1)

        out["fixture_difficulty"] = fdr_vals
        out["is_home"] = home_vals
        out["games_in_next_gw"] = game_count_vals

        for col in FEATURES:
            out[col] = pd.to_numeric(out[col], errors="coerce").fillna(0).astype(np.float64)
        return out

    def _lookup(self, ids: list[int]) -> pd.DataFrame:
        df = self.players[self.players["player_id"].isin(ids)].copy()
        return self._prepare_for_model(df)

    # ------------------------------------------------------------------
    # Prediction layer
    # ------------------------------------------------------------------

    def predict_player_points(self, player_df: pd.DataFrame) -> pd.DataFrame:
        """Attach raw model predictions to a DataFrame, floored at 0."""
        if self.model is None:
            if Path(self._model_path).exists():
                self.model = joblib.load(self._model_path)
            else:
                raise RuntimeError("Model not trained yet. Run train_model.py first.")
        df = player_df.copy()
        raw = self.model.predict(df[FEATURES])
        df["predicted_points"] = raw.clip(min=0).round(2)
        return df

    def adjust_prediction(self, row: pd.Series) -> float:
        """
        Scale raw prediction by fixture context and player availability:
        - Multiply by games_in_next_gw (DGW doubles expected output)
        - Ease-up for easy fixtures (difficulty ≤ 2) or penalise hard ones (≥ 4)
        - Penalise injured / suspended / unavailable players
        - Penalise players with low chance of playing
        """
        adjusted = float(row["predicted_points"]) * int(row["games_in_next_gw"])

        difficulty = int(row["fixture_difficulty"]) if row["fixture_difficulty"] >= 0 else 3
        if difficulty <= 2:
            adjusted *= 1.1
        elif difficulty >= 4:
            adjusted *= 0.9

        status = str(row.get("status", "a"))
        if status != "a":
            adjusted *= 0.5

        chance = row.get("chance_of_playing_next_round", 100)
        try:
            chance = float(chance)
        except (TypeError, ValueError):
            chance = 100.0
        if chance < 75:
            adjusted *= 0.7

        return round(adjusted, 2)

    def apply_rotation_penalty(self, row: pd.Series) -> float:
        """Penalise players with low minutes — likely rotation risks."""
        pts = float(row["predicted_points"])
        if float(row["minutes"]) < ROTATION_MINUTES_CUTOFF:
            pts *= 0.7
        return round(pts, 2)

    def calculate_prediction_confidence(self, row: pd.Series) -> float:
        """
        Heuristic confidence score (0–1) for a player prediction.

        Rewards consistent starters with good form in easy/normal fixtures.
        Penalises rotation risks and tough fixtures.
        """
        confidence = 0.5
        minutes = float(row.get("minutes", 0))
        form = float(row.get("form", 0))
        games = int(row.get("games_in_next_gw", 0))
        difficulty = float(row.get("fixture_difficulty", 3))

        if minutes > 70:
            confidence += 0.2
        elif minutes < 40:
            confidence -= 0.2

        if form > 5:
            confidence += 0.1

        if games >= 1:
            confidence += 0.1

        if difficulty >= 4:
            confidence -= 0.1

        return round(max(0.0, min(1.0, confidence)), 2)

    def _enrich_predictions(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add predicted, adjusted, rotation-penalised, and confidence columns."""
        df = self.predict_player_points(df)
        df["adjusted_points"]   = df.apply(self.adjust_prediction, axis=1)
        df["rotation_adjusted"] = df.apply(self.apply_rotation_penalty, axis=1)
        df["confidence"]        = df.apply(self.calculate_prediction_confidence, axis=1)
        return df

    # ------------------------------------------------------------------
    # Formation optimizer
    # ------------------------------------------------------------------

    def optimize_starting_xi(self, squad_ids: list[int]) -> dict:
        """
        Auto-select the optimal starting XI from a 15-player squad.

        Greedy algorithm:
          1. Lock in the best GK.
          2. Fill remaining 10 slots by descending adjusted_points while
             respecting FPL position constraints (3-5 DEF, 3-5 MID, 1-3 FWD).
          3. Remaining 4 players form the bench, ordered by adjusted_points.
        """
        squad = self._enrich_predictions(self._lookup(squad_ids))

        if squad.empty:
            return {"error": "No matching players found for the provided squad IDs."}

        if len(squad) != 15:
            return {"error": f"Squad must contain exactly 15 players, got {len(squad)}."}

        # Position limits: (min, max) for XI
        MIN = {"GK": 1, "DEF": 3, "MID": 3, "FWD": 1}
        MAX = {"GK": 1, "DEF": 5, "MID": 5, "FWD": 3}

        by_pos = {pos: squad[squad["position"] == pos]
                       .sort_values("adjusted_points", ascending=False)
                  for pos in ["GK", "DEF", "MID", "FWD"]}

        selected_ids: set[int] = set()
        counts = {pos: 0 for pos in MIN}

        # ── Phase 1: lock in minimums ───────────────────────────────────
        for pos in ["GK", "DEF", "MID", "FWD"]:
            candidates = by_pos[pos]
            for _, row in candidates.iterrows():
                if counts[pos] >= MIN[pos]:
                    break
                selected_ids.add(int(row["player_id"]))
                counts[pos] += 1

        # ── Phase 2: fill remaining slots greedily ──────────────────────
        remaining_slots = 11 - len(selected_ids)
        unselected = (
            squad[~squad["player_id"].isin(selected_ids)]
            .sort_values("adjusted_points", ascending=False)
        )

        for _, row in unselected.iterrows():
            if remaining_slots == 0:
                break
            pos = row["position"]
            if counts[pos] < MAX[pos]:
                selected_ids.add(int(row["player_id"]))
                counts[pos] += 1
                remaining_slots -= 1

        # ── Build output DataFrames ──────────────────────────────────────
        xi_df    = squad[squad["player_id"].isin(selected_ids)]
        bench_df = squad[~squad["player_id"].isin(selected_ids)]

        cols = ["player_id", "name", "position", "team", "price",
                "predicted_points", "adjusted_points", "confidence"]

        xi_records = (
            xi_df.sort_values("adjusted_points", ascending=False)[cols]
            .to_dict(orient="records")
        )
        bench_records = (
            bench_df.sort_values("adjusted_points", ascending=False)[cols]
            .to_dict(orient="records")
        )

        return {
            "starting_xi":  xi_records,
            "bench":        bench_records,
            "bench_order":  bench_records,   # alias kept for API consistency
            "formation":    f"{counts['DEF']}-{counts['MID']}-{counts['FWD']}",
            "xi_ids":       [p["player_id"] for p in xi_records],
            "bench_ids":    [p["player_id"] for p in bench_records],
        }

    # ------------------------------------------------------------------
    # Captain & bench
    # ------------------------------------------------------------------

    def rank_captains(self, starting_xi_ids: list[int]) -> list[dict]:
        """
        Return top-5 captain candidates from the starting XI,
        ranked by fixture-adjusted predicted points.
        """
        xi = self._enrich_predictions(self._lookup(starting_xi_ids))

        if xi.empty:
            return [{"error": "No matching players found for the provided XI IDs."}]

        top5 = (
            xi.sort_values("adjusted_points", ascending=False)
            .head(5)[["player_id", "name", "position", "team",
                       "predicted_points", "games_in_next_gw",
                       "fixture_difficulty", "adjusted_points", "confidence"]]
            .to_dict(orient="records")
        )
        return top5

    def optimize_bench(self, bench_ids: list[int]) -> dict:
        """Return bench ordered highest → lowest adjusted points."""
        bench = self._enrich_predictions(self._lookup(bench_ids))

        if bench.empty:
            return {"error": "No matching bench players found."}

        ordered = (
            bench.sort_values("adjusted_points", ascending=False)[
                ["player_id", "name", "position", "team",
                 "predicted_points", "adjusted_points", "confidence"]
            ]
            .to_dict(orient="records")
        )
        return {
            "bench_order": ordered,
            "total_bench_points": round(float(bench["predicted_points"].sum()), 2),
            "total_adjusted_points": round(float(bench["adjusted_points"].sum()), 2),
        }

    # ------------------------------------------------------------------
    # Transfer logic
    # ------------------------------------------------------------------

    def simulate_single_transfer(
        self, squad_ids: list[int], bank: float = 0.0
    ) -> dict:
        """
        Evaluate every possible single transfer within budget.
        Returns the swap with the highest adjusted point gain.
        """
        squad = self._enrich_predictions(self._lookup(squad_ids))
        if squad.empty:
            return {"error": "No matching squad players found."}

        pool = self._enrich_predictions(
            self._prepare_for_model(
                self.players[~self.players["player_id"].isin(squad_ids)].copy()
            )
        )

        best: dict = {}

        for _, out_player in squad.iterrows():
            budget = round(float(out_player["price"]) + bank, 1)
            candidates = pool[
                (pool["position"] == out_player["position"]) &
                (pool["price"] <= budget)
            ]
            if candidates.empty:
                continue

            in_player = candidates.loc[candidates["adjusted_points"].idxmax()]
            gain = round(
                float(in_player["adjusted_points"]) - float(out_player["adjusted_points"]),
                2,
            )

            if not best or gain > best["predicted_gain"]:
                best = {
                    "transfer_out": out_player["name"],
                    "transfer_out_id": int(out_player["player_id"]),
                    "transfer_out_price": float(out_player["price"]),
                    "transfer_out_points": float(out_player["adjusted_points"]),
                    "transfer_in": in_player["name"],
                    "transfer_in_id": int(in_player["player_id"]),
                    "transfer_in_price": float(in_player["price"]),
                    "transfer_in_points": float(in_player["adjusted_points"]),
                    "predicted_gain": gain,
                }

        return best or {"error": "No affordable transfer found within budget."}

    def transfer_decision(self, best_gain: float, free_transfers: int) -> dict:
        """
        Decide whether to roll, use a free transfer, or take a hit.
        Priority: roll if gain is low → use free transfer → take hit.
        free_transfers is capped at MAX_FREE_TRANSFERS (FPL rule).
        """
        free_transfers = min(free_transfers, MAX_FREE_TRANSFERS)
        if best_gain < ROLL_THRESHOLD:
            return {
                "decision": "ROLL_TRANSFER",
                "reason": f"Best gain ({best_gain:.1f} pts) is below {ROLL_THRESHOLD}-pt threshold. Bank the transfer.",
            }
        if free_transfers > 0:
            return {
                "decision": "MAKE_TRANSFER",
                "reason": f"Gain of {best_gain:.1f} pts warrants using a free transfer.",
            }
        if best_gain > HIT_THRESHOLD:
            return {
                "decision": "TAKE_HIT",
                "reason": f"Gain ({best_gain:.1f} pts) exceeds the -4pt hit cost. Take the hit.",
            }
        return {
            "decision": "ROLL_TRANSFER",
            "reason": f"Gain ({best_gain:.1f} pts) is not worth a -4pt hit with no free transfers.",
        }

    # ------------------------------------------------------------------
    # Chip recommendation
    # ------------------------------------------------------------------

    def recommend_chip(self, context: dict) -> dict:
        """
        Recommend the best chip given squad context and available chips.
        Delegates to the pure ``evaluate_chip`` helper after computing stats.
        """
        xi_ids = context["starting_xi_ids"]
        bench_ids = context["bench_ids"]
        available = set(context.get("chips_available", []))

        xi = self._enrich_predictions(self._lookup(xi_ids))
        bench = self._enrich_predictions(self._lookup(bench_ids))
        squad = pd.concat([xi, bench], ignore_index=True)

        blank_count = int((squad["games_in_next_gw"] == 0).sum())
        dgw_detected = bool((squad["games_in_next_gw"] >= 2).any())
        bench_total = float(bench["adjusted_points"].sum())

        if not xi.empty:
            captain_row = xi.loc[xi["adjusted_points"].idxmax()]
            captain_adjusted = float(captain_row["adjusted_points"])
            captain_name = str(captain_row["name"])
        else:
            captain_adjusted, captain_name = 0.0, "Unknown"

        return evaluate_chip(
            blank_count=blank_count,
            dgw_detected=dgw_detected,
            bench_total=bench_total,
            captain_adjusted=captain_adjusted,
            captain_name=captain_name,
            available=available,
        )

    # ------------------------------------------------------------------
    # Wildcard / Free Hit squad builder
    # ------------------------------------------------------------------

    SQUAD_STRUCTURE = {"GK": 2, "DEF": 5, "MID": 5, "FWD": 3}
    MAX_PER_TEAM = 3

    def build_wildcard_squad(self, budget: float) -> dict:
        """
        Build the best possible 15-player squad from ALL available players
        within the given budget, respecting FPL squad rules.

        Two-pass approach:
        1. Reserve minimum budget for each unfilled position slot.
        2. Greedily pick the best player affordable after the reserve.
        """
        all_df = self._enrich_predictions(self._prepare_for_model(self.players.copy()))
        all_df = all_df[all_df["price"] > 0].copy()

        min_price = {}
        for pos in self.SQUAD_STRUCTURE:
            prices = all_df.loc[all_df["position"] == pos, "price"].sort_values()
            min_price[pos] = list(prices.values[: self.SQUAD_STRUCTURE[pos]])

        remaining_budget = budget
        team_count: dict[int, int] = {}
        picked_ids: set[int] = set()
        squad: list[dict] = []
        slots_left = dict(self.SQUAD_STRUCTURE)

        for _ in range(15):
            reserve = 0.0
            for pos, needed in slots_left.items():
                mins = min_price.get(pos, [])
                reserve += sum(mins[:needed])

            best_pick = None
            best_score = -1.0
            for pos, needed in slots_left.items():
                if needed <= 0:
                    continue
                pos_reserve = reserve - sum(min_price.get(pos, [])[:needed])
                if needed > 1:
                    pos_reserve += sum(min_price.get(pos, [])[:needed - 1])
                affordable = remaining_budget - pos_reserve

                pool = all_df[
                    (all_df["position"] == pos)
                    & (~all_df["player_id"].isin(picked_ids))
                    & (all_df["price"] <= affordable + 0.01)
                ]
                for _, row in pool.sort_values("adjusted_points", ascending=False).head(20).iterrows():
                    team = int(row["team"])
                    if team_count.get(team, 0) >= self.MAX_PER_TEAM:
                        continue
                    score = float(row["adjusted_points"])
                    if score > best_score:
                        best_score = score
                        best_pick = (pos, row)
                    break

            if best_pick is None:
                break

            pos, row = best_pick
            pid = int(row["player_id"])
            team = int(row["team"])
            squad.append(row.to_dict())
            picked_ids.add(pid)
            team_count[team] = team_count.get(team, 0) + 1
            remaining_budget -= float(row["price"])
            slots_left[pos] -= 1
            old_mins = min_price.get(pos, [])
            min_price[pos] = [m for m in old_mins if m <= float(row["price"])][: slots_left[pos]] or old_mins[: slots_left[pos]]

        if len(squad) < 15:
            return {"error": f"Could only pick {len(squad)}/15 players within £{budget}m budget."}

        squad_ids = [int(p["player_id"]) for p in squad]
        xi_result = self.optimize_starting_xi(squad_ids)
        xi_ids = xi_result.get("xi_ids", squad_ids[:11])
        bench_ids = xi_result.get("bench_ids", squad_ids[11:])

        captains = self.rank_captains(xi_ids)
        bench_result = self.optimize_bench(bench_ids)

        pred_cols = [
            "player_id", "name", "position", "team", "price",
            "predicted_points", "adjusted_points", "confidence",
            "fixture_difficulty", "games_in_next_gw", "is_home",
        ]
        squad_records = []
        for p in squad:
            rec = {k: p.get(k) for k in pred_cols if k in p}
            rec["role"] = "bench" if int(p["player_id"]) in bench_ids else "starting"
            squad_records.append(rec)
        squad_records.sort(key=lambda r: r.get("adjusted_points", 0), reverse=True)

        return {
            "squad": squad_records,
            "formation": xi_result.get("formation", "4-4-2"),
            "xi_ids": xi_ids,
            "bench_ids": bench_ids,
            "bench_order": bench_result,
            "captain": captains[0] if captains else None,
            "vice_captain": captains[1] if len(captains) >= 2 else None,
            "total_cost": round(budget - remaining_budget, 1),
            "remaining_budget": round(remaining_budget, 1),
        }

    # ------------------------------------------------------------------
    # Master orchestrator
    # ------------------------------------------------------------------

    def optimize_team(self, context: dict) -> dict:
        """
        Full strategy optimisation for the upcoming gameweek.

        Expected context keys:
            current_gameweek  int
            bank_money        float   (e.g. 1.5 for £1.5m in bank)
            free_transfers    int
            chips_available   list[str]
            starting_xi       list[int]
            bench             list[int]
        """
        xi_ids = context["starting_xi"]
        bench_ids = context["bench"]
        squad_ids = xi_ids + bench_ids
        bank = float(context.get("bank_money", 0.0))
        free_transfers = int(context.get("free_transfers", 1))

        xi = self._enrich_predictions(self._lookup(xi_ids))
        bench_df = self._enrich_predictions(self._lookup(bench_ids))
        bench_result = self.optimize_bench(bench_ids)
        top_captains = self.rank_captains(xi_ids)
        transfer = self.simulate_single_transfer(squad_ids, bank)
        transfer_action = self.transfer_decision(
            transfer.get("predicted_gain", 0.0), free_transfers
        )
        chip = self.recommend_chip({
            "starting_xi_ids": xi_ids,
            "bench_ids": bench_ids,
            "chips_available": context.get("chips_available", []),
            "current_gameweek": context.get("current_gameweek"),
        })

        xi_total = round(float(xi["adjusted_points"].sum()), 2) if not xi.empty else 0.0

        # Monte Carlo: team score distribution
        xi_players = xi[["player_id", "name", "position", "predicted_points"]].to_dict(orient="records")
        team_sim = self.simulator.simulate_team(xi_players)
        team_score_distribution = {
            "expected_points": team_sim["expected_points"],
            "median_points":   team_sim["median_points"],
            "max_points":      team_sim["max_points"],
            "min_points":      team_sim["min_points"],
            "std_dev":         team_sim["std_dev"],
            "distribution":    team_sim["distribution"],
        }

        captain_risk_profile = None
        vice_captain_risk_profile = None
        if top_captains:
            captain_sim = self.simulator.simulate_captain(top_captains[0])
            captain_risk_profile = {
                "name":              top_captains[0]["name"],
                "expected_points":   captain_sim["expected_points"],
                "probability_haul":  captain_sim["probability_haul"],
                "probability_blank": captain_sim["probability_blank"],
            }
        if len(top_captains) >= 2:
            vc_sim = self.simulator.simulate_captain(top_captains[1])
            vice_captain_risk_profile = {
                "name":              top_captains[1]["name"],
                "expected_points":   vc_sim["expected_points"],
                "probability_haul":  vc_sim["probability_haul"],
                "probability_blank": vc_sim["probability_blank"],
            }

        captain_line = ""
        if top_captains:
            captain_line = f"Captain pick: {top_captains[0]['name']} ({top_captains[0]['adjusted_points']} adj pts)."
            if len(top_captains) >= 2:
                captain_line += f" Vice-captain: {top_captains[1]['name']} ({top_captains[1]['adjusted_points']} adj pts)."

        explanations = [
            f"GW{context.get('current_gameweek', '?')} projection: {xi_total} adjusted pts from starting XI.",
            f"Monte Carlo expected: {team_score_distribution['expected_points']} pts "
            f"(±{team_score_distribution['std_dev']} std dev).",
            captain_line,
            f"Best transfer: {transfer.get('transfer_out', 'N/A')} → {transfer.get('transfer_in', 'N/A')} "
            f"(+{transfer.get('predicted_gain', 0):.1f} pts).",
            f"Transfer decision: {transfer_action['decision']} — {transfer_action['reason']}",
            f"Chip: {chip['recommended_chip'] or 'None'} — {chip['reason']}",
        ]

        wildcard_squad = None
        if chip.get("recommended_chip") in ("wildcard", "free_hit"):
            total_squad_value = float(
                pd.concat([xi, bench_df], ignore_index=True)["price"].sum()
            )
            wc_budget = total_squad_value + bank
            wc_result = self.build_wildcard_squad(wc_budget)
            if "error" not in wc_result:
                wildcard_squad = wc_result

        all_players = pd.concat([xi, bench_df], ignore_index=True)
        if "news" not in all_players.columns:
            all_players["news"] = ""

        pred_cols = [
            "player_id", "name", "position", "team", "price",
            "predicted_points", "adjusted_points", "confidence",
            "status", "chance_of_playing_next_round", "news",
            "fixture_difficulty", "games_in_next_gw", "is_home",
        ]
        available_pred_cols = [c for c in pred_cols if c in all_players.columns]
        player_predictions = (
            all_players[available_pred_cols]
            .assign(role=lambda df: df["player_id"].apply(
                lambda pid: "bench" if pid in bench_ids else "starting"
            ))
            .sort_values("adjusted_points", ascending=False)
            .to_dict(orient="records")
        )

        return {
            "team_projection": {
                "gameweek": context.get("current_gameweek"),
                "xi_adjusted_points": xi_total,
                "bank": bank,
                "free_transfers": free_transfers,
            },
            "top_captains": top_captains,
            "bench_order": bench_result,
            "transfer_plan": {
                **transfer,
                "action": transfer_action,
            },
            "chip_recommendation": chip,
            "team_score_distribution": team_score_distribution,
            "captain_risk_profile": captain_risk_profile,
            "vice_captain_risk_profile": vice_captain_risk_profile,
            "player_predictions": player_predictions,
            "wildcard_squad": wildcard_squad,
            "explanations": [e for e in explanations if e],
        }


# ---------------------------------------------------------------------------
# CLI smoke test
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import json

    engine = FPLDecisionEngine(model_path="model.pkl")

    CONTEXT = {
        "current_gameweek": 30,
        "bank_money": 0.5,
        "free_transfers": 1,
        "chips_available": ["bench_boost", "triple_captain", "free_hit"],
        "starting_xi": [101, 5, 6, 224, 47, 48, 200, 201, 97, 337, 362],
        "bench":        [138, 225, 256, 242],
    }

    SQUAD = CONTEXT["starting_xi"] + CONTEXT["bench"]

    print("=== Optimal Starting XI ===")
    xi_result = engine.optimize_starting_xi(SQUAD)
    print(f"Formation: {xi_result['formation']}")
    print("Starting XI:")
    for p in xi_result["starting_xi"]:
        print(f"  {p['name']:20s} {p['position']}  {p['adjusted_points']:6.1f} adj pts  conf:{p['confidence']:.2f}")
    print("Bench:")
    for p in xi_result["bench_order"]:
        print(f"  {p['name']:20s} {p['position']}  {p['adjusted_points']:6.1f} adj pts")

    print("\n=== Full Optimize Team ===")
    result = engine.optimize_team(CONTEXT)
    keys = ["team_projection", "chip_recommendation", "explanations"]
    print(json.dumps({k: result[k] for k in keys}, indent=2))
