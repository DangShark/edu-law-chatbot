# Scripts Directory

Thư mục chứa các script hỗ trợ tiền xử lý dữ liệu và nạp chỉ mục vào các cơ sở dữ liệu.

## Các script chính (Dự kiến):
- `parse_pdf.py`: Trích xuất OCR các file PDF thô từ `data/raw/`.
- `build_graph_neo4j.py`: Đọc `data/final/entity_graph.json` và nạp vào Neo4j Graph DB.
- `build_vector_qdrant.py`: Đọc 356 file JSON từ `data/final/` và upsert dense vectors vào Qdrant Vector DB.
