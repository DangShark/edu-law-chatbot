# ADR-0001: Khóa phạm vi corpus ở ba quy chế đào tạo đại học

## Trạng thái

Đã chấp thuận.

## Ngày

2026-08-13

## Bối cảnh

Kho dữ liệu thô chứa nhiều loại tài liệu: quy chế đại học và sau đại học, văn bản
nhân sự, đầu tư, hành chính, quy định mở ngành và các tuyển tập pháp luật lớn.
Index toàn bộ dữ liệu sẽ làm tăng nhiễu retrieval, chi phí OCR/kiểm duyệt và phạm
vi ontology trong khi người thực hiện chỉ có khoảng 32 ngày làm dự án trong bốn
tháng.

Mục tiêu nghiên cứu chính là so sánh Standard RAG với Hierarchical Tree–Graph RAG
theo độ đúng câu trả lời, độ đầy đủ bằng chứng và độ chính xác trích dẫn tới
Văn bản–Chương–Điều–Khoản–Điểm. Số lượng tài liệu lớn không phải đóng góp cần
chứng minh.

## Quyết định

Corpus MVP gồm đúng ba logical document:

1. Quyết định 3079/QĐ-ĐHQGHN năm 2010, trích từ trang PDF 49–103 của
   `data/raw/Phan I.pdf`.
2. Quyết định 5115/QĐ-ĐHQGHN năm 2014.
3. Quyết định 3626/QĐ-ĐHQGHN năm 2022.

Ba file canonical nằm trong `data/main_data/canonical/` và là đầu vào duy nhất
của index. Bản có lớp text của Quyết định 3626/2022 nằm trong
`data/main_data/extraction_support/`; nó chỉ hỗ trợ trích xuất và phải ánh xạ trang
về bản scan canonical trước khi tạo node/citation. Nó không phải logical document
thứ tư.

`data/raw/` được giữ bất biến để truy vết provenance. Pipeline không tự mở rộng
corpus từ dữ liệu thô. Mọi tài liệu mới phải được chấp thuận bằng cập nhật
Specification và ADR mới hoặc ADR thay thế.

Quyết định 685/2013 được 5115/2014 nhắc tới nhưng chưa có bản độc lập trong dữ
liệu. Hệ thống không được suy diễn nội dung văn bản này. Câu hỏi phụ thuộc 685/2013
phải bị loại khỏi benchmark answerable hoặc gắn nhãn thiếu bằng chứng cho tới khi
có nguồn đã kiểm duyệt.

## Các phương án đã cân nhắc

### Index toàn bộ `data/raw/`

- Ưu điểm: phạm vi rộng và ít phải quyết định lựa chọn ban đầu.
- Nhược điểm: nhiều tài liệu ngoài miền, trùng lặp, OCR tốn thời gian và khó kiểm
  duyệt citation; làm yếu thiết kế thực nghiệm do nhiễu không kiểm soát.
- Không chọn: không phù hợp mục tiêu và nguồn lực khóa luận.

### Thêm quy định mở ngành và điều chỉnh chương trình đào tạo

- Ưu điểm: tăng độ bao phủ chủ đề quản trị chương trình.
- Nhược điểm: không trực tiếp là quy chế học vụ dành cho sinh viên và làm mở rộng
  ontology/benchmark.
- Không chọn cho MVP: chỉ xem xét nếu câu hỏi nghiên cứu và benchmark được mở rộng
  có chủ ý.

### Chỉ dùng quy chế hiện hành 3626/2022

- Ưu điểm: xử lý đơn giản nhất.
- Nhược điểm: không đủ dữ liệu để kiểm tra quan hệ thay thế, khác biệt giữa phiên
  bản và câu hỏi cần nhiều nguồn.
- Không chọn: ba thế hệ quy chế tạo đủ độ khó có kiểm soát cho Tree–Graph RAG.

## Hệ quả

- Khối lượng chính khoảng 158 trang canonical, phù hợp kiểm duyệt thủ công.
- Benchmark phải đa dạng theo cấu trúc câu hỏi và bằng chứng, không tăng độ khó
  bằng cách đưa thêm tài liệu ngoài phạm vi.
- Index builder cần allowlist và assertion đúng ba logical document.
- Phải xây page map cho hai representation của 3626/2022.
- Khả năng áp dụng theo khóa/giai đoạn vẫn được đánh giá nhưng chỉ là một lát cắt,
  không phải thước đo trung tâm của đề tài.
