# T140 — Khắc phục điểm nghẽn Adaptive (P0–P5)

16/10/2026. User duyệt giải pháp và chọn baseline đáp án native.
Quyết định: [ADR-0098](../docs/decisions/0098-adaptive-bottleneck-remediation.md).

## Mục tiêu bàn giao

Adaptive (router + Hybrid + Hierarchy, Qwen3.5-4B, AITeamVN) có Recall@5,
MRR@5, Final-context recall và điểm đáp án cao hơn HybridRAG, GraphRAG,
BookRAG-only native trên held-out T140, đo một lần sau khi khóa cấu hình trên dev.
Không hard-code câu hỏi/gold; mọi quy tắc phải tổng quát và có test.

## Chuỗi task và phụ thuộc

| Task | Nội dung | Phụ thuộc | Verification |
|---|---|---|---|
| T140A | Split dev/held-out, BookRAG-only trong benchmark, tài liệu protocol | — | test split tất định, không trùng, phân tầng; ruff/mypy |
| T140B | Clarification `APPLICABILITY_V1` | A | test pre-gate/ block-proof/ fail-open/ PROGRAM anchor; replay T138 0 call |
| T140C | Hybrid `FAMILY_V1` + grid RRF trên dev | A | test retriever; bảng grid offline dev; không đọc held-out |
| T140D | Hierarchy ordering V1 | A | test chapeau/ordering; offline replay planner đã lưu trên dev |
| T140E | Router V2 + escalation | B, C, D | test prompt/escalation; live dev retrieval |
| T140F | Đáp án Adaptive V2 (dedupe sources, verifier non-veto) | B | test payload/verifier; live dev answer |
| T140G | Native answer baselines (Hybrid/Graph/BookRAG) | **BLOCKED**: `standard_RAG` vắng | adapter test; live dev |
| T140H | Promote theo gate dev → held-out một lần → báo cáo | E, F, G | report + seals |

## Quy tắc đo

- Dev retrieval: Adaptive live (router thật) vs kết quả native T138 đã lưu cho
  100 câu T138 trong dev; nhánh ép (Hybrid/Hierarchy) đo offline/không LLM nếu có.
- Gate promote: trên dev không giảm bất kỳ metric retrieval chính nào của
  Adaptive so profile cũ, và cải thiện metric mục tiêu của thay đổi.
- Held-out: chạy một lần, giữ ERROR/CLARIFICATION trong mẫu số, báo cả gated
  và raw (evidence trước cổng).

## Envelope live (theo duyệt của user 16/10)

- Dev retrieval: ≤1000 Qwen call/lượt, ≤10/câu, ≤3 lượt; 0 judge, 0 generation.
- Dev answer: ≤3000 Qwen call/lượt, ≤20/câu, ≤2 lượt; judge DeepSeek ≤600 call.
- Held-out: một lượt retrieval + một lượt answer cùng cap trên; không retry cả
  câu, không resume/reset counter; dừng khi lỗi auth/config/3 lỗi transport liên tiếp.

## Blocker đang mở

- User chốt 16/10: baseline chỉ HybridRAG-only, GraphRAG-only, BookRAG-only;
  standard_RAG/B1 thừa, bỏ. Thư mục đã không còn (không bản sao trên C:/D:/Recycle
  Bin) nên không có gì để xóa; T140 bỏ B1 khỏi bảng so sánh.
- Nhưng hybrid_RAG import `standard_rag.*` (editable `../standard_RAG`) và dùng dense
  index `standard_RAG/artifacts/index-vietnamese-embedding`; Graph_RAG cũng dùng
  index đó (`shared_index_dir`). B2/B3 native không chạy lại được → chặn T140G và
  held-out. Không tự dựng lại baseline khi user chưa duyệt.
- **Đã giải quyết bằng T140R (user duyệt 16/10):** thư viện tái tạo trong
  `hybrid_RAG/standard_rag/`, gate parity 0 LLM PASS (B2 100/100, B3 97/97). Held-out
  retrieval native chạy được. Answer baseline native còn chờ duyệt adapter Qwen cho
  generator tái tạo (README gốc khóa DeepSeek) và định nghĩa BookRAG-only.

## Ghi chú tiếp nối dev answer (16/10)

Lượt dev answer 1 bị ngắt khi phiên kết thúc (V2 141/141, LEGACY 3/141). Tiếp nối
bằng `--resume-from` là cùng lượt 1: counter Qwen mang theo (không reset), judge cap
trừ cận trên số dòng đã ghi, dòng đã ghi không chạy lại; chỉ workflow dở pilot-008
(chưa có dòng) chạy lại, 2 call cũ vẫn tính. Còn 1 lượt dev answer. Quy tắc
"không resume" của held-out giữ nguyên.

## Quay về

Mỗi profile có cờ riêng; default cũ giữ nguyên tới khi gate PASS. Quay về bằng
cách đặt lại profile cũ; không xóa index `standard-v1-3` hoặc prompt cũ.
