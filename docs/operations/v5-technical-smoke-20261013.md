# V5 technical smoke — 13/10/2026

## Kết quả thực tế

**INCOMPLETE / gate FAIL do lỗi freeze của harness**, không phải provider error.
User đã duyệt protocolv5 theo ADR0081. Run duy nhất:
`tmp/t117/v5-smoke-20261013`; không resume, retry whole case, reset reservation
hoặc sửa raw manifest/report. Qwen20 physical attempts, DeepSeek0.
10expectedrows:4COMPLETE/6NOT_RUN; attempt START20/FINISH20,0provider errors,
0output shape failures. Development200/fixed12/judge vẫn NOT_RUN/SKIPPED_BY_GATE.

| Slot pilot-002 | Method identity thật | Response | Qwen calls | Workflow time | Total tokens |
|---|---|---|---:|---:|---:|
| B1_DENSE/CLI | DENSE_ONLY | ANSWER | 5 | 30,785s | 49.586 |
| B2_HYBRID/CLI | DENSE_BM25_RRF | ANSWER | 5 | 27,718s | 48.971 |
| B3_GRAPH/CLI | ENTITY_GRAPH_TRAVERSAL | ANSWER | 5 | 29,258s | 55.579 |
| ADAPTIVE/web/API/SSE | ADAPTIVE_ROUTER → HYBRID_RAG | ANSWER | 5 | 24,241s | 51.225 |

Mỗi slot một citation, first/final verifierPASS, không repair. Saved retrieval
Recall@5 và selected-context recall đều1 trên **một câu duy nhất**; không suy ra
ưu thế Adaptive hoặc accuracy toàn corpus. Totaltokens là sum mọicalls, không
phải context một request. VerifierPASS chưa là kết luận đúng pháp lý.

Browser test thật1PASS/32,7s process time, không fake API hoặc extra inference:
onePOST,HTTP200,SSEdone,0pageerrors, citation clicked/source visible. Canonical
node `node:vnu_qd_3079_2010:attached_regulation:article_43:clause_8`, PDFpage44.
Đã xem ảnh `browser.png`: ANSWER/Hybrid, card ghi năm2010, source panel có đúng
node/page; trace phân biệt total tokens và largest prompt. Không đưa keys sang
Next/Chromium. Owned API/web servers đã dừng, không deploy cloud.

## Nguyên nhân dừng và sửa offline

Sau slot web, toàn bộ299frozen input paths được so hash: tại thời điểm đó chỉ
`apps/web/next-env.d.ts` đổi từ imports `.next/types/...` sang `.next/dev/types/...`.
`next dev` tự sinh file này; runner tính nhầm generated declaration thành authored
source. Hash guard đúng cơ chế, nhưng danh sách input sai nên báo INPUT_DRIFT.
Đây là lỗi instrumentation/preflight, không thể dùng run thiếu này làm benchmark.
Hành vi regenerate được xác nhận trong [tài liệu Next.js](https://nextjs.org/docs/app/api-reference/config/typescript#next-envdts).

TDD: test RED do thiếu API `freeze_diagnostic_inputs`, sau sửa GREEN15focused.
Future freezes bỏ **đúng một generated file** `apps/web/next-env.d.ts`, giữ toàn
bộ authored API/Python/TS/TSX/JSON/config và bổ sung CSS/MJS. Test cũng thay
`next.config.ts` và xác nhận vẫn phát hiện drift. Không sửa existing manifest,
không coi existing FAIL thành PASS hoặc bỏ hash checks/source review.

Verification trước live: root2160PASS/1existingStarlettewarning, RuffPASS,
mypy217PASS,web lint/typecheck/buildPASS; cap mutation1FAIL→restore6PASS.
Sau fix:15focusedPASS/root2161PASS/RuffPASS/mypy59PASS. No gold300/Tree/Graph/
Mapping/canonical/index edits; no.env inspection.

## Immutable receipt bindings

| Artifact dưới run directory | SHA-256 |
|---|---|
| manifest.json | `592b60e38ab297203c13172d0872dd63adac479dec79f0e134c045a253fd63c5` |
| report.json | `07bd47f1d94593777a0462b789e2e6ab46f04ba5cb0b3755d31fd0296529d922` |
| attempts.jsonl | `6730a716739b64b4f879757145695dca551ed534fa045fd30cc2adf6ba4702de` |
| cases.jsonl | `95fff1630d93187531a67c04364bd115b52f455d15f8caf6a73a809353ec7641` |
| browser-receipt.json | `d3d39edeb5c4b1ff7843e03af0fa02bbc067274f676824e1c59c6dd5931eacfd` |

Runtime inputs aggregate hash trước inference:
`4ab726b1fee23020ac18de9bf025ea7dac96c94e851b88fbcce05c3ee036b58e`.
Protocol/approval vẫn hash-bound; runtime fix sau stop cần snapshot mới.

## Disposition cần chốt

Đã hỏi user về **tiếp chỉ6NOT_RUN slots**, không chạy lại4slots, nối exact old
journal/counter20 và giữ cap tổng320 (remaining≤300). Chưa có approval tại mốc
này; runner vẫn chặn per-freeze repeat. Nếu được duyệt cần continuation contract,
freeze/test linkage trước live; báo segmented freeze, không tự gọi same-freeze
complete run. Không tự reset cap/mở development từ4answers hoặc browserPASS.
T109/T116quality OPEN; T109H2/T115D technical acceptance vẫn chưa hoàn tất.

**Update sau phản hồi user:** đã duyệt “Duyệt tiếp6slots,giữcounter/hồsơcũ” tại
ADR0082. Continuation code/TDD đãlàm26focusedPASS/Ruff/mypy218PASS; root đangkiểm
trước live. Counter20/remaining300/deadlinegốc, originalhashes pin trực tiếp;
mọi coreprompt/provider/API/native/corpus drift bị chặn. Khôngrun thêm tại mốc
update này; permission không chuyển oldFAIL thànhPASS.
