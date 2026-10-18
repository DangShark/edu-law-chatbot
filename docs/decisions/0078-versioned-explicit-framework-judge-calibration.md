# ADR-0078 — T116D judge instruction theo framework, versioned development

Trạng thái: ACCEPTED,13/10/2026. User duyệt “Duyệt hai batch có điều kiện”.

## Bằng chứng và quyền

Lượt LEGACY32 đã FAIL:FA1/16,FR0/16,0errors. Judge nhận ra phép tính trung gian
sai nhưng choReasoning1, và có các Citation dựa vào đúngnode thay vì support.
User duyệt một thử nghiệm mới: toàn32input cũ, nếu đạt gate thì thêm32controls/
8families khác, tối đa128attempts cho hai batch. Giữ raw lượtFAIL, nhãn và ngưỡng.

## Quyết định

- Thêm opt-in `EXPLICIT_FRAMEWORK_V2`, LEGACY vẫn default và nguyênprompt/hash.
  Không đổi rubric3axes/StrictAND; instructionV2 làm rõ phép tính hiển thị và
  internal contradiction, appliedclaim support, completeness vs citation,
  correctexplicitfinalconclusion vs sai reasoning theo framework§5.1.
- Không câu/ID/doc/chủđề đặc biệt trong codeprompt. V2 chỉ có consistency check:
  allscores1 không đồng thời khai báo residual errorType. Output mâu thuẫn là
  schemaerror có bounded retry, không force0/PASS; attempts≤2 giữ đầy đủ.
- Cùng DeepSeek official/deepseek-flash/temp0/output2048/thinkingdisabled.
  Profilev2 và prompt/identity hash riêng trong freeze/run. Legacy receipts,
  T110v4/profile approvals và comparison runtimes không tự chuyển.
- Frozen trước live:32labels cũ không đổi; fresh32 từ8families khác bằngmetadata,
  4variants/family2positive2negative, sameStrictFA0/16,FR≤2/16,0errors. Fresh
  nghĩa chưa dùng trongT116, không held-out vìgold300 exposeddevelopment.
- Batch2 chỉ chạy khi batch1 gatePASS. Một version/hypothesis, không model/prompt
  sweep hoặc selective rejudge. FAIL/INCOMPLETE giữtaskOPEN, không relabel/lowerbar.
- Review source/reference/labels vẫn AIđượcusergiao theoADR0077, khônghumantruth;
  AIreview+căn cứ canonical và provenance trước outputs. Humanfinal riêng.

## Verification và hậu quả

RED→GREENcho versionedprompt/legacyidentity/no-labelleak/outputconsistency/
profilebinding/defaultOFF. Rà nguồn và freeze cảtwo batches trước live; code,
source/hash, budget/progress/attempt journals và confusion/failures đầy đủ.
Nếu cảtwo gates đạt, chỉ complete T116developmentcalibration choV2; không tự
promote judge default/chấmcomparison/final hoặc chứng minh Adaptive thắng.
Không corpus/gold/index/router/answer-generation/ACD/finetune/Modal/.env changes.
