import math


def wilson_ci(k: int, n: int, z: float = 1.96):
    """Return the Wilson score interval for k successes in n trials as (low, high) floats.

    Raises TypeError if k or n is not an int (bools rejected), ValueError if n <= 0, k < 0, k > n or z <= 0.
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
