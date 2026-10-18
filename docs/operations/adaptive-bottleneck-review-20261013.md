# Rà điểm nghẽn và sắp lại backlog Adaptive — 13/10/2026

User yêu cầu đọc lại task còn lại, phân tích và cập nhật plan trước triển khai.
Phạm vi lượt này: read-only code/artifacts và sửa tài liệu; providerCalls0.
[Plan hiện hành](../../tasks/plan.md), [todo hiện hành](../../tasks/todo.md).

## Kết luận

Hệ thống có đủ nền tảng hai retriever, router, common baseline adapters, trace,
scorer và công cụ judge để tiến hành chẩn đoán có kiểm soát. Chất lượng semantic
verifier và độ ổn định của judge witness chưa đạt. Chưa có baseline comparison
EmpirioLabs mới để quy lỗi cho retrieval hoặc chứng minh Adaptive vượt baseline.

Kế hoạch cũ gom provider readiness, web demo, nghiên cứu verifier và calibration
thành chuỗi điều kiện trước T117. Điều này làm việc đo lỗi phụ thuộc vào việc
đã sửa xong lỗi. Tách audit offline và technical readiness thành các lát riêng;
live diagnostic cần protocol mới minh bạch về lỗi và độ tin cậy của nhãn. Gate
release/final-quality và stop rule của R1 vẫn nguyên đến khi có quyết định khác.

## Bằng chứng và hành động tương ứng

| Điểm nghẽn | Bằng chứng hiện có | Kết luận có thể rút ra | Task |
|---|---|---|---|
| Guard/layout tính toán | R1 positive-rank: `CALCULATION_INVALID_2`; verifier gọi `calculation_issues(... allow_inline=self._server_owned_rule_witnesses)` | Phép tính đúng nhưng cách ghép prose bị parser từ chối; lỗi chung có thể kiểm offline | T113B |
| Reviewer không kiểm chính claim | R1 negative-cited-exception: rationale kết luận Giỏi nhưng claim Xuất sắc vẫn PASS | Citation/requirements frozen chưa bảo đảm entailment; không thể coi schema PASS là semantic PASS | T117A/D; R1 giữ STOPPED |
| Yes/no và polarity | R1 permission: answer phủ định việc tự động phê duyệt đúng, reviewer lại dùng requirement “chắc chắn phê duyệt” để bác | Representation của vế hỏi và truth-value dễ bị lẫn; cần phân tích claim thực thay vì thêm nhắc prompt | T117A/D |
| Judge tự đếm ký tự | V3 đủ32,12outputerrors; raw witnesses sai slice dù server đã cấp offsets | Có lỗi giao diện LLM–validator riêng với lỗi chấm nghĩa; model có thể chọn ID thay vì tự tạo offset | T116E1 proposal |
| Chưa biết tầng nào làm mất điểm | T115 common runner đã lưu raw/final context, initial draft, PRE/POST và verifier audit; full EmpirioLabs comparison chưa chạy | Dùng công cụ hiện có để phân lập lỗi; chưa có căn cứ chọn rebuild graph/router | T117A–D |
| Khác đơn vị retrieval | Protocolv4: native512chunks, Hybrid164articles, BookRAG726families; cap36000bytes chung | Recall@5 cần đi cùng selected-context coverage/budget và mô tả adaptation | T117/T121/T122 |
| Thống kê mới ở tài liệu | Approvalv4 đã chốt bootstrap10000/CI; tìm kiếm code/tests eval_harness chưa thấy bootstrap/Bonferroni | Phải implement/verify trước final analysis; không coi protocol approved là code complete | T124A |
| Backlog lịch sử trộn trạng thái hiện tại | “việc tiếp theo T113”, T111 còn chờ authoring, final150 mặc định và Modal tasks vẫn có checkbox mở | Người tiếp theo dễ làm lại việc xong hoặc khởi động nhánh đã hoãn | Mapping dưới đây và top-level plan/todo |

Nguồn kiểm:
[receipt R1](t109-t116-next-mechanism-20261013.md),
[common runner](../../packages/eval_harness/src/edu_law_eval/common_baseline_workflow.py),
[verifier](../../packages/rag_engine/src/edu_law_rag/workflow/verification.py),
[arithmetic](../../packages/rag_engine/src/edu_law_rag/workflow/arithmetic.py),
[witness validator](../../packages/eval_harness/src/edu_law_eval/answer_witness.py),
[v4 approval](../evaluation/empiriolabs-development-protocol-v4-approval.md).

R1 đã dùng66calls ở lượt trước, giữ FAIL/INCOMPLETE. Lượt replan này không chạy
lại responses. T104 là thí nghiệm lịch sử với điều kiện khác; không chuyển điểm
của T104 thành điểm EmpirioLabs hoặc bằng chứng graph hiện tại kém.

## Kiểm kê công việc hiện hành

Trong T106–T126:8task có receipt complete (106,107,108,110,111,112,113,114),
13task chính còn mở (109,115,116,117,118,119,120,121,122,123,124,125,126).
Các subtask mới của task complete là scope bổ sung, không phủ nhận receipt cũ.

- T109: phần kết nối/role đã có các receipt; R1 không đạt. T109H tách technical
  readiness của cấu hình đo; T109 tổng giữ OPEN. Không tự thử profile reviewer mới.
- T115: A–C offline có code/test/bridge512; còn D live parity.
- T116: calibration đã chạy, quality chưa đạt; E1 chỉ thiết kế server-owned span
  IDs để sửa nguồn lỗi offset. Nếu phát triển profile mới phải freeze/version
  riêng, vẫn chấm semantics và giữ ngưỡng, không sửa V3 receipt.
- T117: A đọc saved artifacts ngay; B chuẩn bị v5; C/D live conditional và source
  adjudication. PRE/POST giữ đúng stage/context, không lấy best output per case.
- T118–120: ba lựa chọn theo C2, không ba phần bắt buộc phải triển khai lần lượt.
- T121–124: ablation/freeze/phép đo/statistics và judge calibration còn thiếu;
  exposure của bộ300 phải hiện trong tên và kết luận báo cáo.
- T125–126: viết phương pháp/giới hạn, runbook và replay preparation làm ngay;
  bảng kết quả và demo live phụ thuộc artifacts/technical acceptance tương ứng.

## Mapping các checkbox lịch sử còn mở

Không xóa task hoặc đánh dấu hoàn tất chỉ từ tên file/code đã có.

| Backlog cũ | Đầu mối hiện hành / disposition |
|---|---|
| T81 Modal, deadline/cancellation cloud | Hosting PAUSED theo user; không làm trong đợt này. Kiểm deadline API đang dùng thuộc T109H/T126. |
| T78G development acceptance | T109H/T117/T120; hai nhánh đã khôi phục, không khôi phục lại lần nữa. |
| T78H cache cleanup; T65 model-local cleanup | Bảo trì không nằm critical path; chỉ audit consumer/path trước thao tác riêng, không xóa trong replan. |
| T74 BookRAG index rebuild draft | Chưa được duyệt và không cần để đo index hiện hành; không tự chạy extraction/full rebuild. |
| T61B B3 incremental ER | Technical provenance debt riêng; đối chiếu code/receipt nếu cần đóng formal task, không tạo lại Graphv5. |
| T15–18, B1 benchmark checkpoint | T111 đã đóng theo user-approved300 ở phạm vi development. Không tái biên soạn/rà300. Yêu cầu held-out cũ chưa được thỏa bằng approval này. |
| T57/R2-v2 lock | Runtime hiện dùng v5 + Treev1.1; audit/lock hiện hành ở T110/T121. Không dùng v4.1/v4.2 history để suy approval v5, không rebuild để đóng checkbox cũ. |
| T58 evidence alternatives/schema | Đối chiếu contract candidate/group scorer/QC đã có với acceptance formal trong T117B/T121A; thiếu gì ghi riêng, không đổi gold để hợp code. |
| T58A/T50B route/slot labels | Chỉ báo metric có nhãn đã rà. Router gain có thể đo qua paired branch outcome; không sinh expected-route gold từ branch thắng. |
| T50/T50A/T50C harness/scorers | Existing harness và T110/T115/T117/T124 đáp ứng từng phần; cần acceptance mapping trước đóng formal tasks. |
| T50D/T54/T60 verifier challenge | T117D/C2 đo tác động gate; held-out challenge riêng vẫn chưa thực hiện, không lấy8controls reused thay thế. |
| T59/T59A protocol/calibration | V4 protocol đã duyệt; T116 quality còn mở; v5 diagnostic và final gate là các phạm vi riêng. |
| T51 fixed context | Phần RAG ở T117D; phần Base/SFT hoãn. |
| T52 final comparison | T121–124 theo phạm vi dataset chốt lại; bộ300 reused không thành held-out do đổi tên “final”. |
| T55/T55A–C/E1 | T125–126; lịch 08/11 bản kết quả và18/11 ước lượng được theo dõi, hạn nộp chính thức chưa xác nhận. |
| T39–43/T53/M1 | Fine-tuning DEFERRED theo user; ACD không triển khai. |

Todo lịch sử còn trùng tên T71/T76; không renumber trong lượt này vì có liên
kết/hashes cũ. Top-level T106–126 và bảng mapping là nơi xác định thứ tự hiện tại.

## Lựa chọn phương pháp và mức kỳ vọng

Ưu tiên sửa common code giúp phép đo và cả baseline cùng công bằng. Cải thiện
shared generator/guard có thể tăng điểm mọi phương pháp, nên không tự là đóng góp
riêng của Adaptive. Giá trị riêng cần đo ở quyết định route, coverage nguồn có
phụ thuộc hoặc chọn context; ablation cùng generator xác định phần đóng góp đó.

Nếu nguồn đủ mà câu trả lời còn sai, ưu tiên packaging/sử dụng nguồn; nếu thiếu
ngay ở candidate thì xem retrieval expansion; nếu hai nhánh tốt ở nhóm khác nhau
mà Adaptive chọn nhầm thì xem router. Không suy một lựa chọn đúng cho toàn bộ
câu hỏi từ8controls hoặc chỉ điểm trung bình tổng.

Kỳ vọng chắc nhất là giảm lỗi kỹ thuật và xác định được tầng lỗi. Tăng điểm
retrieval/answer và vượt baseline vẫn phải đo. Nếu không tìm được cải tiến ổn
định trước C3, khóa cấu hình tốt nhất đã kiểm và báo cáo kết quả âm/giới hạn;
không thêm nhánh/model/agent mới để kéo dài lịch.

## Quyền thực thi và verification tài liệu

User đã cho phép API nói chung. Lượt này chưa chạy API, chưa sửa runtime hoặc
quyết định final profile. R1 đã kết thúc theo ADR0080. V5 diagnostic là thay đổi
dependency cần được trình cụ thể và review trước live; T117B chuẩn bị trọn gói
để lần review sau chỉ chốt lựa chọn thực sự, không hỏi lại quyền đã có.

Verification: đọc intent/ADR/spec/current/tasks, đối chiếu public modules và
saved reports; rà internal links/IDs/dependencies, diff và protected hashes.
Kết quả:17local links tồn tại,3/3protected hashes (source300/protocolv4/manifestv4)
giữ nguyên, `git diff --check` PASS; chỉ có cảnh báo CRLF/LF sẵn có ở worktree.
Không rerun test suite vì chỉ sửa Markdown; kết quả2119tests ở receipt trước
không được ghi là một lượt test mới. `.env`, benchmark300 và frozen protocolv4
không sửa. Implementation bắt đầu ở T117A rồi T113B trong lượt triển khai sau.
