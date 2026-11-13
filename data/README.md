# Bản đồ artifact dữ liệu

## Hiện hành 28/10/2026 — Tree v1-2 và benchmark v2.3 (T165)

Mọi thành phần dưới đây dựng trên cùng `processed/clean-tree-v1-2.json`:

| Thành phần | Đường dẫn | Ai dùng |
| --- | --- | --- |
| Benchmark | `benchmarks/edu-law-benchmark-v2.3.json` (+ manifest, split; chuỗi dựng v2 → v2.1 → v2.2 → v2.3 giữ đủ để tái lập hash) | Đo hiện hành |
| Tree | `processed/clean-tree-v1-2.json` | Hybrid, BookRAG, benchmark v2.3 |
| Index Hybrid | `indexes/standard-v1-4` (`configs/retrieval/standard-v1-4.yaml`) | App, nhánh Hybrid |
| Bundle BookRAG | `indexes/bookrag-aiteamvn-2048-v1-full-reviewed-20261026` (`bookrag-v1.yaml`) | App, nhánh Hierarchical |
| Bundle xếp hạng | `indexes/bookrag-aiteamvn-2048-v2-aligned-20261026` (`bookrag-ranking-v1.yaml`) | `GRAPH_PRIOR_V1` |
| Dữ liệu Graph/Link chốt (T164-R, 31/10) | `indexes/legal-rule-graph-v1-curated-r3-20261030`, `legal-rule-graph-v3-curated-r3-20261030`, `gt-link-repair-v3-curated-r3-20261030`, `concept-aliases-v2-curated-r3-20261030`, `concept-equivalence-v3-curated-r3-20261030` (promote 31/10 sau đo live; r2 `*-curated-r2-20261028` là đường quay về, r1 lịch sử) | `R3_HIERARCHICAL` (`t164_q4_answers --retrieval r3`) |
| Graph quy tắc v1 / v3 (trước r2) | `indexes/legal-rule-graph-v1-20261026`, `indexes/legal-rule-graph-v3-20261026` | Harness T163/T164, đường quay về |
| GT-Link | `indexes/gt-link-repair-v2-20261026` (T164, trước r2), `-v1-20261026` (T163 F9/native) | `FINAL_HIERARCHICAL`, hồ sơ T163 |
| Khái niệm | `indexes/concept-equivalence-v3-20261027` (chốt), `concept-aliases-v1-20261026`, `concept-cards-v1-20261026` (`tree-rebase`), `concept-equivalence-v1-20261026` (profile Q4 của T164) | `FINAL_HIERARCHICAL`, T163/T164 |
| Model | `model_cache/bookrag-aiteamvn-dea33aa1`, `model_cache/fastembed` | Dense + BM25 |

Giữ thêm vì code/test còn dùng (không phải pointer runtime): `clean-tree-v1-1.json` (dựng benchmark v2,
`standard-v1-3`), Graph/mapping v4.2, `indexes/standard-v1`/`-v1-2`/`-v1-3`, `bookrag-aiteamvn-2048-v1`,
`-v1-full-reviewed-20261015`, `-v2-aligned-20261017`, `legal-rule-graph-v1-20261018` (harness T140–T161 và test),
`graph_extraction/` v1–v6 (pipeline Graph v4), `reports/` T128/T143/T150/T161/T163/T164 và `clean-tree-v1-2`
(provenance của release đang dùng).

T165 (28/10) chuyển 36 mục không còn dùng (8.460 file, 511 MB) sang `D:\archive-KLTN\data\` giữ nguyên đường dẫn tương
đối: Graph v5 (`processed/*-v5*`, `graph_extraction/bookrag-v5`, `reports/bookrag-v5`, report v5), bản nháp 25/10,
`concept-equivalence-v2`/`v2-verified`/`v4`, `legal-rule-graph-v3-20261024`, bundle T127, `standard-v1-2` index, pilot
v4.2/v5, report T127/T133, `graph_extraction/_archive`. Danh sách và sha256 từng file:
`D:\archive-KLTN\data-moved-20261028.{list.txt,sha256}`. Khôi phục: chép mục cần dùng về đúng đường dẫn cũ.
[Receipt](../docs/operations/workspace-cleanup-20261028.md).

## Lịch sử 15/10/2026 — serving bundle full review T128 (đã thay bằng bản 20261026)

Runtime đọc `configs/retrieval/bookrag-v1.yaml`, hiện trỏ
`data/indexes/bookrag-aiteamvn-2048-v1-full-reviewed-20261015/`:

- `citation-tree.json` và `source/trees/*/{legal-records,tree}.json`: Tree nhập
  BookRAG tương thích `processed/clean-tree-v1-1.json`.
- `source/graph.json`: rà đủ 3.667 node/2.726 cạnh ngữ nghĩa; sửa 38 node,
  ngừng dùng 6 node, loại thêm 179 cạnh và đổi loại/hướng 3 cạnh. Serving còn
  3.661 node/2.540 semantic edges; raw giữ rejected records để audit.
- `source/full-review.json`, `source/full-review-notes.json`, `manifest.json`:
  ledger 10.057 records, quyết định primary AI review và lineage/hash.
- `source/vector-review.json`/`vectors.npz`: re-embed 28 label rows bằng pinned
  AITeamVN2048; mọi family/remaining entity rows giữ nguyên. Mapping/crosswalk
  giữ nguyên; Hybrid vẫn `standard-v1-3`.

Parent T127 `bookrag-aiteamvn-2048-v1-reviewed-20261015` và original
`bookrag-aiteamvn-2048-v1` giữ nguyên cho lịch sử/rollback. Mục v4.2/v5
bên dưới là danh mục processed lịch sử, **không còn là pointer runtime**.
[ADR0092](../docs/decisions/0092-full-source-reviewed-bookrag-graph.md),
[báo cáo T128](../docs/operations/t128-full-graph-review-20261015.md).
Đây là rà nghĩa theo nguồn do AI thực hiện, không chứng nhận pháp lý hoặc tăng
điểm đã đo. Source caveats/literal variants giữ trong report; audit/review T127
được copy nguyên byte là hồ sơ lịch sử, không phải count/coverage T128.

## Benchmark gộp T95 (06/10/2026)

`benchmarks/gold-300-candidates-v1.json` thay ba dataset riêng: 1–200 pilot v2,
201–250 v8, 251–300 scenario v9. Chỉ đổi caseId của hai nhóm 50, giữ nội dung;
268 grounded/11 clarification/21 insufficient. [Danh mục](benchmarks/README.md)
và [mapping nguồn](../docs/operations/gold-300-merge-20261006.manifest.json).
Lock v8 lưu lịch sử trong archive; mục T94 bên dưới là snapshot trước gộp.

## Benchmark sau T94 (06/10/2026)

`benchmarks/` giữ pilot200 v2, gold50 v8, scenario50 v9, JSON Schema/standards,
framework/approval lock và development fixture đang dùng. [README](benchmarks/README.md)
là danh mục active. 24 hồ sơ và dataset lịch sử được chuyển nguyên byte sang
`output/archives/benchmark-history-20261006/`; kế hoạch tiến độ sang `tasks/`.
[Receipt giữ/chuyển/xóa](../docs/operations/benchmark-cleanup-20261006.manifest.json)
cung cấp mapping/hash. Không chuyển điểm cũ sang gold mới hoặc đổi approval.

`data/main_data/` là corpus canonical bất biến. `data/interim_markdown/`,
`data/graph_extraction/`, `data/reports/` và `data/indexes/` có provenance riêng;
không coi chúng là cache chỉ vì là dữ liệu dẫn xuất.

## `data/processed/` — bộ đã lưu, lịch sử trước serving bundle

Thư mục này giữ 5 file (28/10, T165): Tree hiện hành `clean-tree-v1-2.json` và bộ lịch sử
`clean-tree-v1-1.json`, `clean-graph-v4-2.json`, `entity-tree-mapping-v4-2.json`,
`review-correction-v4-2.manifest.json`. Sáu file Graph v5 thử nghiệm đã chuyển sang `D:\archive-KLTN\data\processed\`
cùng nhánh gradient ER (user bỏ 28/10). Không tráo Tree v1.1 vào thí nghiệm lịch sử vì hash và nội dung nguồn khác nhau.

## Bản lịch sử và khôi phục

22 Tree/Graph/mapping/manifest cũ được chuyển nguyên byte đến
`../output/archives/legacy-processed/`; ZIP dự phòng là
`../output/archives/legacy-processed-pre-v4-2-2026-09-17.zip`. Hai vị trí này
được Git bỏ qua, phải sao lưu cùng workspace nếu cần tái lập R2/v1–v4.1.
Đã đối chiếu SHA-256 từng file trong thư mục với ZIP: 22/22 khớp.

Các config và R2 lock lịch sử vẫn giữ nguyên byte/hash và có thể tiếp tục ghi
đường dẫn `data/processed/...` cũ. Retrieval loader chỉ chuyển đường dẫn cũ
thuộc danh sách cho phép sang archive khi bản gốc vắng mặt; manifest/report lịch
sử không bị sửa lại. Lệnh CLI cũ nên truyền đường dẫn archive một cách tường
minh. Nếu cần kiểm thử đúng đường dẫn gốc, có thể chép **đúng file cần dùng**
từ ZIP về `data/processed/` rồi dọn lại sau; không dùng nhầm chúng làm mặc định.

## Báo cáo hiện hành và lịch sử

`reports/` giữ 4 file ở gốc (28/10, T165): quality/topology/HTML Graph v4.2 và hợp đồng đối soát benchmark v2
(`t163-benchmark-v2-source-audit-20261026-contract.md`), cùng các thư mục provenance T128/T143/T150/T161/T163/T164 và
`clean-tree-v1-2`. Report v5, pilot v4.2/v5, route dev v1, QC gold-pilot-20 và T127/T133 đã chuyển sang
`D:\archive-KLTN\data\reports\`.

38 report lịch sử (35 file ở gốc và 3 file từ `_archive/` cũ) nằm nguyên byte
trong `../output/archives/legacy-reports/`; ZIP dự phòng là
`../output/archives/legacy-reports-complete-2026-09-17.zip`. SHA-256 khớp
38/38. R2 lock v1/v2 vẫn kiểm đúng hash các report được chuyển; nội dung khóa
không thay. Archive bị Git bỏ qua: mang theo khi tái lập thí nghiệm cũ.

`data/graph_extraction/_archive/` (cleanup 30/08) đã chuyển sang `D:\archive-KLTN\data\graph_extraction\` (T165).
Không xóa corpus, gold, artifact hiện hành hay archive khi chưa kiểm consumer
và hash. Xem ADR-0028 và ADR-0029.
