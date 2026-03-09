"""Tests for FPL chip recommendation logic."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from decision_engine import (
    BENCH_BOOST_THRESHOLD,
    FREE_HIT_BLANK_THRESHOLD,
    TRIPLE_CAPTAIN_THRESHOLD,
    evaluate_chip,
)

ALL_CHIPS = {"bench_boost", "triple_captain", "free_hit", "wildcard"}


def _defaults(**overrides) -> dict:
    base = dict(
        blank_count=0,
        dgw_detected=False,
        bench_total=0.0,
        captain_adjusted=0.0,
        captain_name="TestPlayer",
        available=ALL_CHIPS.copy(),
    )
    base.update(overrides)
    return base


# ── Bench Boost ───────────────────────────────────────────────────────────────

def test_bench_boost_recommended_dgw_high_bench():
    result = evaluate_chip(**_defaults(
        dgw_detected=True,
        bench_total=BENCH_BOOST_THRESHOLD + 1,
    ))
    assert result["recommended_chip"] == "bench_boost"


def test_bench_boost_not_recommended_without_dgw():
    result = evaluate_chip(**_defaults(
        dgw_detected=False,
        bench_total=BENCH_BOOST_THRESHOLD + 5,
    ))
    assert result["recommended_chip"] is None


def test_bench_boost_not_recommended_low_bench():
    result = evaluate_chip(**_defaults(
        dgw_detected=True,
        bench_total=BENCH_BOOST_THRESHOLD - 1,
    ))
    assert result["recommended_chip"] is None


# ── Triple Captain ────────────────────────────────────────────────────────────

def test_triple_captain_recommended_high_captain():
    result = evaluate_chip(**_defaults(
        captain_adjusted=TRIPLE_CAPTAIN_THRESHOLD + 1,
    ))
    assert result["recommended_chip"] == "triple_captain"


def test_triple_captain_not_recommended_low_captain():
    result = evaluate_chip(**_defaults(
        captain_adjusted=TRIPLE_CAPTAIN_THRESHOLD - 5,
    ))
    assert result["recommended_chip"] is None


# ── Free Hit ──────────────────────────────────────────────────────────────────

def test_free_hit_recommended_many_blanks():
    result = evaluate_chip(**_defaults(
        blank_count=FREE_HIT_BLANK_THRESHOLD + 2,
    ))
    assert result["recommended_chip"] == "free_hit"


def test_free_hit_not_recommended_few_blanks():
    result = evaluate_chip(**_defaults(
        blank_count=FREE_HIT_BLANK_THRESHOLD - 1,
    ))
    assert result["recommended_chip"] is None


# ── Priority order: Free Hit > Triple Captain > Bench Boost ───────────────────

def test_free_hit_takes_priority_over_triple_captain():
    result = evaluate_chip(**_defaults(
        blank_count=FREE_HIT_BLANK_THRESHOLD + 1,
        captain_adjusted=TRIPLE_CAPTAIN_THRESHOLD + 5,
    ))
    assert result["recommended_chip"] == "free_hit"


def test_triple_captain_takes_priority_over_bench_boost():
    result = evaluate_chip(**_defaults(
        captain_adjusted=TRIPLE_CAPTAIN_THRESHOLD + 1,
        dgw_detected=True,
        bench_total=BENCH_BOOST_THRESHOLD + 5,
    ))
    assert result["recommended_chip"] == "triple_captain"


# ── Chip cannot be used if not available (already used) ───────────────────────

def test_free_hit_skipped_when_already_used():
    available = ALL_CHIPS - {"free_hit"}
    result = evaluate_chip(**_defaults(
        blank_count=FREE_HIT_BLANK_THRESHOLD + 3,
        available=available,
    ))
    assert result["recommended_chip"] != "free_hit"


def test_triple_captain_skipped_when_already_used():
    available = ALL_CHIPS - {"triple_captain"}
    result = evaluate_chip(**_defaults(
        captain_adjusted=TRIPLE_CAPTAIN_THRESHOLD + 10,
        available=available,
    ))
    assert result["recommended_chip"] != "triple_captain"


def test_bench_boost_skipped_when_already_used():
    available = ALL_CHIPS - {"bench_boost"}
    result = evaluate_chip(**_defaults(
        dgw_detected=True,
        bench_total=BENCH_BOOST_THRESHOLD + 10,
        available=available,
    ))
    assert result["recommended_chip"] != "bench_boost"


def test_no_chips_available_returns_none():
    result = evaluate_chip(**_defaults(
        blank_count=10,
        captain_adjusted=30.0,
        dgw_detected=True,
        bench_total=25.0,
        available=set(),
    ))
    assert result["recommended_chip"] is None


# ── Fallback: nothing triggers ────────────────────────────────────────────────

def test_no_chip_when_conditions_not_met():
    result = evaluate_chip(**_defaults())
    assert result["recommended_chip"] is None
    assert "no chip" in result["reason"].lower()
