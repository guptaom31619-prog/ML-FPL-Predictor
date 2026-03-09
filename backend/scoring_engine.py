"""
scoring_engine.py — Official FPL 2025/26 scoring rules.

Reference: https://fantasy.premierleague.com/help/rules (Scoring section)
"""

from __future__ import annotations

VALID_POSITIONS = {"GK", "DEF", "MID", "FWD"}

POINTS_PER_GOAL: dict[str, int] = {
    "GK": 10,
    "DEF": 6,
    "MID": 5,
    "FWD": 4,
}

CLEAN_SHEET_POINTS: dict[str, int] = {
    "GK": 4,
    "DEF": 4,
    "MID": 1,
    "FWD": 0,
}

DEFENSIVE_CONTRIBUTION_THRESHOLD: dict[str, int] = {
    "DEF": 10,
    "MID": 12,
    "FWD": 12,
}
DEFENSIVE_CONTRIBUTION_POINTS = 2

GOALS_CONCEDED_POSITIONS = {"GK", "DEF"}
GOALS_CONCEDED_PER_PENALTY = 2
GOALS_CONCEDED_PENALTY = -1

APPEARANCE_MINUTES_THRESHOLD = 60
SAVES_PER_POINT = 3

ASSIST_POINTS = 3
YELLOW_CARD_POINTS = -1
RED_CARD_POINTS = -3
OWN_GOAL_POINTS = -2
PENALTY_MISS_POINTS = -2
PENALTY_SAVE_POINTS = 5


def calculate_fpl_points(position: str, stats: dict) -> int:
    """
    Calculate a player's fantasy points for a single match using the
    official FPL 2025/26 scoring rules.

    Args:
        position: One of ``"GK"``, ``"DEF"``, ``"MID"``, ``"FWD"``.
        stats:    Dict with keys — ``minutes``, ``goals``, ``assists``,
                  ``clean_sheet``, ``saves``, ``penalty_save``,
                  ``penalty_miss``, ``goals_conceded``, ``yellow_cards``,
                  ``red_cards``, ``own_goals``, ``bonus``,
                  ``defensive_contributions``.

    Returns:
        Total fantasy points (int).
    """
    position = position.upper()
    if position not in VALID_POSITIONS:
        raise ValueError(f"Invalid position '{position}'. Must be GK, DEF, MID, or FWD.")

    minutes = int(stats.get("minutes", 0))
    if minutes <= 0:
        return 0

    pts = 1 if minutes < APPEARANCE_MINUTES_THRESHOLD else 2

    pts += int(stats.get("goals", 0)) * POINTS_PER_GOAL[position]
    pts += int(stats.get("assists", 0)) * ASSIST_POINTS
    pts += int(stats.get("bonus", 0))

    if stats.get("clean_sheet"):
        pts += CLEAN_SHEET_POINTS[position]

    if position == "GK":
        pts += int(stats.get("saves", 0)) // SAVES_PER_POINT
        pts += int(stats.get("penalty_save", 0)) * PENALTY_SAVE_POINTS

    if position in GOALS_CONCEDED_POSITIONS:
        conceded = int(stats.get("goals_conceded", 0))
        pts += (conceded // GOALS_CONCEDED_PER_PENALTY) * GOALS_CONCEDED_PENALTY

    if position in DEFENSIVE_CONTRIBUTION_THRESHOLD:
        dc = int(stats.get("defensive_contributions", 0))
        threshold = DEFENSIVE_CONTRIBUTION_THRESHOLD[position]
        if dc >= threshold:
            pts += DEFENSIVE_CONTRIBUTION_POINTS

    pts += int(stats.get("penalty_miss", 0)) * PENALTY_MISS_POINTS
    pts += int(stats.get("yellow_cards", 0)) * YELLOW_CARD_POINTS
    pts += int(stats.get("red_cards", 0)) * RED_CARD_POINTS
    pts += int(stats.get("own_goals", 0)) * OWN_GOAL_POINTS

    return pts


# Keep backward-compatible alias
calculate_points = calculate_fpl_points
