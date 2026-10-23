# Archive v1 — bộ đánh giá trước benchmark v2

Chuyển nguyên byte ngày 23/10/2026 (T163A6, [ADR-0114](../../../../docs/decisions/0114-branch-separation-hierarchical-tree-graph-link.md))
khi khóa [benchmark v2](../../edu-law-benchmark-v2.json). Đây là hồ sơ lịch sử, **không** còn là bộ đánh giá hiện hành;
kết quả T140–T161 được đo trên các file này. Benchmark v2 vẫn dùng `gold-300-candidates-v1.json` và `rule-chain-v1.json`
làm nguồn khi build.

Lock, manifest và receipt cũ giữ nguyên đường dẫn đã ghi (`data/benchmarks/<tên file>`). Code đọc các đường dẫn đó qua
`edu_law_eval.benchmark_paths.resolve_recorded_path`, hàm này ánh xạ sang thư mục này. Các file giữ CRLF gốc
(`.gitattributes`: `data/benchmarks/archive/** -text`).

| Đường dẫn cũ (được ghi trong hồ sơ) | File ở đây | SHA-256 |
| --- | --- | --- |
| `data/benchmarks/gold-300-candidates-v1.json` | `gold-300-candidates-v1.json` | `0f00dd14210abb09…` |
| `data/benchmarks/gold-300-candidates-v1.approval.json` | `gold-300-candidates-v1.approval.json` | `2e03472495c31be1…` |
| `data/benchmarks/gold-300-candidates-v1.lock.json` | `gold-300-candidates-v1.lock.json` | `be6caea8c2feb889…` |
| `data/benchmarks/rule-chain-v1.json` | `rule-chain-v1.json` | `08b151c2098afc5b…` |
| `data/benchmarks/rule-chain-v1.manifest.json` | `rule-chain-v1.manifest.json` | `28cb92b4050149e0…` |
| `data/benchmarks/bookrag-stress-v2.json` | `bookrag-stress-v2.json` | `8a29136b55a110a6…` |
| `data/benchmarks/bookrag-stress-v2.manifest.json` | `bookrag-stress-v2.manifest.json` | `2d1ced980d1ddb78…` |
| `data/benchmarks/bookrag-stress-pilot-v1.json` | `bookrag-stress-pilot-v1.json` | `cb02393633e106b7…` |
| `data/benchmarks/bookrag-stress-pilot-v1.manifest.json` | `bookrag-stress-pilot-v1.manifest.json` | `fab0bb9f65d226c6…` |
| `data/benchmarks/t140-split-v1.json` | `t140-split-v1.json` | `a10230e60d6a56e1…` |
