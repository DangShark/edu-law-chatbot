# Mở rộng benchmark chính 315 → 360 câu (T153D, 19/10/2026)

Quyết định: [ADR-0108](../decisions/0108-benchmark-expansion-315-360.md). Tiếp theo
[T155 (300 → 315)](gold-expansion-315-20261019.md).

## Soạn và duyệt 45 câu `pilot-516…560`

- 5 nhóm × 9 câu: STRUCTURE 516–524, CHANGE 525–533, REFERENCE 534–542, AGGREGATE 543–551, MULTIHOP 552–560.
- Viết từ Tree (`clean-tree-v1-1`) bằng script, mọi trích dẫn lấy nguyên văn theo nút; script dừng nếu đoạn trích
  không khớp. Không xem output của hệ thống nào khi soạn.
- Tránh trùng gold: kiểm chủ đề trước khi viết và loại 4 câu dự kiến trùng (113 ngoại ngữ chuẩn quốc tế, 239/083
  thi hộ, 264 vắng thi có lý do, 075 lịch xét tốt nghiệp).
- Một nửa câu STRUCTURE (520, 521, 524 và 517 dạng "liệt kê") dùng cách hỏi không khớp mẫu regex của router V5,
  để G4 đo khả năng tổng quát hóa.
- Agent duyệt từng câu (`AGENT_REVIEWED`, không phải người duyệt độc lập); các câu liệt kê được rà toàn văn để bảo
  đảm đầy đủ. Sửa khi duyệt:
  - 542: thay câu cũ (miễn GDQP-AN khi chuyển trường, 2022) vì dòng dẫn chiếu Điều 24 nằm lẫn trong danh sách miễn
    kiểm tra ngoại ngữ của khoản 3 Điều 29, phạm vi áp dụng không rõ → dùng khoản 6 → khoản 1 Điều 21.
  - 547: thêm điểm a khoản 1 Điều 39 (hội đồng ≥ 3 thành viên).
  - 549: bổ sung khoản 2 Điều 33/2010 (chương trình đạt chuẩn quốc tế dưới 2,50).
  - 539, 550: thu hẹp nhận định cho đúng phạm vi trích dẫn.
- `benchmark-qc` trên 45 câu với gold 315 làm prior: 45/45 schema, 162/162 trích dẫn LITERAL, 0 blocker, không có
  cảnh báo trùng.

## Chia dev/held-out (trước khi chạy hệ thống)

Theo từng nhóm, `random.Random(f"20261019-{nhóm}")` xáo trộn caseId đã sắp xếp: 3 câu đầu DEV, 6 câu sau HELD_OUT
→ 15 dev, 30 held-out. Manifest `data/benchmarks/bookrag-stress-v2.manifest.json` (hash dataset `8a29136b…`).

## Gộp vào gold

- Hash `62f954be…` → `0f00dd14…`; 360 câu: DIRECT 86, SYNTHESIS 96, SCENARIO 146, CLARIFICATION 11,
  INSUFFICIENT_EVIDENCE 21; 328 grounded (dev 155, held-out 173); split dev 171, held-out 189.
- Archive `output/archives/benchmark-history-20261019/gold-300-candidates-v1.pre-t153d.json`; approval, lock, split,
  ledger và hai kế hoạch calibration cập nhật như T155 (kiểm lại xuống dòng LF).
- `benchmark-qc` có ledger: 360/360 schema, 764/764 evidence, 0 blocker.
- `pytest packages/eval_harness/tests`: 1.057 pass, còn 2 fail + 20 error môi trường có sẵn. Bốn test dùng gold làm
  fixture được cập nhật giá trị kỳ vọng theo thành phần mới (logic không đổi): phân bổ mẫu 50 câu, mẫu retrieval 100
  câu, số câu grounded theo split (283 → 328), số câu held-out của T147 (143/159 → 173/189).
