# T145 — Chọn router bằng thực nghiệm + sinh đáp án có graph cho nhánh BookRAG

Quyết định: [ADR-0102](../docs/decisions/0102-adaptive-routing-and-graph-augmented-generation.md).
User chốt 17/10/2026: (1) router V3 hay theo ý tưởng gốc (V4) phải chọn bằng phân tích + thử nghiệm;
(2) mở lại đánh giá đáp án: Qwen cho router/planner/sinh đáp án, judge DeepSeek V4.1 Flash API chính
thức; (3) graph-pool cho BookRAG nếu là bản tốt nhất (đúng: bằng R@5/MRR, FCR cao hơn).

## Mục tiêu bàn giao

Cấu hình AdaptiveRAG khóa trên dev: router (V3 hoặc V4) + Hybrid T141 + BookRAG graph-pool + sinh
đáp án nhánh BookRAG (A0…A4 chọn theo gate); bảng retrieval và đáp án trên dev, phần đóng góp của
graph tách riêng; đề xuất held-out cho user duyệt.

## Chuỗi task

| Task | Nội dung | Phụ thuộc | LLM | Verification |
|---|---|---|---|---|
| T145A | ADR-0102, task plan, plan/todo, Specification | — | 0 | Tài liệu đồng bộ |
| T145B | Khóa retrieval BookRAG: `configs/retrieval/bookrag-ranking-v1.yaml` (graph-pool), runtime trỏ Graph v2 cho profile; test nạp config | A | 0 | Test, ruff, mypy; replay offline khớp receipt T144D2 |
| T145C | Router V4 (OFF) theo ý tưởng gốc; V3 đã có | A | 0 | Test prompt/fallback |
| T145D | Preflight provider (cấu hình, không in key) + freeze input dev | B, C | 0 | Receipt hash |
| T145E | `GRAPH_CONTEXT` builder tất định + prompt; `PLAN_SOLVE`; `FEW_SHOT`; profile OFF, chỉ nhánh BookRAG | B | 0 | Test builder (chỉ quan hệ trong context, trỏ E#, giới hạn dòng), test contract prompt, verifier giữ nguyên; regression |
| T145F | Live dev retrieval: router V3 vs V4 (route, R@5/MRR/FCR, phân bố route theo loại câu) | D | Qwen | Receipt; gate retrieval |
| T145G | Live dev đáp án, retrieval cố định (lưu từ F, nhánh BookRAG): A0 COMPACT_V2, A1 +graph, A2 +plan-solve, A3 +few-shot, A4 tất cả; judge DeepSeek + kiểm tất định + audit mù 24 mẫu | E, F | Qwen + DeepSeek | Receipt; gate đáp án |
| T145H | Đầu-cuối dev: V3 vs V4 với biến thể đáp án thắng → chọn router | G | Qwen + DeepSeek | Receipt; quyết định |
| T145I | Báo cáo dev, đề xuất held-out (chờ user) | H | 0 | Báo cáo, status |

## Envelope đề xuất (chờ user duyệt trước F)

| Bước | Qwen (EmpirioLabs) | DeepSeek judge |
|---|---:|---:|
| T145F retrieval 2 router × 125 câu | ≤ 600 | 0 |
| T145G 5 biến thể × ~88 câu nhánh BookRAG | ≤ 1.800 | ≤ 500 |
| T145H 2 router × 125 câu đầu-cuối | ≤ 1.300 | ≤ 300 |
| Tổng | ≤ 3.700 | ≤ 800 |

Mỗi lượt có `RetrievalBudget`/`DiagnosticBudget`: ≤ 20 Qwen/câu, dừng khi lỗi auth/config hoặc 3 lỗi
transport liên tiếp; không retry cả câu, không reset counter, không chuyển budget dư; temperature 0,
thinking OFF; held-out bị từ chối.

## Quy tắc

Chỉ dev để chọn; ví dụ few-shot tự viết, không lấy từ benchmark; nhãn loại câu chỉ để chấm. Judge
provisional: không gọi là chứng nhận pháp lý. Không đổi Hybrid, Tree, Graph v2, gold, scorer.
