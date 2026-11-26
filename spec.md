# wilson_ci 規格

## 介面
- 檔案：src/wilson.py
- 函式：wilson_ci(k: int, n: int, z: float = 1.96) -> tuple[float, float]
- 只能用 Python 標準函式庫

## 行為
- 回傳 Wilson 信賴區間 (low, high)，不做四捨五入
- k == 0 時 low 等於 0.0；k == n 時 high 等於 1.0；結果夾在 [0, 1]

## 輸入檢查
- k、n 不是 int，或是 bool：TypeError
- n <= 0、k < 0、k > n、z <= 0：ValueError

## 驗收範例
比較方式：abs(實際 − 期望) <= 0.001

| 測試名稱 | 輸入 | 期望 | 驗算 |
|---|---|---|---|
| test_example_9_10 | wilson_ci(9, 10) | (0.596, 0.982) | |
| test_example_4_5 | wilson_ci(4, 5) | (0.376, 0.964) | |
| test_example_0_300 | wilson_ci(0, 300) | (0.0, 0.0126) | |
| test_example_10_10 | wilson_ci(10, 10) | (0.722, 1.0) | |
| test_example_5_0 | wilson_ci(5, 0) | ValueError | |
| test_example_6_5 | wilson_ci(6, 5) | ValueError | |

## 不變式（任何合法輸入）
測試名稱以 test_invariant_ 開頭
- 0 <= low <= high <= 1
- low <= k/n <= high
- abs(wilson_ci(k, n)[0] − (1 − wilson_ci(n−k, n)[1])) <= 1e-12

## 不做
- 不做連續性校正、不做 CLI、不 print、不用 scipy／statsmodels
