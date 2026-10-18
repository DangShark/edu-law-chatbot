# T141 — Cải thiện retrieval AdaptiveRAG và đánh giá 300 câu

Quyết định: [ADR-0099](../docs/decisions/0099-article-merge-and-multi-query-hybrid.md).
User duyệt 17/10/2026: Đề xuất 1 kèm ràng buộc độ dài top-5; thử Đề xuất 2, nếu không
tốt thì bỏ; ngân sách Qwen khoảng 1.000 call cho lượt 300 câu.

## Mục tiêu bàn giao

Bảng retrieval trên 268 câu grounded của `data/benchmarks/gold-300-candidates-v1.json`
cho Adaptive T141, Adaptive T140, HybridRAG-only, GraphRAG-only, BookRAG-only native.
Mỗi bảng báo tổng, dev 125 và held-out 143 tách riêng, kèm cột độ dài top-5 và paired
bootstrap. 32 câu hành vi (11 CLARIFICATION, 21 INSUFFICIENT_EVIDENCE) không có căn cứ
chuẩn nên không có điểm retrieval; báo riêng là không áp dụng.

## Chuỗi task

| Task | Nội dung | Phụ thuộc | Verification |
|---|---|---|---|
| T141A | Plan/todo/ADR | — | Tài liệu đồng bộ |
| T141B | P1 `ARTICLE_MERGE_V1`: gộp Điều ngắn trong lớp chọn context dùng chung (Hybrid và Hierarchy, không chạm baseline native), profile OFF mặc định | A | Unit + contract test, ruff, mypy, rag_engine regression |
| T141C | Chọn ngưỡng trên dev, 0 LLM | B | Grid ngưỡng {1200…2500} × cửa sổ đầu {5, 10, tất cả}; ràng buộc top-5 trung bình ≤ 6.057 byte (1,1 × 5.506, top-5 của HybridRAG native trong context đã chấm ở T138) và không metric nào thấp hơn bản tắt; replay Hierarchy 82 câu không giảm. **Kết quả: 1.800 B, head 5** |
| T141D | P2 `MULTI_QUERY_V1`: subquery của planner, Hybrid từng truy vấn, RRF có trọng số; gate offline 82 câu dev có plan đã lưu | C | Nhận nếu R@5, MRR, FCR đều không thấp hơn P1-only trên 82 câu; nếu không, giữ OFF và ghi kết luận âm |
| T141E | Khóa cấu hình | C, D | Receipt hash code/config/profile trước mọi lượt live |
| T141F | Runner 300 câu | E | Native B2/B3 chạy lại 268 câu (0 LLM) và phải khớp T138 trên 100 câu trùng; BookRAG native dùng lại 100, chạy 168; Adaptive T140 dùng lại dev 125, chạy held-out 143; Adaptive T141 chạy 268 |
| T141G | Báo cáo, cập nhật tài liệu và trang nghiệm thu | F | Bảng tổng/dev/held-out, paired, top-5 bytes |

## Quy tắc đo

- Ngưỡng P1 và lựa chọn P2 chỉ dùng dev; held-out chỉ chạy một lần sau khi khóa.
- Không đưa câu hỏi test vào code; ví dụ/tham số không theo từng câu.
- ERROR và câu không chạy được tính 0 trong mẫu số.
- Top-5 bytes: tổng byte UTF-8 của 5 đơn vị context đầu (native: 5 đơn vị metric đầu).

## Envelope live

- Tổng ≤ khoảng 1.000 Qwen call, 0 judge, không sinh đáp án.
- Mỗi lượt dùng `RetrievalBudget` (≤1.000 call, ≤10/câu, chỉ vai trò decision/planner).
- Không retry cả câu, không reset counter; dừng khi lỗi auth/config/3 lỗi transport liên tiếp.

## Quay về

Profile mới mặc định OFF (`ADAPTIVE_EVIDENCE_UNIT_PROFILE=LEGACY`,
`ADAPTIVE_HYBRID_QUERY_PROFILE=SINGLE`); bỏ biến môi trường là quay về T140.
