# ADR-0098 — Khắc phục điểm nghẽn Adaptive sau T138 (T140)

16/10/2026. **ACCEPTED** — user duyệt toàn bộ giải pháp P0–P5 trong chat ngày
16/10/2026 và chọn baseline đáp án **native** như trong `D:\base_line_KLTN`.

## Bối cảnh

T138 (100 câu grounded, retrieval-only): Adaptive Recall@5 0,5692 / Final-context
recall 0,6438, thấp hơn B2 Hybrid 0,8962 / 0,9829. Phân tích raw T138 và T132C:

1. **Cổng clarification hai pha (ADR-0054)** là nguyên nhân chính: 35/100 câu
   bị pre-gate đánh `required=true`, **0/35 được thả** (24 ERROR schema ở
   `clarification_grounding`, 11 CLARIFICATION vô căn cứ); 65/65 câu còn lại
   READY. Cả 35 câu đều đã xác định được quy chế áp dụng (năm quy chế/khóa).
   Release phải nộp proof (`release.kind/inputQuote/evidenceRefs`) nên Qwen-4B
   quyết định đúng vẫn bị loại (ví dụ pilot-037). Evidence trước cổng ở 35 câu
   này xấp xỉ R@5 0,94/FCR 1,00 (xấp xỉ theo nodeId, lạc quan ~0,02).
2. **Hybrid nội bộ** dùng `ARTICLE_ONLY` (164 vector) và RRF dense:lexical 1:10
   chọn từ 16 câu với encoder MiniLM-384 (ADR-0008); encoder hiện là
   AITeamVN-1024 nhưng trọng số chưa chỉnh. READY Hybrid R@5 0,908 < B2 0,933.
3. **Hierarchy** đủ căn cứ (FCR 1,00) nhưng R@5 0,784: đoạn mở đầu của Điều bị
   xếp như heading phụ ở cuối context, family đầu mỗi văn bản được ép lên top.
4. **Router** chỉ dùng hai cặp reason↔route, confidence ≥0,75, escalation 0 lần.
5. **Tầng đáp án** (T132C): prompt generation median 30,6k token, verifier phủ
   quyết hội; theo judge 15 PRE-pass→POST-fail, 0 chiều ngược.

## Quyết định

1. **Protocol đáp án:** baseline so sánh chính là pipeline **native** của
   `D:\base_line_KLTN` (retrieve → generator riêng của từng baseline) trên cùng
   Qwen3.5-4B/EmpirioLabs và AITeamVN. COMMON_WORKFLOW (T110–T132C) chuyển thành
   ablation/lịch sử, không còn là điều kiện chính. Retrieval-only giữ native
   retrievers và scorer 2.2 như T138.
2. **Tách dev/held-out cho đợt T140** (`data/benchmarks/t140-split-v1.json`):
   dev = 130 câu đã phân tích ở T138/T132C + 11 câu behavior phân tầng; held-out
   = phần còn lại. 285/300 câu đã từng qua hệ thống trước đây, nên held-out chỉ
   có nghĩa "không dùng để thiết kế/tune trong T140", không phải chưa từng thấy.
   Mọi tuning chỉ dùng dev; held-out chạy một lần sau khi khóa cấu hình.
3. **Clarification `APPLICABILITY_V1`** (thay phần gate của ADR-0054):
   - Pre-gate tất định: đã xác định quy chế áp dụng (văn bản/khóa/năm tuyển sinh
     từ câu hỏi hoặc context) thì không gọi LLM và không pending.
   - Post-gate đảo nghĩa vụ chứng minh: **chặn** phải có requirement trích
     nguyên văn evidence (khớp khoảng trắng); **thả** không cần proof.
     Slot PROGRAM chỉ hợp lệ khi quote nêu loại chương trình.
   - Fail-open: output lỗi sau retry → trả lời có điều kiện, không ERROR.
4. **Hybrid `FAMILY_V1`:** đơn vị là 726 legal family cấp khoản của bundle
   T128 (cùng Tree, cùng vector AITeamVN đã có), dense + BM25 + RRF k=60;
   trọng số và candidate limit chọn trên dev, ghi bảng grid đầy đủ.
5. **Hierarchy ordering V1:** family Điều có thân văn bản riêng là bằng chứng
   hạng nhất; thứ tự cuối theo điểm liên quan, bảo đảm phủ văn bản bằng cách
   chèn sau các family có điểm cao hơn thay vì ép lên đầu.
6. **Router V2:** mặc định Hybrid; Hierarchy cho phụ thuộc cấu trúc rõ; bật
   escalation khi evidence Hybrid yếu. Few-shot chỉ lấy từ dev.
7. **Đáp án Adaptive V2:** bỏ text lặp trong `citableSources`; verifier không
   phủ quyết toàn bộ — repair thất bại thì giữ bản nháp đã qua kiểm tất định.

Mọi profile mới mặc định OFF cho tới khi đạt gate trên dev: không giảm Recall@5,
MRR@5, Final-context recall của Adaptive so profile cũ và cải thiện metric mục
tiêu; sau đó mới đổi default, giữ profile cũ để quay về. Không đổi corpus, gold,
scorer, model hoặc embedding; không dùng ID câu hỏi/gold trong runtime.

## Hệ quả

- ADR-0054 còn hiệu lực cho candidate union/atomic packing; phần gate
  "release cần proof/fail closed" bị thay thế khi `APPLICABILITY_V1` được bật.
- ADR-0008 (ARTICLE_ONLY, 1:10) là lịch sử cho nhánh Hybrid nội bộ khi
  `FAMILY_V1` được promote; index `standard-v1-3` giữ để tái lập.
- 3/11 câu CLARIFICATION gold có năm/khóa (pilot-039/217/240) sẽ nhận câu trả
  lời có điều kiện thay vì hỏi lại; đánh đổi được ghi và đo riêng.
- `D:\base_line_KLTN\standard_RAG` vắng mặt ngày 16/10 (sau T138). Native
  B1/B2 không chạy lại được tới khi user khôi phục; dev retrieval dùng kết quả
  native đã lưu của T138 (retriever tất định, input đã hash).
- Bổ sung 16/10 (user chốt): tập baseline khóa luận chỉ gồm HybridRAG-only,
  GraphRAG-only và BookRAG-only; B1 Dense/standard_RAG bị bỏ khỏi so sánh. Vì
  HybridRAG/GraphRAG native dùng code và dense index của standard_RAG, việc chạy
  lại hai baseline này vẫn cần khôi phục hoặc một quyết định tái tạo riêng.
- Bổ sung 16/10 (user duyệt, T140R): tái tạo thư viện `standard_rag` bên trong
  `hybrid_RAG` (thư viện dùng chung, không phải baseline). Chunk store/manifest khớp
  byte hash đã khóa; vectors encode lại cùng encoder (parity điểm ≤3e-6); native
  B2/B3 tái lập đúng thứ tự top-k của receipt T138 (0 LLM). Prompt generator native
  là bản tái tạo và phải được nêu khi báo cáo đáp án baseline.
  [Hồ sơ](../../../base_line_KLTN/hybrid_RAG/standard_rag/RECONSTRUCTION.md) ngoài repo;
  receipt trong repo `tmp/t140/native-restore-v1/receipt.json`.

[Plan T140](../../tasks/t140-adaptive-remediation-plan.md) ·
[Phân tích T138](../operations/retrieval100-20261016.md)
