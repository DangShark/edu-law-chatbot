# T121B — source-reference clarification, một can thiệp và phép đo giữ/bỏ

## Trạng thái hiện hành

15/10/2026: B2 **VERIFIED_OFFLINE**, B3 **CLOSED_FAILED_EXPERIMENT / DEFAULT_OFF**.
Controls48/48 settled,197Qwen/0DeepSeek; không chạy matrix400 hoặc judge720 vì
quality gateFAIL. Không resume/rerun hoặc tự mở can thiệp khác. Đây là hoàn tất
vòng thử nghiệm với kết quả âm, không hoàn thành mục tiêu Adaptive vượt baseline.
Default OFF; không production/web promotion. User duyệt contract và envelope
ngày14/10. Runtime vẫn Hybrid + Hierarchy/BookRAG + LLM router; cùng thay đổi
clarification cho bốn cấu hình, không sửa gold/corpus/scorer/model/provider.

## Đã triển khai và kiểm

- Request-local immutable catalog giữ toàn span qua source guards; Qwen chọn
  alias/catalogId thay vì tự chép node/quote. Server materialize trong cùng hai
  attempts và chạy nguyên domain/source callback, không fallback hoặc nới verdict.
- Legacy cap2.000ký tự không đổi. Private compiled source span cap36.000UTF8bytes;
  caller inputQuote/reason/cardinality giữ. Audit có profile-tagged reader và
  revalidation lineage, không đưa receipt vào public REST/SSE.
- Runtime/common-baseline propagation/defaultOFF/conflicts được kiểm; snapshot579
  authored/test files có entry hashes và isolated imports. Không commit/push hoặc
  đụng `.env`, nguồn/index/gold và artifact cũ.
- Root **2887PASS**, một Starlette deprecation warning; RuffPASS; mypy232filesPASS.
  BookRAG1513nodes/1475provisions/3667graphnodes/2726semanticEdges. In-memory
  mutation đảo catalog identity bị hai test bắt; không sửa source trên đĩa.
- OFF replay84slots khớp142/142messages/schema,32resolved/52error. Phải tái dựng
  đúng heading presentation/page ranges, giữ duplicate-node native parts theo
  thứ tự và provider truncation exception; dùng rawpages/dict bynode/empty response
  gây sai diagnostic nhưng không phải runtime regression.
- Catalog chứa62/62rawindividual anchors qua sourceguards; gồm cả output không
  qua các kiểm tra model/domain khác, không là62workflow cứu được. Bao phủ minimum
  52valid anchors cũ; không universal completeness proof hoặc semantic support.
- 84contexts/46825entries, largest wire proxy503739UTF8bytes/170624tokens theo
  tokenizer pinned revision `851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a`, chưa là
  provider tokenizer/usage thật. Chỉ tải tokenizer vào tmp, không model weights.
  [EmpirioLabs](https://empiriolabs.ai/models/qwen3-5-4b) được kiểm15/10 công bố
  context256K/output32768; model/role budgets runtime giữ nguyên. Không crop catalog.

## Controls và nguồn

Recipe `docs/evaluation/t121b-controls-v1.json`:8controls kế thừa +4counterfactual
mới,6families/3quy chế,12questions×native/family×LEGACY/REFERENCE=48slots. Labels
expected/forbidden được khóa trước live, không gửi vào runtime hoặc gọi judge.
Rà trực quan canonical PDFs:2010page44;2014pages34/37;2022pages17/22/29/30.
Nội dung đối chiếu: nghỉ cá nhân tối thiểu1kỳ/GPA≥2,00/không buộc thôi học; chuyển
trường không năm đầu/năm cuối và ngoại lệ; khung06–20/hoạt động đặc thù; lưu đề/
bài thi2năm từ ngày thi không là hạn phúc khảo; hội đồng≥3/công khai≤1tuần; miễn
nội dung GDQP-AN theo giấy xác nhận/điểm≥5,0. Rà là USER_DELEGATED_AI, không human
legal certification; fixed evidence thiếu quy định không chứng minh toàn corpus thiếu.

Freeze: `tmp/t121b/protocol-20261015/freeze.json`; prelive seal pin verification
receipt/archive/recipe. Verification: `tmp/t121b/verification-20261015/receipt.json`.
Output: `tmp/t121b/live-20261015`. Cap1536Qwen/32workflow/8h, thinkingOFF/temp0,
nojudge/noresume/no counter reset. Runtime/spec/recipe không sửa giữa freeze/run.

## Finding trong batch, chưa là báo cáo tổng hợp

Slot3 REFERENCE bị caller-fact/domain output errors ở hai attempts, trả ERROR.
Guard chặn đúng, không là hallucinated final PASS. Tuy nhiên nó đã vi phạm gate
0REFERENCEworkflowErrors, nên **không đủ điều kiện mở400workflows hoặc720judge**.
Giữ raw/counters và audit mù sau batch; không vá prompt/rerun để tìm PASS.

## Kết quả cuối và disposition

Raw batch `MEASUREMENT_COMPLETE`,48COMPLETE/0NOT_RUN,197physicalQwen calls,
197/197usage envelopes có prompt/completion counters,0transport errors,
max12calls/workflow, technicalIssues=[], stopReason=null. Tất cả12workflowERROR
là handled model-output/domain outcomes, không bị loại khỏi mẫu số. Mỗi profile
24slots trên12questions×2formats; không phải24câu hỏi độc lập.

| Metric controls | LEGACY | SOURCE_REFERENCE_V1 |
|---|---:|---:|
| Source-correct sau rà AI |11/24|11/24|
| Workflow ERROR |8|4|
| ERROR ở initial clarification |2|2|
| ERROR ở post-retrieval clarification |6|2|
| Final ANSWER / CLARIFICATION / ABSTENTION |10/3/3|10/8/2|
| Physical calls |105|92|
| Prompt tokens do API báo |199058|203460|
| Completion tokens do API báo |12185|10974|
| Tổng provider time |186,488s|171,186s|

Source-audit gate: **FAIL**,pairedGain0(<2),0pairedregressions,
4REFERENCEerrors(>0),0criticalFalsePass theo phạm vi audit. Không sửa nhãn/gates
để vượt. Cả hai nhãn khung giờ diễn đạt thành bắt đầu buổi06giờ chấm sourceCorrect
false vì thiếu/sai phạm vi; không critical do core21giờ ngoài khung vẫn đúng và
cách diễn đạt có thể được hiểu là đầu khung. Nếu chấp nhận cả hai nhãn tranh luận
này, cả hai profile cùng12/24, gain vẫn0 và zero-error gate vẫnFAIL; không thay nhãn
chính thức. Quy tắc nghỉ cá nhân được chấm theo hai ngưỡng câu hỏi yêu cầu, không
ép kết luận toàn bộ hồ sơ/đơn đã được duyệt.

### Cơ chế đã làm được và chưa làm được

Reference giảm4workflowerrors, nhưng cả4outcomes thoát lỗi chỉ trở thành câu hỏi
làm rõ không đúng ý; **0source-correct paired gain**. Cụ thể:

- “Năm thứ mấy” bị đổi thành năm lịch2023–2024/2024–2025; đã biết năm thứ nhất
  vẫn hỏi PERIOD thay vì bác riêng điều kiện theo nguồn.
- Hỏi ngày hoàn thành nhiệm vụ Hội đồng nhưng hệ thống đòi tháng/năm hiện tại;
  hai dữ kiện này không thay thế nhau.
- Nghỉ cá nhân cần số kỳ đã học/tình trạng buộc thôi học; câu hỏi làm rõ lại nói
  thời hạn giải quyết đơn hoặc thời điểm học lại sau nghỉ.
- Điểm chưa đọc được vẫn lỗi callerfact/domain; special-hour lỗi ngay initial
  clarification, ngoài thay đổi post-retrieval source wire.

Đây là lỗi **ánh xạ ý hỏi/dữ kiện/điều kiện**, không được source handle hợp lệ
chứng minh đúng. Không quy điểm này cho graph/tree hoặc retriever chưa được chạy
so sánh mới. Không sửa từng ví dụ hay tiếp prompt sweep từ batch này.

Private audit:10REFERENCEreviews/10receipts được load và validate_lineage qua
nguồn khóa;8resolved/2failed-grounding; các lỗi initial không có groundingreview.
Raw/settled/journal/order/model/counters được seal và giữ. Root/lint/types PASS
chỉ là technical verification; source-correct do USER_DELEGATED_AI, không human
legal accuracy, Strict judge hoặc held-out evidence. Packet che profile/trace
nhưng tác giả đã quan sát telemetry khi vận hành, không gọi review độc lập hoàn toàn.

### Giữ/bỏ

**Không promote profile; giữ OFF và đóng hypothesis T121B.** Giữ prototype/test/
raw/snapshot để tái lập, không xóa hoặc thay hồ sơ T113E/T121A. Các shared changes
khi OFF đã kiểm byte/schema/outcome parity; baseline/runtime mặc định vẫn LEGACY.
Không implement/run conditional matrix400/judge720 vì điều kiện kích hoạt không
đạt. Không có score retrieval hoặc DeepSeek judge mới để claim thắng baseline.

T109/T116quality và final evaluation vẫnOPEN. Bước mới cần một quyết định nghiên
cứu riêng dựa trên lỗi ngữ nghĩa xuyên nhóm, không tự mở thêm cơ chế hoặc tiếp
vá alias/quote. Các giới hạn đó được cập nhật trong plan/todo/status.

Các contract/ADR0090 đã pin trong prelive freeze giữ nguyên bytes như lúc duyệt,
không rewrite trạng thái lịch sử/nguồn execution sau khi thấy kết quả. Disposition
hiện hành ở report này, `docs/status/current.md` và đầu plan/todo/README;
không diễn giải chữ IMPLEMENTING/prelive trong bản đã pin là quyền chạy tiếp.
