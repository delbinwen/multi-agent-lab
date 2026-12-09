import math


def wilson_ci(k: int, n: int, z: float = 1.96):
    """回傳 Wilson score 信賴區間 (low, high)。"""
    for v in (k, n):
        if isinstance(v, bool) or not isinstance(v, int):
            raise TypeError("k and n must be int")
    if n <= 0:
        raise ValueError("n must be > 0")
    if k < 0:
        raise ValueError("k must be >= 0")
    if k > n:
        raise ValueError("k must be <= n")
    if z <= 0:
        raise ValueError("z must be > 0")

    z = float(z)
    p = k / n
    z2 = z * z
    denom = 1 + z2 / n
    center = (p + z2 / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n)) / denom

    low = center - half
    high = center + half

    # 邊界與浮點誤差修正
    if k == 0:
        low = 0.0
    if k == n:
        high = 1.0
    low = min(max(low, 0.0), p)
    high = max(min(high, 1.0), p)
    return (float(low), float(high))
