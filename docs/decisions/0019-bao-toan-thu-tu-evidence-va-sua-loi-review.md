# ADR-0019: Bảo toàn thứ tự evidence và sửa lỗi review

## Trạng thái

Triển khai theo yêu cầu sửa lỗi của người thực hiện ngày 06/09/2026. Không thay
thế phê duyệt benchmark hoặc tuyên bố full human semantic review.

## Bối cảnh

TREE_SCOPE giữ đúng chủ sở hữu đoạn kết nhưng node-local text không chứa vị trí
xen giữa các node con. Ghép parent trước children làm đảo thứ tự nguồn. Resolver
trước đây trả text cục bộ trong khi retrieval trả toàn Điều. Prefix ID không đủ
chứng minh evidence. Ba cạnh DEFINED_IN đã duyệt không có quote định nghĩa.

## Quyết định

- Bổ sung `sourceFragments` tùy chọn trên node: mỗi mảnh có `sourceOrder` (chỉ số
  dòng trong body Markdown), text và canonicalPage. Parser lưu tất cả dòng, gồm
  dòng trống để bảo toàn bảng/công thức/đoạn. Không đổi ID, nội dung hay review cũ.
- Consumer mới ghép fragment theo thứ tự nguồn; artifact cũ không có fragment
  vẫn đọc được nhưng chỉ phục vụ tái lập lịch sử, không tuyên bố đã sửa thứ tự.
- SourceResolver trả cùng aggregate cho Điều, đồng thời vẫn resolve local
  Khoản/Điểm. `coveredNodeIds` phân biệt coverage retrieval với exact citation.
- Evidence metric không suy ra quan hệ chứa từ prefix ID; chỉ dùng exact ID hoặc
  coverage đã khai báo. Acceptable evidence ảnh hưởng relevance/MRR, không thay
  required recall; các nhóm bằng chứng thay thế đầy đủ thuộc rubric benchmark.
- Pilot phải kiểm tra đường dẫn thực thi và metadata trước khi mở tài nguyên.
- Sửa graph bằng reject-only review manifest hash-bound, không sinh cạnh thay thế.
  Mapping phải lọc cùng relation ID; entity và evidence hợp lệ vẫn giữ nguyên.
- Xuất Tree/Graph/Mapping sửa lỗi riêng; giữ byte của mọi bản gốc. Index/pilot cũ
  là lịch sử, không được dùng như verification cho implementation mới.

## Hệ quả

Phải rebuild index với cùng chunk strategy nhưng text theo nguồn, chạy lại pilot
và khóa bộ artifact mới. Không cần gọi LLM trích xuất lại toàn bộ graph. Việc
schema/hash/topology đạt không bảo đảm đúng ngữ nghĩa hoặc chính xác toàn bộ PDF.
