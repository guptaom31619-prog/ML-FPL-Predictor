"""Tests for FPL transfer decision logic."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from decision_engine import (
    HIT_THRESHOLD,
    MAX_FREE_TRANSFERS,
    ROLL_THRESHOLD,
    FPLDecisionEngine,
)


def _decide(gain: float, free_transfers: int) -> dict:
    return FPLDecisionEngine.transfer_decision(None, gain, free_transfers)


def test_make_transfer_with_free():
    result = _decide(gain=3.0, free_transfers=1)
    assert result["decision"] == "MAKE_TRANSFER"


def test_roll_when_gain_too_low():
    result = _decide(gain=1.0, free_transfers=1)
    assert result["decision"] == "ROLL_TRANSFER"


def test_take_hit_when_no_free_and_high_gain():
    result = _decide(gain=6.0, free_transfers=0)
    assert result["decision"] == "TAKE_HIT"


def test_roll_when_no_free_and_moderate_gain():
    result = _decide(gain=3.5, free_transfers=0)
    assert result["decision"] == "ROLL_TRANSFER"


def test_free_transfers_capped_at_max():
    result = _decide(gain=3.0, free_transfers=8)
    assert result["decision"] == "MAKE_TRANSFER"


def test_cap_value_is_five():
    assert MAX_FREE_TRANSFERS == 5


def test_gain_exactly_at_roll_threshold_rolls():
    result = _decide(gain=ROLL_THRESHOLD - 0.1, free_transfers=2)
    assert result["decision"] == "ROLL_TRANSFER"


def test_gain_at_hit_boundary_with_no_free():
    result = _decide(gain=HIT_THRESHOLD + 0.1, free_transfers=0)
    assert result["decision"] == "TAKE_HIT"
