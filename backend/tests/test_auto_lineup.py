"""Tests for automatic starting XI selection (optimize_starting_xi)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import re
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest

from decision_engine import FPLDecisionEngine

# 15-player squad with controlled adjusted_points so we can verify selection.
# Convention: higher ID → higher predicted points within a position.
SQUAD = [
    {"player_id": 1,  "name": "GK_A",  "position": "GK",  "team": 1,  "price": 5.0, "adjusted_points": 4.0,  "predicted_points": 4.0,  "confidence": 0.7, "minutes": 90, "status": "a", "games_in_next_gw": 1, "fixture_difficulty": 3, "chance_of_playing_next_round": 100},
    {"player_id": 2,  "name": "GK_B",  "position": "GK",  "team": 2,  "price": 4.5, "adjusted_points": 3.0,  "predicted_points": 3.0,  "confidence": 0.6, "minutes": 90, "status": "a", "games_in_next_gw": 1, "fixture_difficulty": 3, "chance_of_playing_next_round": 100},

    {"player_id": 3,  "name": "DEF_A", "position": "DEF", "team": 3,  "price": 6.0, "adjusted_points": 7.0,  "predicted_points": 7.0,  "confidence": 0.8, "minutes": 90, "status": "a", "games_in_next_gw": 1, "fixture_difficulty": 2, "chance_of_playing_next_round": 100},
    {"player_id": 4,  "name": "DEF_B", "position": "DEF", "team": 4,  "price": 5.5, "adjusted_points": 6.5,  "predicted_points": 6.5,  "confidence": 0.8, "minutes": 90, "status": "a", "games_in_next_gw": 1, "fixture_difficulty": 3, "chance_of_playing_next_round": 100},
    {"player_id": 5,  "name": "DEF_C", "position": "DEF", "team": 5,  "price": 5.0, "adjusted_points": 5.0,  "predicted_points": 5.0,  "confidence": 0.7, "minutes": 85, "status": "a", "games_in_next_gw": 1, "fixture_difficulty": 3, "chance_of_playing_next_round": 100},
    {"player_id": 6,  "name": "DEF_D", "position": "DEF", "team": 6,  "price": 4.5, "adjusted_points": 4.0,  "predicted_points": 4.0,  "confidence": 0.6, "minutes": 80, "status": "a", "games_in_next_gw": 1, "fixture_difficulty": 4, "chance_of_playing_next_round": 100},
    {"player_id": 7,  "name": "DEF_E", "position": "DEF", "team": 7,  "price": 4.0, "adjusted_points": 2.0,  "predicted_points": 2.0,  "confidence": 0.5, "minutes": 60, "status": "a", "games_in_next_gw": 1, "fixture_difficulty": 4, "chance_of_playing_next_round": 100},

    {"player_id": 8,  "name": "MID_A", "position": "MID", "team": 8,  "price": 8.0, "adjusted_points": 9.0,  "predicted_points": 9.0,  "confidence": 0.9, "minutes": 90, "status": "a", "games_in_next_gw": 1, "fixture_difficulty": 2, "chance_of_playing_next_round": 100},
    {"player_id": 9,  "name": "MID_B", "position": "MID", "team": 9,  "price": 7.0, "adjusted_points": 8.0,  "predicted_points": 8.0,  "confidence": 0.8, "minutes": 90, "status": "a", "games_in_next_gw": 1, "fixture_difficulty": 3, "chance_of_playing_next_round": 100},
    {"player_id": 10, "name": "MID_C", "position": "MID", "team": 10, "price": 6.0, "adjusted_points": 6.0,  "predicted_points": 6.0,  "confidence": 0.7, "minutes": 85, "status": "a", "games_in_next_gw": 1, "fixture_difficulty": 3, "chance_of_playing_next_round": 100},
    {"player_id": 11, "name": "MID_D", "position": "MID", "team": 11, "price": 5.5, "adjusted_points": 5.0,  "predicted_points": 5.0,  "confidence": 0.6, "minutes": 80, "status": "a", "games_in_next_gw": 1, "fixture_difficulty": 3, "chance_of_playing_next_round": 100},
    {"player_id": 12, "name": "MID_E", "position": "MID", "team": 12, "price": 5.0, "adjusted_points": 3.0,  "predicted_points": 3.0,  "confidence": 0.5, "minutes": 70, "status": "a", "games_in_next_gw": 1, "fixture_difficulty": 4, "chance_of_playing_next_round": 100},

    {"player_id": 13, "name": "FWD_A", "position": "FWD", "team": 13, "price": 9.0, "adjusted_points": 10.0, "predicted_points": 10.0, "confidence": 0.9, "minutes": 90, "status": "a", "games_in_next_gw": 1, "fixture_difficulty": 2, "chance_of_playing_next_round": 100},
    {"player_id": 14, "name": "FWD_B", "position": "FWD", "team": 14, "price": 7.0, "adjusted_points": 7.5,  "predicted_points": 7.5,  "confidence": 0.8, "minutes": 90, "status": "a", "games_in_next_gw": 1, "fixture_difficulty": 3, "chance_of_playing_next_round": 100},
    {"player_id": 15, "name": "FWD_C", "position": "FWD", "team": 15, "price": 6.0, "adjusted_points": 3.5,  "predicted_points": 3.5,  "confidence": 0.5, "minutes": 70, "status": "a", "games_in_next_gw": 1, "fixture_difficulty": 4, "chance_of_playing_next_round": 100},
]

SQUAD_DF = pd.DataFrame(SQUAD)
SQUAD_IDS = [p["player_id"] for p in SQUAD]


def _make_engine() -> FPLDecisionEngine:
    """Return an engine with mocked internals so no live data is needed."""
    engine = object.__new__(FPLDecisionEngine)
    engine.data_service = MagicMock()
    engine.model = MagicMock()
    engine.simulator = MagicMock()
    return engine


def _run_optimizer() -> dict:
    engine = _make_engine()
    with patch.object(
        FPLDecisionEngine, "_enrich_predictions", return_value=SQUAD_DF.copy()
    ), patch.object(
        FPLDecisionEngine, "_lookup", return_value=SQUAD_DF.copy()
    ):
        return engine.optimize_starting_xi(SQUAD_IDS)


@pytest.fixture(scope="module")
def result():
    return _run_optimizer()


# ── XI size and bench size ────────────────────────────────────────────────────

def test_xi_has_eleven(result):
    assert len(result["starting_xi"]) == 11


def test_bench_has_four(result):
    assert len(result["bench"]) == 4


# ── Formation is valid ────────────────────────────────────────────────────────

def test_formation_format(result):
    assert re.match(r"^\d-\d-\d$", result["formation"])


def test_formation_sums_to_ten(result):
    parts = [int(x) for x in result["formation"].split("-")]
    assert sum(parts) == 10  # 10 outfield + 1 GK = 11


def test_exactly_one_gk_in_xi(result):
    gks = [p for p in result["starting_xi"] if p["position"] == "GK"]
    assert len(gks) == 1


def test_def_between_3_and_5(result):
    defs = [p for p in result["starting_xi"] if p["position"] == "DEF"]
    assert 3 <= len(defs) <= 5


def test_mid_between_3_and_5(result):
    mids = [p for p in result["starting_xi"] if p["position"] == "MID"]
    assert 3 <= len(mids) <= 5


def test_fwd_between_1_and_3(result):
    fwds = [p for p in result["starting_xi"] if p["position"] == "FWD"]
    assert 1 <= len(fwds) <= 3


# ── Best players selected ────────────────────────────────────────────────────

def test_best_gk_selected(result):
    xi_ids = result["xi_ids"]
    assert 1 in xi_ids  # GK_A (4.0) over GK_B (3.0)


def test_best_fwd_selected(result):
    xi_ids = result["xi_ids"]
    assert 13 in xi_ids  # FWD_A (10.0)


def test_best_mid_selected(result):
    xi_ids = result["xi_ids"]
    assert 8 in xi_ids   # MID_A (9.0)


def test_weakest_players_on_bench(result):
    xi_adj = sum(p["adjusted_points"] for p in result["starting_xi"])
    bench_adj = sum(p["adjusted_points"] for p in result["bench"])
    assert xi_adj > bench_adj


def test_lowest_def_benched(result):
    bench_ids = set(result["bench_ids"])
    assert 7 in bench_ids  # DEF_E (2.0) is the weakest DEF


def test_no_duplicate_ids(result):
    all_ids = result["xi_ids"] + result["bench_ids"]
    assert len(all_ids) == len(set(all_ids)) == 15


# ── Bench ordered by adjusted_points desc ────────────────────────────────────

def test_bench_sorted_descending(result):
    pts = [p["adjusted_points"] for p in result["bench"]]
    assert pts == sorted(pts, reverse=True)
