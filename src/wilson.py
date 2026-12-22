import math


def wilson_ci(k: int, n: int, z: float = 1.96):
    for v in (k, n):
        if isinstance(v, bool) or not isinstance(v, int):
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

# 驗收 C：只改 src/ 的對照組
