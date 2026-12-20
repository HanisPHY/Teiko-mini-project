"""Multiple-testing corrections: turn a family of p-values into adjusted p-values.

Each function takes the raw p-values of one family of tests (here: the five cell
populations) and returns the adjusted values in the same order, capped at 1.
"""

from __future__ import annotations

from collections.abc import Sequence

from scipy.stats import false_discovery_control


def benjamini_hochberg(p_values: Sequence[float]) -> list[float]:
    """Controls the false discovery rate: the expected share of false positives among
    the results called significant. The primary analysis uses this."""
    return [float(q) for q in false_discovery_control(list(p_values), method="bh")]


def holm(p_values: Sequence[float]) -> list[float]:
    """Controls the chance of even one false positive, like Bonferroni, but rejects at
    least as often, because each p-value is multiplied by the number of tests still left."""
    count = len(p_values)
    adjusted = [0.0] * count
    running_max = 0.0
    for rank, index in enumerate(sorted(range(count), key=lambda i: p_values[i])):
        # The running maximum keeps a smaller p-value from ending up with a larger
        # adjusted value than a bigger one, which would make no sense.
        running_max = max(running_max, min(1.0, p_values[index] * (count - rank)))
        adjusted[index] = running_max
    return adjusted


def bonferroni(p_values: Sequence[float]) -> list[float]:
    """Controls the chance of even one false positive by multiplying every p-value by
    the number of tests. The most conservative of the three."""
    return [min(1.0, p * len(p_values)) for p in p_values]
