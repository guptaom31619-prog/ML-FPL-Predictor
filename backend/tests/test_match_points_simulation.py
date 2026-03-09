"""Simulate full match scenarios and verify total point calculations."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scoring_engine import calculate_fpl_points


def _match(**kw) -> dict:
    defaults = {
        "minutes": 0, "goals": 0, "assists": 0, "clean_sheet": False,
        "saves": 0, "penalty_save": 0, "penalty_miss": 0,
        "goals_conceded": 0, "yellow_cards": 0, "red_cards": 0,
        "own_goals": 0, "bonus": 0, "defensive_contributions": 0,
    }
    defaults.update(kw)
    return defaults


def test_midfielder_full_match():
    #  +2 appearance  +5 goal  +3 assist  +1 CS  -1 YC  +2 bonus = 12
    stats = _match(
        minutes=90, goals=1, assists=1,
        clean_sheet=True, yellow_cards=1, bonus=2,
    )
    assert calculate_fpl_points("MID", stats) == 12


def test_gk_heroic_performance():
    #  +2 app  +4 CS  +2 saves(6//3)  +5 pen save  +3 bonus = 16
    stats = _match(
        minutes=90, clean_sheet=True,
        saves=6, penalty_save=1, bonus=3,
    )
    assert calculate_fpl_points("GK", stats) == 16


def test_defender_solid_display():
    #  +2 app  +4 CS  +2 DC(10)  +1 bonus = 9
    stats = _match(
        minutes=90, clean_sheet=True,
        defensive_contributions=10, bonus=1,
    )
    assert calculate_fpl_points("DEF", stats) == 9


def test_forward_hattrick():
    #  +2 app  +12 goals(3×4)  +3 bonus = 17
    stats = _match(minutes=90, goals=3, bonus=3)
    assert calculate_fpl_points("FWD", stats) == 17


def test_defender_nightmare():
    #  +2 app  -2 OG  -2 conceded(4//2×-1)  -1 YC  -3 RC = -6
    stats = _match(
        minutes=90, own_goals=1,
        goals_conceded=4, yellow_cards=1, red_cards=1,
    )
    assert calculate_fpl_points("DEF", stats) == -6


def test_midfielder_cameo():
    #  +1 app(<60)  +5 goal = 6
    stats = _match(minutes=15, goals=1)
    assert calculate_fpl_points("MID", stats) == 6


def test_gk_concedes_heavily():
    #  +2 app  +1 saves(3//3)  -3 conceded(6//2×-1)  -1 YC = -1
    stats = _match(
        minutes=90, saves=3,
        goals_conceded=6, yellow_cards=1,
    )
    assert calculate_fpl_points("GK", stats) == -1


def test_forward_penalty_miss_and_goal():
    #  +2 app  +4 goal  -2 pen miss  +2 bonus = 6
    stats = _match(
        minutes=90, goals=1, penalty_miss=1, bonus=2,
    )
    assert calculate_fpl_points("FWD", stats) == 6


def test_midfielder_defensive_hero():
    #  +2 app  +3 assist  +1 CS  +2 DC(12)  +2 bonus = 10
    stats = _match(
        minutes=90, assists=1, clean_sheet=True,
        defensive_contributions=12, bonus=2,
    )
    assert calculate_fpl_points("MID", stats) == 10


def test_gk_goal_and_clean_sheet():
    #  +2 app  +10 GK goal  +4 CS  +1 saves(3//3)  +3 bonus = 20
    stats = _match(
        minutes=90, goals=1, clean_sheet=True,
        saves=3, bonus=3,
    )
    assert calculate_fpl_points("GK", stats) == 20


def test_unused_sub_zero_points():
    stats = _match(minutes=0)
    assert calculate_fpl_points("DEF", stats) == 0
