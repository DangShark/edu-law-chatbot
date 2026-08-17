# Edu-Law Chatbot (GraphRAG / BookRAG + SFT LLM)

Hệ thống Chatbot Tư vấn Pháp luật Giáo dục hỗ trợ Truy xuất Tri thức Đồ thị (GraphRAG/BookRAG), Fine-Tuning SFT dòng mô hình Qwen, và Đánh giá Benchmark 100 câu hỏi.

---

## 📁 Cấu Trúc Dự Án (Project Directory Layout)

```
d:\edu-law-chatbot\
├── apps/
│   ├── api/                     # Backend API Service (FastAPI)
│   └── web/                     # Frontend Interface (Next.js 14)
│
├── packages/
│   ├── rag_engine/              # RAG Engine (GraphRAG, Vector, Hybrid Search, LangGraph)
│   ├── eval_harness/            # Framework đánh giá 100 Benchmark Q&A
│   └── sft_training/            # Pipeline Fine-Tuning LoRA (Unsloth + Qwen)
│
├── data/
│   ├── raw/                     # 43 File PDF/DOCX thô gốc
│   ├── final/                   # 356 File JSON đã tiền xử lý + entity_graph.json (~28MB)
│   └── type.md                  # Thống kê phân loại dữ liệu
│
├── scripts/                     # Scripts hỗ trợ nạp dữ liệu (Ingestion, OCR, Indexing)
├── docker/                      # Cấu hình Docker & Docker Compose setup
│
├── implementation_plan.md       # Lộ trình & Kế hoạch thực hiện khóa luận tốt nghiệp
└── technical_system_design.md   # Tài liệu Thiết kế Kỹ thuật Toàn diện (7 Mục)
```

---

## 📄 Tài Liệu Khóa Luận & Thiết Kế
- 📌 [Implementation Plan (Lộ Trình)](implementation_plan.md)
- 🛠️ [Technical System Design (Thiết Kế Kỹ Thuật)](technical_system_design.md)
