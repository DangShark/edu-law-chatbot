# T110E/T116A — ưu tiên nền đánh giá sau T109 gate chưa đạt

12/10/2026, ADR-0076 user duyệt. **Offline preparation complete**, không phải
T109 readiness, T110 full approval, T116 calibration PASS hoặc benchmark gold.
Không gọi API/judge, đọc `.env`, tải model/embedding, deploy Modal hoặc sửa data.

## T110E — protocol consolidation và freeze

[Protocol v4](../evaluation/empiriolabs-development-protocol-v4.md) giữ v3
methods/units/search budget/common heading, same50IDs/families,45grounded/
5non-grounded, source/scorer/judge prompt/sample/common profile hashes.
`load_frozen_common_protocol` v3/v4 đều PASS; exact parity các fields đã kiểm.
Giữ raw/history v1/v2/v3, không loại case hoặc đổi scorer khi thấy scores.

V4 snapshot `tmp/t110/protocol-v4`:

- Sample SHA256 `3dc93dd7079490397c220c248deef137b78265c7ad3159d9094501523526d7fb`.
- Protocol SHA256 `37ad9af678c67d46dbc89bc1949687f648c97c9e98e59942ed79bbfbb7ef02bd`.
- Manifest SHA256 `307cf741368d15fad1ebd7ac7f5e2d94570b449ecfe28c58b1e8afa0918e7b67`.
- Source300 `ada60627dedd467ab8efb8dba9acfb85a9e6ffda02c3f4a47299427e3efd8f7c`.
- Scorer `d514c5753073b41b8ef1aa21d51337bf69b118c6b6a3e6ac57df80676b29df0d`.

Machine status vẫn DEVELOPMENT_PROTOCOL_PENDING_REVIEW. V4 ghi rõ LEGACY/common
condition, T109 failed experiments OFF; neither legacy nor typed profile được
tự chứng nhận readiness. Full user unit/search/statistics review, T109/C1,
T115 live parity/T116 calibration và T111 held-out gates còn mở. Không dùng
operator reviewed/live flags hoặc chạy T117/final trong lượt này.

## T116A — code và packet có thể rà ngay

Package `judge_calibration.py`: typed seed/review, API chuẩn bị offline và
input-bound readiness checks. CLI `judge-calibration-prepare` chỉ gọi public
package API. Không copy legal domain logic vào CLI hoặc one-off runner.

Artifacts `tmp/t116/review-v1/`:

- [Phiếu đọc](../../tmp/t116/review-v1/review-packet.md): question, answer giữ
  nguyên, proposed gold/actual retrieved evidence và citation/node/page.
- `blind-inputs.json`: cal-001..cal-007, không tags/reviewer/expected scores/
  sourceCaseId trong JudgeInput. Hash
  `0006a69837e1e1235bbc9b7a0bda928f5a09c6b2b492f27cc58c9980b4a2694f`.
- `review-sheet.json`: scores null/sourceReviewedfalse; người rà điền reference,
  source/reviewer/ba axes/status, không dùng verifier PASS làm nhãn. Template hash
  `583d7d302ea80d998c2cb7d9b0594105b30dae2a56557627388b74bbafa18b4b`.
- Manifest pending, providerCalls0/heldOutfalse, DeepSeek official/deepseek-flash/
  temperature0/max2048/revisionUNKNOWN/prompt hash hiện có; manifest hash
  `b92414091024e35cfbc63ec5699e1655a93ba236193b2abb3f5fd5ce61ea8f72`.
- Seed JSON từ7canonical saved controls (không synthetic fixture); hash
  `1d5b38cfb279cf705daf0aa25bfccd99bb2dc048874d34578325f31c02275b1f`.

Đây là **7items/2families khởi động**, đã exposed development, thiếu topic/error
coverage/balance. Không coi7là calibration đầy đủ hoặc nhãn luật đã duyệt.
Exact-input dedupe và source/manual calibration chạy ở lát sau, không triển khai
judge inference trong prep. Blinding IDs không loại hết style/topic cues.

Readiness helper chỉ xác nhận typed record/attestation/input hash; không xác
thực danh tính human/correctness pháp lý hoặc tự duyệt tolerances. Nongrounded
answer axes N/A bị từ chối khỏi seed; false-abstention trên expected-grounded
là NO_ANSWER local guard riêng. Không ép mọi axes chung một label.

## Verification

- A1 RED11FAIL trước module →11PASS; CLI RED1FAIL/11PASS→GREEN12PASS;
  expected-nongrounded RED1FAIL/12PASS→GREEN13PASS.
- Focused prep/protocol24PASS trước eligibility slice; eval_harness regression
  cuối320PASS. Root cuối **1947PASS**,146,98s,1existing TestClient/httpx warning.
- Ruff eval_harness PASS; strict mypy47files PASS. RAM mutation bỏ hash binding
  bị1test bắt (12othersPASS), callable restored/disk SHA unchanged.
- CLI help/prepare/freeze offline đã chạy; actual packet7records thành công,
  protocol loader/hash/sample parity PASS. Unit tests assert no dotenv/network.
- Scoped diff check, no caller-controlled filesystem/network actions; root/tmp
  output guard, reject duplicates/unknown fields/boolean score/input hash drift/
  preexisting output, không silently overwrite. No dependency mới.

## T125 và bước kế tiếp

[Outline/evidence ledger](../evaluation/experiment-evidence-ledger-v1.md) đã
chuẩn bị; không sửa/compile Overleaf hoặc điền bảng kết quả chưa có. T111 user
authoring/approval vẫn giữ; không chỉnh300câu hoặc tự gọi chúng là held-out.

T116B: mở rộng calibration + human/source labels/reference và tolerance trước
live. Đề xuất mới32items/ít nhất8families,16Strict-positive/16Strict-negative,
no false accept/max2false reject/zero evaluation errors chỉ là **proposal chờ
duyệt**, không threshold đã enforce hay chuẩn học thuật. Axes-specific results
vẫn cần báo riêng. Không gọi DeepSeek từ approval đổi thứ tự task.

T109 R1 kế tiếp: một hypothesis tách scope/obligation planning khỏi support
judgment, tối đa hai ngày làm việc kể từ bắt đầu R1. Clock chưa bắt đầu vì lượt
này làm foundations; không lặp prompt cũ. Contract/synthetic RED/pinned batch
và stop gate trước API; chưa triển khai hay cam kết cơ chế mới sẽ đạt.

Không commit/push/cleanup dirty worktree; giữ graph/tree/mapping/canonical,
index/encoder/scorer/rubric/query-time model/default web và mọi historical scores.

## Approval nhận sau technical freeze,12/10

User đã duyệt v4 units/budget/statistics và pilot32/8families/tolerance Strict
FA0/16,FR≤2/16,0errors. [Protocol approval hash-bound](../evaluation/empiriolabs-development-protocol-v4-approval.md)
giữ frozen snapshot PENDING_REVIEW nguyên byte, T110 complete; các chữ pending/
proposal ở phần history trên là trạng thái trước reply. [Pilot32 contract](../evaluation/judge-calibration-pilot32-v1.md)
đã duyệt design/tolerance, chưa human labels/reference/source hoặc judge live.
T116B/C,T109/C1/T115 live và T117/final vẫn chưa đạt; không chạy API từ reply này.
