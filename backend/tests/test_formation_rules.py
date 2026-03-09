"""Tests for FPL formation and squad composition constraints."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

from validation import SQUAD_POSITION_RULES, validate_squad


def _make_players(positions: list[str], start_id: int = 1) -> pd.DataFrame:
    """Build a minimal player DataFrame from a list of position strings."""
    rows = []
    for i, pos in enumerate(positions):
        rows.append({
            "player_id": start_id + i,
            "name": f"Player_{start_id + i}",
            "position": pos,
            "team": (start_id + i) % 20 + 1,
            "price": 5.0,
        })
    return pd.DataFrame(rows)


def _build_squad_and_xi(
    xi_positions: list[str],
    bench_positions: list[str] | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Create a full 15-player squad DataFrame and an XI DataFrame.
    If bench_positions is not provided, fill with sensible defaults.
    """
    if bench_positions is None:
        xi_pos_counts = pd.Series(xi_positions).value_counts().to_dict()
        bench_positions = []
        for pos, total in SQUAD_POSITION_RULES.items():
            needed = total - xi_pos_counts.get(pos, 0)
            bench_positions.extend([pos] * max(0, needed))

    all_positions = xi_positions + bench_positions
    squad = _make_players(all_positions)
    xi = squad.iloc[: len(xi_positions)]
    return squad, xi


# ── Valid formations ──────────────────────────────────────────────────────────

def test_valid_442():
    squad, xi = _build_squad_and_xi(
        ["GK", "DEF", "DEF", "DEF", "DEF", "MID", "MID", "MID", "MID", "FWD", "FWD"]
    )
    assert validate_squad(squad, xi) is None


def test_valid_352():
    squad, xi = _build_squad_and_xi(
        ["GK", "DEF", "DEF", "DEF", "MID", "MID", "MID", "MID", "MID", "FWD", "FWD"]
    )
    assert validate_squad(squad, xi) is None


def test_valid_433():
    squad, xi = _build_squad_and_xi(
        ["GK", "DEF", "DEF", "DEF", "DEF", "MID", "MID", "MID", "FWD", "FWD", "FWD"]
    )
    assert validate_squad(squad, xi) is None


def test_valid_343():
    squad, xi = _build_squad_and_xi(
        ["GK", "DEF", "DEF", "DEF", "MID", "MID", "MID", "MID", "FWD", "FWD", "FWD"]
    )
    assert validate_squad(squad, xi) is None


def test_valid_532():
    squad, xi = _build_squad_and_xi(
        ["GK", "DEF", "DEF", "DEF", "DEF", "DEF", "MID", "MID", "MID", "FWD", "FWD"]
    )
    assert validate_squad(squad, xi) is None


def test_valid_541():
    squad, xi = _build_squad_and_xi(
        ["GK", "DEF", "DEF", "DEF", "DEF", "DEF", "MID", "MID", "MID", "MID", "FWD"]
    )
    assert validate_squad(squad, xi) is None


# ── Invalid: 2 GK in starting XI ─────────────────────────────────────────────

def test_two_gk_in_xi():
    xi_positions = ["GK", "GK", "DEF", "DEF", "DEF", "MID", "MID", "MID", "MID", "FWD", "FWD"]
    bench_positions = ["DEF", "DEF", "MID", "FWD"]
    squad = _make_players(xi_positions + bench_positions)
    xi = squad.iloc[:11]
    error = validate_squad(squad, xi)
    assert error is not None
    assert "GK" in error


# ── Invalid: 6 DEF in starting XI ────────────────────────────────────────────

def test_six_def_in_xi():
    xi_positions = ["GK", "DEF", "DEF", "DEF", "DEF", "DEF", "DEF", "MID", "MID", "FWD", "FWD"]
    bench_positions = ["GK", "MID", "MID", "FWD"]
    squad = _make_players(xi_positions + bench_positions)
    xi = squad.iloc[:11]
    error = validate_squad(squad, xi)
    assert error is not None
    assert "DEF" in error


# ── Invalid: 0 FWD in starting XI ────────────────────────────────────────────

def test_zero_fwd_in_xi():
    xi_positions = ["GK", "DEF", "DEF", "DEF", "DEF", "DEF", "MID", "MID", "MID", "MID", "MID"]
    bench_positions = ["GK", "FWD", "FWD", "FWD"]
    squad = _make_players(xi_positions + bench_positions)
    xi = squad.iloc[:11]
    error = validate_squad(squad, xi)
    assert error is not None
    assert "FWD" in error


# ── Invalid: wrong XI size ────────────────────────────────────────────────────

def test_ten_players_in_xi():
    xi_positions = ["GK", "DEF", "DEF", "DEF", "MID", "MID", "MID", "MID", "FWD", "FWD"]
    bench_positions = ["GK", "DEF", "DEF", "MID", "FWD"]
    squad = _make_players(xi_positions + bench_positions)
    xi = squad.iloc[:10]
    error = validate_squad(squad, xi)
    assert error is not None
    assert "11" in error


# ── Invalid: wrong squad size ─────────────────────────────────────────────────

def test_fourteen_player_squad():
    xi_positions = ["GK", "DEF", "DEF", "DEF", "DEF", "MID", "MID", "MID", "MID", "FWD", "FWD"]
    bench_positions = ["GK", "DEF", "MID"]
    squad = _make_players(xi_positions + bench_positions)
    xi = squad.iloc[:11]
    error = validate_squad(squad, xi)
    assert error is not None
    assert "15" in error


# ── Invalid: 6 MID in starting XI ────────────────────────────────────────────

def test_six_mid_in_xi():
    xi_positions = ["GK", "DEF", "DEF", "DEF", "MID", "MID", "MID", "MID", "MID", "MID", "FWD"]
    bench_positions = ["GK", "DEF", "DEF", "FWD"]
    squad = _make_players(xi_positions + bench_positions)
    xi = squad.iloc[:11]
    error = validate_squad(squad, xi)
    assert error is not None
    assert "MID" in error


# ── Invalid: 4 FWD in starting XI ────────────────────────────────────────────

def test_four_fwd_in_xi():
    xi_positions = ["GK", "DEF", "DEF", "DEF", "MID", "MID", "MID", "FWD", "FWD", "FWD", "FWD"]
    bench_positions = ["GK", "DEF", "DEF", "MID", "MID"]
    squad = _make_players(xi_positions + bench_positions)
    # Manually ensure squad has correct totals: 2 GK, 5 DEF, 5 MID, 3+1 FWD → need 3 FWD total
    # xi: 1 GK, 3 DEF, 3 MID, 4 FWD   bench: 1 GK, 2 DEF, 2 MID → squad: 2 GK, 5 DEF, 5 MID, 4 FWD
    # But squad rule says 3 FWD max — so we can't have 4 FWD in squad either.
    # This means having 4 FWD in XI is impossible under squad rules too.
    # Test verifies it's rejected (at squad or XI level).
    xi = squad.iloc[:11]
    error = validate_squad(squad, xi)
    assert error is not None
