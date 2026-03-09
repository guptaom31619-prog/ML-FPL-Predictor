"""Tests for FPL max-3-per-club squad constraint."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

from validation import validate_squad

XI_POSITIONS = ["GK"] + ["DEF"] * 4 + ["MID"] * 4 + ["FWD"] * 2
BENCH_POSITIONS = ["GK", "DEF", "MID", "FWD"]


def _make_squad(team_ids: list[int]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Build a 15-player squad with the given per-player team assignments."""
    all_positions = XI_POSITIONS + BENCH_POSITIONS
    rows = []
    for i, (pos, team) in enumerate(zip(all_positions, team_ids)):
        rows.append({
            "player_id": i + 1,
            "name": f"Player_{i + 1}",
            "position": pos,
            "team": team,
            "price": 6.0,
        })
    squad = pd.DataFrame(rows)
    xi = squad.iloc[:11]
    return squad, xi


def test_three_from_same_team_is_valid():
    teams = [1, 1, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13]
    squad, xi = _make_squad(teams)
    assert validate_squad(squad, xi) is None


def test_four_from_same_team_rejected():
    teams = [1, 1, 1, 1, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13]
    squad, xi = _make_squad(teams)
    error = validate_squad(squad, xi)
    assert error is not None
    assert "3 players" in error.lower() or "club" in error.lower()


def test_four_from_same_team_on_bench_rejected():
    teams = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 12, 12, 12]
    squad, xi = _make_squad(teams)
    error = validate_squad(squad, xi)
    assert error is not None


def test_multiple_teams_over_limit_rejected():
    teams = [1, 1, 1, 1, 2, 2, 2, 2, 3, 4, 5, 6, 7, 8, 9]
    squad, xi = _make_squad(teams)
    error = validate_squad(squad, xi)
    assert error is not None
