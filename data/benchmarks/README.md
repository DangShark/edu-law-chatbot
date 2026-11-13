# Bộ đánh giá hiện hành

## capability-v1 — BENCHMARK CUỐI, KHÓA 13/11/2026 (300 câu, ADR-0121, F26)

- Nội dung câu nằm ngoài repo: `D:/KLTN/benchmark-capability-v1/authored/capability-v1-300.json`, sha256
  `2202fbec15c9bccfcad6e4d04d7d0ce7aac3c4737ff03a7b7c9d3d514e6189f0`. Repo chỉ giữ cam kết
  [capability-v1.commitment.json](capability-v1.commitment.json): hash, số câu theo năng lực/trục ẨN–LỘ, 34 cặp, hash các file
  nguồn. Bản `LOCK.json` cùng nội dung nằm cạnh bộ câu; các file `authored/` đặt read-only.
- Chưa chép nội dung câu vào repo trước khi user ghi nhận đóng băng hệ thống. Chạy Adaptive và 4 baseline đúng một lần.
- v2.3 bên dưới là bộ phát triển; `final-benchmark-v1.commitment.json` (`final-candidate-10`) đã bị bỏ ngày 13/11 và chỉ còn
  là lịch sử.

## Benchmark v2.3 — HIỆN HÀNH từ 28/10/2026 (300 câu, v2.2 sửa câu chữ 54 câu)

[edu-law-benchmark-v2.3.json](edu-law-benchmark-v2.3.json) (sha `db9883593e5e…`, [manifest](edu-law-benchmark-v2.3.manifest.json),
[split](edu-law-benchmark-v2.3-split-v1.json): dev 151 / held-out 149) = v2.2 + [corrections-v2.3.json](v2-authoring/corrections-v2.3.json).
User 28/10 duyệt sửa 54 câu kém chất lượng do rà câu chữ chỉ ra (không dựa trên điểm hệ thống): mơ hồ hai cách hiểu (206, 235,
258, 278, 282, 298, 317, 341, 347), lộ đáp án (134, 316), claim hẹp hơn câu hỏi (055), còn lại là câu chữ khó đọc/dẫn dắt/
thuật ngữ ("cap" → "giới hạn tối đa"). Chỉ đổi câu hỏi, dữ kiện, phạm vi và claim cho khớp ý định gold: **0 câu đổi nhãn, 0 đổi
nhánh, 0 evidence đổi**, mã câu và split giữ nguyên. QC 300/300 schema, 569/569 evidence, 0 blocker. 42 câu đổi là gold
Hierarchical; số đo v2.2 của các câu này không còn dùng được, phải đo lại cả hai nhánh. Dựng lại:
`uv run --locked --offline edu-law-eval benchmark-v2-correct --dataset data/benchmarks/edu-law-benchmark-v2.2.json --split
data/benchmarks/edu-law-benchmark-v2.2-split-v1.json --corrections data/benchmarks/v2-authoring/corrections-v2.3.json --output
<file mới> --split-output <file mới>` (test tái lập hash trong `test_benchmark_corrections.py`).

## Benchmark v2.2 — nguồn dựng v2.3 (26/10/2026, 300 câu, user chốt; thay bởi v2.3 ngày 28/10)

Từ 28/10 đo mới dùng v2.3 (`t163_native_offline` đọc v2.3; 137 câu gold Hierarchical như v2.2). F9 (`t163_f9_answers`) đã khóa
`freeze.json` trên v2.1 nên ghim v2.1 làm hồ sơ; `t163_graph_gate` giữ v2 theo freeze cũ. v2 và v2.1 bên dưới là chuỗi dựng
của v2.2 (test tái lập hash cần cả hai), không còn là bộ hiện hành.

[edu-law-benchmark-v2.2.json](edu-law-benchmark-v2.2.json) (sha `8bd618ec4a55b9c1d26b97639ae55793d8cb421d91fda8f88045544705e9ef94`,
[manifest](edu-law-benchmark-v2.2.manifest.json), [split](edu-law-benchmark-v2.2-split-v1.json): dev 151 / held-out 149)
là tập con của v2.1 theo [subset-v2.2.json](v2-authoring/subset-v2.2.json). **Chọn không dựa trên điểm của hệ thống nào**:

- bỏ 32 câu còn lỗi gold theo [remaining-fixes A8](../reports/t163-benchmark-v2.1-verification-20261026/remaining-fixes.json)
  (3 nội dung 220/339/345, 2 chưa rõ thời hạn 239/342, 27 nhãn/path/căn cứ);
- bỏ 8 câu mức L trùng questionFamily với câu được giữ (091, 111, 112, 118, 124, 142, 144, 149);
- bỏ thêm 4 L1 + 3 L2 theo thứ tự `sha256("20261026:<caseId>")` (079, 097, 101, 108, 169, 170, 172) để tỷ lệ L1/L2 giữ như v2.1.

| Loại | v2.1 | v2.2 |
|---|---:|---:|
| L1 / L2 | 71 / 53 | 62 / 46 |
| R1 / R2 / R3 / R4 / R5 | 45 / 28 / 32 / 40 / 23 | 31 / 23 / 29 / 36 / 18 |
| OUT_OF_SCOPE / INSUFFICIENT_EVIDENCE / CLARIFICATION | 20 / 20 / 15 | 20 / 20 / 15 |

Gold Hierarchical 168 → 137, Hybrid 124 → 108. R1 giảm nhiều nhất vì 14/32 câu lỗi gold là R1. Mỗi dòng giữ lại trùng byte
với v2.1 (cùng mã, thứ tự tương đối, split), nên số đo cũ trên v2.1 lọc theo mã câu là số đo trên v2.2, không cần gọi lại.
Còn 4 questionFamily có hai câu (034/270, 277/278, 308/310, 314/315; ba cặp đầu nằm hai phía split). Tập này đã từng được
đo trong T163F/F9 nên không phải tập kiểm tra mù. Dựng lại: `uv run --locked --offline edu-law-eval benchmark-v2-subset
--output <file mới> --split-output <file mới>` (test tái lập hash: `packages/eval_harness/tests/test_benchmark_subset.py`).

## Benchmark v2.1 — LỊCH SỬ, nguồn dựng v2.2 (26/10/2026)

[edu-law-benchmark-v2.1.json](edu-law-benchmark-v2.1.json) = v2 khóa + [corrections-v2.1.json](v2-authoring/corrections-v2.1.json)
(67 câu sửa, mỗi câu có lý do; 7 phát hiện không áp, có lý do). Nguồn phát hiện:
[đối soát 347 câu](../reports/t163-benchmark-v2-source-audit-20261026/review-summary.md); mỗi phát hiện được đối chiếu lại
với Tree và PDF canonical trước khi áp. **Giữ nguyên mã câu và thành viên dev/held-out**
([split v2.1](edu-law-benchmark-v2.1-split-v1.json) chép danh sách của split v1, chỉ đếm lại theo nhãn mới), nên điểm v2 và
v2.1 so được theo từng câu. 18 câu đổi nhãn, 4 câu đổi nhánh (bench-250, 321, 328, 344: Hierarchical → Hybrid); gold
Hierarchical 172 → 168, Hybrid 120 → 124. 347/347 câu đúng schema v2, mọi trích dẫn khớp nguyên văn Tree, trang tính lại theo
fragment; 721 → 736 evidence. Dựng lại: `uv run --locked --offline edu-law-eval benchmark-v2-correct --corrections
data/benchmarks/v2-authoring/corrections-v2.1.json --output <file mới> --split-output <file mới>` (test tái lập hash trong
`packages/eval_harness/tests/test_benchmark_corrections.py`). Bản v2 bên dưới giữ nguyên byte làm hồ sơ. Đã bị thay bởi v2.2.

## T163A — benchmark v2, ĐÃ KHÓA, LỊCH SỬ (23/10/2026, ADR-0114; thay bởi v2.1 rồi v2.2)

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

Lệnh `benchmark-qc` (T111) đã gỡ ngày 28/10 (T165) cùng các module eval T82–T139; artifact `tmp/t111/` nằm trong
`output/archives/tmp-history-t109-t139-20261028.tar.gz`. QC của benchmark v2.x chạy trong `benchmark-v2-*`.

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

## Phạm vi đo của v2.3 (09/11/2026, ADR-0119)

`edu-law-benchmark-v2.3.json` giữ nguyên 300 câu vì receipt lưu hash của file. Harness chỉ đo 265 câu: bỏ CLARIFICATION (15) và
OUT_OF_SCOPE (20) theo `caseType`.
