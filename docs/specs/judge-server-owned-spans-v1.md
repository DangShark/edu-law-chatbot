# T116E1 — contract judge chọn answer span IDs

13/10/2026. **DESIGNED_FOR_REVIEW, chưa code/profile/live**. Một thay đổi giao diện
để xử lý lỗi offset đã xác minh; R1/V3 vẫn STOPPED theo ADR0080.

## Mục tiêu và invariant

LLM đánh giá claim theo rubric và chọn IDs của đoạn đã có trong candidate answer.
Server sở hữu text/offsets; LLM không đếm ký tự hoặc viết lại witness. Checklist
thuộc reference offline, không vào chatbot. DeepSeek official/deepseek-flash,
temperature0/thinkingdisabled, output2048 giữ; profile mới opt-in, LEGACY/V2/V3
prompt/input identities và frozen scores không đổi.

Định vị chuỗi đúng chỉ xác nhận ownership. Cùng chủ đề chưa đủ PRESENT;
negation/condition/time/cohort phải được judge kiểm cùng source. Không suy
support từ span ID hợp lệ hoặc từ referenceAnswer có ý còn thiếu trong answer.

## Input và output

Input riêng của profile: question/context/reference/gold source/citation metadata
như judge hiện hành, checklist IDs/text đã freeze, answer literal/hash và catalog
`{spanId,start,end,text}`. Chỉ catalog của **candidate answer** là selectable;
source/reference không có selectable span IDs. Expected scores/method names/
verifier verdict/reviewer labels không đưa vào payload.

Server chia theo literal line boundaries rồi câu/delimiter xác định; không cắt
decimal/fraction/citation hoặc tách negation khỏi câu. Nếu segmentation còn
ambiguous giữ nguyên dòng; line quá dài có bounded windows với toàn answer được
phủ. SpanIDs A1..An theo thứ tự, position-based để text trùng vẫn có ID khác.
Lưu segmenter version và answerSha256. Multi-span selection cho phép tối đa8IDs
cho mỗi claim; chọn toàn câu rồi judge giải thích ngắn, không cần minimal span.
Phải test segmentation/length/output2048 trước freeze; nếu không fit contract
thì dừng để ghi thay đổi, không tăng maxTokens hoặc drop claims âm thầm.

Output vẫn3scores/reasons/errorType và array có exact checklist ID bijection:
`{claimId,status:PRESENT|ABSENT|CONTRADICTED,spanIds:[...]}`. Không start/end/text
do model tạo. ABSENT có[]; PRESENT/CONTRADICTED có1..8uniqueIDs trong catalog.
Duplicate JSON keys/IDs, unknownIDs, missing/extra checklist IDs, score ngoài0/1
hoặc reason rỗng đều output error. ABSENT/CONTRADICTED không có Conclusion1;
all-pass không có residual errorType. Citation/Reasoning vẫn độc lập theo rubric.

Server resolveIDs thành exact snippets/offsets đã khóa, verifyanswer hash trước
resolve và ghi selectedspan receipt. Không concatenate thành lời diễn giải mới,
không tìm text tương tự/fuzzy match, không chọn alternate ID khi model sai.
Nếu model chọn cả câu nhưng lời phủ định trái required claim, literalvalid vẫn
cần chấm CONTRADICTED/ABSENT phù hợp; không rule-based keyword force score.

## Attempts và calibration proposal

Tối đa2attempts/input cho output invalid; valid scoreFAIL không retry. Response
truncated/JSONreject không lấy partial score. Journal START/FINISH/response cùng
answer/catalog/checklist/profile hash; per-freeze reservation ngăn budgetreset.

Đề xuất2batch32 trên development/confirmation packets đã review, giữ source/
reference/labels; label variants6/7credits có đúng case-ownedchecklist. Profile
new freeze, không sửa v3 manifests. Batch1PASS mới batch2, max64calls/batch,
tổng128; samegateFA0/16,FR≤2/16,errors0. Development packets đã exposed; không
gọi fresh/held-out. Confirmation chưa đủ general validity nếu vẫn reused/tuned.

Một hypothesis, implementation/calibration timebox2ngày sau approvalcontract.
FAIL/INCOMPLETE kết thúc, không prompt sweep hoặc chọn score tốt nhất. Protocol
v5 diagnostic dùng LEGACYprovisional, không tự đổi sang profile này dù E đạt;
final promotion cần acceptance mapping riêng. Dùng raw32controls sau validation
không có nghĩa phát triển labels lại theo output.

## Slices và verification trước live

E2a: pure catalog/output/ownership models+tests; E2b: opt-in judge prompt/parser/
freezeprofile và compatibility tests; E3: manifests/boundedrun/journals/report.
Mỗi slice≤5files trong eval_harness, CLI gọi public API. Không code một lần ởtmp.

Tests: repeated Vietnamese text, UnicodeNFC/NFD giữ raw ownership, multiline,
decimal/fraction, leading/trailing spaces/citation, empty/long answer, negated
claim, missing premise, unchanged oldprofile identities, invalid spanIDs và
answer drift. Fake transport no-network. T116quality chỉ đóng khi live gate
đạt và đủ review; test/catalogvalid không là legal truth.
