# Ý tưởng nghiên cứu: Adaptive Legal Tree–Graph RAG

## Bài toán

Một cấu hình retrieval cố định có thể phù hợp với câu hỏi hỏi thẳng một điều
khoản nhưng không nhất thiết phù hợp với câu hỏi cần tổng hợp nhiều điều, so sánh
hai phiên bản quy chế hoặc cần mở rộng ngữ cảnh theo cấu trúc văn bản. Đề tài cần
kiểm tra liệu việc thích ứng chiến lược retrieval theo câu hỏi có giúp hệ thống:

- lấy đúng văn bản và đúng đoạn bằng chứng hơn;
- tạo câu trả lời đúng và đầy đủ hơn;
- trích dẫn nguồn chính xác hơn;
- vẫn giải thích và tái lập được quá trình xử lý.

## Câu hỏi nghiên cứu

**RQ chính:** Adaptive RAG có cải thiện chất lượng truy xuất bằng chứng và chất
lượng trả lời câu hỏi trên ba quy chế đào tạo đại học so với một baseline RAG dùng
cấu hình retrieval cố định hay không?

Các câu hỏi phụ:

1. Loại câu hỏi nào được hưởng lợi từ việc thích ứng: trực tiếp, nhiều điều khoản,
   so sánh phiên bản hay cần ngữ cảnh cấu trúc?
2. Query analyzer có chọn đúng chiến lược retrieval đã định nghĩa hay không?
3. Cải thiện retrieval có chuyển thành cải thiện answer correctness,
   faithfulness và citation quality hay không?
4. Chi phí độ trễ của Adaptive RAG so với baseline có chấp nhận được cho demo hay
   không?

## Giả thuyết

- Với câu hỏi trực tiếp, chiến lược retrieval gọn sẽ có chất lượng tương đương
  nhưng nhanh hơn mở rộng ngữ cảnh.
- Với câu hỏi nhiều điều khoản hoặc so sánh, mở rộng theo cấu trúc và/hoặc truy
  xuất nhiều văn bản sẽ tăng evidence recall.
- Nếu evidence tốt hơn và prompt sinh được giữ cố định, độ đúng câu trả lời và độ
  đầy đủ citation sẽ tăng.

## Phương pháp đề xuất

```text
Question
   │
   ▼
Clarification Agent
   │
   ▼
Routing Agent
   ├── STANDARD_RAG
   │      └── dense + lexical retrieval → RRF → rerank
   ├── HIERARCHICAL_RAG
   │      └── entity graph → tree mapping/expansion → hybrid candidates → rerank
   └── GENERAL_LLM
          └── không retrieval, không citation ĐHQGHN, có nhãn rõ
   │
   ▼
Grounded Answer Generator (chỉ hai nhánh RAG)
   │
   ▼
Answer & Citation Verifier → sửa tối đa một lần hoặc abstain
```

`STANDARD_RAG` phù hợp câu hỏi một điều khoản. `HIERARCHICAL_RAG` phù hợp câu hỏi
nhiều điều khoản, quy trình, ngoại lệ, so sánh hoặc cần ngữ cảnh cấu trúc.
`GENERAL_LLM` chỉ dùng cho câu hỏi rõ ràng ngoài miền; câu trong phạm vi nhưng
thiếu bằng chứng phải abstain, không được fallback sang kiến thức tham số.

Legal Tree–Graph Index gồm cây Document → Chapter → Section → Article → Clause →
Point, entity graph giới hạn và ánh xạ mọi thực thể/quan hệ retrieval về node cây
cung cấp bằng chứng. Đây là Hierarchical RAG lấy cảm hứng từ BookRAG, không tuyên
bố tái triển khai đầy đủ BookRAG.

## Baseline và biến thí nghiệm

### Baseline RAG

- Cùng một chunking/index cho mọi câu hỏi.
- Cùng một dense/sparse retrieval, top-k và reranker cố định.
- Không dùng query analyzer để thay đổi chiến lược.

### Adaptive Tree–Graph RAG

- Clarification chỉ hỏi khóa/giai đoạn khi thiếu thông tin có thể đổi kết luận.
- Router chọn Standard, Hierarchical hoặc General bằng structured output.
- Hierarchical route chọn graph traversal và tree expansion có giới hạn.
- Luôn trả về cùng một hợp đồng `Evidence` để generator không phụ thuộc cách
  retrieval.

Để so sánh công bằng, hai hệ thống phải dùng cùng corpus, phiên bản dữ liệu sạch,
embedding, reranker, LLM sinh câu trả lời, prompt và benchmark.

## Nhánh QLoRA

Fine-tune các checkpoint Qwen 3.5 Base 2B, 4B và 9B bằng cùng một legal-instruction
dataset/config có version. SFT dạy cách trình bày câu trả lời pháp lý, không dạy
model ghi nhớ ba quy chế. So sánh `(2B, 4B, 9B) × (Base, SFT)` trên fixed evidence
context để tách ảnh hưởng của model khỏi retrieval.

## Phạm vi MVP

- Đúng ba logical document 3079/2010, 5115/2014 và 3626/2022.
- Dữ liệu được phân đoạn theo cấu trúc văn bản và giữ canonical page provenance.
- Có Standard RAG và Hierarchical Tree–Graph RAG dùng cùng nguồn dữ liệu.
- Có Clarification/Router/General LLM theo workflow có giới hạn.
- Có answer generator chỉ dùng evidence được cung cấp.
- Có citation tới nguồn canonical và hành vi abstain khi evidence không đủ.
- Có tập development riêng và benchmark khoảng 150 câu được khóa trước đánh giá cuối.
- Có ba QLoRA run 2B/4B/9B và so sánh Base/SFT bằng fixed context.
- Có API và giao diện chat tối giản để demo.

## Không thực hiện trong đề tài hiện tại

- Knowledge graph cho toàn bộ dữ liệu thô hoặc ontology pháp luật rộng.
- Neo4j; MVP dùng graph JSON/NetworkX có phiên bản.
- Agent tự do, đệ quy hoặc tranh luận không giới hạn.
- Huấn luyện model để ghi nhớ corpus hoặc dùng checkpoint SFT làm dependency demo.
- Authentication, lưu lịch sử người dùng và hạ tầng production phức tạp.

Các kỹ thuật trên có thể được nêu là hướng phát triển nếu kết quả thực nghiệm cho
thấy cần thiết, nhưng không nằm trên đường găng của MVP.

## Các quyết định còn mở

1. Dùng embedding và reranker nào cho tiếng Việt?
2. Tiêu chí/threshold router cụ thể sau pilot là gì?
3. Entity/relation nào được tạo bằng quy tắc, LLM hoặc review thủ công?
4. Cách biểu diễn hiệu lực theo giai đoạn nào có đủ bằng chứng từ ba văn bản?
5. LLM API nào dùng cho sinh câu trả lời và demo?
6. Giới hạn dataset/compute nào khả thi cho ba lần QLoRA?
