# ADR-0089 — Protected typed predicate execution

14/10/2026. **DEFERRED — không chọn cho critical path mục tiêu hiện hành.**

Theo yêu cầu mới nhất của user và [rà mục tiêu/bằng chứng](../operations/adaptive-objective-alignment-20261014.md),
hoãn đề xuất chưa triển khai này: thêm rule annotation cho hai nhóm predicate
không trực tiếp cải thiện retrieval, chưa có bằng chứng giúp Adaptive hơn common
baseline. Không có code/ruledata/live được duyệt từ ADR này. Giữ nội dung đề xuất
để tham khảo, không xóa lịch sử. Tiếp T121B theo plan/todo; không đổi kiến trúc
Hybrid+Hierarchy+router đã accepted trong ADR0086 hoặc mở lại T113E.

## Trạng thái trước khi hoãn — lịch sử

**PROPOSED / SPEC_REVIEW_PENDING.** User đã duyệt hướng cải thiện
generator/verifier, chưa duyệt contract/data/schema/live envelope cụ thể này.

## Context

T113E đã đóng thất bại: prompt/catalog thống nhất không chặn rule sai với
citation hợp lệ. G3B/R1 cũng cho thấy premise/requirements do cùng LLM tạo không
tự bảo đảm reasoning đúng. Không tiếp tục thêm nhắc nhở và gọi đó là cơ chế mới.

Fresh-context review loại hướng chỉ khóa quote còn APPLICATION tự do; hướng đó
vẫn có thể phát hành nguyên quy tắc sai cũ. Review tiếp giới hạn cơ chế typed
execution ở predicate hẹp, không giả vờ hiểu đúng toàn câu/eligibility.

## Proposal

[Contract v1](../specs/t113f-typed-rule-execution-v1.md): source-reviewed typed rule
data + Qwen caller/target binding + evaluator/renderer xác định. Qwen không tự
viết expression/threshold/verdict/protected application. Bắt đầu hai nhóm chức
năng được giới hạn rõ ở cả ba phiên bản; không manual answer lookup theo gold.

Giữ Hybrid+Hierarchy+router và common baseline fairness. Output compile về
GroundedDraft/public union hiện có; legacy defaultOFF. Các profile cũ không kết
hợp. Không sửa frozen ADR0088/T113E, không tăng budget hoặc dùng DeepSeek query-time.

## Trade-offs and unresolved approval

- Formalized legal contracts là knowledge annotation thích nghi theo corpus;
  tốn công source review và có thể sai scope/exception. Không gọi zero-hardcoding.
- Typed evaluation chỉ đúng nếu rule và fact/intent bindings đúng; literal/type
  validation không chứng minh semantics. Ngoài predicate hẹp vẫn legacy/unprotected.
- Protected path không cho free-form repair ghi đè result. Đây là contract mới,
  không phải fix một dòng trong prompt; phải duyệt trước implementation.
- New bounded live32slots≤1024Qwen/0judge chỉ đề xuất, không được dùng quyền cũ.
  Không hứa qualityPASS hoặc Adaptive thắng baseline từ pilot này.

Chưa có code/artifact rules/runtime change/inference. Đề xuất ban đầu cần duyệt
contract trước implementation. Sau rà mục tiêu, **không còn yêu cầu user duyệt
nó trong turn sau**; chỉ xem lại nếu được chọn riêng qua T121B.
