"""Verify official FPL 2025/26 scoring rules — one test per rule."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scoring_engine import calculate_fpl_points

FULL_MATCH = {"minutes": 90}


def _s(**kw) -> dict:
    return {**FULL_MATCH, **kw}


# ── 1. Defender goal → +6 ────────────────────────────────────────────────────

def test_defender_goal():
    pts = calculate_fpl_points("DEF", _s(goals=1))
    goal_pts = pts - 2  # subtract appearance
    assert goal_pts == 6


# ── 2. Midfielder goal → +5 ──────────────────────────────────────────────────

def test_midfielder_goal():
    pts = calculate_fpl_points("MID", _s(goals=1))
    goal_pts = pts - 2
    assert goal_pts == 5


# ── 3. Forward goal → +4 ─────────────────────────────────────────────────────

def test_forward_goal():
    pts = calculate_fpl_points("FWD", _s(goals=1))
    goal_pts = pts - 2
    assert goal_pts == 4


# ── 4. Goalkeeper goal → +10 ─────────────────────────────────────────────────

def test_goalkeeper_goal():
    pts = calculate_fpl_points("GK", _s(goals=1))
    goal_pts = pts - 2
    assert goal_pts == 10


# ── 5. Assist → +3 ───────────────────────────────────────────────────────────

def test_assist():
    pts = calculate_fpl_points("MID", _s(assists=1))
    assist_pts = pts - 2
    assert assist_pts == 3


# ── 6. Clean sheet defender → +4 ─────────────────────────────────────────────

def test_clean_sheet_defender():
    pts = calculate_fpl_points("DEF", _s(clean_sheet=True))
    cs_pts = pts - 2
    assert cs_pts == 4


# ── 7. Clean sheet midfielder → +1 ───────────────────────────────────────────

def test_clean_sheet_midfielder():
    pts = calculate_fpl_points("MID", _s(clean_sheet=True))
    cs_pts = pts - 2
    assert cs_pts == 1


# ── 8. Goalkeeper saves: 3 → +1, 6 → +2 ─────────────────────────────────────

def test_gk_3_saves():
    pts = calculate_fpl_points("GK", _s(saves=3))
    save_pts = pts - 2
    assert save_pts == 1


def test_gk_6_saves():
    pts = calculate_fpl_points("GK", _s(saves=6))
    save_pts = pts - 2
    assert save_pts == 2


# ── 9. Penalty save → +5 ─────────────────────────────────────────────────────

def test_penalty_save():
    pts = calculate_fpl_points("GK", _s(penalty_save=1))
    pen_pts = pts - 2
    assert pen_pts == 5


# ── 10. Defensive contributions ───────────────────────────────────────────────

def test_def_10_dc():
    pts = calculate_fpl_points("DEF", _s(defensive_contributions=10))
    dc_pts = pts - 2
    assert dc_pts == 2


def test_mid_12_dc():
    pts = calculate_fpl_points("MID", _s(defensive_contributions=12))
    dc_pts = pts - 2
    assert dc_pts == 2


# ── 11. Yellow card → -1 ─────────────────────────────────────────────────────

def test_yellow_card():
    pts = calculate_fpl_points("MID", _s(yellow_cards=1))
    yc_pts = pts - 2
    assert yc_pts == -1


# ── 12. Red card → -3 ────────────────────────────────────────────────────────

def test_red_card():
    pts = calculate_fpl_points("MID", _s(red_cards=1))
    rc_pts = pts - 2
    assert rc_pts == -3


# ── 13. Own goal → -2 ────────────────────────────────────────────────────────

def test_own_goal():
    pts = calculate_fpl_points("DEF", _s(own_goals=1))
    og_pts = pts - 2
    assert og_pts == -2


# ── 14. Goals conceded: 2 conceded (DEF) → -1 ────────────────────────────────

def test_goals_conceded_def():
    pts = calculate_fpl_points("DEF", _s(goals_conceded=2))
    gc_pts = pts - 2
    assert gc_pts == -1


# ── 15. Penalty miss → -2 ────────────────────────────────────────────────────

def test_penalty_miss():
    pts = calculate_fpl_points("FWD", _s(penalty_miss=1))
    pm_pts = pts - 2
    assert pm_pts == -2


# ── 16. Bonus points: bonus=3 → +3 ───────────────────────────────────────────

def test_bonus_points():
    pts = calculate_fpl_points("FWD", _s(bonus=3))
    bonus_pts = pts - 2
    assert bonus_pts == 3
