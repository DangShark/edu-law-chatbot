# T135 — Replay đủ lỗi clarification và prototype typed wire

15/10/2026. **T135 COMPLETE_OFFLINE / CANDIDATE_OFF / T136A_PREPARED.**
Đã hoàn tất replay và prototype offline. Hiệu quả trả lời thực tế chờ T136;
lượt này không gọi inference mới.

## Kết quả chẩn đoán chính

Đã đối chiếu đủ 200 workflow và nhật ký 1.106 lượt gọi từ T132C, tái lập đúng
phần trình bày tiêu đề và chạy lại chính `ClarificationAgent.resolve` bằng
response đã lưu. Có 84 workflow qua grounding, gồm 141 attempts;
hash input/schema/response và mã lỗi khớp toàn bộ, không phát sinh inference.

| Lý do terminal được replay | Workflow | Ý nghĩa kỹ thuật |
|---|---:|---|
| SOURCE_CANONICAL_QUOTE |23| Quote không bind được node canonical/frame đã chỉ định; gồm parent/child address hoặc frame ghép, không suy là corpus thiếu |
| SOURCE_QUOTE |7| Quote không xuất hiện nguyên văn trong evidence đã gửi, không được tự fuzzy-match hoặc bỏ kiểm |
| DOMAIN_CALLER_FACT |12| inputQuote không là dữ kiện nguyên văn của question; nhiều output sao chép quy định vào trường caller |
| MODEL_CONSTRAINT |12|5release-kind/conditional mâu thuẫn,7DECISIVE_FACT thiếu caller fact |
| Tổng |54|54/55 workflow ERROR tập trung tại clarification_grounding |

54 lỗi thuộc 20 case IDs, không phải 54 câu hoặc nguyên nhân độc lập. Phân bố:
Native Hybrid 15, Hybrid nội bộ 6, Adaptive 15, Hierarchy 18. Cả 141 response
có cú pháp JSON hợp lệ; mã public INVALID_JSON bao gói cả lỗi contract/source.
Không có bằng
chứng các lỗi này là mất kết nối provider hoặc cần rebuild graph/embedding.

73/180 lượt grounded không có draft gồm 50 ERROR và 23 CLARIFICATION. Trên toàn
200 lượt, 85 lượt không có draft gồm 55 ERROR và 30 CLARIFICATION; chênh lệch
12 lượt thuộc nhóm kiểm hành vi. Không gộp
mọi no-draft thành crash hoặc mặc định mọi CLARIFICATION là sai.

Source binding failure không chứng minh pending đúng nghĩa. Đã đọc question/
pending của20case IDs: có hỏi lại chương trình/thời kỳ dù dữ kiện hoặc phạm vi
được hỏi đã giới hạn, và có câu thật sự cần làm rõ. Rà này không sửa gold300
hoặc gán nhãn legal correctness cho54failed decisions.

## Bằng chứng có thể kiểm lại

`tmp/t135/verified-replay-20261015/summary.json`, `workflow-ledger.json` và
`seal.json` lưu200identities,54failures với calls/trace/schema/input/responsehash,
safe validator reasons và kết quả full resolve.11inputhashes gồm saved ledgers,
source manifest/Tree/config, clarification/grounding/source_witness/structured,
presentation và replay owner. Source T132C giữ nguyên:

- cases SHA256 `382389f6c1fe77f09ed33a6cc560261d79e63d164cccdd1e2a00e750850f74df`.
- attempts SHA256 `eec597a88ab3493e496cad783902ad9b3147458e11fa544dceceda6e18835e13`.

Các output preliminary ởtmp/t135 được giữ: replay ban đầu dùng raw pages trước
heading gây2mismatch ởpilot-016; node-key dictionary có thể trộn native chunks
cùng canonical node. Đã sửa **replay owner**, tái dùng presentation owner và
bảo toàn thứ tự occurrences; có regression riêng. Không sửa runtime validator
để ép parity hoặc sửa các raw responses đã đóng. Counts sơ bộ26canonical/9caller
được final full replay23canonical/12caller thay thế.

## Một can thiệp đã chọn và triển khai OFF

[ADR0095](../decisions/0095-typed-clarification-offline-prototype.md)/
[contract](../specs/t135-typed-clarification-wire-v1.md): model chọn một mode,
sourceRef và callerRef; server suy required/missingSlots/conditional/release
và nguyên văn inputQuote, rồi chạy catalog.materialize/grounded_shape cũ.
Nguồn và caller dùng hai miền tham chiếu khác nhau. Không sửa parent node
thành child để cho qua, không dùng phép suy luận pháp luật trong compiler.

T121B source-only đã FAIL; vì vậy chọn typed wire không có nghĩa được dùng lại
thành tích T121B hoặc coi giảm gánh chép quote tự tăng chất lượng. T136 phải có
SOURCE_REFERENCE_V1 cùng LEGACY làm đối chứng. T134 ANSWER_LED cũng giữ OFF;
T135 không thay cả generator/verifier/repair flow như cơ chế đó.

Trusted flag mới mặc địnhfalse tại agent/engine/factory, yêu cầu reference và
source-bound release; copy cùng flag vào native common baselines. Tests thực thi
quaHybrid/Hierarchy vàB1/B2/B3/commonAdaptive, giữ số generator/verifier calls,
private source receipts và public privacy. Chưa có env/HTTP switch hoặc deploy.

Các test compiler độc lập RED trước code,47PASS sau implementation; thêm8agent
wiring và3shared route/baseline cases.10eval focused tests kiểm replay/accounting.
Review độc lập chưa tìm compiler-safety blocker; lưu ý caller span là vị trí,
không chứng minh một khẳng định đúng hay decisive. Whitespace ngoài cùng của
compiledinputQuote kế thừa normalization cũ, nội dung/phủ định không đổi.

## Verification và giới hạn hiện hành

Focused regression110PASS. RuffpackagesPASS/mypy268sourcefilesPASS/BookRAGPASS
(1513Tree/1475provisions/3661nodes/2540edges). Root đầu3107PASS/1FAIL vì historical
test gọi buildT134 trên source hiện tại đã thay. Source-drift guard từ chối
đúng. Giữ guard và mọi assertion identity/controls/39inputs; kiểm positive
parity bằng sealedT134freeze/archived source bytes và thêm test reject current
source. Root rerun **3109PASS/1existingStarlettewarning/161,71s**, Dtechnical
đã đạt. Lầnfail vàrerun giữ trong receipt; không sửa production guard hoặc
raw/freeze cũ.11replay inputs/2artifactseals và T132Craw/T134freeze đã hậu kiểm
khớp. `tmp/t135/offline-verification-20261015.json` lưu commands/status/hashes.

Không có54raw outputs được “sửa đúng” bởi compiler mới: Qwen chưa sinh typed
wire thật. Unit/contract PASS không chứng minh giảm lỗi live, hỏi đúng hoặc
đáp án đúng pháp lý. Source/Graph/Tree/mapping/embedding/gold/scorer và runtime
LEGACYdefault vẫn giữ nguyên. Worktree trước đó được bảo toàn; không commit/push.

## Tiếp nối

T136A đã chuẩn bị source packet24cases/48frames/30source-review rows, kế thừa
nhãn đã AIreview trước đây, ghi rõ exposed/khôngheldout. Judge vẫnprovisional
theo T116D/T132C; chọn source adjudication mọi output controls thay mở judge
profile mới. [ProtocolT136](../evaluation/t136-typed-clarification-controls-v1.md)
đề xuất144workflow/4608Qwencap/0judge vàgate source-correct trước T137; envelope
đang chờ phản hồi user, chưa freeze/reserve/live. Không dùng budget T134 dư.
