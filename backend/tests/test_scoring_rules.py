"""Tests for official FPL 2025/26 scoring rules implemented in scoring_engine.py."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

from scoring_engine import calculate_fpl_points


def _base(**overrides) -> dict:
    defaults = {
        "minutes": 90, "goals": 0, "assists": 0, "clean_sheet": False,
        "saves": 0, "penalty_save": 0, "penalty_miss": 0,
        "goals_conceded": 0, "yellow_cards": 0, "red_cards": 0,
        "own_goals": 0, "bonus": 0, "defensive_contributions": 0,
    }
    defaults.update(overrides)
    return defaults


# ── Goal scoring by position ──────────────────────────────────────────────────

def test_gk_goal():
    assert calculate_fpl_points("GK", _base(goals=1)) == 2 + 10


def test_def_goal():
    assert calculate_fpl_points("DEF", _base(goals=1)) == 2 + 6


def test_mid_goal():
    assert calculate_fpl_points("MID", _base(goals=1)) == 2 + 5


def test_fwd_goal():
    assert calculate_fpl_points("FWD", _base(goals=1)) == 2 + 4


# ── Assists ───────────────────────────────────────────────────────────────────

def test_assist():
    assert calculate_fpl_points("MID", _base(assists=1)) == 2 + 3


# ── Clean sheets ──────────────────────────────────────────────────────────────

def test_gk_clean_sheet():
    assert calculate_fpl_points("GK", _base(clean_sheet=True)) == 2 + 4


def test_def_clean_sheet():
    assert calculate_fpl_points("DEF", _base(clean_sheet=True)) == 2 + 4


def test_mid_clean_sheet():
    assert calculate_fpl_points("MID", _base(clean_sheet=True)) == 2 + 1


def test_fwd_clean_sheet():
    assert calculate_fpl_points("FWD", _base(clean_sheet=True)) == 2


# ── GK saves ──────────────────────────────────────────────────────────────────

def test_gk_3_saves():
    assert calculate_fpl_points("GK", _base(saves=3)) == 2 + 1


def test_gk_5_saves():
    assert calculate_fpl_points("GK", _base(saves=5)) == 2 + 1


def test_gk_6_saves():
    assert calculate_fpl_points("GK", _base(saves=6)) == 2 + 2


# ── Penalty save ──────────────────────────────────────────────────────────────

def test_gk_penalty_save():
    assert calculate_fpl_points("GK", _base(penalty_save=1)) == 2 + 5


# ── Goals conceded (GK & DEF only) ───────────────────────────────────────────

def test_gk_2_goals_conceded():
    assert calculate_fpl_points("GK", _base(goals_conceded=2)) == 2 - 1


def test_def_4_goals_conceded():
    assert calculate_fpl_points("DEF", _base(goals_conceded=4)) == 2 - 2


def test_mid_goals_conceded_no_penalty():
    assert calculate_fpl_points("MID", _base(goals_conceded=4)) == 2


def test_fwd_goals_conceded_no_penalty():
    assert calculate_fpl_points("FWD", _base(goals_conceded=4)) == 2


# ── Defensive contributions (new 2025/26 rule) ───────────────────────────────

def test_def_10_dc():
    assert calculate_fpl_points("DEF", _base(defensive_contributions=10)) == 2 + 2


def test_def_9_dc_no_bonus():
    assert calculate_fpl_points("DEF", _base(defensive_contributions=9)) == 2


def test_mid_12_dc():
    assert calculate_fpl_points("MID", _base(defensive_contributions=12)) == 2 + 2


def test_mid_11_dc_no_bonus():
    assert calculate_fpl_points("MID", _base(defensive_contributions=11)) == 2


def test_fwd_12_dc():
    assert calculate_fpl_points("FWD", _base(defensive_contributions=12)) == 2 + 2


def test_gk_no_dc_bonus():
    assert calculate_fpl_points("GK", _base(defensive_contributions=20)) == 2


# ── Cards ─────────────────────────────────────────────────────────────────────

def test_yellow_card():
    assert calculate_fpl_points("MID", _base(yellow_cards=1)) == 2 - 1


def test_red_card():
    assert calculate_fpl_points("MID", _base(red_cards=1)) == 2 - 3


# ── Penalty miss ──────────────────────────────────────────────────────────────

def test_penalty_miss():
    assert calculate_fpl_points("FWD", _base(penalty_miss=1)) == 2 - 2


# ── Own goal ──────────────────────────────────────────────────────────────────

def test_own_goal():
    assert calculate_fpl_points("DEF", _base(own_goals=1)) == 2 - 2


# ── Bonus points ──────────────────────────────────────────────────────────────

def test_bonus_3():
    assert calculate_fpl_points("FWD", _base(bonus=3)) == 2 + 3


# ── Appearance ────────────────────────────────────────────────────────────────

def test_zero_minutes():
    assert calculate_fpl_points("FWD", _base(minutes=0)) == 0


def test_sub_under_60():
    assert calculate_fpl_points("MID", _base(minutes=30)) == 1


def test_full_90():
    assert calculate_fpl_points("MID", _base(minutes=90)) == 2


# ── Edge cases ────────────────────────────────────────────────────────────────

def test_invalid_position():
    with pytest.raises(ValueError, match="Invalid position"):
        calculate_fpl_points("ST", _base())


def test_combined_haul():
    stats = _base(
        goals=2, assists=1, clean_sheet=True, bonus=3,
        defensive_contributions=10,
    )
    # 2 (app) + 12 (2 DEF goals) + 3 (assist) + 4 (CS) + 3 (bonus) + 2 (DC)
    assert calculate_fpl_points("DEF", stats) == 26


def test_nightmare_match():
    stats = _base(
        own_goals=2, yellow_cards=1, red_cards=1,
        penalty_miss=1, goals_conceded=4,
    )
    # 2 (app) - 4 (2 OG) - 1 (YC) - 3 (RC) - 2 (pen miss) - 2 (4 conceded)
    assert calculate_fpl_points("DEF", stats) == -10
