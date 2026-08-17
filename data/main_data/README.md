# Dữ liệu chính của khóa luận

Thư mục này chỉ chứa các quy chế trực tiếp điều chỉnh hoạt động đào tạo đại học tại ĐHQGHN.

## Dữ liệu được index (`canonical/`)

1. `3079_2010_quy_che_dao_tao_dai_hoc_trich_tu_phan_I.pdf`
   - Trích từ trang PDF 49-103 (đánh số từ 1) của `data/raw/Phan I.pdf`.
   - Gồm quyết định ban hành và quy chế đào tạo đại học tương ứng.
2. `5115_2014_quy_che_dao_tao_dai_hoc.pdf`
   - Bản quy chế đào tạo đại học ban hành năm 2014.
3. `3626_2022_quy_che_dao_tao_dai_hoc_ban_scan.pdf`
   - Bản scan được giữ làm nguồn chính để đối chiếu và trích dẫn.

## Dữ liệu chỉ hỗ trợ trích xuất (`extraction_support/`)

- `3626_2022_quy_che_dao_tao_dai_hoc_ban_text.pdf`
  - Là bản có lớp văn bản của cùng Quyết định 3626/2022.
  - Chỉ dùng để hỗ trợ lấy nội dung và phục hồi cấu trúc.
  - Không index như một văn bản độc lập và không tính là tài liệu thứ tư.

## Quy tắc sử dụng

- Giữ nguyên `data/raw/` làm nguồn dữ liệu gốc.
- Pipeline RAG mặc định chỉ đọc các tệp trong `canonical/`.
- Khi dùng bản text của Quyết định 3626/2022, phải ánh xạ lại trang sang bản scan trước khi tạo trích dẫn.
- Mỗi đoạn dữ liệu sạch phải giữ tối thiểu: số hiệu văn bản, năm ban hành, trang nguồn, chương, điều, khoản và điểm (nếu có).
