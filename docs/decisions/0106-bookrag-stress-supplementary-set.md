# ADR-0106: Tập bổ sung đo sức mạnh cấu trúc của BookRAG, giữ nguyên gold-300 (T152)

Trạng thái: ACCEPTED (user chốt ngày 19/10/2026). Không sửa benchmark chính
`data/benchmarks/gold-300-candidates-v1.json` (dataset T146 `5d94e440…`), kể cả 32 câu hành vi.
Liên quan: [ADR-0101](0101-bookrag-graph-usage-and-ranking.md), [ADR-0104](0104-legal-rule-graph-v1.md).

## Bối cảnh

Số liệu trên gold-300 (19/10, 0 LLM):
- 265/268 câu có đáp án nêu năm/khóa hoặc quy chế. Đính chính 19/10: trong đó 86 câu (69 tình huống, 17 tra cứu)
  chỉ nêu khóa tuyển sinh, không nêu quy chế; V4 đã xử lý tốt loại suy luận khóa → quy chế này.
- 130/131 câu tình huống chỉ cần căn cứ trong một văn bản.
- Hybrid lấy đủ căn cứ ở khoảng 99% số câu (FCR 0,99).
- Phần thắng của nhánh BookRAG đến từ cách sinh đáp án (Plan-and-Solve 0,675 → 0,805, T145G), không
  đến từ graph (T144: trọng số graph trong top 5 bằng 0).

Benchmark chính vì vậy gần như không có câu nào bắt buộc phải dùng cấu trúc Tree/graph. Đây là loại
câu mà paper BookRAG và GraphRAG cho rằng graph có lợi: nhiều bước, xuyên văn bản, tổng hợp.

User đề xuất thay câu INSUFFICIENT_EVIDENCE và CLARIFICATION bằng câu loại này. Sau khi bàn, user chốt
**giữ nguyên gold-300 và thêm tập riêng**, vì:
- Câu hành vi kiểm thành phần bắt buộc của kiến trúc (Clarification, `GENERAL_LLM`).
- Kết quả câu hành vi đang kém (2–3/16), xóa đi sẽ bị coi là chọn lọc dữ liệu.
- Benchmark chính vừa được khóa ngày 18/10; sửa nó làm mất khả năng so sánh T145–T150.

## Quyết định

1. **Tập bổ sung** `data/benchmarks/bookrag-stress-v1.json`, khoảng 60 câu. Dùng đúng schema
   `answer-gold-candidate-v1` (`gold-pilot-candidate-v1.schema.json`) để judge và scorer hiện có chạy
   được không cần sửa. Schema bắt buộc `caseId` dạng `pilot-NNN`, nên tập bổ sung dùng `pilot-501` trở đi;
   nhóm câu nằm trong manifest (nhóm, chia dev/held-out, hash, ghi chú duyệt). Pilot:
   `bookrag-stress-pilot-v1.json` + `.manifest.json`. Báo cáo **riêng và song song**
   với gold-300, không gộp điểm.
2. **Năm nhóm, định nghĩa trước khi viết câu:**

   | Nhóm | Mã | Ví dụ |
   |---|---|---|
   | Cấu trúc | `STRUCTURE` | Một Chương/Điều gồm những điều/khoản nào; tiêu đề các điều con không trùng từ với câu hỏi |
   | Theo dõi thay đổi | `CHANGE` | Quy định bị dời chỗ, tách/gộp, đổi chức danh hoặc đổi mốc qua các lần ban hành |
   | Theo dẫn chiếu | `REFERENCE` | Điều A "theo quy định tại Điều B"; đáp án cần nội dung Điều B |
   | Tổng hợp, liệt kê | `AGGREGATE` | Liệt kê mọi trường hợp X, căn cứ rải ở nhiều Điều |
   | Điều kiện nhiều Điều | `MULTIHOP` | Tình huống phải ghép điều kiện ở 2–3 Điều khác nhau |

   Một câu chỉ được đưa vào khi mọi bước suy luận đều có trích dẫn nguyên văn trong corpus. Không suy
   diễn nội dung pháp lý.

   **Điều chỉnh khi soạn pilot (19/10, trong phạm vi mục tiêu đã duyệt):** bỏ nhóm `IMPLICIT` vì gold-300
   đã có 86 câu chỉ nêu khóa, và điều khoản hiệu lực của ba quy chế đơn giản (2010: từ QH2010; 2014: từ
   QH2014; 2022: từ khóa tuyển sinh 2022), không có chuyển tiếp phức tạp. Thay bằng `STRUCTURE` (điều hướng
   theo cây, đúng thế mạnh BookRAG). Thu hẹp `CHANGE` vì gold-300 đã có 60 câu so sánh ba phiên bản.
3. **Chống thiên lệch:**
   - Câu hỏi và đáp án mẫu viết từ Tree (`clean-tree-v1-1`, nguyên văn có trích dẫn), không từ bản ghi
     Legal Rule Graph, không xem output của hệ thống nào.
   - Khóa bộ câu (hash trong manifest) trước khi chạy bất kỳ phương pháp nào.
   - Chia dev/held-out theo nhóm bằng seed cố định trước khi chạy. Chỉ dev được dùng để điều chỉnh.
   - Báo cáo cả Hybrid, BookRAG và Adaptive trên cùng tập.
   - Kiểm trùng lặp và rò rỉ với gold-300 bằng `edu-law-eval benchmark-qc --prior-inputs`.
4. **Duyệt (user chốt):** coding agent đóng vai người duyệt, đối chiếu **từng câu** với nguyên văn
   quy chế và logic. Ghi trong manifest là `AGENT_REVIEWED`, không phải duyệt bởi người độc lập.
   `candidateStatus` vẫn theo schema (`CANDIDATE_UNREVIEWED`). Báo cáo phải nêu rõ giới hạn này.
5. **Làm thử trước (pilot):**
   - Khoảng 15 câu (3 mỗi nhóm), thuộc phần dev.
   - Chỉ đo retrieval (R@5, MRR@5, FCR) của Hybrid T141, nhánh BookRAG và V4. Không judge.
   - Envelope user duyệt 19/10: ≤ 50 call Qwen (router/planner), 0 judge.
   - Nếu BookRAG không hơn Hybrid ở nhóm nào, đó là phát hiện về retrieval (liên quan T150H), không
     phải lý do sửa câu hỏi cho hợp hệ thống.
6. Mở rộng lên 60 câu và đo đáp án trên tập bổ sung cần envelope Qwen/judge mới, user duyệt sau pilot.

## Hệ quả

- Thêm file dữ liệu benchmark và manifest dưới `data/benchmarks/`; không đụng `data/main_data/`.
- Module đo pilot trong `edu_law_eval` (gọi API công khai), test offline.
- **Rủi ro:**
  - Tập nhỏ, độ tin cậy thống kê thấp; báo cáo theo từng nhóm và kèm số câu.
  - Agent tự viết và tự duyệt, nên vẫn có thể thiên lệch về cách diễn đạt; đã giảm bằng quy tắc 3.
  - Nhóm `STRUCTURE` và `AGGREGATE` đòi nhiều căn cứ trong top 5, nên R@5 có thể thấp với mọi phương pháp;
    so sánh tương đối giữa các phương pháp mới có ý nghĩa.

## Kết quả pilot 19/10/2026

R@5 Hybrid 0,694 / BookRAG 0,739 / V4 0,739; top 5 BookRAG trùng hoàn toàn Hybrid ở 10/15 câu; chỉ CHANGE khác (pilot-506); STRUCTURE 0,333 ở cả ba; REFERENCE/MULTIHOP 1,0 ở cả ba; 30 Qwen, 0 judge. Nhánh BookRAG hiện gần như lấy cùng căn cứ với Hybrid; câu STRUCTURE thất bại ở mọi phương pháp. Theo quyết
định 5, đây là phát hiện về retrieval, không phải lý do sửa câu hỏi. Mở rộng tập chờ user.
[Báo cáo](../operations/t152-bookrag-stress-pilot-20261019.md).
