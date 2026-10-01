# ADR-0032: Gỡ ngân sách local khỏi query-time FPT

Ngày: 23/09/2026. Trạng thái: được người thực hiện chọn; bổ sung ADR-0031 và
thay phần ngân sách output compact của T34B.

## Bối cảnh

Query-time đã trở lại `DeepSeek-V4-Flash` qua FPT API nhưng runtime còn giữ các
giới hạn từng dùng để giảm tải và độ trễ: cắt evidence khi tổng text vượt 10.000
ký tự, dùng 1.024 output token cho context nhỏ và 2.048 token cho các trường hợp
còn lại. Việc cắt theo thứ tự có thể loại mất văn bản bắt buộc trước coverage
gate, làm câu đủ nguồn thành `ABSTENTION` hoặc làm generator thiếu căn cứ.

Người thực hiện xác nhận cấu hình API hiện hành có context length 500K và max
output 200K. Đây là trần năng lực provider, không phải độ dài mặc định cần dùng
cho mọi câu trả lời.

## Quyết định

1. Runtime query-time dùng duy nhất một FPT provider với `max_tokens=8.192` cho
   Clarification, Routing, General, generation, verification và repair. Bỏ
   provider compact 1.024/2.048 cùng nhánh retry riêng của nó.
2. Bỏ hoàn toàn việc cắt evidence theo tổng 10.000 ký tự. Final evidence vẫn bị
   giới hạn bởi retrieval `topK=5`, document scope, dedup/rerank và coverage;
   đây là giới hạn chất lượng retrieval, không phải giới hạn bộ nhớ model.
3. Nâng guard của serialized grounded prompt từ 100.000 lên 400.000 ký tự. Guard
   chỉ từ chối request bệnh lý trước network, không âm thầm bỏ evidence. Dùng
   ký tự thay token vì tokenizer provider không có trong runtime; mức này cố ý
   bảo thủ so với context 500K token và chừa chỗ cho system prompt/output.
4. Giữ fail-closed khi provider trả `finish_reason=length`, giữ semantic verifier
   và one-repair. Không đặt output mặc định 200K: đáp án có tối đa 20 claim, cần
   ngắn gọn và có cấu trúc; trần quá lớn không tự tăng độ đúng nhưng có thể tăng
   độ trễ, chi phí và rủi ro output dài ngoài mục đích.

## Hệ quả

Các câu nhiều Điều/đa quy chế không còn mất căn cứ vì ngưỡng ký tự local. Prompt
có thể lớn hơn trước, nên latency phải được đo theo stage và kích thước prompt;
không được giảm evidence để làm số latency đẹp. Route/retrieval/Tree/Graph,
temperature 0, citation verifier và HTTP response contract không đổi.
