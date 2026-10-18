# Protocol development v6 — diagnostic readiness trên shared contract v3

13/10/2026. APPROVED_GATE_AND_FREEZE theo ADR0085 và user reply “Duyệt hướng v6,
triển khai gate và freeze mới”. Live/quality receipts là artifact riêng, không suy
ra từ approval hoặc offline tests. V5 FAIL và mọi kết quả âm giữ nguyên.

## Contract kế thừa và delta được duyệt

Các mục 2–7 của [protocol v5](empiriolabs-development-protocol-v5.md), SHA-256
`46279c23bfaf5145191001dbe01c579697635b8dbd32c159524ebb5a620b8333`, là contract
kế thừa ngoại trừ các thay thế ghi rõ dưới đây. Không sửa nguồn v5.

1. Common profile pin mới `native-common-workflow-v3`, server document coverage,
   source-bound clarification release và conditional propagation của ADR0083.
   Sources-first/R1/experimental reviewer flags OFF; không sửa router/retrievers.
2. Thay smoke zero-output-error/behavior-correctness gate bằng **diagnostic gate**
   tại [disposition đã duyệt](../specs/c2-diagnostic-next-step-v1.md). Runtime vẫn
   từ chối invalid output, không ép verdict hoặc đổi rubric/threshold release.
3. Freeze/reservation/counters mới, không continuation/reset/retry v5. CLI/gate
   từ chối drift hoặc caller trỏ sang protocol/run v5 để nhận v6 acceptance.

## Smoke gate v6 — điều kiện đều bắt buộc

- Đúng 10 slots/pairs và order đã định: pilot002/pilot146 ×4methods; pilot019 và
  outside-scope cho Adaptive; một pilot002 Adaptive slot qua real API/web/SSE.
  Mọi row phải settled COMPLETE với typed response, dù response type ERROR;
  NOT_RUN/unhandled exception không đạt gate. Workflow/output errors giữ nguyên.
- Journal START/FINISH khớp, call IDs liên tục từ1, đúng binding case/method/role,
  cap320 total/32 workflow, không inference rerank/support/không retries. Mỗi
  wire response có model `qwen3-5-4b`; runtime/input/model/auth/config/envelope/
  HTTP/transport/cap/deadline/lineage lỗi đều FAIL. Validation output error chỉ
  được giữ khi có detailed output-attempt diagnostic; unknown lỗi không coi đạt.
- Parity chung đúng frozen native-common-v3/query profile, methods/source bridge;
  presented context không quá36000 UTF-8 bytes. Không bỏ evidence/citation gate.
- Ít nhất một structurally valid nonempty PRE draft của grounded request cho
  mỗi method, kèm selected evidence/metric context và journal generation call.
  Đây là readiness để đo, không khẳng định đáp án đúng hoặc verifier tốt.
- Web receipt exit0/realApi/postCount1/done/canonicalSource, không pageErrors hoặc
  webTechnicalIssues. Không gọi thêm inference thay slot lỗi.
- Semantic FAIL/ABSTENTION, behavior mismatch, guarded role-output failure là
  **diagnostic outcomes**, không quality PASS. Luôn lưu issues/trace/PRE/POST.

Gate PASS chỉ mở diagnostic đã quy định; không release hay certify legal accuracy.
T109/T116/T118 quality OPEN, judge PROVISIONAL_UNCALIBRATED. Không dùng verifier
PASS làm reference hoặc chấm reference/gold bên trong workflow.

## Sampling, budgets, review và thống kê

Same exact sample bytes/IDs/families của `tmp/t117/protocol-v5-proposed-r2`,
seed20261008, source300 SHA `ada60627dedd467ab8efb8dba9acfb85a9e6ffda02c3f4a47299427e3efd8f7c`.
13DIRECT/10COMPARISON/22SCENARIO/2CLARIFICATION/3INSUFFICIENT; 45grounded/5behavior.
Development200pairs cap6400Qwen/720DeepSeek; fixed12 cap72Qwen/24DeepSeek; smoke
cap320Qwen/0judge. Mỗi batch≤8h, workflow≤32calls, timeout240s/transport retry0;
fatal drift/config/auth hoặc3transport errors liên tiếp stop, remainingNOT_RUN.

Giữ v5 fixed12 IDs/metadata-only selection, random24 method/case source audit và
targeted errors/disagreements, PRE/POST/usage/latency/denominators, scorer2.2,
paired family bootstrap10000/seed20261010/CI95% và adjusted99,1667% cho6contrasts.
Scorer/DeepSeek official LEGACY temp0/thinkingOFF/rubric giữ; judge chưa calibrated
chỉ là provisional. AI source adjudication theo quyền user không HUMAN_REVIEWED.

## Implementation boundary

Gate/freeze offline và smoke execution là acceptance riêng. Freeze phải pin
approved protocol/ADR, same sample/scorer/judge/common profile và authored
runtime/config/source/baseline inputs trước credentials/network. Generated
next-env.d.ts không là authored input; mọi authored API/web code vẫn được pin.
Một reservation exclusive/batch/freeze. Không tạo freeze khác để retry outcome.
Development/judge/fixed12 chưa được mở bởi chỉ freeze PASS; cần smoke receipt
hash-bound đúng freeze và gate v6 đạt, rồi runner downstream enforce dependency.
