# Rà flow Adaptive RAG — 02/10/2026

**Snapshot trước khôi phục T78.** Hiện trạng sau implementation/verification
nằm tại [báo cáo khôi phục](../operations/adaptive-hybrid-restoration-20261002.md).
Các mô tả “hiện tại” bên dưới là thời điểm audit trước thay đổi, không phải
policy runtime ADR-0043 đã triển khai.

## Kết luận

Runtime hiện tại **không còn Adaptive retrieval hai nhánh** như yêu cầu của
người thực hiện. Nó giữ Clarification, routing phạm vi và generator/verifier,
nhưng mọi câu grounded đều chạy một BookRAG retriever. Khôi phục Hybrid online
là thay đổi wiring/dispatch/prompt và test, không chỉ đổi nhãn route.

Người thực hiện xác nhận lại ngày 02/10/2026: phương pháp phải là **LLM router
chọn Hybrid RAG hoặc Hierarchy RAG**. BookRAG chỉ thay implementation của nhánh
Hierarchy, không thay cả Adaptive workflow. T78 ghi kế hoạch khôi phục; chưa
triển khai trong lần rà này. ADR-0042 mô tả bản đã phát hành, không phải yêu cầu
đích mới. Không cần người thực hiện xác nhận lại yêu cầu này.

## Flow đang chạy, theo code

```text
Web / API question + context
  → Clarification + document/cohort scope
  → Routing phạm vi
      ngoài phạm vi → từ chối cố định, không retrieval/generation
      trong phạm vi → HIERARCHICAL_RAG (bị ép)
  → BookRAG planner (FPT, question-only)
  → query embedding AITeamVN
  → dense entity/family + graph/PPR + Skyline + multi-query fusion
  → chọn tree-family evidence, tối đa 36.000 byte UTF-8
  → kiểm coverage document
  → grounded generator (DeepSeek, FAST hoặc DEEP)
  → kiểm citation/số học/ngữ nghĩa
  → PASS: render answer/citations
     chưa đạt: tối đa 2 repair trên context hiện có, kiểm lại
     vẫn chưa đạt: ABSTENTION
```

Clarification có thể trả câu hỏi làm rõ và kết thúc trước routing. Generator
FAST/DEEP là chế độ sinh, **không phải** hai nhánh retrieval. Hierarchy hỗ trợ
tìm căn cứ có liên hệ/cấu trúc; suy luận tình huống thuộc trách nhiệm LLM sinh.

## Bằng chứng implementation

| File | Hiện trạng xác minh |
| --- | --- |
| `apps/api/main.py` | Runtime factory gọi `build_workflow_runtime`. |
| `packages/query_api/src/edu_law_api/app.py` | Answer và stream gọi cùng `runtime.workflow.answer`. |
| `packages/rag_engine/src/edu_law_rag/workflow/runtime.py` | Chỉ tạo `BookRAGRetriever`, truyền một `retriever` cho workflow; source resolver không aggregate Điều. |
| `packages/rag_engine/src/edu_law_rag/workflow/routing.py` | Prompt chỉ cho Hierarchy/General; multi-document bypass LLM và trả Hierarchy; output Hybrid của LLM cũng bị ghi lại thành Hierarchy. |
| `packages/rag_engine/src/edu_law_rag/workflow/engine.py` | Chỉ giữ `self._retriever`; `_prepare_evidence` không chọn retriever theo route. Repair không retrieval lại. |
| `packages/rag_engine/src/edu_law_rag/workflow/contracts.py` | Enum `HYBRID_RAG`/`HYBRID_ONLY` còn tồn tại, nhưng enum không chứng minh nhánh online hoạt động. |
| `packages/eval_harness/src/edu_law_eval/legacy_retrieval/standard.py` | Hybrid thực chất vẫn có: dense + BM25 sparse + weighted RRF, document filter; hiện chỉ là implementation offline tên lịch sử `StandardRetriever`. |
| `packages/rag_engine/tests/workflow/test_bookrag_workflow.py` | Có test yêu cầu output Hybrid bị đổi thành Hierarchy. Đây là regression khóa single-retriever policy, cần thay khi T78 triển khai. |
| `packages/rag_engine/tests/workflow/test_adaptive_routing.py` | Import router lịch sử từ `edu_law_eval.legacy_workflow`, không kiểm router online. |

Root/package README và Specification có phần lịch sử hai nhánh nằm dưới đoạn
ADR-0042; đọc riêng phần lịch sử dễ hiểu nhầm trạng thái. T78 phải đồng bộ chúng,
không dùng README/enum làm bằng chứng runtime.

## Dữ liệu/embedding

- `data/indexes/bookrag-aiteamvn-2048-v1/manifest.json`: AITeamVN revision
  `dea33aa1ab339f38d66ae0a40e6c40e0a9249568`, 1.024 chiều, no-prefix,
  normalized, max 2.048; 726 family + 3.664 entity vector theo manifest.
- `data/indexes/standard-v1-3/manifest.json`: 164 Article points, cùng model,
  revision/dimension/prefix/max length; sparse `Qdrant/bm25`.
- Config flat hiện có lexical weight 10/dense weight 1 và reranker DISABLED.
  Đây là cấu hình lịch sử để khởi đầu kiểm chứng, không coi là tối ưu đã chứng minh.
- Index `standard-v1` (MiniLM 384) và `standard-v1-2` (bqbbao6 768) còn local,
  không được runtime BookRAG sử dụng. Chưa xóa trong lần audit/plan này.
- Không tái sinh Tree/Graph/Mapping hoặc sửa ba canonical PDF để khôi phục nhánh.

## Verification lần rà này

```powershell
uv run --locked --offline pytest packages/rag_engine/tests/workflow/test_bookrag_workflow.py packages/rag_engine/tests/workflow/test_runtime.py -q --basetemp=tmp/t78-flow-audit-tests -p no:cacheprovider
uv run --locked --offline edu-law-rag bookrag-verify
```

Kết quả: **7 passed**; bundle verification PASS: 1.513 tree node, 1.475 provision,
3.667 graph node, 2.726 semantic edge. Không gọi LLM thật, không đọc `.env`,
không sửa implementation và không xóa data/model. Các test này xác nhận policy
hiện tại, **không** chứng minh router đã đáp ứng yêu cầu hai nhánh.

Kế hoạch và acceptance: T78 trong [plan](../../tasks/plan.md) và
[todo](../../tasks/todo.md).
