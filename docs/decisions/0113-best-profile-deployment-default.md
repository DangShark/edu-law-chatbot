# ADR-0113: Cấu hình tốt nhất làm mặc định của app; dừng T161 Rule-Chain (T162)

Trạng thái: ACCEPTED, phần "mặc định của app" bị thay bởi [ADR-0119](0119-final-research-configuration-and-metrics.md) ngày 07/11/2026 (profile giữ tên `ADR_0113_PROFILE_ENVIRONMENT` cho harness T163). Gốc: ACCEPTED (user 23/10/2026: "back về phiên bản tốt nhất … V4 + Plan-and-Solve + thinking DEEP", chọn
"đổi mặc định code"). Thay mục "chưa promote" ở [system-overview §6](../architecture/system-overview.md#6-cấu-hình-mặc-định-runtime-và-cấu-hình-tốt-nhất).
Dừng hướng chuỗi suy luận của [ADR-0112](0112-legal-rule-graph-v2-rule-chain.md) (user 23/10: "bỏ hướng làm chuỗi
suy luận này"); hướng khóa luận tiếp theo chờ user nêu lại. Task: T162 trong [todo](../../tasks/todo.md).

## Bối cảnh

1. Cấu hình tốt nhất đã đo (T145, T151/T156): router V4, BookRAG `PLAN_SOLVE_V1`, thinking DEEP, ranking
   `GRAPH_PRIOR_V1` + graph pool, `ARTICLE_MERGE_V1`, Hybrid `FAMILY_V1`, `COMPACT_V2`, `APPLICABILITY_V1`. Trước đây chỉ bật
   qua biến môi trường; mặc định code là LEGACY, nên app chạy LEGACY nếu `.env` không đặt các biến này. Chưa promote vì
   T147 trượt tiêu chí A2 (pilot-238).
2. T161 (LRG v2) dựng xong lần 1 nhưng G0 trượt: nối nhóm dev 0,453 < 0,60; audit L3 0,767; benchmark chỉ khoảng 6% câu
   cần chuỗi thật, 88% câu phụ thuộc phiên bản. Bỏ TEXT khỏi nhánh BookRAG làm tụt retrieval (dev: R@5 0,950 → 0,830,
   MRR 0,937 → 0,698, FCR 0,995 → 0,961). Chi tiết: plan/todo T161E.
3. Harness đánh giá (56 nơi gọi `build_workflow_runtime`) dựa vào mặc định LEGACY của factory; đổi mặc định ở factory làm
   receipt đã khóa không tái lập được.

## Quyết định

1. `BEST_PROFILE_ENVIRONMENT` + `deployment_environment()` trong `workflow/runtime.py`; app ASGI (`apps/api/main.py`)
   dùng nó: biến đã đặt trong môi trường/`.env` luôn thắng, biến chưa đặt lấy cấu hình tốt nhất. Đặt một biến về `LEGACY`
   (ví dụ `ADAPTIVE_ROUTER_PROFILE=LEGACY`) là quay lại hành vi cũ của biến đó.
2. Mặc định của factory `build_workflow_runtime` **không đổi** (LEGACY) để mọi harness và receipt cũ giữ nguyên.
   `apps/api/development_smoke.py` (smoke T109B lịch sử) không đổi.
3. T161: dừng phần chạy live (G1/G2/held-out không làm). Code LRG v2, bộ câu chuỗi, fixture phiên bản và build
   `data/reports/t161-legal-rule-graph-v2/` giữ làm hồ sơ; không nối runtime. L4 (phiên bản) và L2 có thể dùng làm tư liệu
   phân tích nếu hướng mới cần.

## Kiểm chứng (23/10, 0 LLM)

- Test: `test_runtime.py` (cấu hình tốt nhất qua `deployment_environment`, factory vẫn LEGACY),
  `query_api/tests/test_api_entrypoint.py` (app dùng cấu hình tốt nhất; biến đặt tay thắng).
- Runtime dựng từ `deployment_environment({})`, planner phát lại, dev 125 câu: BookRAG R@5 0,9500 / MRR 0,9369 / FCR 0,9953;
  Hybrid 0,9371 / 0,9345 / 0,9991 — khớp số đã ghi của cấu hình tốt nhất (T144/T145).

## Hệ quả

- App/web mặc định chạy cấu hình tốt nhất: gọi router V4 và thinking DEEP nên chậm hơn LEGACY (DEEP trung vị khoảng 14 s
  so với 4 s, T151) và tốn call hơn.
- Rủi ro đã biết của cấu hình này: lỗi A2 T147 (pilot-238) vẫn còn; verifier/repair không đổi.
- Quay về: đặt các biến `ADAPTIVE_*` tương ứng về `LEGACY` trong `.env`, hoặc revert thay đổi ở `apps/api/main.py`.
