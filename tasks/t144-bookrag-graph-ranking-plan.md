# T144 — BookRAG dùng graph như prior có giới hạn + liên kết phiên bản

Quyết định: [ADR-0101](../docs/decisions/0101-bookrag-graph-usage-and-ranking.md). User chọn
hướng (a) ngày 17/10/2026: giữ Graph v2, sửa cách BookRAG dùng graph và xếp evidence.

## Chuỗi task

| Task | Nội dung | Phụ thuộc | Verification |
|---|---|---|---|
| T144A | ADR-0101, plan/todo, task plan, Specification | — | Tài liệu đồng bộ |
| T144B | Phân rã khâu mất thứ hạng (0 LLM, dev) + prototype scratch | A | Bảng khâu; prototype chỉ để chọn hướng |
| T144C | Code profile `BookRAGRankingProfile` (fusion β, trọng số câu hỏi, đồng thuận phiên bản λ), OFF mặc định, nối runtime | B | Unit/contract test, ruff, mypy, rag_engine regression |
| T144D | Grid cố định trên dev (β, λ, trọng số subquery) + gate ADR-0100 | C | Receipt `tmp/t144/`; báo phần graph đóng góp |
| T144D2 | (user duyệt 17/10) `graph_pool`: top text-first + family top-skyline còn thiếu; lưới 8 cấu hình; chọn trên 32 cấu hình với dung sai FCR 0,006 (R@5/MRR không giảm); gate ADR-0100 cùng dung sai | D | Test, receipt `tmp/t144/bookrag-ranking-grid-dev-v2/` |
| T144E | Nếu PASS: router V3 (OFF) + test; live dev cần provider/envelope; held-out cần user | D | Test + receipt |
| T144F | Báo cáo, status | D/E | Báo cáo |

## Quy tắc

Chỉ dev để chọn tham số; lưới cố định trước khi chạy; không dùng câu hỏi/ID benchmark trong
code. Không đổi Hybrid, Tree, Graph v2, gold, scorer, model.
