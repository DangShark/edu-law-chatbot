# ADR-0108: Mở rộng benchmark chính 300 → 315 → 360 câu bằng câu thế mạnh BookRAG (T155/T153D)

Trạng thái: ACCEPTED (user chốt ngày 19/10/2026). Thay quyết định 1 của
[ADR-0106](0106-bookrag-stress-supplementary-set.md) ("tập bổ sung báo cáo riêng, không gộp điểm"). Liên quan
[ADR-0107](0107-bookrag-structured-retrieval.md) (G4), [ADR-0079](0079-user-confirmed-benchmark-approval-and-development-lock.md).

## Bối cảnh

Gold-300 gần như không có câu buộc phải dùng cấu trúc cây/graph (ADR-0106). 15 câu pilot `pilot-501…515` (5 nhóm
STRUCTURE, CHANGE, REFERENCE, AGGREGATE, MULTIHOP) đã soạn từ Tree, agent duyệt từng câu, `benchmark-qc` 0 blocker.
User chốt: "Gold hiện tại là có 300 câu … thêm 15 câu … thì nó sẽ là gold mới gồm 315 câu và lúc sau mà bạn thêm
45 câu … thì lại chốt gold mới là 360 câu → và gold này tôi vẫn có thể chỉnh sửa nếu tôi muốn".

## Quyết định

1. **Benchmark chính** là `data/benchmarks/gold-300-candidates-v1.json`, sửa tại chỗ theo quy trình revision
   (như T146/T154): lưu bản cũ vào archive, cập nhật approval, lock, split, usage ledger.
   - **T155:** thêm `pilot-501…515` → **315 câu**.
   - **T153D:** thêm 45 câu `pilot-516…560` (9 câu/nhóm) → **360 câu**.
   - Tên file giữ nguyên (tên lịch sử): đổi tên sẽ làm hỏng freeze và harness của mọi lần đo trước.
2. **Chia dev/held-out:**
   - 15 câu pilot vào **dev**, vì đã được dùng để thiết kế toán tử T153.
   - 45 câu mới chia theo nhóm bằng seed cố định **trước khi chạy bất kỳ hệ thống nào**: 3 câu/nhóm vào dev,
     6 câu/nhóm vào held-out (15 dev, 30 held-out). Phần held-out này là tập đo G4 của ADR-0107.
3. **Soạn và duyệt:** như ADR-0106 (viết từ Tree, trích nguyên văn, agent duyệt từng câu, ghi `AGENT_REVIEWED`
   trong manifest, `benchmark-qc` 0 blocker và không trùng câu cũ). Nhóm câu ghi trong manifest
   `bookrag-stress-*.manifest.json`; kết quả vẫn báo theo nhóm để thấy thế mạnh BookRAG.
4. **User có thể sửa gold** bất kỳ lúc nào; mỗi lần sửa đi qua quy trình revision ở mục 1 và có receipt.
5. **Kết quả cũ không chấm lại:** T140–T154 đo trên bản 300 câu (hash ghi trong từng báo cáo). Số liệu sau mở rộng
   ghi rõ số câu và hash dataset.
6. **Kế hoạch calibration judge** đóng băng lại theo hash mới như tiền lệ T146C; câu mới không thuộc kế hoạch
   calibration nên file authored giữ nguyên.

## Hệ quả

- Tổng số câu, số grounded, dev/held-out thay đổi; harness đọc split nên tự nhận câu mới.
- Held-out gốc (159 câu) không đổi; held-out mới chỉ thêm 30 câu G4.
- Rủi ro: câu mới do agent soạn và tự duyệt, có thể thiên về toán tử T153; giảm bằng soạn trước, khóa hash và chia
  held-out trước khi đo, báo cáo theo nhóm.

## Thực hiện 19/10/2026

T155: 315 câu (`62f954be…`). T153D: 360 câu (`0f00dd14…`), 45 câu mới chia 15 dev/30 held-out trước khi đo. [Receipt 315](../operations/gold-expansion-315-20261019.md), [receipt 360](../operations/gold-expansion-360-20261019.md).
