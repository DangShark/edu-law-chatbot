# T110 — user approval cho protocol v4

12/10/2026. User trả lời **“Duyệt điều kiện và thống kê v4”** trước outputs mới.
Approval riêng, không sửa frozen snapshot/protocol-manifest PENDING_REVIEW.

- Protocol `empiriolabs-development-protocol-v4.md`, SHA256
  `37ad9af678c67d46dbc89bc1949687f648c97c9e98e59942ed79bbfbb7ef02bd`.
- Lock `tmp/t110/protocol-v4/protocol-manifest.json`, SHA256
  `307cf741368d15fad1ebd7ac7f5e2d94570b449ecfe28c58b1e8afa0918e7b67`.
- Same50families/45grounded/5non-grounded; context36000bytes chung, native512/
  Hybrid164/Book726units và search depth khác nhau công bố rõ, không equal-search-budget.
- Paired family bootstrap10000,seed20261010,CI95%;6primary contrasts
  (3baselines × Recall@5/Strict), adjusted percentileCI99,1667%. Không exact
  coverage guarantee; T124 cần implementation/tests, chưa có kết quả thống kê.
- Scorer/common policy/stages/providers/failures/exposure và claim limits giữ v4.

**T110 protocol authoring/technical freeze/user review complete.** Không phê duyệt
gold/human labels, T109/C1 readiness, T115 live parity, T116 calibration hoặc
judge live. T117/final vẫn chặn bởi gates đó; operator protocol-reviewed flag
không đủ để gọi API hoặc thay status readiness. Protocol/source/sample/scorer/
profile drift cần version/approval mới, không override loader hash checks.
