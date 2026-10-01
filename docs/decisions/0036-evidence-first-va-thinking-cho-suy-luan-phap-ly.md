# ADR-0036: Evidence-first và thinking cho suy luận pháp lý

Ngày: 24/09/2026. Trạng thái: được người thực hiện chọn; bổ sung ADR-0035 cho
query-time. Các pipeline Graph và LLM-as-a-judge không đổi cấu hình bởi quyết định này.

## Bối cảnh

Câu hỏi so sánh ba quy chế có thể retrieval được điều khoản đúng nhưng vẫn trả
`ABSTENTION`, hoặc sinh kết luận thiếu/mâu thuẫn. Nguyên nhân là scope chỉ nhận năm
đầu tiên, các văn bản cạnh tranh trong cùng một top-k nhỏ, evidence focus có thể
thay toàn bộ candidate pool bằng một Khoản, và verifier một lượt vừa kiểm citation
vừa kiểm tính đầy đủ nên bỏ lọt mâu thuẫn toàn cục. DeepSeek-V4.1-Flash có context
1M và thinking mode; ưu tiên của sản phẩm là độ chính xác trước token/latency.

## Quyết định

- Parser khóa toàn bộ năm/số quyết định được nêu. Scope nhiều văn bản chạy cả
  Standard và Hierarchical độc lập cho từng văn bản, tối đa 100 candidate mỗi
  truy vấn trước dedup/fusion; không dùng Recall@5 của evaluation làm trần runtime.
- Evidence được nhóm theo văn bản và relevance. Focus chỉ thay parent bằng clause
  chính xác rồi đưa lên đầu; không được xóa evidence khác đã retrieval.
- Generator lập bảng sự kiện nội bộ theo từng văn bản, cấm suy vắng mặt từ một
  điều khoản và phải rà đủ nhóm đối tượng với câu hỏi liệt kê.
- Verifier giữ kiểm support từng claim và thêm lượt audit phản biện cho câu nhiều
  claim/đa văn bản. Audit đánh giá từng evidence là liên quan/đã được phản ánh,
  tìm mâu thuẫn, bỏ sót và sai phạm vi; ID bị bỏ sót được đưa vào repair feedback.
- Cho phép tối đa hai repair tuần tự bằng cùng evidence. Mỗi bản repair đều phải
  qua lại deterministic, semantic và holistic verification; hết lượt vẫn lỗi thì
  abstain, không hạ gate.
- Runtime dùng provider non-thinking, `temperature=0`, 8.192 output token cho
  Clarification/Router; Grounded Generator và Verifier dùng thinking `high`, JSON
  mode, vẫn gửi `temperature=0`, output budget 65.536. Theo tài liệu DeepSeek,
  temperature không có hiệu lực trong thinking mode. Graph/judge giữ cấu hình riêng.

## Hệ quả

Recall và khả năng phát hiện sai tăng, đổi lại câu so sánh lớn có thêm lượt model,
context rộng và latency cao. Đây là đánh đổi có chủ đích; tối ưu sau phải đo theo
state và không được khôi phục cắt top-5 hay tắt audit để lấy tốc độ. Trace công khai
chỉ báo repair đã chạy; audit chi tiết vẫn là dữ liệu nội bộ.

Corpus, Tree v1.1, Graph/mapping v4.2/v5, index và benchmark không bị sửa. Không có
case ID, node ID, Điều hoặc đáp án gold trong production rule/prompt.

## Nguồn chính thức

- DeepSeek Thinking Mode: https://api-docs.deepseek.com/guides/thinking_mode/
- DeepSeek Chat Completions: https://api-docs.deepseek.com/api/create-chat-completion/
- DeepSeek JSON Output: https://api-docs.deepseek.com/guides/json_mode/
