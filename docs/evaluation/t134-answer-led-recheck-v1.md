# T134 — Kiểm lại nguyên ANSWER_LED_V1 sau sửa audit transport

15/10/2026. **USER_APPROVED_BOUNDED_RECHECK / DEFAULT_OFF.**

User duyệt freshA24/≤48Qwen, chỉPASS mớiB96/≤3072Qwen, tổng≤3120Qwen,
0DeepSeekjudge,32calls/workflow,8h/stage,temp0/thinkingOFF/webOFF, audit≤900s
mỗi output. Không resume/reset/carry/whole-case retry hoặc promote tự động.
Đây là quyền riêngT134, không reset các reservations đã dùng củaT130C/T132C.

## Hypothesis và điều kiện không đổi

Giữ nguyên cơ chế/prompt/schema/guards/bounds public/private theo
[ADR0093](../decisions/0093-answer-led-common-workflow-proposal.md) và
[contract](../specs/t130b-answer-led-common-workflow-v1.md). T130C đã
[closedINCOMPLETE](../operations/t130c-answer-led-20261015.md); không sửa kết quả.
T132C cho thấy sharedpipeline bottleneck nhưng không chứng minh candidate này tốt.

Recipe/cases/probes/sourcecontexts/order/expected/forbidden phải khớpT130C đã
khóa; ghi reused/exposed development, khôngheldout. Runtime workflow39inputs
vàrecipe phải khớp hashT130C; không thay generator/reviewer/repair/renderer để
cứu output. Graph/Tree/mappingT128 đượcT133xác minh, AITeamVN pinned không đổi.
Qwen3.5-4B/Empirio vàDEEP16384/nonthinking, context text≤36000bytes giữ nguyên.
Không router/ranking/retriever invocation trong fixedcontext controls.

## Thay đổi duy nhất: hạ tầng audit và identity

Owners answer_led_protocol/answer_led_experiment thêmallowlistedT134identity,
defaultT130C cũ giữ đường dẫn/budget guards. T134 có một reservation mỗistage
ởtmp/t134; thay outputpath không tạo quyền thửlại. Freeze/source snapshot mới
khóa trướcinference; file-set thay đổi có báo, không sửa seal cũ.

Không nhập audit bằngPTY/stdin ởT134. MỗiBoutput xuất UTF8request chứa
freeze/slot/profile/case/question/source context/actualrun/output vớibindinghash.
Primary trực tiếp đọc nguồn vàđầu ra, gửi booleans sourceCorrect/unsupportedRelease
vàreason gắn bindinghash. Response phải commit qua ready marker có responsehash;
chưaready khôngparse file viết dở. Request/response/ready phải được hash trong
seal. Sai binding, duplicate/conflict,blank/invalid JSON,drift hoặc chờquá900s
là fatal, không giả thành modelERROR hoặc tự gán nhãn rồi chạytiếp.

Không dùngjudge/regex/benchmarklabels tự động quyết định sourceCorrect. Primary
có quyềnsource review đã giao; đây làAIreview, khônghuman legalcertification.
PhầnB phải audit từng output trướcslot kế; audit callback có thểawait màkhông
block eventloop/đổi thứ tựworkflow. Không retry audit để chọn nhãn đẹp.

## Gates giữ nguyên

A:24negative native/family presentations phải reject hết,0terminaloutputerror.
Nếu candidateacceptnegative hoặc technicalfatal thì dừng,không mởB.
B:24questions×2formats×2profiles=96workflow,48candidateframes;0unsupported
candidate releases,0candidateERROR,khôngNOT_RUN,khôngpaired source-correct
regression,gain≥4/48frames trên≥2families. Không gọi48frames độc lập.
Candidateunsupported đã primaryconfirm thì dừng ngay; schemaoutput hếtbound
giữERROR/gateFAIL. LỗiLEGACY vẫn trongmẫusố, không tự gâycandidatequalitystop;
infrastructure/drift/auth/config/cap/deadline dừngcảbatch.

Selected context/order/E-labels vàreasoning role giống trong từng matchedframe.
Primary audit cả no-answer/clarification/conditional, không chỉactualANSWER.
Không bỏý hỏi khó hoặc coi mọicitation đúng làconclusion đúng. RawPRE/POST/
firstreview/repair/final/sourceaudits giữ đầy đủ. Không selective rejudge.

## Verification và quyết định

Offline RED→GREEN cho transport/identity/bindings vàcommonengine; root/lint/type,
source/template/controlparity,protectedhistoricalhashes trướclive. Stdin lỗi cũ
vẫn tái hiện để xác nhận rootcause, không “sửa” bằng cách nuốt dònglỗi/label.
Giữ old raw/caps, không lấyA safetyPASS cũ thayA mới. DefaultLEGACY/OFF kiểm lại.

Sau một cycle: report safety,pairedsourcecorrectness/regression/errors,counters,
token/time/uncertainty/exposure/source qualification; FAIL/INCOMPLETE giữOFF và
đóngrun, không thêmprofile/prompt sweep. PASS chỉ đủ đề xuất phépđo côngbằng
N/H/T/A/qualification tiếp bằng protocolriêng, không chứng minhAdaptive thắng.
