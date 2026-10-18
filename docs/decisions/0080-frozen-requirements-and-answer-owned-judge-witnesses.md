# ADR-0080 — Requirements trước draft và judge witness thuộc answer

Trạng thái: ACCEPTED,13/10/2026. User duyệt toàn contract
[next mechanism v1](../specs/t109-t116-next-mechanism-v1.md), tổng tối đa312calls.

## Quyết định

T109 một hypothesis: requirements từ question/context/selected sources trước
draft, server IDs/hash bất biến; review từng ID, phân biệt RULE/INPUT_FACT với
DERIVED/APPLICATION. Không gold query-time, defaultOFF. T116 một hypothesis:
frozen required-claim checklist offline và answer-owned literal witnesses,
strict duplicate JSON rejection; cùng DeepSeekofficial/temp0/output2048/rubric.

T109 hai batch8control có điều kiện,≤40calls/batch; sau cùngPASS mới workflow/
web/SSE≤40calls. T116 ba batch32 có điều kiện,≤2attempts/input/≤192calls.
Giữ nhãn/tolerance/failures, không best-of/sweep/relabel hoặc lấy budget dư cũ.
T109 research timebox hai ngày từR1 ngày13/10. Không mặc định promote profile.

## Slices và verification

R2a: pure frozen contracts/witness validation và independent RED; R2b: opt-in
generator/verifier/engine + common baseline parity/default legacy; R2c: frozen
checklist/control manifests, bounded public runners/attempt journals. R3: offline
root/Ruff/mypy/source/hash/negative mutations trước live; batch fail/incomplete
dừng hypothesis, không mở T115/T117. Protocol mới pin profiles cần review trước
comparison; giữ v4 và các snapshots cũ. Không .env/gold/corpus/index edits.

## Outcome13/10 — không promote

Thử nghiệm đã thực hiện theo contract: T109original8FAIL22calls,
T116development32INCOMPLETE44calls/12witnesserrors. Batch tiếp skipped theo gate;
dừng cả hai hypothesis, không tuning/nới acceptance. Quality tasks vẫnOPEN,
profilesOFF, T115live/T117NOT_RUN. [Receipt](../operations/t109-t116-next-mechanism-20261013.md).
