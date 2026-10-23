# Ý định đề tài: Edu Law Chatbot

## Quyết định hiện hành 23/10/2026 — nhánh nào làm việc của nhánh đó

Theo [ADR-0114](../decisions/0114-branch-separation-hierarchical-tree-graph-link.md), user nêu lại mục tiêu: LLM router
đưa câu hỏi vào một trong ba nhánh — `GENERAL_LLM` từ chối nhẹ nhàng câu ngoài quy chế; `HYBRID_RAG` (BM25 + dense + RRF)
cho tra cứu đơn thuần/không quá khó; `HIERARCHICAL_RAG` (trước gọi BookRAG) cho câu suy luận, xuyên văn bản, chuỗi, tính
toán, truy vấn trên Tree + Graph thực thể/quan hệ + Link graph↔tree và trả kèm quan hệ hỗ trợ sinh. Nhánh 2 được dùng
BM25/dense/RRF nhưng phải phát huy Tree + Graph + Link; sinh đáp án dùng chung. Khóa luận báo cáo trên kiến trúc và
benchmark v2 mới; model giữ Qwen3.5-4B (query-time) và DeepSeek V4.1 Flash (chỉ xây graph, judge). Deadline 20–25/11/2026.
Mục 20/10 bên dưới là lịch sử: nhận biết phiên bản trở thành nhóm câu R1, không còn là luận điểm duy nhất.

## (lịch sử) 20/10/2026 — trọng tâm luận điểm: nhận biết phiên bản

Theo [ADR-0111](../decisions/0111-version-aware-adaptive-bookrag.md), user chốt: tên đề tài giữ nguyên; câu hỏi nghiên
cứu chính là *vì sao RAG có cấu trúc (BookRAG) thất bại trên quy chế nhiều phiên bản và cần thành phần nào để đúng*.
Hệ thống là Version-Aware Adaptive RAG (router + Hybrid + V-BookRAG + Clarification + `GENERAL_LLM`). Đóng góp của graph
thực thể được báo cáo trung thực theo số đo, kể cả khi không đáng kể; graph giữ vai ràng buộc cấu trúc (mặt nạ phiên bản,
ghép cặp phiên bản, dẫn chiếu). Thời hạn hoàn thành khoảng 20/11/2026.

## Quyết định hiện hành16/10/2026 — bỏ training và ACD

Theo [ADR0097](../decisions/0097-remove-training-acd-scope.md), user hủy hẳn
fine-tune/SFT/QLoRA/Base–SFT và ACD, không để nhánh “hoãn/làm sau”. Không có
training/adapter/checkpoint milestone hoặc dependency vào final evaluation.
Giữ Adaptive router + Hybrid + Hierarchy; đo retrieval và chất lượng đáp án
so baseline trên cùng model API. Các mục QLoRA/ACD bên dưới là quyết định lịch
sử đã bị thay thế ở phần phạm vi này, không phải cam kết cần thực hiện.

<!-- PLAN-20261010-START -->
## 10/10/2026 — Phạm vi mới đã xác nhận, triển khai còn kế hoạch

Theo [ADR-0063](../decisions/0063-empiriolabs-small-model-evaluation-scope.md),
query-time chuyển sang Qwen3.5-4B qua EmpirioLabs; DeepSeek-V4.1-Flash API chính
thức, temperature 0 vẫn làm judge và phục vụ data-building offline. Modal tiếp
tục đóng băng. Adapter/migration chưa triển khai trong lần cập nhật tài liệu này.

Không fine-tune bất kỳ model nào và không dùng ACD; user đã hủy hẳn ngày16/10
theo ADR0097. Nhánh QLoRA/Base–SFT lịch sử không là dependency bàn giao.
Mục tiêu nghiên cứu vẫn là cải thiện retrieval và điểm judge so với baseline
trên cùng Qwen4B; không thay bằng mục tiêu chỉ nhanh/rẻ hơn hoặc hứa ưu thế chưa đo.
Giữ Adaptive = LLM router + Hybrid + Hierarchy/BookRAG và corpus/embedding hiện có.
[Kế hoạch 40 ngày](../../tasks/plan.md#ke-hoach-40-ngay) ưu tiên phần này nếu các
mốc/phạm vi cũ bên dưới mâu thuẫn; không ghi lại kết quả lịch sử thành kết quả mới.
<!-- PLAN-20261010-END -->

## 08/10/2026 — Modal tạm dừng theo yêu cầu người dùng (T105)

Dừng vì chi phí; Qwen và reranker đều stopped/tasks0, container inventory[].
Giữ source/Secrets/Volumes, không tự chọn provider thay thế. Query-time Qwen
remote hiện không khả dụng. Deploy và billable launchers mặc định bị khóa;
chỉ bật lại có chủ ý bằng EDU_LAW_MODAL_ENABLED=1 sau yêu cầu mới của user.
[Receipt / cách dùng lại](../operations/modal-pause-20261008.md).


## Trạng thái

Đã được người thực hiện khóa luận xác nhận ngày 17/08/2026.

## Tên đề tài

**Phát triển hệ thống truy vấn quy chế đào tạo đại học dựa trên phương pháp RAG
thích ứng.**

## Cách hiểu từ “truy vấn”

Trong đề tài này, “truy vấn” là một luồng hoàn chỉnh, không chỉ là tìm kiếm:

1. Nhận và phân tích câu hỏi của người dùng.
2. Truy xuất đúng văn bản và đúng đoạn bằng chứng cần thiết trong corpus.
3. Dùng bằng chứng đã truy xuất để sinh câu trả lời hỏi–đáp bằng tiếng Việt.
4. Trả kèm nguồn để người dùng kiểm chứng tới văn bản, điều, khoản, điểm và trang
   khi dữ liệu có cấu trúc tương ứng.

Một hệ thống chỉ trả danh sách tài liệu, hoặc chỉ để LLM trả lời mà không truy xuất
được bằng chứng phù hợp, đều chưa đạt mục tiêu đề tài.

## Ý định đã xác nhận

- **Kiểm chứng judge (05/10/2026, ADR-0055):** giữ raw full-answer scores;
  lượt bổ sung chấm mỗi saved input khác biệt một lần và dùng cùng score cho
  input giống hệt nhau. Giữ model/rubric/reference/context, không chấm lại riêng
  baseline thua hoặc gọi Qwen. Automated candidate judgment chưa là legal accuracy.

- **Clarification có căn cứ (05/10/2026, ADR-0054):** giữ Adaptive; pre-gate chỉ
  đề xuất pending, kiểm dữ kiện thiếu trên evidence sau router/retrieval. BookRAG
  chọn trên toàn bounded candidate union; đo lại pilot181/scenario50 và full
  answer50, báo router diagnostic riêng. Không dùng benchmark làm luật runtime.

- **Đủ căn cứ trước generation (04/10/2026, ADR-0053):** tìm đúng và đủ căn cứ
  là điều kiện cho câu trả lời có nguồn. Giữ router Hybrid/BookRAG; cải tiến
  clarification theo intent, candidate coverage và atomic legal-family packing
  với budget text chung. Đo toàn Adaptive qua router và baseline cùng protocol;
  không đổi metric/labels hoặc ghép nhánh theo gold để tuyên bố thắng. Pilot đã
  dùng debug là development; kết luận cuối cần held-out reviewed và answer eval.

- **Đánh giá retrieval (04/10/2026):** điểm chính đo toàn Adaptive qua router
  thật; từng câu chạy nhánh Hybrid hoặc BookRAG được chọn rồi chấm selected
  context cuối. Điểm ép riêng một retriever chỉ dùng ablation, không thay điểm
  hệ thống. [Protocol T83](../../tasks/router-aware-retrieval-evaluation-plan.md).

- **Sửa query/context (04/10/2026, ADR-0052):** trả tra cứu điểm theo ba quy chế
  khi không chọn bản; dùng schema theo role, sửa output verifier tại verifier,
  literal context đổi điểm có fallback bảo toàn nguồn; excerpt từng citation
  giữ nguyên sau khi thử nghiệm span cho thấy dẫn sai nguồn.
  Usage từng call tách khỏi tổng workflow; đánh giá pilot là diagnostic, chưa
  chứng minh thắng baseline. [Plan T82](../../tasks/query-evidence-efficiency-plan.md).

- **Modal serving (03/10/2026, ADR-0051):** triển khai host L4 online FP8 W8A8,
  BF16 residual/KV, total native context 262144. Login/Secret/Billing/deploy,
  readiness và provider smoke đã đạt. Capacity/latency/workflow xem
  [báo cáo live](../operations/modal-qwen-verification.md); không suy legal quality
  từ smoke. ACD là hướng decoding tương lai, không thay nhánh QLoRA 2B/4B.
  [Kế hoạch](../../tasks/modal-qwen-plan.md), [vận hành](../operations/modal-qwen.md).
- **LLM query-time (03/10/2026, ADR-0050; precision theo ADR-0051):** giữ `Qwen/Qwen3.5-4B` remote cho
  clarification/router/planner/generator/verifier/repair. Đã ngừng và gỡ host
  Colab/ngrok theo yêu cầu; đã chuyển sang endpoint Modal theo ADR-0051.
  FP8 serving và native context 262144 là mục tiêu, cần đo active GPU budget/VRAM/latency;
  không cắt evidence/output âm thầm hoặc tự dùng DeepSeek khi thiếu remote config.
  Greedy/non-thinking mặc định; deep thinking opt-in. DeepSeek vẫn dành cho
  xây dữ liệu/extraction/review và judge offline. Không đổi Adaptive/corpus/index/
  embedding/QLoRA; mock tests không chứng minh chất lượng model hay fit GPU.
  [Contract client](../specs/remote-llm-inference-v1.md) độc lập nền tảng; profile
  L4/chunk/ngrok và live gates cũ chỉ còn lịch sử ADR-0045–0049.

- **Phạm vi đánh giá (07/09/2026, ADR-0021):** chỉ Tầng 2 — hiểu câu hỏi/retrieval
  và Tầng 3 — sinh/kiểm tra câu trả lời. Không yêu cầu metric nghiên cứu riêng
  cho dữ liệu/Tree/Graph hoặc điểm tổng end-to-end; quality gate và test sản phẩm
  vẫn giữ nguyên. Nhánh QLoRA được đánh giá bằng metric answer của Tầng 3.
- **Người dùng:** Sinh viên cần hỏi và tra cứu quy chế đào tạo đại học của Đại học
  Quốc gia Hà Nội (ĐHQGHN).
- **Corpus:** Đúng ba quy chế đào tạo đại học ban hành theo Quyết định 3079/2010,
  5115/2014 và 3626/2022.
- **RAG thích ứng (02/10/2026, ADR-0043):** LLM router chọn `HYBRID_RAG`
  (dense AITeamVN + BM25 + RRF) hoặc `HIERARCHICAL_RAG` (BookRAG-style).
  BookRAG chỉ thay nhánh Hierarchy, không thay toàn workflow. So sánh trực tiếp
  nhiều quy chế có thể dùng Hybrid; scope không tự quyết định route.
  ADR-0044 làm rõ: multi-hop là phụ thuộc giữa căn cứ, không phải số văn bản;
  requested scope không bị cohort/context làm mất nguồn cần đối chiếu.
  Giữ Clarification, `GENERAL_LLM`, Citation Verifier và QLoRA offline.
- **Đầu ra:** Câu trả lời ngắn gọn, bám bằng chứng và có citation có thể kiểm tra.
- **Đánh giá retrieval (15/09/2026, ADR-0025):** So sánh B1 Standard Dense RAG,
  B2 Hybrid RAG, B3 Knowledge-Graph RAG và Ours Adaptive Legal Tree–Graph RAG
  trên cùng grounded subset, corpus, mô hình sinh và benchmark đã khóa.
- **Ngoài phạm vi corpus (23/09/2026, ADR-0034):** Giữ route `GENERAL_LLM` để
  tương thích kiến trúc, nhưng câu hỏi kiến thức tổng quát được từ chối lịch sự;
  không gọi LLM, không retrieval, không citation ĐHQGHN và có nhãn rõ ràng.
- **Sản phẩm:** Một prototype có API và giao diện chat tối giản, đủ để chạy thực
  nghiệm, demo và giải thích trước hội đồng.
- **LLM API hiện hành (24/09/2026, ADR-0035):** DeepSeek‑V4.1‑Flash qua API
  chính thức của DeepSeek cho query-time, Graph extraction/review và LLM judge;
  tên model API là `deepseek-flash`, non-thinking, `temperature=0`. Prompt tự
  nhiên dùng tiếng Việt; không thay thí nghiệm QLoRA offline.
- **Suy luận query-time thích nghi (24/09/2026, ADR-0037):** giữ candidate
  retrieval rộng nhưng chỉ gửi context đã chọn theo từng văn bản. Câu tra cứu trực
  tiếp dùng non-thinking ở `temperature=0`; câu nhiều bước/rủi ro dùng thinking
  `high`, và fast path không qua verifier tự nâng lên deep path.
- **Dense embedding hiện hành (30/09/2026, ADR-0041):**
  `AITeamVN/Vietnamese_Embedding` revision `dea33aa1...`, 1.024 chiều,
  L2-normalized, không prefix, max sequence length 2.048; mọi index mới phải
  khóa contract này và không ghi đè provenance lịch sử.
- **Ràng buộc:** Dự án cá nhân, ưu tiên khả năng hoàn thành, tái lập và debug trong
  thời gian khóa luận hơn số lượng công nghệ hoặc tính năng.

## Ranh giới dữ liệu

- Ba file canonical trong `data/main_data/canonical/` là toàn bộ nguồn được index.
- Bản text của 3626/2022 trong `data/main_data/extraction_support/` chỉ hỗ trợ
  trích xuất; nó phải ánh xạ về bản scan canonical và không phải tài liệu thứ tư.
- `data/raw/` và `data/main_data/` là nguồn bất biến.
- Không tự mở rộng sang quy chế sau đại học, nhân sự, đầu tư, hành chính hoặc văn
  bản khác chỉ vì chúng có sẵn trong dữ liệu thô.

## Ngoài phạm vi hiện tại

- Xây dựng knowledge graph pháp luật đầy đủ.
- Workflow agent tự do, tự ủy quyền hoặc nhiều vòng không giới hạn.
- Dùng model QLoRA làm knowledge base hoặc làm dependency của demo trực tiếp.
- Huấn luyện mô hình nền từ đầu.
- Authentication, lưu hội thoại dài hạn hoặc giao diện cầu kỳ.

Legal Tree–Graph trong dự án chỉ giới hạn ở ba quy chế và các loại thực thể/quan
hệ đã định nghĩa trong Specification; không phải knowledge graph pháp luật toàn diện.
