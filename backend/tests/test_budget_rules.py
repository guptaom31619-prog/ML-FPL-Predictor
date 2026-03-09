"""Tests for FPL squad budget validation."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

from validation import validate_squad

XI_POSITIONS = ["GK"] + ["DEF"] * 4 + ["MID"] * 4 + ["FWD"] * 2
BENCH_POSITIONS = ["GK"] + ["DEF"] + ["MID"] + ["FWD"]


def _make_squad(total_budget: float) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Build a valid 15-player squad whose prices sum to exactly *total_budget*.
    XI comes first (1 GK), bench after. Last player absorbs the price remainder.
    """
    all_positions = XI_POSITIONS + BENCH_POSITIONS
    base_price = 5.0
    n = len(all_positions)
    last_price = round(total_budget - base_price * (n - 1), 1)

    rows = []
    for i, pos in enumerate(all_positions):
        rows.append({
            "player_id": i + 1,
            "name": f"Player_{i + 1}",
            "position": pos,
            "team": i % 20 + 1,
            "price": base_price if i < n - 1 else last_price,
        })

    squad = pd.DataFrame(rows)
    xi = squad.iloc[:11]
    return squad, xi


def test_under_budget_is_valid():
    squad, xi = _make_squad(99.5)
    assert squad["price"].sum() == 99.5
    assert validate_squad(squad, xi) is None


def test_exactly_100_is_valid():
    squad, xi = _make_squad(100.0)
    assert squad["price"].sum() == 100.0
    assert validate_squad(squad, xi) is None


def test_over_budget_rejected():
    squad, xi = _make_squad(101.0)
    assert squad["price"].sum() == 101.0
    error = validate_squad(squad, xi)
    assert error is not None
    assert "100" in error
    assert "101" in error


def test_way_over_budget_rejected():
    squad, xi = _make_squad(120.0)
    error = validate_squad(squad, xi)
    assert error is not None
    assert "exceeds" in error.lower() or "100" in error
