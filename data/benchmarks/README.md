# Bộ đánh giá hiện hành

## T163A — benchmark v2 HIỆN HÀNH, ĐÃ KHÓA (23/10/2026, ADR-0114)

[edu-law-benchmark-v2.json](edu-law-benchmark-v2.json): 347 câu, sha `0ea67dca2effb20464d4fa32a11ab06caea1b29dde763f09341d85f05c680f4d`
([lock](edu-law-benchmark-v2.lock.json), [manifest](edu-law-benchmark-v2.manifest.json),
[split dev 173 / held-out 174](edu-law-benchmark-v2-split-v1.json), seed 20261023, chia 50/50 trong từng nhóm). Phân bố:
OUT_OF_SCOPE 20, CLARIFICATION 15, INSUFFICIENT_EVIDENCE 20, L1 70, L2 50, R1 45, R2 30, R3 32, R4 40, R5 25.
Định nghĩa: [taxonomy](edu-law-benchmark-v2-taxonomy.md), [schema](edu-law-benchmark-v2.schema.json). Nguồn dựng:
[nhãn câu cũ](v2-authoring/relabel-v1.json), [câu mới](v2-authoring/new-cases-v1.json) (67),
[revisions câu cũ](v2-authoring/revisions-v1.json) (8, có lý do); build đặt trang trích dẫn theo fragment của Tree.
Rà duyệt: hai lượt do agent được user ủy quyền (100 câu: 65 ACCEPT / 35 FIX; 36 mục sửa: 33 ACCEPT / 3 FIX đã áp dụng),
**không phải người duyệt độc lập**; 247 câu cũ còn lại chỉ qua gán nhãn + QC tự động. QC 347/347 schema, 721/721 evidence,
0 blocker. Dựng lại: `uv run --locked --offline edu-law-eval benchmark-v2-build --output <file mới>`.

Bộ cũ (gold-360, rule-chain, stress, split T140 và sidecar) đã chuyển nguyên byte vào [archive/v1](archive/v1/README.md); các
mục bên dưới là **lịch sử** và mô tả các file đó tại vị trí cũ.

## T146 — sửa nội dung 16 câu tại chỗ ngày 18/10/2026

Theo duyệt của user, [gold-300-candidates-v1.json](archive/v1/gold-300-candidates-v1.json) được sửa trực tiếp
(không tạo v2): bổ sung căn cứ cho pilot-008 và pilot-064, và chỉnh nhẹ 14 câu. caseId, caseType,
family và câu hỏi không đổi; evidence tăng từ 541 lên 550. SHA hiện hành
`5d94e440483799413e5a94b7065a2df155aff98329642ba2b9f66c33111cd634` (trước đó `ada60627…f8f7c`).
Split T140, usage ledger, approval và lock đã chuyển sang hash mới và ghi hash trước. Bản byte cũ
nằm ở `output/archives/benchmark-history-20261018/`. Các mục T140/T111 bên dưới mô tả bản trước
T146; kết quả đo trước 18/10 dùng bản cũ.
[Biên bản](../../docs/operations/gold300-content-review-20261018.md).

## T140 — split dev/held-out cho đợt khắc phục 16/10/2026

[t140-split-v1.json](archive/v1/t140-split-v1.json) do `python -m edu_law_eval.evaluation_split`
tạo tất định (seed 20261016) từ bộ 300 đã khóa, không sửa dataset. Dev 141 câu =
130 câu đã phân tích ở T138/T132C + nửa mỗi loại behavior; held-out 159 câu
(143 grounded). 285/300 câu từng chạy qua pipeline cũ, nên held-out nghĩa là
**không dùng để thiết kế/tune trong T140**, không phải chưa từng thấy. Xem
[ADR-0098](../../docs/decisions/0098-adaptive-bottleneck-remediation.md).

## T111 — phê duyệt và khóa bộ 300 ngày 13/10/2026

Chủ đề tài xác nhận toàn bộ 300 câu đã được duyệt nhiều lần; không rà lại hoặc
sửa dataset. [Approval](archive/v1/gold-300-candidates-v1.approval.json) ghi
`USER_CONFIRMED_APPROVED`; [lock](archive/v1/gold-300-candidates-v1.lock.json) bind nguyên
byte source/schema/standards/Tree/3PDF. Đây là **bộ được user duyệt dùng đánh
giá phát triển**, `DEVELOPMENT_REUSED`, không independent held-out.
`candidateStatus` nguồn giữ lịch sử; đọc approval sidecar để biết phê duyệt.
Các hash guards/protocol gate hiện hữu không tự thay đổi từ sidecar.
[Receipt](../../docs/operations/benchmark-lock-t111-20261013.md).

## T111A — QC và phiếu rà 13/10/2026

QC offline của bộ300 hiện hành:300/300 schema và541/541 evidence đạt tầng
node/doc/path/hash/page-range/quote, **không chứng minh câu trả lời đúng pháp lý**.
Không đổi nội dung/status của300candidate, không chọn/loại câu theo điểm phương pháp.
Source đã dùng phát triển: ledger tại
[benchmark-usage-ledger-v1.json](../../docs/evaluation/benchmark-usage-ledger-v1.json).
Packet từngcâu giữ C1/C2/PDF/duplicate review `PENDING`, reviewer null; không tự
đặt `GOLD`, `HUMAN_REVIEWED` hoặc `heldOut`. T111B còn mở ở thời điểm QC;
sau đó đã đóng bằng xác nhận user và approval sidecar phía trên, không sửa packet.
[Receipt/IDs cần rà](../../docs/operations/benchmark-qc-t111-20261013.md).

Chạy bằng `uv run --locked --offline edu-law-eval benchmark-qc --help`;
artifact riêng dưới `tmp/t111/`, không commit source-derived packets.

[gold-300-candidates-v1.json](archive/v1/gold-300-candidates-v1.json) là một JSON array
300 câu, gộp theo thứ tự user yêu cầu ngày 06/10/2026:

| Vị trí / caseId mới | Nguồn | Số câu grounded |
| --- | --- | ---: |
| 1–200 / pilot-001…pilot-200 | Pilot200 v2 đã sửa | 181 |
| 201–250 / pilot-201…pilot-250 | Gold50 v8 | 37 |
| 251–300 / pilot-251…pilot-300 | Scenario50 v9 | 50 |

Nội dung ngoài `caseId` giữ nguyên. ID nguồn của v8 vốn là 251–300, v9 là
201–250; đã đổi theo vị trí mới. Không dedupe hoặc đổi questionFamilyId,
question, context, answer, claims, evidence hay candidateStatus.

Ba file dataset riêng được xóa sau verification. [Manifest/mapping](../../docs/operations/gold-300-merge-20261006.manifest.json)
giữ đủ source hashes, 300 ID cũ → mới và mô tả serialization để tái dựng
đúng byte/hash các nguồn từ segment của file gộp khi cần đối chiếu.
[Báo cáo](../../docs/operations/gold-300-merge-20261006.md),
[verification](../../docs/operations/gold-300-merge-20261006.verification.json).

## Các file cần giữ cùng dataset

| File | Vai trò |
| --- | --- |
| [gold-pilot-candidate-v1.schema.json](gold-pilot-candidate-v1.schema.json) | JSON Schema dùng chung cho 300 candidate. |
| [gold-pilot-standards-v1.md](gold-pilot-standards-v1.md) | Tiêu chuẩn gold pilot (`gold_pilot` trong yêu cầu dọn). |
| [edu-law-evaluation-framework-v1.md](edu-law-evaluation-framework-v1.md) | Framework, metric/protocol và điều kiện so sánh baseline. |
| [development-v1.jsonl](development-v1.jsonl) | Fixture 22 câu cho CLI/test/baseline lịch sử, riêng với bộ 300. |
| [development-v1.manifest.json](development-v1.manifest.json) | Manifest legacy đang được CLI/R2/test dùng. |
| [development-v1-1.manifest.json](development-v1-1.manifest.json) | Manifest cùng fixture cho citation tree hiện hành. |

File gộp có 268 grounded, 11 clarification và 21 insufficient-evidence.
Schema/status candidate được giữ; approval v8 chỉ thuộc nội dung source v8,
không tự thành approval toàn bộ 300 hoặc independent held-out. Approval toàn
bộ 300 hiện tại là xác nhận riêng ngày13/10, không kế thừa ngầm từ v8.
[Lock v8 lịch sử](../../output/archives/benchmark-history-20261006/gold-50-candidates-v8.lock.json)
giữ nguyên byte và được manifest gộp tham chiếu.

## Chạy mới và tái lập lịch sử

CLI/launcher evaluation đo mới dùng file 300 và output folder mới. Không resume
checkpoint cũ bằng input mới. Offline `retrieval-rescore` vẫn mặc định đọc
pilot gốc trước sửa tại [archive](../../output/archives/benchmark-history-20261006/README.md)
để giữ annotation của kết quả cũ; các hash guards giữ nguyên.

Changes/source-review/manifests cũ vẫn lưu source caseId và source paths lịch sử;
tra bảng mapping T95 trước khi đối chiếu v8/v9 với bộ gộp. Không so hoặc gộp
score 200/50 cũ thành score 300. Kế hoạch lịch trình giảng viên nằm ở
[tasks](../../tasks/thesis-schedule-history-20260907.md).

## Kiểm tra và lưu hồ sơ sau dọn workspace T96

Chạy offline: `uv run --locked --offline python scripts/maintenance/verify_gold300_merge.py`.
Verifier kiểm schema/hash/mapping và nội dung nguồn được bảo toàn sau gộp;
không thay thế review tính đúng pháp lý hoặc approval gold.
Hồ sơ QC tạm T88–T95 đã chuyển nguyên byte vào
`output/archives/workspace-artifact-history-20261006/curation/`.
Tra [manifest T96](../../docs/operations/workspace-cleanup-20261006.manifest.json)
để ánh xạ đường dẫn cũ; các JSON lịch sử giữ nguyên byte.
