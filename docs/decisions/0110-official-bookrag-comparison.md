# ADR-0110: Đối chứng code BookRAG gốc trên Tree/Graph/Mapping của mình (T158, evaluation-only)

Trạng thái: ACCEPTED cho đánh giá (user yêu cầu ngày 20/10/2026). Không đổi runtime, router, gold, scorer, judge hay
cấu hình tốt nhất. Kế thừa [ADR-0109](0109-bookindex-v3-paper-bookrag.md). Task: T158 trong
[todo](../../tasks/todo.md).

## Bối cảnh

User clone repo gốc `sam234990/BookRAG` (commit `5ddf9eb`) vào `D:\BookRAG` và muốn biết nhánh BookRAG yếu vì
(a) BookRAG không hợp domain quy chế, (b) graph/mapping kém, hay (c) nhánh BookRAG trong Adaptive của mình kém.
Baseline "BookRAG native" trong T140–T149 không phải code gốc mà là bản viết lại paper-style
(`legal_bookrag_paper.py` trong fork `D:\base_line_KLTN\BookRAG`), nên chưa từng có phép đo trên code gốc.

## Quyết định

1. Chạy **nguyên văn lớp thuật toán của code gốc**: `Core/rag/gbc_rag|gbc_plan|gbc_retrieval|gbc_answer|gbc_utils`,
   `Core/Index/Tree|Graph`, backend `local` của `Core/provider/rerank`. Provider thay ở biên import
   (`edu_law_eval.bookrag_official_runtime`): LLM Qwen3.5-4B (EmpirioLabs); embedding AITeamVN của index mình;
   entity VDB cosine chính xác (code gốc dùng Chroma HNSW cosine); `modelscope` → `transformers`. Không sửa file nào
   của checkout; dòng `from numpy import source` (numpy 2 đã bỏ) được cấp thuộc tính tạm khi import.
2. **Index**: ba quy chế thành một "cuốn sách" (root giả → 3 văn bản → phần → Chương → Điều → Khoản → Điểm);
   `select_depth` = mức Điều (trong mỗi quy chế Chương là cấp 1, Điều cấp 2 như mặc định `select_depth: 2`).
   Hai bản graph: **v2** = Graph v2 + Mapping bundle `bookrag-aiteamvn-2048-v2-aligned-20261017` (graph của nhánh
   hiện tại); **v3** = Legal Rule Graph v1 (concept không `STOP`, rule card, provision) + GT-Link tất định. Entity hợp
   nhất theo (tên thường, TYPE) như ER của code gốc; danh sách entity type của câu hỏi được bổ sung type của graph.
3. **Thinking (user cho phép 20/10):** bật cho call sinh văn bản (DEEP, ngân sách 1024 — như nhánh mình sinh đáp
   án); tắt cho call JSON (planner, trích entity, chọn mục) với ngân sách 1.024 token, gần với `5000 − input` của code
   gốc. Reranker: `Qwen/Qwen3-Reranker-0.6B` revision `e61197ed…` (paper dùng 4B, không vừa GPU 4 GB), chạy local
   trong venv CUDA riêng `tmp/t158/venv-cuda` (torch 2.14.0+cu130, các gói khác pin theo `uv.lock`); model nằm trong
   `data/model_cache/` (git-ignored). Model này chỉ dùng cho T158, không vào runtime.
4. **Đo lường**: 50 câu (mẫu phân tầng seed 20261020) trong các câu mà cấu hình tốt nhất (V4 + thinking) gửi sang
   BookRAG; chỉ câu có căn cứ (code gốc không có clarification/abstention). Retrieval chấm bằng scorer của repo trên
   ngữ cảnh code gốc theo thứ tự đưa vào sinh, thêm biến thể "quote hiển thị" trung lập với kích thước đơn vị và phép
   cắt ngữ cảnh nhánh mình về cùng số byte. Đáp án chấm bằng judge DeepSeek đã ghim (cùng manifest với T151); đáp án
   code gốc không có citation có cấu trúc nên trục citation = 0, so sánh trên conclusion/reasoning. Thêm arm "bộ sinh
   gốc trên ngữ cảnh của nhánh mình" để tách lỗi retrieval và lỗi sinh. Nhánh mình đọc từ row đã lưu, không chạy lại.

## Hệ quả

- Kết quả là chẩn đoán development (50 câu, phần lớn đã dùng trong phát triển), không phải held-out hay tuyên bố
  vượt trội. Lệch so với config gốc được ghi trong báo cáo: reranker 0.6B, temperature 0 (gốc 0,1), thinking cho
  call sinh văn bản, ngân sách output cố định thay `5000 − input`, không có VLM (corpus không có ảnh).
- Thêm `EmpirioLabsChatClient.complete_text` (cùng transport/kiểm tra, không response_format) và extra
  `bookrag-official` (tiktoken, json-repair, beautifulsoup4) trong `pyproject.toml`.
