"""Unit tests for the SM-2 spaced repetition algorithm."""
import sys
from pathlib import Path
from datetime import date, timedelta

sys.path.insert(0, str(Path(__file__).parent.parent / "backend"))

from services.sm2 import calculate_next_review


def _fresh():
    return 2.5, 1, 0  # ease_factor, interval, repetitions


def test_first_success_q5():
    ef, iv, reps, next_rev = calculate_next_review(*_fresh(), quality=5)
    assert reps == 1
    assert iv == 1
    assert abs(ef - 2.6) < 0.001
    assert next_rev == date.today() + timedelta(days=1)


def test_second_success_q5():
    _, iv1, reps1, _ = calculate_next_review(*_fresh(), quality=5)
    ef2 = 2.6
    ef, iv, reps, _ = calculate_next_review(ef2, iv1, reps1, quality=5)
    assert reps == 2
    assert iv == 6


def test_third_success_q5():
    ef0, iv0, reps0 = _fresh()
    ef1, iv1, reps1, _ = calculate_next_review(ef0, iv0, reps0, quality=5)
    ef2, iv2, reps2, _ = calculate_next_review(ef1, iv1, reps1, quality=5)
    ef3, iv3, reps3, _ = calculate_next_review(ef2, iv2, reps2, quality=5)
    assert reps3 == 3
    assert iv3 == round(iv2 * ef2)


def test_failure_resets():
    ef0, iv0, reps0 = _fresh()
    ef1, iv1, reps1, _ = calculate_next_review(ef0, iv0, reps0, quality=5)
    ef2, iv2, reps2, _ = calculate_next_review(ef1, iv1, reps1, quality=5)
    ef_fail, iv_fail, reps_fail, _ = calculate_next_review(ef2, iv2, reps2, quality=1)
    assert reps_fail == 0
    assert iv_fail == 1


def test_ef_floor_never_below_1_3():
    ef, iv, reps = 1.4, 1, 2
    for _ in range(20):
        ef, iv, reps, _ = calculate_next_review(ef, iv, reps, quality=3)
    assert ef >= 1.3


def test_next_review_is_today_plus_interval():
    ef, iv, reps, next_rev = calculate_next_review(*_fresh(), quality=4)
    assert next_rev == date.today() + timedelta(days=iv)


def test_quality_below_3_triggers_reset():
    ef, iv, reps = 2.5, 10, 4
    ef2, iv2, reps2, _ = calculate_next_review(ef, iv, reps, quality=2)
    assert reps2 == 0
    assert iv2 == 1
    assert ef2 < ef  # EF should decrease


def test_quality_5_increases_ef():
    ef, iv, reps = 2.5, 1, 1
    ef2, _, _, _ = calculate_next_review(ef, iv, reps, quality=5)
    assert ef2 > ef
