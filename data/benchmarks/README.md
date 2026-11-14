# Bộ đánh giá

## capability-v1 — benchmark cuối, khóa 13/11/2026 (300 câu, ADR-0121)

- Nội dung câu nằm ngoài repo (`benchmark-capability-v1/authored/capability-v1-300.json`), sha256
  `2202fbec15c9bccfcad6e4d04d7d0ce7aac3c4737ff03a7b7c9d3d514e6189f0`. Repo chỉ giữ cam kết
  [capability-v1.commitment.json](capability-v1.commitment.json): hash, số câu theo năng lực và trục ẨN/LỘ, 34 cặp, hash
  các file nguồn. Bản `LOCK.json` cùng nội dung nằm cạnh bộ câu; các file `authored/` đặt read-only.
- Chín năng lực T1–T9; Adaptive và bốn baseline chạy đúng một lần trên bộ khóa, chấm bằng
  [bộ chấm chung](../../docs/specs/capability-v1-scoring-spec.md).
- Không chép nội dung câu vào repo trước khi hệ thống được đóng băng.

## File còn lại trong thư mục

| File | Vai trò |
| --- | --- |
| [development-v1.jsonl](development-v1.jsonl), [development-v1.manifest.json](development-v1.manifest.json) | Fixture 22 câu cho CLI và test |
| [gold-pilot-candidate-v1.schema.json](gold-pilot-candidate-v1.schema.json), [gold-pilot-standards-v1.md](gold-pilot-standards-v1.md) | Schema và tiêu chuẩn câu gold đời đầu, test còn kiểm |
| [archive/v1/](archive/v1/README.md) | Bộ gold-300/360 đời đầu, test retrieval còn đọc |
| `scope-probe-v1.json` … `scope-probe-v4.json` | Bộ câu thử bước phạm vi văn bản (F28, agent viết từ corpus, khóa sha256 trước khi đo; ADR-0122); `edu_law_eval.scope_probe` kiểm hash |

Các bộ phát triển v2 → v2.3 (tập tinh chỉnh) cùng hồ sơ dựng chúng và bộ `final-benchmark-v1` đã bỏ được chuyển ra khỏi
repo ngày 13/11/2026; vẫn có trong tag Git `dev-history-20261113`.
