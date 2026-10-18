# Audit hardcode và nguy cơ overfit T82/T84

Ngày 04/10/2026. Theo yêu cầu người dùng: đọc code, chạy probe/test offline và
đính chính tài liệu. Không thay runtime, corpus, gold, model hoặc gọi Modal.
Finding về intent dưới đây **chưa sửa** trong lần audit này.

## Kết luận

**Có heuristic viết cố định và có nguy cơ overfit do phát triển trên cùng pilot.**
Trong phạm vi nguồn query đã kiểm, chưa phát hiện lookup đáp án/case gold để
điều khiển retrieval/generation. Điều này không chứng minh không overfit: sửa
prompt, regex, ranking và selection sau khi xem lỗi benchmark cũng là thích
nghi với dữ liệu development, dù không fine-tune trọng số LLM.

97,91% finalContextRecall là development retrieval, không phải held-out hoặc
độ chính xác trả lời/pháp lý. Báo cáo T84 đã ghi development; audit bổ sung
lý do và finding ngoài test hiện hành.

## Heuristic và hằng số

| Vị trí | Hành vi và giới hạn |
| --- | --- |
| `workflow/question_scope.py`, `_RULE_LOOKUP` | Cụm từ học cải thiện, rút môn, GPA, tốt nghiệp, điểm chữ… được mở rộng khi debug câu lỗi; có nguy cơ khớp quá mức/bỏ sót paraphrase. |
| Cùng file, `_LIMITED_CONDITION` / `_PERSONAL_ELIGIBILITY`; `clarification.py:67` | Regex có quyền bypass LLM clarification. Đã tái hiện xử lý sai phủ định. |
| `workflow/literal_context.py` | Alphabet `ABCDF`, marker chuyển đổi, guard 160 ký tự. Bắt đầu từ lỗi B+; không chứa bảng đáp án nhưng phụ thuộc dạng diễn đạt. |
| `workflow/evidence_focus.py` | Guard 160 ký tự, n-gram 2/3 từ, heading 100 ký tự; chưa có chứng minh tối ưu trên held-out. |
| `retrieval/bookrag/profile.py` | Các marker comparison/enumeration/threshold/exception đã có; heuristic theo miền. |
| `retrieval/bookrag/operators.py` | Hằng số RRF 20 và ưu tiên proof trước support heading; chính sách chung, chưa có ablation held-out. |
| Router/budget/schema | Confidence 0,6; 36.000 UTF-8 text bytes; tối đa 20 claims/part là giới hạn vận hành/chính sách, không phải đáp án hoặc hyperparameter tối ưu đã chứng minh. |
| Corpus IDs và decision-number/year mapping | Phù hợp ba document khóa. Audit này không xác nhận mọi suy luận applicability theo năm là đúng pháp lý. |

Atomic clause/point packing, lexical candidates và document citation coverage
là thay đổi chung. Nhưng lựa chọn các thay đổi sau khi xem lỗi pilot vẫn làm
pilot mất tính độc lập của test set. Không thể khẳng định mọi cải thiện sẽ giữ
nguyên trên câu mới.

## Truy vết gold và kiểm nguồn

- Factory `workflow/runtime.py` tải config, index/tree/canonical sources và
  provider, không tải benchmark cho đường query. Router nhận question, context
  và documentScope, không có nhãn expected route/evidence hoặc đáp án gold.
- `eval_harness/retrieval_comparison.py` dùng labels khi preflight kiểm dữ liệu
  và chấm sau retrieval. `workflow.retrieve` nhận question, context rỗng và
  override theo variant, không nhận căn cứ gold để chọn kết quả.
- Đính chính câu cũ “runtime không nhận caseId”: harness nhúng case ID trong
  `request_id` để đối soát. Engine đã rà dùng ID cho response/correlation,
  không đưa ID vào prompt hoặc quyết định chọn nhánh/tìm căn cứ.
- `workflow/route_pilot.py` đọc expectedRoute/caseId cho CLI đánh giá router;
  labels không vào prompt, module này không dùng trong factory online đã rà.
- Quét AST literals **53 file** thuộc workflow/retrieval/providers, query API
  và app entrypoints: không thấy nguyên question, nguyên referenceAnswer
  (tối thiểu 24 ký tự) hoặc case ID của 200 cases nhúng trong nguồn. Tất cả
  200 referenceAnswer là string. Quét literals/truy vết code không phải chứng
  minh tuyệt đối về mọi đường rò rỉ gián tiếp.
- Hash benchmark khớp manifest T84:
  `633ed378e2c014ad480e311983c18a1d4c0ba9475259f8a76e6f56a2b8488df8`.

## Probe mới và finding

9 probe offline dùng fake provider để quan sát gate. Fake response không khẳng
định slot nào thực sự cần về pháp lý; đây không phải live answer evaluation.

| Probe | Kết quả |
| --- | --- |
| `Điểm B+ tương ứng với điểm số bao nhiêu?` | Lookup=true, anchor=B+, bypass clarification. |
| `B+ tương ứng với điểm số bao nhiêu?` | Lookup=false, anchor=null, gọi clarification provider. Bỏ một từ đã đổi đường xử lý. |
| `Điểm P tương ứng với điểm số bao nhiêu?` | Lookup=false, anchor=null; heuristic chưa gồm P. Không kết luận P có quy đổi số. |
| `Điểm D+ quy đổi sang thang điểm 4 thế nào?` | Anchor=D+; shortcut không chỉ áp dụng B+. |
| `Điểm B+ và D+ tương ứng với điểm số bao nhiêu?` | Anchor=null, giữ context rộng. |
| Câu B+ thêm lời đề nghị trình bày, dài 205 ký tự | Anchor=null do vượt 160; độ dài thay đổi tối ưu context. |
| `Tôi có đủ điều kiện tốt nghiệp không?` | Personal eligibility=true; gọi clarification provider. |
| `Tôi không hỏi riêng điều kiện tín chỉ. Tôi muốn biết mình có đủ điều kiện tốt nghiệp không?` | **Personal eligibility=true nhưng limitedCondition=true; bypass clarification dù cụm “riêng điều kiện” bị phủ định.** |
| Biến thể `không hỏi riêng về điều kiện…` | Cùng lỗi phủ định. |

Finding phủ định là lỗi phân loại/gate đã tái hiện, chưa chứng minh câu trả lời
live sẽ sai pháp lý. **69 test liên quan PASS** nhưng thiếu regression phủ định.
Test PASS không chứng minh không overfit hoặc không còn lỗi ngoài mẫu đã biết.

## Tính độc lập và hướng khắc phục

200 cases đều CANDIDATE_UNREVIEWED, không có trường split. 181 grounded đã
được đo/debug lại nhiều lần; các ca lỗi, nhãn evidence và điểm đã được xem để
chọn phương án sửa. Đây là development đã được sử dụng. Chưa có run held-out
mới sau khi khóa hệ thống. Chia lại các câu đã xem không biến phần test thành
chưa từng được sử dụng; chưa thể xác định mức overfit thực tế.

Scorer 2.2 cũng được sửa sau chẩn đoán development. T84 chấm lại trước/sau và
baselines bằng cùng protocol, giữ Hybrid context/điểm: hợp lệ cho so sánh pilot,
nhưng không khôi phục tính độc lập của test set đã dùng debug.

1. Thêm regression/minimal pairs, rồi sửa intent gate theo ngữ nghĩa với
   contract có kiểu. Regex chỉ cung cấp tín hiệu; không tự bypass ở câu phủ
   định/ý định hỗn hợp. Chưa triển khai sửa này trong lần audit.
2. Ablation bật/tắt clarification shortcut, literal grade, lexical supplement
   và atomic packing trên development, báo cả token/latency và coverage.
3. Khóa code/prompt/config/metric; tạo tập câu mới được duyệt độc lập, cân bằng
   ba document và nhóm câu. Không để paraphrase cùng question family rơi vào
   cả development và test; không dùng kết quả test để sửa rồi gọi lại là held-out.
4. Đo Adaptive qua router thật và baselines cùng protocol/ngân sách; báo retrieval,
   answer/citation, lỗi/từ chối và chi phí riêng.

## Verification

Artifact và source hashes: `tmp/t84/hardcode-audit/audit.json`; diagnostic script
cùng thư mục, không phải runtime. Chạy bằng
`uv run --locked --offline python tmp/t84/hardcode-audit/audit.py`.

Test: `uv run --locked --offline pytest` cho sáu file
`test_literal_context.py`, `test_question_scope.py`, `test_clarification.py`,
`test_restored_routing.py` của workflow và `test_retrieval_comparison.py`,
`test_retrieval_scoring.py` của eval harness, với
`-q --basetemp=tmp/t84/hardcode-audit/pytest -p no:cacheprovider`: **69 PASS**.

Không có inference, thay model/corpus hoặc thêm chi phí GPU trong audit này.
