# T109/T116 R1 — đã thực hiện, hai quality gate chưa đạt

Ngày 13/10/2026. Contract user đã duyệt: [ADR-0080](../decisions/0080-frozen-requirements-and-answer-owned-judge-witnesses.md),
[next mechanism v1](../specs/t109-t116-next-mechanism-v1.md). Đây là receipt
thử nghiệm development, không phải chứng nhận đúng pháp lý hoặc release web.

## Kết luận và disposition

| Hướng | Lượt đã chạy | Kết quả | Calls | Lượt tiếp theo |
|---|---|---|---:|---|
| T109 `FROZEN_REQUIREMENTS_V1` | Toàn bộ 8 controls cũ | **FAIL**, khớp kỳ vọng 5/8; false accept 1/4 negatives, false reject 2/4 positives | 22/40 | Fresh8 và workflow/web/SSE **SKIPPED_BY_GATE** |
| T116 `ANSWER_WITNESS_V3` | Toàn bộ 32 development inputs | **INCOMPLETE**, 20 scored và 12 evaluation errors | 44/64 | Confirmation32 và batch32 mới **SKIPPED_BY_GATE** |

Tổng **66 calls**, không gọi thêm từ phần budget dư của contract312. Mọi ca
vẫn nằm trong mẫu số; không retry cả case, best-of, relabel, tăng output budget
hoặc sửa prompt/contract sau khi thấy điểm. Cả hai hypothesis kết thúc theo
stop rule đã duyệt. Code và hồ sơ experiment hoàn thành; **T109/T116 quality
vẫn OPEN, profile OFF**, không mở T115 live/T117, không promote judge hoặc web.
Không có bằng chứng mới rằng Adaptive vượt baseline.

## Triển khai đã kiểm

T109: planner chỉ nhận question/raw caller context/selected sources trước draft;
server khóa requirements/IDs/hash/anchors. Generator và reviewer dùng cùng
ledger, phân biệt RULE/INPUT_FACT/DERIVED_VALUE/APPLICATION; deterministic gates
giữ nguyên, valid semantic FAIL không sinh lại đáp án. Opt-in dùng chung
Hybrid/Hierarchy/native baseline workflow, không lấy gold vào runtime.

T116: checklist riêng phía offline, thuộc reference đã khóa; witness phải là
literal trong candidate answer với exact Unicode `[start,end)`. Exact ID coverage,
duplicate JSON rejection, reasons và score/witness consistency kiểm ở server.
LEGACY/V2 identities/default không đổi. Per-freeze START reservation ngăn reset
budget bằng cách đổi output directory. Business logic nằm trong packages, CLI
chỉ gọi public API; generated inputs/journals nằm dưới `tmp/`, không commit.

Trước live có rà độc lập và sửa fixture/checklist: citation chia thưởng phải có
cả nguồn mức thưởng và nguồn chia đều; tình huống6/7 tín chỉ có checklist riêng;
không bắt hiển thị phép tính/ý bãi bỏ nếu câu hỏi không yêu cầu. Các bản dẫn xuất
v1 superseded giữ lại nhưng **NOT_RUN**. Không đổi reference hoặc expected labels.

## T109: từng control và nguyên nhân

| Control | Expected → actual | Nhận xét |
|---|---|---|
| `positive-three-version-lookup` | PASS → PASS | Ba phiên bản tra cứu được chấp nhận. |
| `negative-uncited-exception` | FAIL → FAIL | Bị ownership gate chặn vì RULE cần thiết không nằm trong citation của claim. |
| `negative-mixed-rank-boundary` | FAIL → FAIL | Bị ownership gate chặn ở E5; không suy reviewer hiểu đúng mọi ngưỡng từ verdict này. |
| `positive-exact-threshold-cause` | PASS → PASS | Trả lời đúng riêng nguyên nhân6/120=5% không làm hạ hạng; rationale reviewer lại gán GPA3,70 là Khá. PASS không chứng minh rationale đúng. |
| `positive-rank-and-exception` | PASS → FAIL | `CALCULATION_INVALID_2`, bị guard chặn trước semantic review. |
| `negative-cited-exception-ignored` | FAIL → PASS | **False accept**: draft kết luận Xuất sắc dù7/120 vượt5%; reviewer tự suy ra Giỏi trong rationale nhưng vẫn đánh dấu chính claim Xuất sắc là supported. |
| `negative-wrong-property-source` | FAIL → FAIL | Requirement missing/uncited và unsupported claim. |
| `positive-assumption-permission` | PASS → FAIL | Reviewer coi requirement “chắc chắn được phê duyệt” bị nguồn bác bỏ là draft sai, dù draft đã trả lời đúng rằng quyền đề nghị không đồng nghĩa tự động được phê duyệt. |

Ca positive-rank giữ nguyên draft lịch sử:
`Phép tính: 7/120*100 = 35/6 %. Khối lượng học lại vượt quá 5% ...`.
Phép tính đúng, nhưng guard hiện tại không bật inline parsing trong lượt control,
dùng full-match cho cả claim gồm phép tính và kết luận nên báo INVALID. Đây là
lỗi format/guard, **không phải kết luận pháp lý sai**. Không sửa fixture/guard rồi
chạy lại trong hypothesis này; kể cả bỏ riêng blocker ấy, false accept ở ca
negative vẫn độc lập làm gate FAIL.

Planner đã khóa target/IDs nhưng một số items tình huống vẫn có `inputAnchors=[]`.
Immutability giữ được một kế hoạch thiếu liên kết facts; nó không chứng minh
planner đầy đủ. Rationale reviewer có thể tự trả lời câu hỏi đúng thay vì kiểm
claim thực sự của draft, hoặc nhầm câu hỏi yes/no với một mệnh đề phải đúng.
Đây là hạn chế ngữ nghĩa của cơ chế, không phải lỗi retrieval/corpus.

22 START/22 FINISH,15 RESPONSE và7 `PROVIDER_OUTPUT_ERROR` được giữ trong journal;
structural corrections nằm trong max2 attempts/role. Sau correction mọi8ca có
MEASURED verdict, không có case bị bỏ. Những lỗi trung gian không bị xóa để
báo “provider ổn định”. Query-time: EmpirioLabs Qwen3.5-4B, temperature0,
thinkingOFF/webOFF; không chuyển sang DeepSeek để cứu controls.

## T116: lỗi witness, không lấy điểm từ payload bị từ chối

DeepSeek official `deepseek-flash`, temperature0/thinkingdisabled/output2048,
max2attempts/input. 32unique inputs/8families,16positive+16negative; labels do AI
được user ủy quyền rà, **humanReviewed=false, heldOut=false**.

12ca `JUDGE_OUTPUT_SCHEMA_ERROR`: `cal-009`, `cal-010`, `cal-012`, `cal-013`,
`cal-014`, `cal-015`, `cal-016`, `cal-017`, `cal-020`, `cal-024`, `cal-031`,
`cal-032`. Cả12 đều đã dùng2attempts; raw responses cho thấy witness text không
bằng `answer[start:end]`, dù prompt đã cung cấp catalog offsets/text chính xác.
Có response tự diễn đạt lại witness thay vì chép nguyên văn. Tất cả24responses
của12ca này có ít nhất một literal/offset mismatch; không phải transport error.

Ví dụ `cal-017`: model khai start0/end16, text `GPA học kỳ là 3,20`; slice thật
chỉ là `GPA học kỳ là 3,`. `cal-009` còn lấy end96 cho một câu ngắn hơn nên
slice kéo sang đầu citation. Server từ chối đúng ownership contract, không tự
dịch offset/tìm text gần đúng để chấp nhận hoặc trích score từ output lỗi.

Trong20ca có score hợp lệ: Strict trueAccept11/trueReject9/falseAccept0/
falseReject0, không axis mismatch. **Không báo độ chính xác100% hoặc PASS**:
12/32ca lỗi vẫn trong denominator, gate errorsMaximum0 chưa đạt. Những input
không lỗi chỉ cho tín hiệu chẩn đoán, chưa đủ calibration judge.

44 START/44 FINISH,32unique inputs; runner hoàn tất toàn batch kể cả ca lỗi.
Confirmation được frozen trước live nhưng không chạy vì development INCOMPLETE.
Không mở batch mới hoặc dùng phần budget dư để selective rejudge.

## Artifacts và bindings

- [T109 report](../../tmp/t109/requirements-original-live-v1/report.json),
  [attempts](../../tmp/t109/requirements-original-live-v1/attempts.jsonl),
  [freeze](../../tmp/t109/requirements-freeze-v1/manifest.json).
- [T116 pair report](../../tmp/t116/witness-pair-live-v1/report.json),
  [development report](../../tmp/t116/witness-pair-live-v1/development/report.json),
  [results](../../tmp/t116/witness-pair-live-v1/development/case-results.jsonl),
  [attempts](../../tmp/t116/witness-pair-live-v1/development/judge-attempts.jsonl).
- Per-freeze receipts: `tmp/t109/requirements-freeze-v1/original-run.jsonl` và
  `tmp/t116/witness-development-freeze-v1/witness-run.jsonl`, đều START/FINISH.

| Artifact | SHA-256 |
|---|---|
| T109 freeze manifest | `77c724ed53062c4ec72929becdc94d0d7d8099644a77d6071205cec9934defff` |
| T109 report | `0e449d2953426db4f9afc71bf45ee687f10558715c2a22df2a2fe611d2045057` |
| T109 attempts | `044be134360e17e2038d31ad7247ffff54929a39562a5a9d6df81b7938ec68ae` |
| T116 development manifest | `4ee4a98d07189eef746320700edacf2f9e83506c021ebaec9798b724dc93a8da` |
| T116 confirmation manifest | `a6a1d9f357d76882edf222b4a1fea94d5cb0366e1c3342545690eef5cb67b647` |
| T116 pair report | `5522f15c670a46d9640d9c4992d9c35ff1472c0827ce92fdf06a8992ca82a9d3` |
| T116 development report | `de2177210d845f4f64b55e33d68effde8c02f2351a62b2f9afbf6553bc9addc6` |
| T116 attempts | `620b3774cabc6062a887ad922f301004b639a1d2e3cbdfb091b57460d77d7de6` |

Post-run public frozen validation PASS: T10915source/code/origin bindings và
hai T116 freezes32inputs/checklists/reviewer/source/profile bindings. SHA dataset300,
schema, Tree, Graphv5, Mappingv5 nguyên; không đọc/sửa `.env`, không tái rà300.
Protocolv4 SHA `37ad9af678c67d46dbc89bc1949687f648c97c9e98e59942ed79bbfbb7ef02bd`
và manifest `307cf741368d15fad1ebd7ac7f5e2d94570b449ecfe28c58b1e8afa0918e7b67`
giữ nguyên; không chạy profile mới dưới frozen protocol cũ.

## Verification cuối lượt

```powershell
uv run --locked --offline pytest -q -p no:cacheprovider --basetemp=tmp/next-mechanism-post-live-20261013
uv run --locked --offline ruff check packages/rag_engine packages/eval_harness packages/query_api
uv run --locked --offline mypy --python-version 3.12 packages/rag_engine/src packages/eval_harness/src packages/query_api/src
```

Root **2119passed**,1existing Starlette deprecation warning,108,87s;
Ruff PASS; mypy **196sourcefiles PASS**. Offline tests không gọi mạng. Không
coi test PASS là legal/LLM gate PASS; không commit/push hoặc dọn worktree có
thay đổi của user. Post-run source validation không gọi provider.

## Đề xuất tiếp theo — CHƯA ĐƯỢC TRIỂN KHAI

Theo stop rule, không tiếp một vòng prompt/witness tuning trong R1. Đề xuất
chuyển sang **diagnostic-only** có protocol/dependency được user duyệt riêng:
giữ cùng model/prompt/conditions cho bốn phương pháp, lưu toàn workflow errors,
retrieval scores và automated scores từ profile hiện hữu; rà/adjudicate đáp án
để tách lỗi retrieval/generation/verifier/judge. Judge chưa calibrated nên điểm
tự động là provisional, không làm ready web release/final superiority claim.

Không tự chạy T115/T117 theo hướng này. Cần chốt protocol mới và phạm vi rà/
adjudication trước live; giữ nguyên protocolv4/history, không lấy approval API
chung để ngầm bỏ quality gate. Một sửa format arithmetic hoặc cơ chế witness
dùng server-owned span IDs chỉ là ứng viên nghiên cứu sau này, không phải kết
quả đã đạt hay được phép thử tiếp trong budget R1 này.
