# ADR-0037: Chọn evidence và mức suy luận thích nghi

Ngày: 24/09/2026. Trạng thái: được người thực hiện chọn; thay phần quyết định về
context gửi LLM và mức thinking query-time của ADR-0036. Candidate retrieval rộng,
verifier fail-closed, Graph extraction và LLM-as-a-judge không đổi.

## Bối cảnh

T70 đã khắc phục lỗi bỏ sót nguồn bằng cách retrieval độc lập theo từng văn bản,
giữ tối đa 100 candidate và dùng thinking `high` cho mọi lượt sinh/kiểm chứng. Cách
này ưu tiên accuracy nhưng khiến câu tra cứu trực tiếp cũng gửi hàng chục đến hơn
100 evidence vào nhiều lời gọi thinking. Số candidate retrieval không đồng nghĩa
với số evidence cần đặt vào answer context: câu “điểm nào” có thể dẫn ba điều khoản
dù retrieval cần pool rộng để tìm đúng ba điều khoản đó.

## Quyết định

- Tách ba đại lượng: `candidate evidence` của retrieval, `selected evidence` gửi
  Generator/Verifier và `cited evidence` thực sự xuất hiện trong đáp án. Candidate
  pool vẫn được giữ nguyên trong audit; không quay lại lấy top-5 toàn cục.
- Selector xác định chọn theo từng document bắt buộc. Mặc định vận hành là bốn
  evidence/document cho fast path và mười hai evidence/document cho deep path.
  Candidate có điểm cao hơn và có tín hiệu từ nhiều retriever được ưu tiên. Thiếu
  coverage một document bắt buộc thì fail closed trước generation.
- Câu một ý tra cứu trực tiếp dùng DeepSeek non-thinking, `temperature=0`. Câu có
  nhiều vế, phép tính, ngoại lệ, so sánh/liệt kê đầy đủ, route rủi ro hoặc ngữ cảnh
  dài dùng thinking `high`. Phân loại không phụ thuộc case ID, node, Điều hay đáp án
  benchmark.
- Nếu draft hoặc verification của fast path thất bại, workflow tự mở rộng context
  sang ngân sách deep và dùng thinking `high` cho repair; tối đa hai repair và mọi
  gate deterministic/semantic/holistic của ADR-0036 vẫn giữ nguyên.
- Trace công khai số candidate/selected/cited evidence, `FAST`/`DEEP`/
  `FAST_TO_DEEP`, latency theo stage, số lượt provider và token usage khi API trả
  metadata. Telemetry không giữ prompt, response, chain-of-thought hoặc credential.

## Hệ quả

Câu trực tiếp thường chỉ gửi phần nhỏ của candidate pool và tránh thinking, nên giảm
latency/token mà không làm retrieval mất recall. Câu khó vẫn nhận context rộng hơn
và thinking cao; fast path sai hoặc thiếu được nâng cấp tự động thay vì hạ verifier.
Các ngưỡng 4/12 là tham số vận hành ban đầu, không phải kết luận benchmark và phải
được kiểm lại trên gold đã khóa trước khi báo cáo chất lượng.

Không sửa corpus, Tree, Graph, mapping, index hoặc benchmark. `evidence_count` cũ
tiếp tục mang nghĩa selected context để giữ tương thích; client mới dùng ba trường
đếm tường minh.
