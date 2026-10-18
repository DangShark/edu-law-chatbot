# T116A — chuẩn bị calibration judge độc lập, offline

12/10/2026, ADR-0076. **PREPARATION_ONLY, HUMAN_LABELS/TOLERANCES_PENDING.**
Không gọi judge, không phê duyệt gold, không đổi rubric để hợp điểm của Adaptive.

## Phạm vi và công cụ

Judge hiện có: DeepSeek official `deepseek-flash` (DeepSeek-V4.1-Flash),
temperature0/max2048, revisionUNKNOWN; giữ `AnswerJudge`/prompt/rubric hiện có.
Không dùng Qwen verifier PASS hoặc score cũ làm nhãn chuẩn. Không dùng coverage
calibration T103 thay calibration ba axes Citation/Reasoning/Conclusion.

Input prep là array `CalibrationSeed`: familyId, tags và judgeInput theo typed
`JudgeInput` hiện có. Không ghi key/provider settings hoặc filesystem commands
trong seed. CLI chỉ gọi package API, không tải model, dotenv hoặc API/network.
Output chỉ thư mục mới dưới tmp, không overwrite hoặc ghi vào corpus/gold.

Output: blind-inputs.json (IDs cal-001...), review-sheet.json (score null,
sourceReviewedfalse, reviewer/reference pending), review-packet.md (question,
answer, proposed gold/actual retrieved evidence/citations), manifest.json
(source/protocol/judge prompt hashes + private lineage/families/tags).
Private lineage và review labels không đưa vào prompt judge; answer và evidence
giữ nguyên. ID blinding không tự loại hết manh mối phương pháp trong văn phong.

## Người rà làm gì

1. Đọc câu hỏi, đáp án cần chấm, selected evidence, cited canonical nodes/pages
   và toàn quy định/ngoại lệ cần thiết; kiểm reference/gold evidence đề xuất.
2. Điền referenceAnswer đúng nguồn, sourceReviewedtrue, reviewer, reviewNote;
   Citation/Reasoning/Conclusion mỗi score0/1, statusHUMAN_REVIEWED. Không yêu cầu
   mọi score giống nhau. Sai đáp án không tự động làm citation validity bằng0
   ở mọi trường hợp; chấm đủ rubric hiện có, không chỉ presence của [E#].
3. Khóa record/input hash và family exposure trước judge. Nếu input cần sửa,
   tạo version/packet mới; không thay answer để thuận chấm hoặc ghi đè packet.

`calibration_readiness` kiểm exact IDs/không trùng/input hashes, typed score,
attestations và reference/gold đủ cho grounded case. Không xác thực danh tính
human, correctness pháp lý, hoặc tự phê duyệt tolerances. READY_FOR_CALIBRATION_REVIEW
không phải calibration PASS, không quyền live hoặc chứng nhận legal accuracy.

## Mẫu và tolerances trước live

Seed đầu từ bảy canonical T109 fixed-control inputs đã dùng phát triển; fixture
synthetic permission không đưa vào legal calibration. Đây chỉ là packet khởi
động, nhóm hạng tốt nghiệp trùng family và thiếu độ phủ, **không là tập calibration
cuối hoặc held-out**. Expected locals/verdict của T109 không thành axis labels.

T116B cần bổ sung reference/labels source-reviewed và biến thể độc lập: đúng/sai
ngưỡng, ngoại lệ, áp dụng quy chế, citation đúng/sai/không đủ, phép tính, thiếu
fact và false-abstention trên câu đủ căn cứ. Expected-nongrounded trả N/A theo
judge hiện có, báo riêng behavior, không ép chấm0/1 thành answer accuracy.
False-abstention trên expected-grounded/no-answer là guard local NO_ANSWER,
không giả rằng đã gọi judge hay kiểm khả năng LLM chấm khi không có answer.

Trước live phải user duyệt tolerance false-accept/false-reject cho từng axis,
strict và error policy, mẫu số/balance/family coverage. Chưa đặt threshold như
chuẩn học thuật phổ quát; không chọn tolerance sau khi thấy scores. Khóa rubric,
canonical sources, input/reference/review hashes, cùng prompt/config tất cả cases.
Exact-input dedupe ADR-0055: một input khác biệt được chấm theo protocol cố định,
giữ mapping mọi rows/families. Correlated variants không là quan sát độc lập.

T116C chưa chạy: cần human review + tolerance approval + live DeepSeek opt-in
riêng, cap cố định và lưu cả failures. Judge invalid/transport errors=INCOMPLETE,
không drop/mặc định0 hoặc rejudge riêng method thua. Báo confusion/false accept/
reject/missing/errors theo axis/strict/family; random audit và targeted defects
phân biệt. Calibration gate chưa đạt thì chưa final evaluation.

## Verification/lệnh

```powershell
uv run --locked --offline edu-law-eval judge-calibration-prepare --help
uv run --locked --offline edu-law-eval judge-calibration-prepare --inputs tmp/t116/calibration-seeds-v1.json --protocol docs/evaluation/judge-calibration-preparation-v1.md --output-dir tmp/t116/review-v1
uv run --locked --offline pytest packages/eval_harness/tests/test_judge_calibration.py -q -p no:cacheprovider
```

Prep/binder no-network/no-env, IDs/hash/drift/bounds/labels tests; root/Ruff/mypy.
Không sửa `.env`, candidate300, Tree/Graph/Mapping/scorer/default workflow.
