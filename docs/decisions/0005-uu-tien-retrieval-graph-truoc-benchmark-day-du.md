# ADR-0005: Ưu tiên retrieval và graph trước benchmark đầy đủ

## Trạng thái

Đã chấp thuận.

## Ngày

2026-08-21

## Bối cảnh

Kế hoạch ban đầu biên soạn, review và khóa toàn bộ benchmark khoảng 150 câu ở
T13–T18 trước khi triển khai Standard RAG và Entity–Relation Graph. Cách này giảm
nguy cơ thiên lệch đánh giá nhưng trì hoãn khá lâu thời điểm có thể quan sát và
debug sản phẩm retrieval/graph, trong khi dự án cá nhân có quỹ thời gian hạn chế.

Người thực hiện muốn ưu tiên xây dựng Standard RAG và Legal Tree–Graph trước, sau
đó mới dành một giai đoạn tập trung để hoàn thiện benchmark. Tuy nhiên retrieval,
router và graph vẫn cần một tập câu hỏi phát triển nhỏ; nếu bỏ toàn bộ evaluation
foundation thì không có cơ sở chọn chunking, top-k, fusion, traversal limit hoặc
phân tích lỗi.

## Quyết định

1. T12 vẫn là quality gate bắt buộc. Không lập index hoặc graph từ candidate Tree
   còn `UNREVIEWED`.
2. Sau T12, triển khai T19 để khóa retrieval contracts.
3. T13 chỉ xây benchmark/evaluation schema, rubric và leakage validator; T14 xây
   development set nhỏ khoảng 20–30 câu. Development set không thuộc benchmark
   test và được phép dùng để tune.
4. Hoàn thành Standard RAG T20–T23, sau đó Entity Graph và Hierarchical RAG
   T24–T30. Standard RAG vẫn phải được khóa trước Hierarchical RAG để giữ baseline
   độc lập.
5. Tại checkpoint R2, khóa content representation, retrieval/graph config và
   sampling/rubric của đánh giá. Chỉ sau đó mới biên soạn, review và khóa benchmark
   khoảng 150 câu ở T15–T18.
6. Benchmark sau khi khóa là test-only: không dùng để đổi prompt, top-k, embedding,
   reranker, ontology, relation, traversal hoặc router. Final evaluation chỉ chạy
   sau checkpoint benchmark B1.
7. Nếu phát hiện lỗi implementation sau khi đã xem kết quả benchmark, sửa lỗi phải
   được ghi nhận như thay đổi protocol; không được tối ưu theo từng câu hoặc che
   kết quả âm.

Thứ tự đường găng mới:

```text
T12 → T19 → T13–T14 → T20–T23 → T24–T30 → T15–T18
    → adaptive workflow/demo/final evaluation theo dependency hiện có
```

## Các phương án đã cân nhắc

### Giữ toàn bộ T13–T18 trước Standard RAG

- Ưu điểm: benchmark được khóa sớm nhất, nguy cơ confirmation bias thấp nhất.
- Nhược điểm: tốn nhiều phiên review thủ công trước khi có retrieval/graph chạy
  được; phản hồi kỹ thuật về ontology và evidence contract đến muộn.
- Không chọn: không phù hợp ưu tiên hiện tại là sớm có sản phẩm retrieval/graph để
  kiểm chứng khả năng hoàn thành.

### Bỏ cả schema và development set cho tới khi Graph hoàn thành

- Ưu điểm: bắt đầu code retrieval ngay.
- Nhược điểm: không có rubric hoặc dữ liệu phát triển để chọn stack và giới hạn;
  dễ điều chỉnh bằng ví dụ ngẫu nhiên, khó tái lập và không có baseline đáng tin.
- Không chọn: làm yếu cả phương pháp kỹ thuật lẫn thiết kế thực nghiệm.

### Dựng Graph trực tiếp từ candidate Tree chưa qua T12

- Ưu điểm: có artifact Graph sớm hơn.
- Nhược điểm: quan hệ và mapping có thể kế thừa lỗi phân đoạn chưa review, sau đó
  phải rebuild và review lại; trái DATA-012 và ADR-0004.
- Không chọn: dữ liệu sạch/citation canonical là quality gate không được cắt.

## Hệ quả

- Benchmark đầy đủ được làm muộn hơn nhưng evaluation schema, leakage rule và
  development set nhỏ vẫn có trước mọi quyết định tuning retrieval.
- Có thể quan sát Standard/Hierarchical RAG sớm hơn mà không dùng benchmark test để
  phát triển.
- Nguy cơ confirmation bias tăng vì benchmark được biên soạn sau implementation;
  giảm thiểu bằng sampling/rubric định trước, khóa config tại R2, review thủ công
  100% nguồn tham chiếu và cấm tune bằng benchmark.
- Task ID được giữ ổn định; chỉ đổi phase, dependency và thứ tự thực hiện.
