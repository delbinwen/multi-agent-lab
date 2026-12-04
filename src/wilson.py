import math


def wilson_ci(k: int, n: int, z: float = 1.96):
    """Wilson score interval for a binomial proportion (no continuity correction)."""
    if type(k) is not int or type(n) is not int:
        # bool is rejected too (type() is not int)
        raise TypeError("k and n must be int")
    if n <= 0:
        raise ValueError("n must be positive")
    if k < 0:
        raise ValueError("k must be non-negative")
    if k > n:
        raise ValueError("k must not exceed n")
    if z <= 0:
        raise ValueError("z must be positive")

    p = k / n
    z2 = z * z
    denom = 1.0 + z2 / n
    center = (p + z2 / (2.0 * n)) / denom
    margin = (z / denom) * math.sqrt(p * (1.0 - p) / n + z2 / (4.0 * n * n))

    low = center - margin
    high = center + margin

    if k == 0:
        low = 0.0
    if k == n:
        high = 1.0

    low = max(0.0, min(low, p))
    high = min(1.0, max(high, p))
    return (float(low), float(high))
