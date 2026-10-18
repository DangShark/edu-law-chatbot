# ADR-0064 — Biểu diễn heading canonical chung trong comparison

- Ngày: 11/10/2026.
- Trạng thái: ACCEPTED theo xác nhận của người dùng về header treatment;
  implementation/verification đang thực hiện tại T110D.
- Bổ sung ADR-0063; không thay kiến trúc Adaptive hoặc scorer.

## Bối cảnh

T110C phát hiện body native có quy định nhưng thiếu một số title fragments,
trong khi scorer2.2 đòi đầy đủ source fragments. Người dùng duyệt đồng nhất
cách biểu diễn tiêu đề/căn cứ cả bốn phương pháp, giữ scorer và không bỏ câu.
pilot-005 đã sửa riêng theo PDF; dataset hiện tại vẫn development/unreviewed.

## Quyết định

Trong COMMON_WORKFLOW comparison, post-retrieval policy chung thêm **fragment
đầu tiên của tiêu đề Điều** từ canonical Tree khi fragment đó vắng trong text.
Resolve theo node/document/segment của evidence thực, không theo gold hoặc câu
hỏi. Fragment phải bắt đầu đúng số Điều; không sao chép paragraph mở đầu,
khoản, điểm, sibling, nguồn khác hoặc toàn article. Heading nhiều dòng chỉ dùng
fragment đầu có ranh giới source rõ, không suy đoán chỗ kết thúc tiêu đề.

Áp dụng sau selection gốc của cả4methods, trước grounded clarification và
generation/verifier/repair. Cap36000UTF-8 bytes tính cả heading; giữ nguyên thứ
tự, chỉ giữ whole units còn fit, không cắt text, backfill hay tạo unit heading.
Raw selected context giữ riêng; native retrieval/index/vector/rank/partIDs
không đổi. Đây là **presentation adaptation có source expansion chỉ ở heading**,
không phải native unmodified-answer comparison hay equal search-budget trial.
Không đánh đồng expanded prompt text với text đã dùng embedding.

Metric nhận đúng expanded selected text; không credit metadata hoặc header
riêng thay body. Scorer giữ byte/hash. Raw/native metric context giữ diagnostic
riêng; không relabel kết quả cũ. Pin policy/version/source hash trong snapshot
v3 mới; không ghi đè v1/v2 và không tiếp tục dùng lock nguồn cũ.

Production web mặc định không bật adaptation này. Không fine-tune/ACD/Modal,
không thêm model/corpus. User chỉ duyệt header policy; budget/unit/statistics,
T109 live readiness, T116 calibration và live opt-in vẫn là gates riêng.

## Phương án không chọn và giới hạn

- Không bỏ title khỏi scorer, credit chỉ bằng nodeID hay bỏ câu khó.
- Không rebuild vectors để đưa title vào ranking trong lượt này: như vậy sẽ đổi
  retrieval experiment thay vì chỉ đồng nhất generator/metric presentation.
- Không thêm body canonical để chữa missing retrieval.

Availability toàn kho sau normalization chỉ là diagnostic; không chứng minh
Recall@5 thực tế, legal correctness hoặc Adaptive vượt baseline. Khác granularity
và search depth của methods vẫn phải công bố trước phép đo.
