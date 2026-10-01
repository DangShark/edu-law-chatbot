# ADR-0041: Chuyển dense embedding sang AITeamVN/Vietnamese_Embedding

Ngày: 30/09/2026. Trạng thái: **Đã chấp nhận và triển khai**.

## Bối cảnh

Người thực hiện đã so sánh các embedding model và chọn
`AITeamVN/Vietnamese_Embedding` là model phù hợp nhất với project. Runtime
và hai baseline dense trước đó dùng
`bqbbao6/vietnamese-legal-embedding`. Việc chỉ đổi tên model sẽ làm
index/query không tương thích vì dimension và preprocessing khác nhau.

## Quyết định

Mọi thành phần **vốn có dùng dense embedding** trong lần chạy mới dùng:

- model `AITeamVN/Vietnamese_Embedding`;
- revision `dea33aa1ab339f38d66ae0a40e6c40e0a9249568`;
- 1.024 chiều, không cắt vector, `normalize_embeddings=True`;
- `max_seq_length=2048`;
- không thêm query/passage prefix vì SentenceTransformer config không
  khai báo prompt và model card encode trực tiếp câu/văn bản;
- `trust_remote_code=False`; revision, dimension, prefix và max length phải
  nằm trong config/manifest và mismatch phải fail closed.

Model card công bố dot-product similarity và package có module Normalize.
Hệ thống tiếp tục dùng cosine trên vector L2-normalized; với hai vector
đã chuẩn hóa, dot product và cosine cho cùng thứ tự xếp hạng.

Phạm vi gồm Hybrid query-time của repo chính, dense source của
Hierarchical RAG, Standard baseline, dense branch dùng chung của Hybrid
baseline, evaluation pilot mới và model embedding của các lần chạy Gradient
ER v5 mới. KG-RAG baseline thuần graph không dùng embedding và không bị
gắn thêm dense retrieval.

Runtime chính chuyển sang `configs/retrieval/standard-v1-3.yaml`, index
`data/indexes/standard-v1-3/` và binding Hierarchical v4.2 tương ứng. Baseline
Standard/Hybrid dùng artifact path mới để không ghi đè index cũ.
`hf-xet` là dependency runtime vì weight model được phân phối qua Xet.
Gradient inference config được lưu theo hash thay vì ghi đè
`model-config.json`; embedding dùng cache Hugging Face chung trong khi reranker
tiếp tục dùng weight cache hiện có.

## Artifact lịch sử và xóa cache

Config/index/report đã sinh bằng model cũ giữ nguyên byte và provenance;
chúng không phải runtime mặc định. Graph v5 đã publish trước ADR này
vẫn là artifact lịch sử; đổi `MODEL_CONFIG` chỉ áp dụng cho lần ER
mới, không hồi tố provenance hay tự publish lại graph.

Chỉ xóa cache weight của `bqbbao6/vietnamese-legal-embedding` sau khi model
mới tải hợp lệ, index mới build xong và smoke retrieval đạt. Chỉ xóa
thư mục model cụ thể trong cache repo/Hugging Face/Gradient; không xóa
cache root, reranker, corpus hoặc artifact lịch sử.

## Hệ quả đánh giá

Mọi kết quả Recall/MRR/answer cũ thuộc embedding contract cũ. Migration
và smoke chỉ chứng minh tính tương thích kỹ thuật; tuyên bố model
mới tốt hơn phải dựa trên báo cáo thử nghiệm/benchmark được khóa
riêng, có cùng corpus, chunk, top-k, generator và metric.

Nguồn model: https://huggingface.co/AITeamVN/Vietnamese_Embedding.
