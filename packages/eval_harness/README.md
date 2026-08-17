# Package - Evaluation Harness (100 Benchmark Q&A)

Framework đo đạc và đánh giá tự động các chỉ số RAG và chất lượng sinh câu trả lời của mô hình SFT.

## Cấu trúc thư mục:
- `benchmarks/`: Bộ 100 câu hỏi & đáp án chuẩn (Ground Truth JSON).
- `metrics/`: Bộ tính toán chỉ số (Faithfulness, Answer Relevance, BLEU, ROUGE, LLM-as-a-Judge).
- `runners/`: Scripts khởi chạy đánh giá tự động và xuất báo cáo.
