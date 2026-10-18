# T115A — native baseline inventory và interface read-only

Trạng thái: **T115A hoàn tất offline; T115 toàn phần chưa hoàn tất.** Đây là
audit/connection smoke, không phải kết quả chất lượng hoặc chứng minh Adaptive
vượt baseline. Không đọc/sửa `.env`, gọi provider, tải/re-embedding model,
ghi vào checkout baseline, hay thay corpus/Tree/Graph/Mapping của Adaptive.

## Checkout và thuật toán đã xác minh

| Method | Checkout dưới `D:/base_line_KLTN/` | Public runtime | Retriever gốc |
|---|---|---|---|
| B1_DENSE | `standard_RAG` | `standard_rag.runtime:load_pipeline` | Dense cosine flat |
| B2_HYBRID | `hybrid_RAG` | `hybrid_rag.runtime:load_pipeline` | Dense + BM25 + RRF |
| B3_GRAPH | `Graph_RAG` | `kg_rag.runtime:load_pipeline` | Entity matching + bounded graph traversal |

B3 không phải BookRAG và không gọi dense encoder khi query. Graph được tạo
trước bằng cấu hình extraction riêng; không đổi nó khi nối query-time.
Graph `PUBLISHED_AUTO_REVIEWED`, `human_reviewed=false` không là chứng nhận đúng
pháp lý. Empty graph hits giữ rỗng, không fallback sang method khác.

`baseline_inventory.py` audit read-only và pin 57 source/config/artifact files.
`native_baselines.py` load public runtime, inject cùng một embedder cho B1/B2,
`generator=None`, chỉ gọi `pipeline.retriever.retrieve`. Không gọi pipeline
`ask`/`retrieve` vốn có logger/generator cũ. Log settings trỏ vào main repo
`tmp/` nhưng không được ghi. Import scope tắt bytecode, kiểm module origin,
restore path/bytecode và đóng suite kể cả khi lỗi. Interface chỉ cho CLI serial
với checkout do operator chọn, không cho request/API input chọn plugin path.

## Encoder và corpus: điều gì đã, chưa được chứng minh

- Native Dense active: `standard_RAG/artifacts/index-vietnamese-embedding`.
- Native BM25 active: `hybrid_RAG/artifacts/bm25-vietnamese-embedding`.
- Graph dùng chunk store Dense active qua settings explicit, không dùng default
  legacy `standard_RAG/artifacts/index`.
- Cả ba native method chia sẻ 512 chunks, ba logical document và fingerprint
  `9bc526a3384777778da297159ed8db34aaf5053fc5c23882e53e37b6a2d44cb2`.
- Dense profile khớp AITeamVN/Vietnamese_Embedding, revision
  `dea33aa1ab339f38d66ae0a40e6c40e0a9249568`, dimension1024, sequence2048,
  không query/passage prefix. Không cần rebuild những artifact này cho T115A.
- Hash native document tính trên decoded `utf-8-sig` text/universal newline
  theo code gốc; hash byte file pin riêng. Graph manifest dùng hash JSON
  sorted/compact, không phải hash byte `graph.json`.

**Cùng logical corpus không đồng nghĩa cùng extraction/chunk unit.** Native
unit có cả Điều/Khoản/Điểm/part; internal Adaptive Hybrid dùng ARTICLE_ONLY,
Hierarchy dùng grouped families. Không thay native B2 bằng internal Hybrid
của Adaptive hoặc đổi tên Hierarchy-only thành B3.

Diagnostic NFC + casefold + bỏ khoảng trắng tìm toàn văn 412/512 native chunks
trong concat node text theo document của Clean Tree v1.1; 100 chưa khớp.
Đây **không** là 100 lỗi pháp lý: có chunk chứa phần ban hành/header/footer,
khác dấu/boundary hoặc extraction. 412 text match cũng **chưa** xác nhận node,
page, source fragment hay applicability. ID mapping lịch sử không tự chứng
minh mọi nội dung chunk đều có canonical citation đã xác minh.

## Artifact và verification

- `tmp/t115/baseline-inventory-v1.json`: file hashes, method identity, model
  contract, toàn bộ unmatched IDs; `evaluationReady=false`.
- `tmp/t115/native-runtime-smoke-v2.json`: ba public runtime load và retrieve
  được, source/artifact hashes trước–sau không đổi, không tạo native log.
  **Dense query dùng synthetic unit vector**, không gọi AITeamVN inference;
  đây là wiring smoke, không phải recall/relevance/answer accuracy.
- `native-runtime-smoke-v1.json` giữ nguyên nhưng **không dùng**: PowerShell
  stdin làm mất dấu câu hỏi. v2 dùng Unicode escapes trong ASCII input để bảo
  toàn câu hỏi; không sửa output v1 để che lỗi môi trường.
- TDD: hai module thiếu ở RED; shape/BOM-newline failures tái hiện riêng trước
  khi sửa. 29 focused cases PASS sau hardening.
- Final root verification: **1403 PASS**, 1 warning Starlette/httpx hiện hữu,
  182,66 giây, bao gồm V-E/V-A và 29 cases mới trên source cuối. Lượt regression
  trước hardening: 1400 PASS; V-E + V-A riêng trước ba shape cases: 261 PASS.
- Ruff PASS; strict mypy Python3.12 PASS, 177 source files.
- Mutation encoder guard `any` → `all`: 6 cases FAIL đúng kỳ vọng; restore đúng
  SHA256 `C537CDF5DBA932E2B48840B627A563A6838DB3627B712176E7AB56C84D96A994`.

```powershell
$env:UV_CACHE_DIR = 'D:/edu-law-chatbot/tmp/uv-cache'
uv run --locked --offline pytest -q --basetemp=tmp/t115/pytest-final -p no:cacheprovider
uv run --locked --offline ruff check packages/rag_engine packages/eval_harness packages/query_api
uv run --locked --offline mypy --python-version 3.12 packages/rag_engine/src packages/eval_harness/src packages/query_api/src
```

`git diff --check` thấy blank line EOF ở phần README đã thay đổi trước lát T115A;
không sửa unrelated hunk. T115A thêm section đầu README, không cleanup worktree.

## Phần còn lại của T115

1. **T115B:** xây bridge theo document/segment/Điều/Khoản/Điểm và source
   fragments thực sự visible. Không thay chunk bằng full article, tự credit
   covered IDs hoặc bỏ chunk chưa khớp để làm điểm đẹp. Lưu riêng trường hợp
   không map được; review unit/corpus trong T110C trước phép đo.
2. **T115C:** nối native retriever vào common-workflow generator/clarification/
   calculation/verifier dùng Qwen EmpirioLabs. Test fake-provider parity,
   method identity, budget và pre/post-verifier trước khi chạy live.
3. Báo riêng RAW_BASELINE (native generator cũ) với COMMON_WORKFLOW. Raw score
   lịch sử không được so trực tiếp với Adaptive mới để tuyên bố ưu thế.

Chưa có common-workflow comparison runner hoặc live comparison mới từ T115A.
Không dùng runner Modal/QWEN_REMOTE lịch sử để gắn nhãn EmpirioLabs. Giữ T115
mở cho đến khi B/C đạt acceptance và verification tương ứng.
