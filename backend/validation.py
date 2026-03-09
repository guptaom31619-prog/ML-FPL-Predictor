"""FPL squad and starting-XI validation rules.

Extracted from api.py so tests can import without triggering heavy
module-level initialisations (model loading, live data service, etc.).
"""

import pandas as pd

SQUAD_POSITION_RULES = {"GK": 2, "DEF": 5, "MID": 5, "FWD": 3}

STARTING_XI_POSITION_RULES = {
    "GK":  (1, 1),
    "DEF": (3, 5),
    "MID": (3, 5),
    "FWD": (1, 3),
}

VALID_CHIPS = {"triple_captain", "bench_boost", "free_hit", "wildcard", None}


def validate_squad(squad: pd.DataFrame, xi: pd.DataFrame) -> str | None:
    if len(squad) != 15:
        return f"Squad must contain exactly 15 players, got {len(squad)}."

    if len(xi) != 11:
        return f"Starting XI must contain exactly 11 players, got {len(xi)}."

    total_price = squad["price"].sum()
    if total_price > 100:
        return f"Total squad price £{total_price:.1f}m exceeds the £100m budget."

    team_counts = squad["team"].value_counts()
    over_limit = team_counts[team_counts > 3]
    if not over_limit.empty:
        teams = ", ".join(str(t) for t in over_limit.index.tolist())
        return f"Maximum 3 players allowed per club. Exceeded for club(s): {teams}."

    squad_pos = squad["position"].value_counts().to_dict()
    for pos, required in SQUAD_POSITION_RULES.items():
        if squad_pos.get(pos, 0) != required:
            return (
                f"Full squad must have exactly {required} {pos}(s), "
                f"got {squad_pos.get(pos, 0)}."
            )

    xi_pos = xi["position"].value_counts().to_dict()
    for pos, (min_c, max_c) in STARTING_XI_POSITION_RULES.items():
        count = xi_pos.get(pos, 0)
        if not (min_c <= count <= max_c):
            return (
                f"Starting XI: invalid number of {pos}s — "
                f"got {count}, expected {min_c}–{max_c}."
            )

    return None
