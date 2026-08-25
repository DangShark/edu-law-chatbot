# Review mẫu pilot Hierarchical RAG — Checkpoint R2

## Trạng thái

`REVIEWED_ACCEPTED` ngày 2026-08-25.

Reviewer: `codex-human-review-proxy`, theo phạm vi người dùng đã ủy quyền cho Codex
thực hiện review thay trong các lượt trước và yêu cầu hoàn tất Checkpoint R2 ở lượt
này. Đây là review proxy có ghi provenance, không được mô tả là đánh giá độc lập
của chuyên gia pháp lý.

## Artifact được duyệt

- Report: `data/reports/hierarchical-rag-pilot.json`.
- SHA-256 file report: `1192a42eecee54e6e3fc9b8d037e484000603a5a97898abdb6ffc2861527e0a0`.
- Chữ ký retrieval không gồm latency:
  `290522e6cd3d1af4f81b6698a94ff2332aef4b303d00fce5a11319e1c9983072`.
- Implementation SHA-256:
  `80d9a4da90be6bd070ab2de71116e4718d3c0695f061667783ee5b253c1ee5c4`.
- Development data SHA-256:
  `e07be417f5450d00c35ac1a3fcdf0ee5c6ab8bdfe3e9b740ff364072004ea819`.
- Clean Tree SHA-256:
  `81f58a9ddb0a22f61e57859b7b4491f91fcc82feb8275ad45471923d232db452`.
- Clean graph SHA-256:
  `8727f4a03133cba7fd1e90bcd57eaf36804dc41208ee67ed6b92bcaf65f9fd95`.
- Entity–Tree mapping SHA-256:
  `1ef21c7a3bc9cc5babb472cc4423deac6ef0f578ad9f24b006e8372ff7732657`.

## Kết quả định lượng

Pilot chỉ dùng 16 câu `GROUNDED_ANSWER` trong development set đã duyệt; không đọc
hoặc dùng benchmark test để chọn cấu hình.

| Chỉ số | Standard | Hierarchical |
| --- | ---: | ---: |
| Recall@5 | 0,7708 | 1,0000 |
| MRR theo relevance score | 0,4885 | 0,7417 |
| MRR theo thứ tự context cấu trúc | 0,4885 | 0,4333 |

Hierarchical cứu 5 ca Standard thiếu evidence, không có regression, `BOTH_MISS` hay
`PARTIAL_REQUIRED_EVIDENCE`. MRR context thấp hơn là hệ quả của RET-HIER-007: sau
khi chọn top-k theo relevance, context được sắp lại theo văn bản/cấu trúc. Vì vậy
so sánh retrieval dùng MRR theo relevance; MRR context chỉ audit thứ tự đầu vào cho
generator.

## Mẫu review thủ công

| Case | Nội dung đối chiếu | Kết luận |
| --- | --- | --- |
| `dev-007` | Điều 36/3626, “Quyền lợi của sinh viên”, trang 37–38; trace alias chính xác về provision đã duyệt. | Đạt |
| `dev-013` | Điều 29/3079, Điều 21/5115, Điều 23/3626; “rút môn học” được nối với “rút học phần” bằng rule tương đương có trace. | Đạt đủ 3/3 |
| `dev-014` | Điều 34/3079, Điều 26/5115, Điều 29/3626 về chuyển trường; node/trang đều tồn tại trong Clean Tree. | Đạt đủ 3/3 |
| `dev-016` | Điều 32/3079, Điều 24/5115, Điều 26/3626; ba cách gọi “bằng kép/chương trình thứ hai/học cùng lúc” được phân giải có kiểu và trace. | Đạt đủ 3/3 |

Review thêm trace `REFERS_TO` xác nhận bằng chứng chi tiết tại điểm b khoản 3 Điều
29/3626 ánh xạ tới Điều 24, không suy diễn node ngoài clean graph. Mọi final evidence
trong report thuộc Clean Tree và có trace. Graph/tree trace ghi giới hạn cấu hình,
trạng thái cắt và `limitReason`; kiểm tra report cuối có 0 child self-echo.

## Phản biện trước khi duyệt

Fresh-context adversarial review từng yêu cầu sửa ba lỗi blocking: child expansion
tự cộng điểm cho article nguồn, evaluator không chặn benchmark split và thiếu review
artifact. Ba lỗi đã có regression test và được sửa. Các finding về MRR, hash đầu vào
và trace giới hạn cũng đã xử lý trước report cuối.

## Quyết định và giới hạn

Chấp nhận pilot và cho phép khóa cấu hình retrieval/graph tại R2. Kết quả này chỉ là
pilot trên development set nhỏ, chưa phải kết quả nghiên cứu cuối. Nó chưa đánh giá
độ đúng câu trả lời hay citation do generator/verifier thuộc T36–T37 chưa triển khai.
Benchmark khoảng 150 câu vẫn phải giữ test-only sau khi được biên soạn và khóa.
