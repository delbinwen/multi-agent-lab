import math


def wilson_ci(k: int, n: int, z: float = 1.96):
    """Return the Wilson score interval for k successes in n trials.

    Args:
        k: Number of successes (int, 0 <= k <= n). n: Number of trials (int, > 0).
        z: Normal quantile (> 0); the default 1.96 gives about 95% confidence.
    Returns:
        A (low, high) tuple of floats.
    Raises:
        TypeError: k or n is not an int (bools are rejected).
        ValueError: n <= 0, k < 0, k > n or z <= 0.
    Examples:
        >>> tuple(round(x, 3) for x in wilson_ci(9, 10))
        (0.596, 0.982)
        >>> wilson_ci(0, 5)[0]
        0.0
    """
    for v in (k, n):
        if isinstance(v, bool) or not isinstance(v, int):
            raise TypeError(f"k and n must be int, got {v!r}")
    if n <= 0:
        raise ValueError(f"n must be positive, got {n!r}")
    if k < 0:
        raise ValueError(f"k must be non-negative, got {k!r}")
    if k > n:
        raise ValueError(f"k must not exceed n, got k={k!r}, n={n!r}")
    if z <= 0:
        raise ValueError(f"z must be positive, got {z!r}")

    p = k / n
    z2 = z * z
    denom = 1 + z2 / n
    center = (p + z2 / (2 * n)) / denom
    margin = z * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n)) / denom

    low = center - margin
    high = center + margin

    low = min(max(low, 0.0), p)
    high = max(min(high, 1.0), p)
    if k == 0:
        low = 0.0
    if k == n:
        high = 1.0
    return (float(low), float(high))


def wilson_ci_many(pairs, z: float = 1.96):
    """Return the Wilson score interval for each (k, n) pair.

    Args:
        pairs: List of (k, n) tuples, each validated like in wilson_ci.
        z: Normal quantile (> 0) applied to every pair.
    Returns:
        A list of (low, high) float tuples in input order.
    Raises:
        TypeError: a k or n is not an int (bools are rejected).
        ValueError: a pair has n <= 0, k < 0 or k > n, or z <= 0 with non-empty pairs.
    Examples:
        >>> wilson_ci_many([])
        []
        >>> wilson_ci_many([(0, 5), (5, 5)]) == [wilson_ci(0, 5), wilson_ci(5, 5)]
        True
    """
    return [wilson_ci(k, n, z) for k, n in pairs]
