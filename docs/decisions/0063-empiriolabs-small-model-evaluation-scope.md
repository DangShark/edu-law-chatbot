# ADR-0063 — Qwen4B qua EmpirioLabs, hoãn fine-tune và ACD

- Ngày: 10/10/2026, Asia/Saigon.
- Trạng thái: ACCEPTED về lựa chọn provider/phạm vi theo xác nhận của người dùng;
  triển khai và live verification CHƯA THỰC HIỆN.
- Điều chỉnh ADR-0050/0051 về nơi phục vụ query-time; giữ pause T105.
- Tạm hoãn phần fine-tune/Base–SFT của ADR-0020 trong đợt hiện tại, không xóa
  thiết kế/lịch sử. Không dùng ACD. Các nghiên cứu này không là gate bàn giao đợt này.

## Bối cảnh và quyết định

Người dùng còn khoảng 40 ngày để hoàn thiện khóa luận và muốn kiểm chứng Adaptive
vượt baseline trên retrieval và LLM-as-a-judge, với cùng LLM nhỏ. T104 chưa chứng
minh ưu thế; T98–T103 không cho phép mặc định bật lại rerank/support verifier.

1. Query-time dùng Qwen3.5-4B có sẵn qua EmpirioLabs, model ID `qwen3-5-4b`,
   base URL `https://api.empiriolabs.ai/v1`. Bao gồm các role đang được bật:
   analysis/clarification/router/planner/generator/verifier/repair. Không tự bật
   role rerank/support đang disabled chỉ vì đã có provider mới.
2. Cấu hình mốc so sánh: `temperature=0`, `enable_thinking=false`; web search
   không được bật. Khóa budget từng role và sampling metadata trước so sánh.
   Không dùng DeepSeek làm fallback query-time; thiếu cấu hình phải báo lỗi.
3. Judge giữ DeepSeek-V4.1-Flash qua API chính thức DeepSeek, model ID
   `deepseek-flash`, `temperature=0`. Data-building/extraction offline vẫn dùng
   cấu hình riêng; migration query-time không sửa credential hay provider judge.
4. Modal Qwen/reranker vẫn đóng băng. Không deploy/run, không bật opt-in; giữ
   source, Secrets, Volumes và artifact. Không tuyên bố tài khoản không phát sinh
   phí lưu trữ chỉ từ việc compute đã dừng.
5. Không fine-tune bất kỳ model nào, không SFT/QLoRA/Base–SFT và không ACD trong
   đợt này. Muốn mở lại cần yêu cầu mới. Không đánh dấu các task hoãn là hoàn tất.
6. Giữ LLM router chọn Hybrid hoặc Hierarchy/BookRAG, ba văn bản canonical,
   AITeamVN embedding và Tree/Graph/Mapping hiện hành. Cải tổ truy xuất có mục tiêu
   chỉ là nhánh thí nghiệm trong kế hoạch, cần checkpoint review trước triển khai
   và gate trước promotion; không thay cả Adaptive bằng BookRAG.

## Contract migration và tính công bằng

Client hiện tại đòi `/health`, revision của host riêng và trường request riêng.
Không thay URL rồi giả định tương thích: adapter mới phải test model ID, auth,
JSON Schema, thinking, finish reason, usage, timeout/429/5xx và lỗi cấu hình.
Không giả lập readiness/revision mà provider không cung cấp, không sửa parser
để nhận JSON thiếu hoặc response bị cắt. API key không được ghi vào artifact.

Tài liệu provider công bố 256K context, max output 32.768 và FP8 weights + FP8 KV;
thinking mặc định bật. Đây là thông tin tài liệu, chưa phải kết quả live. Không
coi nó tương đương bit-for-bit với Modal FP8 weights/BF16 KV trước đây. Chạy lại
các phương pháp trên cùng provider; lưu model/revision nếu có, nếu không ghi
UNKNOWN, cùng thời điểm và manifest. Temperature 0 không chứng minh tái lập tuyệt đối.

Baseline B1 Dense/B2 Hybrid/B3 Graph và Adaptive phải dùng chung generator,
decoding, prompt, budget và judge tại stage so sánh đã khóa. Hierarchy-only là
ablation, không thay B3. Sửa lỗi dùng chung áp dụng cho tất cả phương pháp.
Không dùng điểm, gold IDs hay đáp án test để routing/chọn context runtime.

## Phương án không chọn và giới hạn

- Không khởi động lại Modal để đổi provider trong đợt này.
- Không chuyển sang model lớn để che lỗi RAG; chưa mở thí nghiệm nhiều model.
- Không hứa mức điểm hoặc ưu thế trước thực nghiệm; kết quả âm vẫn được lưu.
- Không hạ gate T103 hay bật lại verifier đó để thực hiện vòng truy xuất mới.

## Nguồn và thực hiện

- [EmpirioLabs model reference](https://docs.empiriolabs.ai/models/qwen3-5-4b),
  kiểm tra 10/10/2026; cần xác minh lại capability trước live smoke.
- [T104](../operations/full-answer-stratified50-20261008.md),
  [T103](../operations/verified-coverage-20261008.md).
- [Kế hoạch 40 ngày](../../tasks/plan.md#ke-hoach-40-ngay),
  [backlog T106–T126](../../tasks/todo.md#dot-40-ngay).
