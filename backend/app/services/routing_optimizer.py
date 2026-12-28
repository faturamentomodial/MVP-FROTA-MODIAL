"""Single route sequencing implementation for plans, templates and tasks."""

from functools import lru_cache
from math import isfinite
from collections.abc import Sequence


def optimal_order(
    cost: Sequence[Sequence[float]], *, separate_return: bool = False
) -> list[int]:
    """Order intermediate stops, starting at index 0.

    By default the route returns to index 0. With separate_return=True the
    last matrix node is the fixed return destination, never a visit.
    The caller's matrix is not modified.
    """
    size = len(cost)
    if size < (2 if separate_return else 1) or any(len(row) != size for row in cost):
        raise ValueError("Invalid route cost matrix dimensions")
    if any(not isfinite(value) or value < 0 for row in cost for value in row):
        raise ValueError("Route costs must be finite and non-negative")

    n = size - (2 if separate_return else 1)
    end = size - 1 if separate_return else 0

    if n > 10:
        order, remaining, current = [], set(range(1, n + 1)), 0
        while remaining:
            current = min(remaining, key=lambda j: (cost[current][j], j))
            order.append(current)
            remaining.remove(current)
        return order

    @lru_cache(None)
    def solve(current: int, remaining: int) -> tuple[float, tuple[int, ...]]:
        if not remaining:
            return cost[current][end], ()
        candidates = []
        for j in range(1, n + 1):
            bit = 1 << (j - 1)
            if remaining & bit:
                tail_cost, tail = solve(j, remaining ^ bit)
                candidates.append((cost[current][j] + tail_cost, (j,) + tail))
        return min(candidates)

    return list(solve(0, (1 << n) - 1)[1])
