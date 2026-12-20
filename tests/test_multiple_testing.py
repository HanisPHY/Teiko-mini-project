"""Tests for the multiple-testing corrections, against values worked out by hand."""

import pytest

from analysis.multiple_testing import benjamini_hochberg, bonferroni, holm

# Deliberately unsorted, so every function has to put results back in input order.
P_VALUES = [0.01, 0.04, 0.03]


def test_benjamini_hochberg_matches_hand_calculation():
    # Sorted: 0.01 x 3/1 = 0.03, 0.03 x 3/2 = 0.045, 0.04 x 3/3 = 0.04.
    # Stepping back from the largest, 0.045 is lowered to the 0.04 after it.
    assert benjamini_hochberg(P_VALUES) == pytest.approx([0.03, 0.04, 0.04])


def test_holm_matches_hand_calculation():
    # Sorted: 0.01 x 3 = 0.03, 0.03 x 2 = 0.06, 0.04 x 1 = 0.04.
    # The running maximum raises 0.04 to the 0.06 before it.
    assert holm(P_VALUES) == pytest.approx([0.03, 0.06, 0.06])


def test_bonferroni_multiplies_every_p_value_by_the_number_of_tests():
    assert bonferroni(P_VALUES) == pytest.approx([0.03, 0.12, 0.09])


@pytest.mark.parametrize("correct", [benjamini_hochberg, holm, bonferroni])
def test_adjusted_values_are_never_below_the_raw_ones_and_never_above_one(correct):
    raw = [0.001, 0.2, 0.5, 0.9]

    adjusted = correct(raw)

    assert all(p <= q <= 1.0 for p, q in zip(raw, adjusted, strict=True))


def test_holm_is_never_more_conservative_than_bonferroni():
    raw = [0.001, 0.01, 0.02, 0.3]

    assert all(h <= b for h, b in zip(holm(raw), bonferroni(raw), strict=True))


def test_a_single_test_is_left_unchanged():
    for correct in (benjamini_hochberg, holm, bonferroni):
        assert correct([0.03]) == pytest.approx([0.03])
