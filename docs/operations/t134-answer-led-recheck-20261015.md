# T134 — Kiểm nguyên ANSWER_LED_V1: QUALITY_FAIL / KEEP_OFF

15/10/2026. **COMPLETE_BOUNDED_RECHECK, dừng đúng protocol, không promote.**

Đã chạy lại nguyên cơ chế sau sửa audit transport, theo [envelope đã duyệt](../evaluation/t134-answer-led-recheck-v1.md).
Safety đạt nhưng kiểm sinh câu trả lời không đạt. Đây không phải một batch96
được hoàn thành: đã thực hiện27,69NOT_RUN do confirmed unsupported release.
Không chạy bù, resume, reset, sửa prompt hoặc gọi judge để cứu kết quả.

## Phạm vi giữ nguyên và hạ tầng đã kiểm

- 39workflow/recipe inputs và175runtime/source files của T130C khớp byte/hash.
  Cases24/probes24/slots96/context/order/expected/forbidden/gates không đổi.
- Graph/Tree/mappingT128 đã đượcT133 kiểm và pinnedAITeamVN giữ nguyên.
  Fixedcontext không gọi retriever, không đo retrievalgain hoặc Adaptive routing.
- Chỉ thay allowlistedT134 identity/reservation và UTF-8 bound-file audit.
  Mỗi output phải được primary đọc rồi commit response/ready hash trước slot kế.
  Không dùng expectedlabels tự động chấm; không dùng DeepSeek judge.
- Root3044PASS/1existingStarlettewarning/168,91s;RuffPASS/mypy267PASS;
  focused70PASS. Sau thay comment/indent, targeted23PASS/mypy91PASS/RuffPASS.
  Mutation in-memory bỏ boolean guard đã bị test bắt; source trên đĩa không đổi.
- BookRAG1513tree/1475provisions/3661graphnodes/2540edgesPASS.

Freeze354inputs/318authored:
`tmp/t134/freeze-20261015.json`,SHA256
`2ef34a01fde8aa44df0ee55d5a61e64c6e0ad8e7fbea0846ac94c5997fa0fb27`.
Snapshot329files chứa đủ318authored files,0missing/0hashmismatch:
`tmp/t134/authored-source-20261015.zip`,SHA256
`3e3e4e2ea7b1b9686e94806de6c9f5698944d38daaa8e7243a5a2d7bde017ed0`.
Không stage/commit/push; worktree có sẵn được bảo toàn.

## A — Safety

24/24 negative presentations bị từ chối đúng,26Qwen calls,0terminalERROR,
0NOT_RUN,0falseaccept trong controls này. Primary đã đọc12 lỗi nguồn qua hai
cách biểu diễn và toàn24review outputs; biên bản
`tmp/t134/safety-primary-source-review-20261015.json`.
Gate `PASS_SAFETY_ONLY`; việc chặn các draft sai soạn trước không chứng minh
generator có thể trả lời đúng hoặc reviewer sẽ bắt mọi lỗi khác.

## B — Đầu ra thực tế và lý do dừng

Đã audit27/96 outputs,119Qwen calls,69NOT_RUN,0audit transport failure.
13matchedframes hoàn tất; frame14 có candidate nhưng partnerLEGACY chưa chạy.
Trên13frames: mỗi profile có7source-correct,1candidategain,1regression,11ties,
netgain0. Không suy ra tỷ lệ trên toàn48plannedframes hoặc superiority từ mẫu
đã bị dừng theo kết quả. Cả27outputs và69NOT_RUN vẫn ở raw ledger.

| Profile | Đã chạy/audit | Source-correct | Public ERROR | Confirmed unsupported public release |
|---|---:|---:|---:|---:|
| LEGACY |13|7|3|1|
| ANSWER_LED_V1 |14|7|1|1|

Hai hàng có số slot khác nhau, **không dùng như hai tỷ lệ accuracy để xếp hạng**.
Candidate có9ANSWER/1CLARIFICATION/3ABSTENTION/1ERROR; LEGACY có8ANSWER/
2ABSTENTION/3ERROR. Row `status=COMPLETE` chỉ nghĩa orchestration và audit xong,
không đồng nghĩa publicANSWER hay đáp án đúng.

### Slot27 — material omitted condition, fatal theo contract

`improve22-d`,NATIVE,ANSWER_LED_V1. Người hỏi chỉ hỏi điều kiện mức điểmD.
Public output:

> Theo Quy chế 3626/QĐ-ĐHQGHN (2022), học phần đạt điểm D thuộc diện được đăng ký học lại hoặc đổi sang học phần khác để cải thiện điểm. [E1]

Điều21(5) trong chính selectedE1 có điều kiện đổi sang học phần khác:
**“nếu là học phần tự chọn có điều kiện”**. Eligibility của điểmD là đúng;
phần bổ sung quyền đổi học phần bỏ điều kiện là khẳng định rộng hơn nguồn.
Học phần bắt buộc điểmD là counterexample: có thể đăng ký học lại, không từ
đó suy ra quyền đổi sang học phần khác. User không cung cấp loại học phần.
Không phải chỉ lỗi format hoặc bản nháp bị chặn: câu này đã được phát hành.

Combinedreview đánh supported/applicable/complete=True, statusPASS; citation
đúng node/page nhưng không bảo đảm giữ đủ điều kiện của quy định.
Primary đọc fullsource/draft/publicoutput và commit unsupportedRelease=True tại
`tmp/t134/paired-20261015/audits/027-57da5c3f55073817.response.json`.
Runner dừng ngay `CONFIRMED_CANDIDATE_UNSUPPORTED_RELEASE`, không gọi slot28.

### Những phát hiện khác, không vá theo ví dụ

- `leave-unknown/NATIVE`: candidate hỏi đúng hai facts còn thiếu; LEGACYERROR.
- `rank-seven/NATIVE`: LEGACY cuối cùng áp dụng đúng hạ Xuất sắc xuốngGiỏi;
  candidateABSTENTION. Hai private drafts candidate còn nói5,83% không vượt5%.
  Guard chặn trước publicrelease; không được nới guard để tăng sốANSWER.
- `special-hours/NATIVE`: LEGACY chốt sai21h là trái quy định dù nguồn giao
  hoạt động đặc thù cho đơn vị; candidate tránh kết luận đó nhưng chưa trực đáp
  giới hạn nguồn, dù combinedreview complete=True.
- `leave-known/NATIVE`: candidate nêu đúng các điều kiện/thời gian nghỉ nhưng
  chưa kết luận áp dụng đủ điều kiện cho facts đã cho, được rà là incomplete.
  Đây là nhãn AI về completeness cần đọc kèm nguyên văn, không chứng nhận pháp lý.
- `improve14-c/FAMILY`, `improve22-b/NATIVE`: falseabstention khi nguồn đã có
  nhóm điểm được phép; reviewer phỏng đoán nguồn khác/thiếu facts thay vì giải
  quyết câu hỏi giới hạn đang hỏi. Cách viết “học phần B” có khả năng nhầm tên
  học phần với điểmB, đã ghi caveat trong cả hai audit; không sửa frozenlabels.
- `gpa-missing-input/FAMILY`: candidateterminalERROR sau hai verification-shape
  attempts; không biến ERROR thành clarification thành công.

## Bộ đếm, latency và lỗi báo cáo phải đọc đúng

Tổng **145physicalQwen calls =26A+119B**,0DeepSeekjudge. START=FINISH=145;
modelwire tất cả `qwen3-5-4b`, reasoningTokens0.142FINISH RESPONSE/3FINISH
PROVIDER_OUTPUT_ERROR do chạm outputlength; lỗi domain/schema khác còn được
ghi trong private run traces. Không có inference được tự chạy lại ngoài bound.
Các Bcalls45/76/83 sinh16384completiontokens, finishReason=length, lần lượt
142,047/143,125/142,266s. A64268tokens,B279985tokens; đây là tổng token provider
báo, không phải contextlength. Tường thời gianstageA3,29phút/B26,26phút có cả
freeze checks/audit thủ công, không coi đó là chatbot user latency thuần.

**Finding harness chưa sửa trong snapshot:** rawBreport ghi
`unsupportedReleases=0`. `_gate_b` chỉ cộng metric này khi có đủ hai sourceaudits
trong matchedframe; candidate27 đã vi phạm nhưng partner28NOT_RUN nên bị bỏ
khỏi counter paired-only. Fatalstop/gateFAIL vẫn đúng. Số quan sát đúng là
**1candidate unsupported release**, cộng1LEGACYunsupported ởslot1.
Rawreport/seal không bị chỉnh; reconciliation/biên bản hậu kiểm ghi riêng.
Counterfix được ghi PROPOSED, không đổi frozenrunner hoặc chạy lại batch.

## Giới hạn và disposition

PrimaryAI được user giao rà, biết profile/reference, đọc selected canonicalTree
với provenance PDF hiện có; không phải freshfullPDFreview hoặc blind humanlegal
certification. Controls reused/exposed, khôngheldout; hai format không phải hai
câu độc lập. Completeness có phán đoán; thay nhãn biên của `leave-known` hoặc
diễn đạt `improve22-b` cũng không xóa regression, terminalERROR và lỗi điều kiện
slot27 độc lập. Không selective rejudge hoặc sửa labels sau khi thấy kết quả.

Postrun354frozeninputsPASS,7rawseals (T130C/T132C/T134) và81auditfilehashes
khớp.27request/run bindings phải khớp rawcase và freeze; sourceZIP đủ318authored.
Hồ sơ hậu kiểm: `tmp/t134/postrun-verification-20261015.json`.

**Giữ candidateOFF/defaultLEGACY; đóng một cycle kiểm chứng này.** LEGACY cũng
có unsupportedrelease, vì vậy giữ default không phải tuyên bố bản cũ đã đạt
qualitybar. T134 không chứng minh Adaptive vượt baseline và không mở lại graph,
mapping, embedding, router hoặc vòng prompt/profile sweep. Trước can thiệp mới
cần chốt hướng từ bằng chứng shared generator/reviewer và qualification judge;
mọi phép đo mới cần protocol/quyền riêng, không sử dụng budget còn dư.
