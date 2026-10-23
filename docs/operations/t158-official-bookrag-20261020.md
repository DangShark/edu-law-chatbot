# T158 — Code BookRAG gốc trên Tree/Graph/Mapping của mình (20/10/2026)

Quyết định: [ADR-0110](../decisions/0110-official-bookrag-comparison.md). Harness `edu_law_eval.t158_official_bookrag`
(+ `t158_report`), receipt `tmp/t158/run-v2/` (freeze, journal, `*/cases.jsonl`, `*/judged.jsonl`, `report.json`;
không commit). Mẫu 50 câu do user chốt.

## 1. Repo gốc hoạt động như thế nào

Repo `sam234990/BookRAG` (VLDB 2026, commit `5ddf9eb`). Hai giai đoạn:

**Offline — BookIndex = (Tree, KG, GT-Link)**

- Tree: MinerU tách PDF thành node `title`/`text`/`table`/`image` (index_id = vị trí, root 0), có tóm tắt node.
- KG: LLM trích entity/quan hệ theo từng node cây với danh sách entity type cố định; ER (gradient) gộp entity theo
  (tên thường, TYPE); mỗi entity giữ `source_ids` = các node cây chứa nó (đó chính là GT-Link / mapping).
- Entity VDB: Chroma lưu embedding của chuỗi `"Name: …\nType: …"` của từng entity.

**Online — `GBCRAG.generation` (Core/rag/gbc_rag.py)**

1. Planner (`gbc_plan.TaskPlanner`, 1–2 call JSON): phân loại `simple` / `complex` / `global`. `complex` → tách thành
   các câu con `retrieval` độc lập + một bước `synthesis`; `global` → bộ lọc cấu trúc (section/page/table/image) và
   phép gộp COUNT/LIST/SUMMARIZE/ANALYZE.
2. Với mỗi câu con `retrieval` (`_retrieve`):
   - Extract: VDB lấy 5 entity gần câu hỏi → LLM trích entity của câu hỏi (được gợi ý 5 entity đó) → khớp tên chính
     xác hoặc khớp VDB với ngưỡng khoảng cách cosine 0,3 (ép lấy 1 nếu không có).
   - Select_by_Entity: entity → node cây (GT-Link) → tổ tiên ở `select_depth` = các "section" được liên kết.
   - Select_by_Section: LLM xem tiêu đề + đường dẫn của mọi section còn lại và chọn thêm section bổ sung.
   - Phạm vi = các subtree của section đã chọn; đồ thị con KG = entity gắn vào node trong phạm vi.
   - Graph_Reasoning: thêm cạnh ngữ nghĩa (cosine ≥ phân vị 85% của cạnh sẵn có), PPR (alpha 0,5) với seed là entity
     đã nối; điểm node cây = tổng điểm PPR của entity gắn vào node.
   - Text_Reasoning: reranker Qwen3-Reranker (4B trong paper) chấm từng node trong phạm vi.
   - Skyline_Ranker: giữ các node không bị trội trên (điểm graph, điểm text); nếu ít hơn top-k (10) thì lấy hợp của
     top 5 graph và top 5 text. Ngữ cảnh là tập node này, không xếp theo độ liên quan.
3. Sinh (`gbc_answer.AnswerAgent`): chia evidence thành các prompt ≤ ngân sách token, mỗi prompt một câu trả lời
   từng phần, rồi gộp (map/reduce); câu `complex` tổng hợp các câu trả lời con theo bước `synthesis`; `global` map theo
   từng node rồi reduce. Prompt chung chung ("Please refer to the following background information…"), không yêu cầu
   trích dẫn, không có clarification, abstention hay verifier.

Khác biệt cấu trúc với nhánh BookRAG trong Adaptive: code gốc là một pipeline tự trị (planner → selector → PPR +
reranker + Skyline → map/reduce), đơn vị evidence là từng node cây; nhánh của mình dùng family (Khoản + Điểm), text
retrieval dense + BM25 + RRF (graph trọng số 0 trong top 5), ngữ cảnh khoảng 36 KB, sinh có trích dẫn +
Plan-and-Solve + verifier/repair.

## 2. Cách chạy code gốc trên index của mình

(xem ADR-0110: provider ở biên, cây gộp 3 quy chế, select_depth = Điều, v2 = Graph v2 + Mapping, v3 = LRG v1 +
GT-Link, thinking cho call sinh văn bản, reranker 0.6B trên GPU.)

## 3. Kết quả

(điền sau khi chạy xong)

**21/10/2026:** phần kết quả của T158 được thay bằng [báo cáo T159 E2](t159-e2-official-ladder-20261021.md) (bậc 0 =
`OFFICIAL_LRG` đủ 50 câu, cùng `OFFICIAL_GV2`, và các bậc version-aware). Mục 3 ở trên không còn được điền.
