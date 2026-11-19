# Bộ đánh giá

## test-v2 — benchmark chính, khóa r3 19/11/2026 (200 câu)

- Bản khóa: `D:/KLTN/benchmark-test-v2/authored/test-v2-200.json` (`LOCK.json` r3), sha256
  `c93dfdc4774d625181f1e1a1bf6c118d74f71d03edda2b55d2aca5dc26673929`. Bản sao trong repo theo yêu cầu user (19/11):
  [test-v2-200.json](test-v2-200.json), cùng byte. Đây là ngoại lệ với quy tắc giữ câu held-out ngoài repo.
- r3 = r2 + errata-02 (rà lại 200 câu, 5 câu sửa câu cấm/metadata, không đổi điểm), khóa sau lượt rà 200/200 ACCEPT
  (`review/claude-audit-20261119/REPORT.md`). Giới hạn đã biết ghi trong `LOCK.json` (vd test-244 phạm vi câu hỏi).
- r2 = r1 + errata-01: rà người 200 câu, 5 câu sửa gold (test-027, 102, 209, 267, 268), 0 câu hỏi, nhãn hay dữ kiện
  đổi. Hồ sơ: `D:/KLTN/benchmark-test-v2/errata/` (`ADJUDICATION-01.md`, `errata-01.json`, `apply_errata.py`).
- r1 (khóa 18/11, sha `a96bc53a…`, F43/F47.5) là lịch sử, lưu ở `D:/KLTN/benchmark-test-v2/history/lock-r1-20261118/`.
  Commitment r2 khai r1 trong `questionCompatibleDatasets`, nên run và subset làm trên r1 vẫn chấm được theo gold r2.
  Run mới ghi sha r2. Chấm lại mọi run tham chiếu theo r2 (phát lại journal) trùng điểm `scores-errata-01`.
- Cam kết: [test-v2.commitment.json](test-v2.commitment.json) (`benchmark: test-v2`, cùng schema test-v1, 30 cặp); là
  mặc định của `--commitment` từ 19/11 (F54.1).
- Lỗi phát hiện sau r2 ghi errata riêng (`score --errata`, chỉ sửa gold, cấm đổi câu hỏi) và báo điểm trước/sau.
- Chấm bằng cùng bộ chấm (`--commitment data/benchmarks/test-v2.commitment.json`). Thay test-v1 làm bộ held-out;
  test-v1 nửa đầu (`subset-100`) là dev từ 17/11.

## test-v1 — bộ held-out cũ, khóa r5 16/11/2026 (200 câu, ADR-0124; đã thay bằng test-v2)

- Nội dung câu nằm ngoài repo (`benchmark-test-v1/authored/test-v1-200.json`), sha256
  `b22e6d4e35ab42f74857abaefc3350bc3cf607f048be174f461f2f41144fcb88` (user chốt 16/11; r1–r4 là lịch sử). Repo chỉ giữ
  cam kết [test-v1.commitment.json](test-v1.commitment.json): hash, số câu theo topology, reach, operation, freshness,
  31 cặp HIDDEN/LEXICAL.
- Chấm bằng cùng bộ chấm với capability-v1 (`--commitment data/benchmarks/test-v1.commitment.json`), mục 9 của
  [spec chấm](../../docs/specs/capability-v1-scoring-spec.md). Mỗi hệ thống chạy đúng một lần; không tinh chỉnh hệ thống
  theo test-v1; lỗi phát hiện sau ghi errata riêng.
- Tập con (F40, 16/11): `python -m edu_law_eval.capability.cli subset --size N --output FILE` chọn tất định N câu phân
  tầng theo topology × operation (cặp đi cùng nhau, 0 call, không ghi đè); `--case-ids FILE` cho `validate`, `score`,
  `run-adaptive` chỉ chạy/chấm các câu đó, `report.json` ghi `caseSubset`. Tập 100 câu đang dùng nằm ngoài repo:
  `D:/KLTN/test-v1-subset100/subset-100.json` (sha `dd30b8f9…`, seed 859).
- Ghép run chạy theo phần (F41, 17/11): `cli merge-runs --run A --run B --output C` kiểm cùng hệ thống/dataset/config/
  model/ngân sách, câu rời nhau, hợp đủ bộ (hoặc đủ `--case-ids`), chép nguyên record, rồi kiểm như mọi run.
  `--accept-config-difference REASON` chỉ dùng khi đã kiểm phần khác không ảnh hưởng bước sinh; lý do ghi vào
  `mergeNote`. Chấm lại bộ đã ghép: chép `judge-journal.jsonl` cũ sang thư mục chấm mới để câu cũ phát lại 0 call.

## capability-v1 — benchmark cuối, khóa 13/11/2026 (300 câu, ADR-0121)

- Nội dung câu nằm ngoài repo (`benchmark-capability-v1/authored/capability-v1-300.json`), sha256
  `2202fbec15c9bccfcad6e4d04d7d0ce7aac3c4737ff03a7b7c9d3d514e6189f0`. Cam kết `capability-v1.commitment.json` đã
  chuyển sang `D:/KLTN/data-archive-20261119/data/benchmarks/` (F54.1, 19/11); chấm lại run cũ thì truyền `--commitment` tới file đó: hash, số câu theo năng lực và trục ẨN/LỘ, 34 cặp, hash
  các file nguồn. Bản `LOCK.json` cùng nội dung nằm cạnh bộ câu; các file `authored/` đặt read-only.
- Chín năng lực T1–T9; Adaptive và bốn baseline chạy đúng một lần trên bộ khóa, chấm bằng
  [bộ chấm chung](../../docs/specs/capability-v1-scoring-spec.md).
- Không chép nội dung câu vào repo trước khi hệ thống được đóng băng.

## File còn lại trong thư mục

| File | Vai trò |
| --- | --- |
| [development-v1.jsonl](development-v1.jsonl), [development-v1.manifest.json](development-v1.manifest.json) | Fixture 22 câu cho CLI và test |
| [gold-pilot-candidate-v1.schema.json](gold-pilot-candidate-v1.schema.json) (`gold-pilot-standards-v1.md` ở archive F54.1) | Schema và tiêu chuẩn câu gold đời đầu, test còn kiểm |
| [archive/v1/](archive/v1/README.md) | Bộ gold-300/360 đời đầu, test retrieval còn đọc |

Các bộ phát triển v2 → v2.3 (tập tinh chỉnh) cùng hồ sơ dựng chúng và bộ `final-benchmark-v1` đã bỏ được chuyển ra khỏi
repo ngày 13/11/2026; vẫn có trong tag Git `dev-history-20261113`. Bộ câu thử bước phạm vi `scope-probe-v1…v4.json` (F28, ADR-0122) nằm trong
tag `dev-history-20261114`.
