# ADR-0104: Xây lại graph và mapping thành Legal Rule Graph v1 (Graph v3), phục vụ suy luận đáp án (T150)

Trạng thái: ACCEPTED (user duyệt hướng ngày 18/10/2026); chưa triển khai. Đây là "cách 2 — xây lại
graph" mà [ADR-0100](0100-graph-v2-structured-upgrade.md) để dành. Kế thừa
[ADR-0101](0101-bookrag-graph-usage-and-ranking.md), [ADR-0102](0102-adaptive-routing-and-graph-augmented-generation.md),
[ADR-0103](0103-heldout-promotion-and-behavior-task.md). Schema:
[legal-rule-graph-v1-schema](../specs/legal-rule-graph-v1-schema.md). Task plan:
[T150](../../tasks/t150-legal-rule-graph-plan.md).

Tên: trong trao đổi gọi là **Graph v3**. Tên chính thức là **Legal Rule Graph v1 (LRG v1)**, release
`legal-rule-graph-v1-*`, vì "Graph v3/v4" đã được dùng cho các vòng sửa cũ (INDEX-024, INDEX-030).

## Bối cảnh

**Kết quả trên benchmark chính** (T149, dataset T146 `5d94e440…`):
- Adaptive V4 có retrieval tốt nhất: 0,9567 / 0,9253 / 0,9904.
- Đáp án held-out đạt strict 0,748. Nhóm so sánh chỉ 0,613, nhóm tình huống 0,708.
- 34/36 câu trượt đã có đủ căn cứ trong context (FCR = 1). Điểm nghẽn nằm ở suy luận, không ở retrieval.

**Đo graph/mapping đang dùng** (bundle `v2-aligned-20261017`, 18/10, 0 LLM):
- **Graph phần lớn là bản sao của Tree.** 1.475/3.667 node là PROVISION (chính các node cây), và
  3.664/7.494 cạnh là `MAPPED_TO`.
- **Có hub cấp văn bản.** 3 node DOCUMENT có bậc 1.439 / 1.222 / 1.007, trong khi bậc trung vị là 3.
  PPR dồn xác suất vào các hub này. Vì vậy khi đưa graph vào xếp hạng, MRR BookRAG cũ tụt còn 0,83
  (ADR-0101).
- **Khái niệm không được dùng chung.** 1.333/1.548 LEGAL_CONCEPT chỉ nối 1 điều khoản. Tên khái niệm
  là cụm mô tả dài, nên nó là nhãn tóm tắt của từng khoản chứ không làm cầu nối giữa các khoản.
- **Thiếu quan hệ pháp lý cần cho suy luận.**
  - 204 node chứa ngưỡng (không dưới, tối đa…), nhưng graph không có trường điều kiện, ngưỡng hay hệ
    quả.
  - Chỉ có 12 cạnh `EXCEPTION_TO` và 98 cạnh `REFERS_TO`.
  - APPLICABILITY_SCOPE lẫn nhiễu, ví dụ "Sau mỗi học kỳ".
- **Mapping phiên bản dựa vào heuristic.** `CORRESPONDS_TO` (T143) được sinh từ độ giống embedding
  hoặc tên trùng. Nó cho biết "hai đoạn giống nhau", không cho biết quy định thay đổi thế nào.
- **Graph đóng góp nhỏ.**
  - T144 chọn trọng số graph β = 0 và λ = 0; graph-pool chỉ thêm 0,002 FCR.
  - Đưa evidence map vào prompt (T145 A1) tăng strict 0,675 → 0,714 nhưng trượt gate vì verifier.

**Đặt kỳ vọng.** Trong các paper GraphRAG/BookRAG, graph phát huy ở câu nhiều bước và câu tổng hợp.
Corpus ở đây nhỏ (3 văn bản) và câu hỏi nêu rõ quy chế, nên trần cải thiện retrieval còn khoảng
4 điểm R@5. Giá trị chính của graph ở đây nằm ở khâu suy luận.

## Quyết định

1. **Mục tiêu (user chốt):**
   - Chính: tăng strict của nhóm SYNTHESIS_COMPARISON và SCENARIO_CALCULATION.
   - Phụ: retrieval.
2. **Xây mới graph và mapping, giữ nguyên Tree.**
   - Tree, citation, family vectors, corpus và embedding không đổi.
   - LRG v1 không sao chép cây. Mỗi entity hoặc cạnh gắn với node cây bằng `nodeId` và trích dẫn
     nguyên văn.
   - Không có node DOCUMENT trong traversal; văn bản chỉ là thuộc tính.
3. **Ba lớp dữ liệu** (chi tiết ở schema):
   - **Concept vocabulary:** bộ khái niệm chuẩn hóa dùng chung cho cả 3 văn bản, có alias và nhóm.
     Khái niệm quá chung (ví dụ "sinh viên") được đánh dấu `STOP` và không dùng khi lan truyền.
   - **Rule card cho từng đơn vị quy định:**
     - Loại quy tắc, chủ thể, điều kiện.
     - Ngưỡng có cấu trúc (đại lượng, phép so sánh, giá trị số, đơn vị).
     - Hệ quả, ngoại lệ, thẩm quyền và thời hạn.
     - Mỗi trường có `quote` là chuỗi con của văn bản node và kèm offset.
   - **Quan hệ:**
     - `ABOUT` (rule → concept).
     - `REFERS_TO` và `EXCEPTION_TO`, đã resolve tới node.
     - `CORRESPONDS_TO` phiên bản mức Điều/Khoản/Điểm, có `changeType` và danh sách thay đổi cấu trúc
       (trước/sau, kèm trích dẫn).
4. **Cách trích xuất:**
   - LLM là **DeepSeek V4.1 Flash** (`deepseek-flash`, API chính thức), temperature 0, JSON schema.
     Đây là bước build offline; Qwen vẫn lo mọi vai query-time.
   - Ứng viên sinh tất định: regex cho dẫn chiếu/ngoại lệ/ngưỡng; embedding và cặp T143 cho mapping.
     LLM xác minh và điền cấu trúc.
   - Code kiểm mọi output: quote phải là chuỗi con, số phải xuất hiện trong quote, mọi ID phải resolve.
     Output không đạt bị loại, không được "sửa cho khớp".
   - Output LLM là dữ liệu không tin cậy. Ledger khóa hash nguồn, prompt và output thô.
5. **Ngân sách và điểm dừng DeepSeek:**
   - User không đặt trần số call.
   - Retry tối đa 2 lần cho lỗi transport, 1 lần cho JSON sai schema. Không retry cả batch.
   - **Dừng để điều tra** khi: lỗi auth/config; 3 lỗi transport liên tiếp; hoặc trong cửa sổ 50 call
     gần nhất, tỉ lệ lỗi (transport + output bị loại) > 10%. Chỉ chạy tiếp sau khi đã tìm ra nguyên
     nhân và ghi vào plan/todo.
6. **Dùng LRG trong Adaptive** (chỉ nhánh HIERARCHICAL_RAG, OFF tới gate):
   - **Sinh đáp án:** thêm khối `ruleCards` và `versionDiff`, dựng tất định từ LRG, chỉ cho các node
     đang có trong context. Đi kèm Plan-and-Solve. Profile mới là `RULE_GRAPH_V1`.
   - **Verifier (tùy chọn, arm riêng):** đối chiếu số và ngưỡng trong đáp án với rule card.
   - **Retrieval (phụ, arm riêng):** mở rộng ứng viên theo concept, dẫn chiếu và mapping, bỏ qua concept
     `STOP`. Gate no-loss theo ADR-0101.
   - Graph v2 và cấu hình V4 hiện tại giữ nguyên làm mốc và đường quay về. Bật hoặc tắt LRG bằng biến
     môi trường.
7. **Đánh giá** (user chốt dùng `gold-300-candidates-v1.json`, chưa làm tập test mới):
   - **Nội tại (bắt buộc trước khi dùng):**
     - 100% record của release đạt schema, quote và resolve.
     - Agent audit có phân tầng: ≥ 120 rule card, ≥ 80 cặp mapping, toàn bộ `REFERS_TO` và
       `EXCEPTION_TO`.
     - Precision tối thiểu 0,90 cho trường của rule card; 0,95 cho `changeType` của mapping, cho
       dẫn chiếu và cho ngoại lệ.
   - **Dev (chọn cấu hình):**
     - Đo trên câu dev mà V4 gửi sang BookRAG.
     - Mốc: chạy lại PLAN_SOLVE_V1 trên dataset mới (đáp án dev T145 được chấm trên bản cũ).
     - **Gate A:**
       - Strict(SYNTHESIS ∪ SCENARIO) của arm LRG ≥ mốc + 0,03 và số câu thắng > số câu thua.
       - DIRECT không thấp hơn mốc.
       - Số verifier FAIL ≤ mốc + 2.
       - Câu hành vi không giảm.
     - **Gate R** (nếu dùng arm retrieval): R@5 và MRR ≥ V4; FCR ≥ V4 − 0,006.
   - **Held-out:** chạy một lần sau khi đã chọn xong trên dev. Đây là lần dùng thứ 3 của held-out;
     báo cáo phải ghi rõ, kèm giới hạn. Tiêu chí như Gate A. Đáp án V4 + PLAN_SOLVE trên held-out
     (T147, dataset mới) dùng lại làm mốc.
   - Judge giữ nguyên: DeepSeek `deepseek-flash`, temperature 0, prompt hash đã khóa.
8. **Promote** chỉ khi đạt gate held-out, và do user quyết định. Không đạt thì giữ OFF và báo cáo
   trung thực.

## Hệ quả

- **Không đổi:** corpus, gold, scorer, judge, embedding, Tree, Hybrid, router V4, Graph v2 bundle.
- **Thêm mới:**
  - Module `edu_law_rag.retrieval.rule_graph` (contract, validator, build, publish, loader).
  - CLI `edu-law-rag rule-graph-*`.
  - Release dưới `data/indexes/legal-rule-graph-v1-<YYYYMMDD>/`.
  - Ledger và output thô dưới `data/reports/t150-legal-rule-graph/`.
- **Rủi ro:**
  - LLM trích sai nội dung pháp lý. Giảm bằng quote bắt buộc, kiểm bằng code và audit.
  - Không tăng được strict. Khi đó báo cáo phát hiện, không hạ gate.
  - Held-out không còn sạch (lần dùng thứ 3).
- Số Qwen call cho đo đáp án theo envelope trong task plan; user duyệt riêng phần này.

## Phụ lục 18/10/2026 — tinh chỉnh điểm dừng DeepSeek (ACCEPTED: user đồng ý 18/10)

Quyết định 5 đếm mọi lần output bị loại vào cửa sổ 10%/50. Thực tế T150D/E: các validator (trích nguyên văn, đơn vị,
mốc thời hạn, câu neo phiên bản) loại 10–25% lần gọi đầu ở đuôi khó, nhưng lần retry có phản hồi sửa được gần hết
(rule card v2: 719/726 family hợp lệ). 11 lần dừng liên tiếp đều được điều tra; không lần nào là lỗi hệ thống của
provider hay prompt hỏng — đó là validator hoạt động đúng. Tinh chỉnh: cửa sổ chỉ đếm **lỗi transport và đơn vị
còn hỏng sau retry**; giữ nguyên dừng ngay khi lỗi cấu hình/auth, 3 lỗi transport liên tiếp, retry tối đa, ledger và
RESUME có ghi chú. Ngưỡng chất lượng (precision audit) không đổi. Nếu user không đồng ý, quay về định nghĩa cũ bằng
cách bỏ `_window_events` trong `calls.py`.

## Kết quả 18/10/2026

Release `legal-rule-graph-v1-20261018` đạt audit lần 2 (rule 0,975; mapping 0,975; dẫn chiếu 0,985) sau khi audit lần 1
trượt và pipeline được sửa (không hạ ngưỡng). Đo dev T150I: `RULE_GRAPH_V1` 0,779 vs mốc 0,792; nhóm mục tiêu 0,781 = 0,781;
Gate A trượt → theo quyết định 8 giữ OFF, không chạy held-out. [Báo cáo](../operations/t150-legal-rule-graph-20261018.md).

T150K (user chọn 18/10) `RULE_CHECK_V1` = Plan-and-Solve + phép so ngưỡng tất định từ rule card + kiểm mâu thuẫn sau sinh vào vòng repair (chỉ BookRAG). Đo dev cặp `tmp/t150/dev-v2`: PLAN_SOLVE_V1 chạy lại 0,805 (khớp 76/77 câu với baseline T150I) vs RULE_CHECK_V1 0,792; nhóm mục tiêu 0,795 → 0,781; thắng 7/thua 8; DIRECT 4/4 = 4/4; verifier FAIL 4 → 5 → Gate A trượt, giữ OFF, không chạy held-out. Không thay đổi gate, scorer hay benchmark.
