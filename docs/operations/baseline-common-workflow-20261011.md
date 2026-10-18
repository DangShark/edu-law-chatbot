# T115B/C — canonical bridge và common workflow

**Bước tiếp theo 11/10:** [T110C audit/protocol v2](development-unit-audit-20261011.md)
đã sửa ancestor-visible bridge và freeze snapshot mới chờ duyệt. Native body thiếu
tiêu đề của một số Điều khi so full-node text; chưa mở phép đo chính. Các receipts/
test counts/hash bên dưới là checkpoint B/C trước audit, giữ nguyên lịch sử.

11/10/2026. Hoàn tất implementation/verification **offline**; chưa chạy phép đo
Qwen/DeepSeek thật, chưa có bằng chứng Adaptive vượt baseline. T115 tổng thể và
T110C vẫn mở đến khi duyệt corpus/unit/điều kiện so sánh.

## 100/512 chunk là của phương pháp nào?

Kho `D:/base_line_KLTN/standard_RAG/artifacts/index-vietnamese-embedding/chunks.jsonl`
có 512 chunk, dùng chung cho B1 Dense, B2 Hybrid và B3 GraphRAG. Graph dùng chunk
store để resolve graph evidence, **không dùng dense query encoder**. Đây không
phải 100 chunk riêng của Adaptive/BookRAG.

Diagnostic T115A so **toàn text của chunk** với text Clean Tree sau NFC/casefold/
loại whitespace: 412 khớp, 100 chưa khớp, gồm 47 của 2010, 21 của 2014, 32 của
2022. Khác boundary, heading/chân trang, nội dung con xen giữa và part split có
thể làm phép so này thất bại. Không suy từ đó rằng 100 chunk sai pháp lý; cũng
không suy 412 chunk khớp đã được người rà phê duyệt.

## T115B: bridge không thay nội dung truy hồi

`canonical_chunk_bridge.py` ánh xạ document + segment quyết định/quy chế + Điều/
Khoản/Điểm sang **node có thật**. Phân biệt `d` và `đ` (`point_d`/`point_dd`),
không dùng suffix `_occ2` để đoán nội dung. Citation/path/page lấy từ nguồn
canonical, không lấy trang Markdown hoặc PDF extraction support.

- Native chunk ID, text, score và rank được giữ; không thay bằng toàn Điều, không
  merge part để làm unit lớn hơn, không thêm text legal vào prompt từ mapping.
- Hit phải khớp text, source và mọi metadata nguồn của collection đã pin. Chỉ
  cho phép bổ sung các trace fields đã có trong retriever gốc (dense/BM25/RRF,
  graph entities/path); không cho thay document/Điều/Khoản/Điểm.
- Citable descendants chỉ gồm node có excerpt hoặc toàn bộ source fragments
  hiện trong chunk. Source metadata không tự trở thành evidence đã truy hồi.
- Metric dùng **native chunk ID làm ranking unit**, canonical IDs làm coverage.
  Hai part cùng node không bị dedup mất một part; scorer chỉ cộng fragments
  trong cùng document, theo protocol `2.2-fragment-visible-context` hiện hành.
- Node không ánh xạ được bị chặn, không fuzzy-match hay fallback sang Điều khác.

Audit dữ liệu thật: **512/512 có địa chỉ canonical**, không có unmapped ID.
**500/512 chứa đủ excerpt/fragments của node đích** theo scorer; 12 part còn lại
không được credit toàn node khi đứng riêng. Đây là hai phép kiểm khác nhau với
412/512 whole-chunk match của T115A, không phải tăng điểm benchmark hay xác nhận
pháp lý. Không sửa Tree/Graph/Mapping/index hoặc source baseline.

Receipt local: `tmp/t115/canonical-bridge-native-smoke-v1.json`. Đã convert cả
512 chunk và gọi public native retrievers: B1/B2/B3 trả 100/100/69 hits trong
smoke dùng **synthetic query vector**, text nguyên vẹn và hash 57 source/artifact
baseline không đổi. Không coi ranking/coverage smoke này là chất lượng retrieval.

## T115C: điều kiện COMMON_WORKFLOW

`common_baseline_workflow.py` dùng chính `AdaptiveWorkflow` cho clarification,
router/domain check, generation, verifier và tối đa hai semantic repairs.
Baseline chỉ thay context-preparer bằng native retriever đã audit:

| Method | Retriever | Escalation sang BookRAG |
|---|---|---|
| B1_DENSE | Dense gốc | Không |
| B2_HYBRID | Dense + BM25 + RRF gốc | Không |
| B3_GRAPH | Entity matching + graph traversal gốc | Không |
| ADAPTIVE | Router Hybrid/Hierarchy đang hoạt động | Giữ bounded escalation hiện tại |

`HYBRID_RAG` trong forced baseline workflow là transport/presentation grounded
chung; **không đổi identity B3 thành Hybrid hoặc Hierarchy**. B3 empty giữ empty.
Native pipeline `ask`, generator/logger cũ không được gọi. Runtime public cho
phép mượn cùng provider roles và encoder đã hash-validate, không nạp model thứ hai.

Điều kiện phải được duyệt T110C trước live:

- Query-time EmpirioLabs `qwen3-5-4b`, temperature0, thinking/web false, timeout240,
  transport retries0. Cùng **DEEP non-thinking role/max_tokens16384** cho generator/
  verifier/repair của cả bốn method; không để planner chọn budget lớn riêng Adaptive.
  DEEP ở đây là lớp budget, không bật thinking. Decision/planner1024 như protocol.
- Budget context36.000 UTF-8 bytes, chọn nguyên unit; native scope filter và
  document-balanced selection được khai báo. Không cắt giữa text, không expansion
  canonical cho native. Native top_k100 thay final top_k5 gốc; Hybrid gốc dùng
  `max(20, top_k)` nên candidate breadth cũng thành100. Đây là adaptation phải
  báo rõ, không gọi ranking này là kết quả baseline nguyên cấu hình cũ.
- Native chunk, Adaptive article/family có kích thước khác nhau. @5 là native-unit
  metric; final-context recall và bytes phải báo riêng. Không tự duyệt common-unit
  parity hoặc legal equivalence chỉ từ mapping.
- Web runtime không bật override này: vẫn giữ FAST/DEEP/routing/context mặc định.
  Adapter workflow lịch sử chỉ mở rộng signature tương thích, mặc định không đổi.

`baseline_comparison.py` runner serial lưu vào **folder mới** dưới `tmp/`:
manifest/profile/source+artifact hashes, START/FINISH, cases, context snapshots,
raw native retrieval context, selected generator context, native/selected metrics,
PRE draft và POST response riêng. `RAW_BASELINE_CONTEXT` là receipt retrieval,
**không phải RAW_BASELINE answer từ generator cũ**; không trộn hai điều kiện.

`common_answer_judgment.py` dùng lại builder judge chung, xuất
`judge-inputs.jsonl` cho hai stages; method/route không vào payload judge. Judge
profile giữ official DeepSeek `deepseek-flash`, temperature0. Hiện **NOT_SCORED**:
chưa gọi judge hoặc tự coi contract smoke là legal accuracy. Saved-judgment
orchestration/calibration ở T116–T118; không dùng runner ba nhánh Modal lịch sử
để chấm hoặc relabel output bốn method mới.

Runner giữ đủ Cartesian product method/case, kể cả workflow ERROR/no-answer.
Source/sample/protocol/scorer/judge drift bị chặn trước network; input hashes
được kiểm trước/sau run. Không overwrite/resume/best-of. Lỗi eval ngoài workflow
sẽ để lại run dang dở/START receipt, không tự gọi inference lại hoặc báo COMPLETE.

Freezer mới ghi `commonWorkflowProfile` có version, role/budget, top_k100,
native-unit/coverage policy và hai giới hạn no-expansion/no-fallback. Runner từ
chối lock v1 cũ chưa có profile này, dù operator bật live/review flags; phải
freeze folder mới. Snapshot cũ không bị sửa hoặc tự coi là đã duyệt.

## Cách dùng sau khi duyệt T110C

Runner chỉ dùng environment của process, không tự đọc `.env`; không có key trong
manifest. `--protocol-reviewed` là operator attestation sau review, **không phải**
tool tự phê duyệt protocol/gold. Chưa chạy live lệnh dưới trong lần này:

```powershell
uv run --locked --offline edu-law-eval baseline-comparison --help
# Chỉ sau khi duyệt snapshot protocol mới và nạp environment của process:
uv run --locked --offline edu-law-eval baseline-comparison `
  --baseline-root D:/base_line_KLTN `
  --protocol-dir tmp/t110/protocol-v2 `
  --output-dir tmp/t115/common-answers-v1 `
  --confirm-live-api --protocol-reviewed
```

Không dùng folder v1 để ghi đè protocol sau khi bổ sung điều kiện T115. Snapshot
v2 là bước tiếp theo của T110C, chưa được tạo/phê duyệt trong lần triển khai này.

## Verification

- RED trước GREEN cho bridge, common workflow, runner và blinded stage inputs;
  regression Hybrid/Graph trace metadata đã tái hiện trên native smoke thật.
- Fake parity receipt `tmp/t115/common-workflow-fake-v1/`: 4 method/case pairs,
  4 decision calls, 8 generation/verifier calls; messages giống nhau khi context
  giống nhau; 8 stage-specific judge inputs. Chỉ synthetic contract, không quality.
- Mutation `any → all` làm yếu kiểm nguồn metadata: **2 test FAIL**, rồi restore
  đúng SHA-256 `5DDB79EC43CD2A19324E6478BEAF26E56EE29AB63C4DC8F0FD034F4D13A9C389`.
- Focused B/C **25 PASS**; V-E + V-A **289 PASS**; root cuối **1.429 PASS**,
  một Starlette/httpx deprecation warning; Ruff PASS, strict mypy **181 source files PASS**.
- Hash Tree v1.1/Graph v4.2/Mapping v4.2/Graph v5/Mapping v5 không đổi; không đọc
  credential, gọi API, deploy Modal, fine-tune, ACD hoặc ghi vào checkout ngoài workspace.
