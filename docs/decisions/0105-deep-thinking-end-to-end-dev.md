# ADR-0105: Đo đầu-cuối thinking của Qwen cho vai trò DEEP trên dev (T151)

Trạng thái: ACCEPTED (user chốt ngày 19/10/2026). Mở rộng [ADR-0069](0069-bounded-deep-thinking-diagnostic.md)
từ chẩn đoán 8 input cố định sang một lượt đo đầu-cuối có judge trên dev. Không đổi default runtime,
model, provider, retrieval, corpus, gold, scorer hay judge.

## Bối cảnh

- Điểm nghẽn đáp án là suy luận. Ở held-out T149, 34/36 câu trượt đã có đủ căn cứ. Ở T150I và T150K,
  model có ngưỡng đúng trong tay mà vẫn kết luận sai ("đúng 24 tín chỉ" bị coi là "quá 24").
- T109 (ADR-0069) chỉ thử 8 input cố định, không judge:
  - Có lợi ở 2 trường hợp, không giúp khi căn cứ bị thiếu.
  - Một call chạy 142 giây, dùng hết 16.384 token và không ra JSON.
  - Độ trễ trung vị tăng từ 3,1 lên 11,6 giây mỗi call.
  - Kết luận lúc đó: chưa đủ bằng chứng, giữ OFF.
- Ở V4 + Plan-and-Solve (T145H), 68/88 câu so sánh và tình huống chạy chế độ DEEP, còn 29/37 câu DIRECT
  chạy FAST. Bật thinking chỉ cho DEEP đánh đúng vào nhóm mục tiêu mà không làm chậm câu tra cứu đơn giản.
- Với dòng Qwen3, nhà phát triển khuyến nghị không dùng greedy decoding khi bật thinking vì dễ lặp.
  Dự án khóa temperature 0 (ADR-0045). User chọn thử temperature 0 trước.

## Quyết định

1. **Cấu hình (user chốt):** EmpirioLabs Qwen3.5-4B, `enable_thinking=true`, `thinking_budget=1024`,
   temperature 0, chỉ vai trò DEEP (sinh đáp án, sửa đáp án, kiểm chứng ở chế độ DEEP). Router, planner,
   FAST, rerank và support vẫn tắt thinking. Đây đúng là cấu hình opt-in của ADR-0069
   (`build_query_providers(..., development_deep_thinking=True)`). Không thêm biến môi trường.
2. **Thiết kế đo:**
   - V4 + `PLAN_SOLVE_V1`, toàn bộ 141 câu dev (125 grounded + 16 hành vi), dataset T146.
   - Chạy arm OFF hết 141 câu rồi mới chạy arm ON, mỗi lúc một runtime (máy 15,7 GB RAM; mỗi runtime nạp
     một model embedding). Nếu dừng giữa chừng, chỉ so các câu có ở cả hai arm.
   - Router và planner dùng chung bộ nhớ đệm, nên hai arm có cùng route và cùng retrieval.
   - Judge DeepSeek pinned `7025b82b…`. Không chạm held-out.
3. **Gate T151 (đặt trước khi chạy):**
   - Nhóm mục tiêu (SYNTHESIS ∪ SCENARIO): strict ON ≥ OFF + 0,03, và số câu thắng > số câu thua.
   - DIRECT không thấp hơn; số câu hành vi đúng không thấp hơn.
   - Verifier FAIL ≤ OFF + 2.
   - Số câu kết thúc bằng lỗi provider (cắt cụt, JSON hỏng) ở ON ≤ OFF + 2. Lỗi được ghi nhận, không
     chạy lại câu, không nâng ngân sách thinking.
   - Báo cáo kèm: token (prompt, completion, reasoning), độ trễ trung vị và p90 theo vai trò, tỷ lệ
     `finish_reason=length`.
4. **Envelope (user duyệt 19/10):** ≤ 1.100 call Qwen và ≤ 260 call judge cho T151. Dừng theo
   `DiagnosticBudget` hiện có (lỗi cấu hình/auth, 3 lỗi transport liên tiếp, thay đổi hợp đồng response,
   hạn 8 giờ).
5. **Kết quả:** đạt gate thì thinking DEEP vẫn là opt-in. Bật mặc định, chạy held-out hay thử
   temperature 0,6 đều cần user quyết định mới. Trượt gate thì giữ OFF và báo cáo như kết quả âm.

## Hệ quả

- Harness mới `edu_law_eval.t151_thinking_dev` (freeze, preflight, run). `wrap_diagnostic_providers` có
  thêm tùy chọn chỉ cho phép thinking ở vai trò DEEP; mặc định vẫn từ chối mọi provider có thinking.
- Receipt dưới `tmp/t151/`. Không commit raw output.
- **Rủi ro:**
  - Temperature 0 với thinking có thể gây lặp và cắt cụt; gate đã tính lỗi này.
  - Độ trễ tăng là chi phí thật cho bản demo, phải nêu trong báo cáo.
  - 141 câu vẫn nhỏ so với dao động sinh: T150K cho thấy đổi prompt làm khoảng 15/77 câu đổi kết quả.

## Kết quả 19/10/2026

T151 trên 141 câu dev: strict grounded 0,840 → 0,920; nhóm mục tiêu 0,807 → 0,920 (thắng 13/thua 3); DIRECT 0,919 = 0,919; hành vi 3 → 6; verifier FAIL 7 = 7; lỗi provider 1 = 1; không call nào bị cắt cụt; độ trễ DEEP trung vị 4,1 → 14,3 s, completion token ≈ 5,5×. **Đạt cả 6 tiêu chí gate.** 885 Qwen / 247 judge. Thinking DEEP vẫn opt-in;
held-out, bật mặc định hay đổi temperature chờ user. [Báo cáo](../operations/t151-deep-thinking-20261019.md).

## Held-out 19/10/2026

Audit mù 36 mục khớp judge 30/36 (mức tăng dev sau hiệu chỉnh +0,091). Held-out một lần: held-out 159 câu: strict grounded 0,769 → 0,860; nhóm mục tiêu (103) 0,709 → 0,806 (+0,097, thắng 16/thua 6); DIRECT (40) 0,925 → 1,000; hành vi 2 → 3; verifier FAIL 11 → 7; lỗi provider 2 → 1; 1/275 call DEEP bị cắt cụt; 1.038 Qwen/276 judge. **Đạt cả 6 tiêu
chí.** Thinking DEEP vẫn opt-in đến khi user quyết định bật mặc định.

## Nguồn

- [ADR-0069](0069-bounded-deep-thinking-diagnostic.md), [báo cáo T109](../operations/t109-bounded-thinking-20261011.md).
- [EmpirioLabs Qwen3.5-4B](https://docs.empiriolabs.ai/models/qwen3-5-4b): `enable_thinking`, `thinking_budget`.

## Quyết định 19/10/2026: bật mặc định (user chốt)

User: "Chốt có bật thinking DEEP làm mặc định cho cấu hình khóa luận". Runtime tự dựng provider (API/demo) bật
thinking cho vai trò DEEP khi provider là EmpirioLabs (`enable_thinking=true`, `thinking_budget=1024`, temperature 0).
Đường quay về: `EMPIRIOLABS_DEEP_THINKING=0`. Harness thí nghiệm tự truyền cờ tường minh nên các phép đo cũ tái lập
được. Router, planner, FAST, rerank, support vẫn non-thinking.
Triển khai (T156): `query_factory.runtime_deep_thinking` + `build_workflow_runtime` khi tự dựng provider. Các CLI cũ
dựng runtime trực tiếp từ env (`answer_comparison`, `development_quality_check`, `retrieval_comparison`) nay chạy với
mặc định mới; muốn tái lập số liệu trước 19/10 thì đặt `EMPIRIOLABS_DEEP_THINKING=0` (retrieval không bị ảnh hưởng).
