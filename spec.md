# wilson_ci 規格

每條需求有編號 REQ-NNN。測試函式名稱以 `test_reqNNN_` 開頭（例如 REQ-009 → `test_req009_float_k`）；
一個測試涵蓋多條時可以連寫（`test_req004_req005_...`）。每條 REQ 至少要有一個測試，
orchestrate.py 會檢查。「不做」一節是範圍說明，不編號。

## 介面
- REQ-001：src/wilson.py 提供 `wilson_ci(k: int, n: int, z: float = 1.96)`，回傳 (low, high) 兩個 float 組成的 tuple
- REQ-002：src/wilson.py 只 import Python 標準函式庫

## 行為
- REQ-003：回傳 Wilson score 信賴區間，不做四捨五入；與「驗收範例」的期望值相差 <= 0.001
- REQ-004：k == 0 時 low 等於 0.0
- REQ-005：k == n 時 high 等於 1.0
- REQ-006：任何合法輸入都滿足 0 <= low <= high <= 1
- REQ-007：任何合法輸入都滿足 low <= k/n <= high
- REQ-008：任何合法輸入都滿足 abs(wilson_ci(k, n)[0] − (1 − wilson_ci(n−k, n)[1])) <= 1e-12

## 輸入檢查
測這幾條時，輸入只違反該條，其他條件都合法。
- REQ-009：k 或 n 不是 int（例如 float、str、None）：TypeError
- REQ-010：k 或 n 是 bool：TypeError
- REQ-011：n <= 0：ValueError
- REQ-012：k < 0：ValueError
- REQ-013：k > n：ValueError
- REQ-014：z <= 0：ValueError

## 驗收範例
比較方式：abs(實際 − 期望) <= 0.001

| REQ | 測試名稱 | 輸入 | 期望 | 驗算 |
|---|---|---|---|---|
| REQ-003 | test_req003_example_9_10 | wilson_ci(9, 10) | (0.596, 0.982) | |
| REQ-003 | test_req003_example_4_5 | wilson_ci(4, 5) | (0.376, 0.964) | |
| REQ-003 | test_req003_example_0_300 | wilson_ci(0, 300) | (0.0, 0.0126) | |
| REQ-003 | test_req003_example_10_10 | wilson_ci(10, 10) | (0.722, 1.0) | |
| REQ-011 | test_req011_example_5_0 | wilson_ci(5, 0) | ValueError | |
| REQ-013 | test_req013_example_6_5 | wilson_ci(6, 5) | ValueError | |

## 不做
- 不做連續性校正、不做 CLI、不 print、不用 scipy／statsmodels
