# ADR-0038: Thống nhất Vietnamese Legal Embedding

Ngày: 25/09/2026. Trạng thái: **Đã chấp nhận và triển khai cho các lần chạy mới**.

## Bối cảnh

Các thành phần dùng dense embedding trước đây không đồng nhất: runtime chính dùng
MiniLM qua FastEmbed, Standard/Hybrid baseline dùng một model pháp lý khác với phép
cắt vector, còn Gradient ER v5 dùng chính model đó nhưng giữ đủ 1.024 chiều. Sự khác
nhau này làm kết quả retrieval khó so sánh và manifest chưa khóa đầy đủ preprocessing.

## Quyết định

Mọi thành phần **vốn có dùng embedding** từ lần chạy mới dùng cùng cấu hình:

- model: `bqbbao6/vietnamese-legal-embedding`;
- revision: `8c751e8ca9395c98ad06d5afaed6281b73e29f9f`;
- output: 768 chiều, L2-normalized, không truncate vector;
- query retrieval: tiền tố `query: `;
- văn bản corpus/entity: tiền tố `passage: `;
- `trust_remote_code=False`, giới hạn ngữ cảnh của model là 512 token.

Phạm vi áp dụng gồm dense retrieval của Standard/Hierarchical trong hệ thống chính,
Standard baseline, nhánh dense của Hybrid baseline và embedding entity của các lần
chạy Gradient ER v5 mới. Sparse BM25, reranker và answer LLM không đổi.

KG-RAG baseline độc lập không có bước embedding: nó match tên/cụm từ/token rồi duyệt
đồ thị có giới hạn. Không thêm dense retrieval vào baseline này chỉ để có tên model
giống các baseline còn lại.

Runtime chính chuyển sang `configs/retrieval/standard-v1-2.yaml` và index
`data/indexes/standard-v1-2/`. `standard-v1.yaml` và `standard-v1-1.yaml` tiếp tục là
contract lịch sử để đọc báo cáo cũ; chúng không còn là cấu hình runtime mặc định.

## Artifact lịch sử và tái lập

Graph v5 đã publish trước ngày 25/09/2026 được tạo bằng embedding ghi trong ADR-0023.
Không đổi nhãn provenance của artifact đó. Muốn công bố một Graph v5 sử dụng model
mới phải chạy lại ER, review và publication gates; model smoke mới không tự biến
artifact lịch sử thành artifact mới.

Các index/cache đang hoạt động của model cũ được thay sau khi model mới qua smoke và
index mới truy vấn thành công. Artifact báo cáo cũ vẫn giữ hash/model trong manifest
hoặc ADR để giải thích kết quả lịch sử.

## Hệ quả đánh giá

Thay embedding làm thay đổi vector, thứ hạng và có thể thay đổi Recall@k/MRR. Kết quả
retrieval trước migration không được so trực tiếp như kết quả của cấu hình v1.2.
Trước báo cáo benchmark cuối, phải chạy lại cùng gold dataset đã khóa và lưu model,
revision, dimension, prefix, corpus fingerprint cùng hash cấu hình trong manifest.

Nguồn cấu hình model: https://huggingface.co/bqbbao6/vietnamese-legal-embedding.
