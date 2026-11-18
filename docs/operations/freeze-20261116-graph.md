# Đóng băng Tree–Graph–Link (16/11/2026, ADR-0129)

> **LỊCH SỬ — user mở đóng băng hệ thống và dữ liệu ngày 17/11/2026** (F44). Release r4b vẫn là bản phục vụ cho tới
> khi có quyết định mới; bản ghi băm dưới đây dùng để tái lập. Trạng thái hiện hành: [docs/status/current.md](../status/current.md).

User duyệt ngày 16/11/2026: bộ Tree–Graph–Link dưới đây dùng cho mọi lượt dev và test kế tiếp. Không đổi release hay
cạnh khi chưa có quyết định mới. Băm từng file: [freeze-20261116-graph.json](freeze-20261116-graph.json) (33 file,
tổng `695c5036…`).

| Thành phần | Release | Ghi chú |
|---|---|---|
| Tree | `data/indexes/bookrag-aiteamvn-2048-v1-full-reviewed-20261026/citation-tree.json` | sha `76d8a9df…` |
| Graph v3 | `data/indexes/legal-rule-graph-v3-curated-r4b-20261116/` | 1.724 cạnh: r3 + 20 + 31 CURATED; edges `3c7289a9…` |
| Legal Rule Graph v1 | `data/indexes/legal-rule-graph-v1-curated-r3-20261030/` | không đổi |
| Link (GT-Link repair) | `data/indexes/gt-link-repair-v3-curated-r3-20261030/` | không đổi |
| Concept aliases | `data/indexes/concept-aliases-v2-curated-r3-20261030/` | không đổi |
| Concept equivalence | `data/indexes/concept-equivalence-v3-curated-r3-20261030/` | không đổi |

Nguồn cạnh CURATED: `D:/KLTN/VNU_node_relations.md` (20 cạnh nhận) và `D:/KLTN/report_quan_he.md` (31 cạnh nhận); quyết định
từng cạnh ở `data/reports/f38-legal-rule-graph-pairs/curated/review-20261115.json`, `review-20261116.json`. Cạnh DeepSeek
F38.4 không nằm trong bản này.

Profile phục vụ `RESEARCH_PROFILE_ENVIRONMENT` đọc `GRAPH_V3_FROZEN`; profile V7 lịch sử giữ r3. Code chưa commit/tag —
khi user commit, nên gắn tag cho commit chứa ADR-0129.
