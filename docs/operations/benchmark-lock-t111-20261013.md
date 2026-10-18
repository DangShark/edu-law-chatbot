# T111 — đóng hồ sơ phê duyệt và khóa bộ 300 hiện hành

Ngày 13/10/2026. **T111 COMPLETE trong phạm vi user-approved development benchmark.**
Không tạo tập mới, không rà lại hoặc sửa nội dung 300 câu.

## Căn cứ đóng hồ sơ

Chủ đề tài xác nhận toàn bộ 300 câu đã được duyệt nhiều lần và yêu cầu không
duyệt lại; sau đó yêu cầu đóng T111. Theo
[ADR-0079](../decisions/0079-user-confirmed-benchmark-approval-and-development-lock.md),
ghi nhận đúng xác nhận này, không thay bằng lời khẳng định agent đã rà nguồn.

- [Approval](../../data/benchmarks/gold-300-candidates-v1.approval.json):
  `USER_CONFIRMED_APPROVED`, reviewer theo vai trò chủ đề tài; phạm vi toàn bộ
  300 record trong đúng byte nguồn. Không dựng lịch sử duyệt từng câu.
- [Lock](../../data/benchmarks/gold-300-candidates-v1.lock.json): source/schema/
  standards/Tree/3PDF/approval/exposure ledger/QC snapshot được bind SHA-256.
- Source SHA-256:
  `ada60627dedd467ab8efb8dba9acfb85a9e6ffda02c3f4a47299427e3efd8f7c`.
- Không sửa `candidateStatus` trong nguồn. Đây là trạng thái kỹ thuật lịch sử;
  phê duyệt nội dung được ghi riêng trong sidecar, không suy từ schema PASS.

## Verification thực hiện sau khi tạo lock

`uv run --locked --offline python -`, chỉ đọc các đường dẫn cố định của lock:
JSON Schema Draft 2020-12 **300/300 PASS**, **10/10 hash bindings PASS**;
276 families; 77 DIRECT, 60 SYNTHESIS_COMPARISON, 131 SCENARIO_CALCULATION,
11 CLARIFICATION, 21 INSUFFICIENT_EVIDENCE. 268 grounded, 300 source statuses
vẫn CANDIDATE_UNREVIEWED. Không provider call, không đọc `.env`.

Verification này là cấu trúc/hash, không phải một lượt rà lại luật. Công cụ QC
không đổi; verification regression của T111A vẫn tại
[receipt gốc](benchmark-qc-t111-20261013.md), không trình bày như test mới ở đây.

## Exposure và giới hạn không thay đổi

`DEVELOPMENT_REUSED`, `heldOut=false`, independent final benchmark
`NOT_CERTIFIED`. Nội dung được user duyệt không xóa lịch sử dùng phát triển.
Không chuyển 300 câu này thành held-out bằng random split hoặc đổi tên.

Packet `tmp/t111/qc-gold300-20261013/` giữ PENDING của **lượt QC agent lịch sử**,
các proxy/negative-search flags và source/README snapshot tại lúc tạo. Không
ghi đè manifest để phản ánh README mới, không bịa negative-search records.
Approval hiện tại giải quyết quyền phê duyệt nội dung, không chứng nhận thêm
một audit độc lập hoặc các gate chất lượng hệ thống.

T111 ban đầu dự kiến 150 câu mới; scope đóng thực tế là bộ 300 được user chọn.
Điều kiện đánh giá độc lập cuối chưa được chứng nhận, không đánh dấu thành đạt.
T109/T116 quality chưa đạt; T115 live/T117 vẫn theo các dependencies hiện hành.
