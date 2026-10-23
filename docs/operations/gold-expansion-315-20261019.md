# Mở rộng benchmark chính 300 → 315 câu (T155, 19/10/2026)

Quyết định: [ADR-0108](../decisions/0108-benchmark-expansion-315-360.md). User: "Gold hiện tại là có 300 câu …
thêm 15 câu … thì nó sẽ là gold mới gồm 315 câu … và gold này tôi vẫn có thể chỉnh sửa nếu tôi muốn".

## Thay đổi

- Thêm 15 câu `pilot-501…515` từ `data/benchmarks/bookrag-stress-pilot-v1.json` (hash khớp manifest), nguyên
  nội dung đã duyệt ở T152 (agent duyệt từng câu, `AGENT_REVIEWED`). Câu cũ không đổi.
- Cả 15 câu vào **dev** (đã dùng để thiết kế toán tử T153). Held-out cũ (159 câu) giữ nguyên.
- Hash dataset `e86237d4…` (sau T154) → `62f954bea51e…`. Bản byte cũ:
  `output/archives/benchmark-history-20261019/gold-300-candidates-v1.pre-t155.json` (gitignore).
- Thành phần mới: 315 câu; DIRECT 79, SYNTHESIS_COMPARISON 69, SCENARIO_CALCULATION 135, CLARIFICATION 11,
  INSUFFICIENT_EVIDENCE 21; 283 grounded (dev 140, held-out 143).
- Cập nhật theo quy trình T146/T154: approval (`approvedCount` 315, revision T155), lock (đếm, bindings, revision),
  split `t140-split-v1.json` (`devCaseIds`, `devCounts`, `sourceRevision`), usage ledger (hash).
- Hai kế hoạch calibration judge đóng băng lại theo hash mới (tiền lệ T146C; trước đó chúng vẫn ghi hash T146
  `5d94e440…` vì chưa đóng băng lại ở T154). Không chứa câu mới; file authored giữ nguyên.

## Kiểm tra

- `benchmark-qc` có ledger: 315/315 schema, 602/602 evidence, 0 blocker.
- `pytest packages/eval_harness/tests`: 1.057 pass; còn 2 fail + 20 error môi trường có sẵn (cần
  `D:\base_line_KLTN\…\chunks.jsonl`). `test_calibration_pilot` đạt trở lại.
- Ba test dùng gold làm fixture và ghim kết quả lấy mẫu theo thành phần cũ được cập nhật giá trị kỳ vọng (logic
  sampler không đổi): phân bổ mẫu 50 câu (SYNTHESIS 10 → 11, SCENARIO 22 → 21), mẫu retrieval 100 câu
  (DIRECT 29 → 28, SYNTHESIS 22 → 24, SCENARIO 49 → 48), số câu grounded theo split (268 → 283, dev 125 → 140).

## Sự cố trong lúc làm

Lần chạy đầu của script dừng giữa chừng: kiểm tra hash của kế hoạch calibration thất bại sau khi đã ghi gold,
approval và ledger. Đã khôi phục chính xác (gold từ archive, approval bỏ revision, ledger trả hash) và đối chiếu
khớp binding của lock trước khi chạy lại. Script sửa để kiểm tra hết trước khi ghi. Lần ghi kế hoạch calibration đầu
đổi xuống dòng LF → CRLF; đã trả về LF.

## Ảnh hưởng

Kết quả T140–T154 đo trên bản 300 câu, không chấm lại. Từ T153D trở đi số liệu ghi rõ số câu và hash.
