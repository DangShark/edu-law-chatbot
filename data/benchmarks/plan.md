# KẾ HOẠCH THỰC HIỆN KHÓA LUẬN

## 1. Thông tin chung

| Nội dung | Thông tin |
|---|---|
| Tên đề tài | **Phát triển hệ thống truy vấn quy chế đào tạo đại học dựa trên phương pháp RAG thích ứng** |
| Thời gian thực hiện | 20/07/2026 – 20/11/2026 |
| Tổng thời gian | 18 tuần, trong đó tuần cuối kéo dài 5 ngày |
| Ngày cập nhật tiến độ | 07/09/2026; snapshot chi tiết 02/09 được giữ và gắn nhãn lịch sử |
| Phạm vi dữ liệu | Ba quy chế đào tạo đại học của ĐHQGHN: 3079/2010, 5115/2014 và 3626/2022 |
| Nguồn lực | Một sinh viên thực hiện ngoài giờ làm việc; hai tài khoản Colab Pro phục vụ thí nghiệm QLoRA |
| Mục tiêu cuối | Có prototype hỏi–đáp chạy được, citation kiểm tra được và đủ artifact để đánh giá, viết khóa luận, demo trước hội đồng |

Tài liệu này là bản kế hoạch tiến độ dành cho trao đổi với giảng viên hướng dẫn.
Kế hoạch kỹ thuật chi tiết và acceptance criteria vẫn được quản lý trong
`tasks/plan.md`, `tasks/todo.md` và Specification của dự án.

**Điều chỉnh 06/09:** bỏ 9B theo yêu cầu; còn 2B/4B và bốn điều kiện Base/SFT.
Deadline 20/11 bao gồm **báo cáo viết hoàn chỉnh**, không chỉ code/demo. Lịch tuần
8–18 dưới đây là đề xuất mới, cần xác nhận khoảng 14 giờ/tuần ngoài giờ làm và
lịch phản hồi của giảng viên. Dự toán 128 giờ chủ động (47 giờ viết) + khoảng
22 giờ dự phòng; không phải cam kết đã được đo. Xem review/gate T57–T59 trong
`tasks/todo.md`; chưa tự phê duyệt R2 hay benchmark.

**Phạm vi metric 07/09 (ADR-0021):** chỉ Tầng 2 — hiểu câu hỏi/retrieval và
Tầng 3 — answer/verifier. Giữ A/B/C nhưng C đo component của S3, không có điểm
tổng workflow. Không lập gold/metric riêng cho dữ liệu/Tree/Graph; kiểm nguồn,
hash và browser E2E vẫn là gate kỹ thuật. T50A–T50D là phân rã scorer, T59A là
calibration judge, T60 là verifier challenge; ngân sách giờ cần rà lại ở T59.

## 2. Mục tiêu nghiên cứu và sản phẩm

### 2.1 Câu hỏi nghiên cứu chính

Việc kết hợp cấu trúc phân cấp của văn bản, đồ thị quan hệ pháp lý và cơ chế định
tuyến thích ứng có cải thiện độ chính xác câu trả lời, độ đầy đủ bằng chứng và độ
chính xác trích dẫn so với Standard RAG hay không?

Các nội dung đánh giá bổ sung gồm:

1. Nhóm câu hỏi nào được hưởng lợi nhiều nhất từ Hierarchical Tree–Graph RAG?
2. Router có chọn đúng `STANDARD_RAG`, `HIERARCHICAL_RAG` và `GENERAL_LLM` không?
3. Citation verifier có giảm câu trả lời không bám nguồn không?
4. Khi giữ cố định evidence, kích thước Qwen 2B/4B và QLoRA ảnh hưởng thế nào
   tới correctness, faithfulness và khả năng dùng citation?

### 2.2 Sản phẩm cần hoàn thành

- Kho dữ liệu sạch từ ba quy chế, có provenance và ánh xạ trang canonical.
- Standard RAG làm baseline.
- Hierarchical RAG sử dụng Legal Tree, Entity Graph và Entity–Tree Mapping.
- Workflow hỏi làm rõ và định tuyến thích ứng có giới hạn.
- Câu trả lời trong phạm vi chỉ dựa trên evidence và có citation.
- Câu hỏi ngoài phạm vi được chuyển sang General LLM, không gắn citation ĐHQGHN.
- API và giao diện chat tối giản để demo.
- Benchmark khoảng 150 câu được review và khóa trước đánh giá cuối.
- Thí nghiệm QLoRA Qwen 2B/4B và ba nhóm thí nghiệm của khóa luận.

## 3. Trạng thái: snapshot 02/09 và cập nhật 06/09/2026

Sau sửa lỗi F01–F05, hiện hành là Tree v1.1 (1.513 node), Graph v4.2 (1.664 entity,
2.574 relation), index 164 Điều; 313 tests/Ruff/mypy đạt. Paired Recall@5 vẫn là
0,7708/1,0000 trên 16 grounded development cases, không phải gold QA accuracy.
Graph còn 4 full isolate, 213 semantic isolate; không suy semantic quality từ
topology. Cần khóa và duyệt R2 cho bộ mới; lock v2/v4.1 bên dưới chỉ là lịch sử.

### 3.1 Snapshot lịch sử ngày 02/09 (không đại diện artifact hiện hành)

| Hạng mục | Kết quả hiện có | Bằng chứng chính |
|---|---|---|
| Phạm vi và thiết kế | Đã khóa đề tài, corpus, câu hỏi nghiên cứu và kiến trúc Adaptive Tree–Graph RAG | Intent, Specification và 18 ADR |
| Xử lý dữ liệu | 158/158 trang hoàn tất; không còn `FAILED` hoặc `PENDING_VLM` | Markdown, manifest và quality report |
| Legal Tree | 3 document, 1.513 node; không cycle, orphan hoặc isolate | `clean-tree.json` |
| Standard RAG | Dense + lexical + weighted RRF trên 164 Điều | Index và development pilot |
| Standard baseline | Recall@5 = 0,7708; MRR = 0,4885 | `standard-rag-development.json` |
| Entity Graph | Entity/relation do LLM trích xuất, qua deterministic validation và review gate | Extraction/review artifacts |
| Graph v4.1 | 1.664 entity, 2.577 relation; 0 dangling endpoint và 0 self-loop | `clean-graph-v4-1.json` |
| Chất lượng topology | Giant component 99,82%; 3 isolate được giữ có chủ đích | Quality/topology report và HTML visualization |
| Hierarchical RAG | Có graph traversal, entity resolution, Tree expansion, fusion và trace có giới hạn | `rag_engine` và tests |
| Hierarchical pilot | Recall@5 = 1,0000; MRR = 0,6406; không regression top-5 so với Graph v4 | Paired pilot và R2-v2 lock |
| Evaluation foundation | Có schema, leakage validator và development set 22 câu | `eval_harness` và development manifest |
| Chất lượng phần mềm | 297 test pass; Ruff và mypy pass | Quality gate ngày 02/09/2026 |

Theo snapshot backlog 02/09, **43/72 task đã hoàn thành**. Tỷ lệ này phản ánh số lượng
task, không đồng nghĩa chatbot end-to-end đã hoàn thành 60%, vì các phần workflow,
demo và thí nghiệm cuối vẫn nằm ở nửa sau của kế hoạch.

### 3.2 Phần đang chờ xác nhận

- Checkpoint R2-v2/v4.1 lịch sử ở `READY_FOR_USER_APPROVAL`; cần khóa và duyệt bộ
  Tree v1.1/Graph v4.2 hiện hành, không tự kế thừa phê duyệt.
- Cần giảng viên/người thực hiện xác nhận hướng đánh giá trước khi khóa benchmark.
- Framework mục 4/5 đã đồng bộ phạm vi/contract vào Specification v0.18.0 và tasks;
  metric implementation, gold labels, calibration và protocol lock vẫn chưa xong.

### 3.3 Phần chưa thực hiện

| Nhóm | Công việc còn lại |
|---|---|
| Benchmark | Soạn, kiểm nguồn, review và khóa khoảng 150 câu test-only |
| Adaptive workflow | Provider runtime, state, clarification, router, General LLM, answer generator, verifier và integration |
| QLoRA | Chuẩn bị SFT data; pilot và fine-tune Qwen 2B, 4B |
| API/web | Health, answer/source API, giao diện chat, citation/source panel và browser E2E |
| Đánh giá cuối | Metric harness, fixed evidence, thí nghiệm A/B/C và phân tích lỗi |
| Hoàn thiện | Reproduction guide, bảng/biểu đồ, kịch bản demo và diễn tập bảo vệ |

## 4. Nguyên tắc phân bổ tiến độ

1. Không tiếp tục chỉnh Graph sau khi R2 hiện hành được phê duyệt, trừ khi phát hiện lỗi
   dữ liệu nghiêm trọng có bằng chứng.
2. Benchmark phải được khóa trước khi chạy đánh giá cuối và không được dùng để
   tune retrieval, router, prompt hoặc model.
3. Workflow phải chạy ổn định bằng fake provider trước khi kiểm thử live API.
4. Chuẩn bị SFT/pilot ngay tháng 9; final run sau SFT lock, xen kẽ runtime/API/web.
5. Ưu tiên demo tối thiểu, khả năng tái lập và chất lượng citation hơn giao diện đẹp.
6. Viết báo cáo từ 07/09; code freeze 25/10, result freeze 01/11, bản đầy đủ 08/11,
   xin phản hồi 09–13/11, bản cuối 19/11. Đây là mốc nội bộ đề xuất.

## 5. Kế hoạch theo tuần

Ký hiệu trạng thái:

- **Hoàn thành:** đã có code/artifact và bằng chứng kiểm tra.
- **Đang thực hiện:** thuộc tuần hiện tại hoặc còn checkpoint cần xác nhận.
- **Dự kiến:** chưa bắt đầu tại ngày cập nhật.

| Tuần | Thời gian | Trạng thái | Công việc chính | Kết quả/điểm kiểm tra cuối tuần |
|---:|---|---|---|---|
| 1 | 20/07–26/07 | Hoàn thành | Khởi động repository; xác định bài toán chatbot quy chế đào tạo và mục tiêu demo khóa luận. | Có repository ban đầu và phạm vi vấn đề sơ bộ. |
| 2 | 27/07–02/08 | Hoàn thành | Khảo sát RAG, Hierarchical RAG/BookRAG và hướng so sánh model nhỏ; nhận diện rủi ro phạm vi quá rộng. | Chọn hướng Adaptive Legal Tree–Graph RAG thay vì knowledge graph pháp luật tổng quát. |
| 3 | 03/08–09/08 | Hoàn thành | Kiểm kê dữ liệu thô; thu hẹp corpus về quy chế đào tạo đại học. | Chọn đúng ba logical document 3079/2010, 5115/2014, 3626/2022. |
| 4 | 10/08–16/08 | Hoàn thành | Hoàn thiện tên đề tài, câu hỏi nghiên cứu, Specification, ADR và backlog; thiết kế pipeline PDF → Markdown → clean nodes → Tree/Graph. | Có thiết kế và kế hoạch kỹ thuật có checkpoint. |
| 5 | 17/08–23/08 | Hoàn thành | Chuyển PDF sang Markdown; sửa bảng/công thức; chuẩn hóa, phân đoạn văn bản pháp lý; Qwen audit và publish Clean Tree. | 158/158 trang hoàn tất; Clean Tree 1.513 node đạt quality gate. |
| 6 | 24/08–30/08 | Hoàn thành | Xây Standard RAG; LLM entity/relation extraction; review Graph; Graph traversal, Tree expansion, pilot và nhiều vòng cải thiện isolate/coverage. | Graph v4.1 đạt quality `PASS`; Hierarchical Recall@5 đạt 1,0000. |
| 7 | 31/08–06/09 | Hoàn thành kỹ thuật | Refactor, sửa F01–F05, xuất v4.2 và review kế hoạch. | 313 tests; chưa duyệt R2 cho bộ mới. |
| 8 | 07/09–13/09 | Đề xuất | Audit/khóa bộ mới, gold schema/protocol; provider/state; đề cương báo cáo. | T57–T59 có quyết định/gate, chưa tự mở benchmark. |
| 9 | 14/09–20/09 | Đề xuất | Scorer dev, direct batch, SFT data, generator; viết dữ liệu/phương pháp. | Bắt đầu benchmark chỉ sau R2; runtime không chờ B1. |
| 10 | 21/09–27/09 | Đề xuất | Review batch, Standard QA/verifier và pilot 2B/kiểm khả thi 4B; viết pipeline. | Vertical slice và compute pilot. |
| 11 | 28/09–04/10 | Đề xuất | Review/khóa 150 câu, clarification/router; viết benchmark/rubric. | B1 nếu đủ human review, không nâng silver thành gold. |
| 12 | 05/10–11/10 | Đề xuất | Workflow integration/API tối thiểu/final train xen kẽ; chương phương pháp. | A1 và bản nháp methods. |
| 13 | 12/10–18/10 | Đề xuất | Web/citation E2E, hai adapter, runtime harness/context; viết setup thí nghiệm. | P1/M1; bốn condition. |
| 14 | 19/10–25/10 | Đề xuất | Dry run dev, sửa lỗi; hoàn thiện chương 1–3. | Code/config freeze 25/10. |
| 15 | 26/10–01/11 | Đề xuất | Chạy A/B/C, audit/completeness; viết kết quả/phân tích lỗi. | Result freeze 01/11. |
| 16 | 02/11–08/11 | Đề xuất | Tái lập mẫu; ghép/kiểm báo cáo đầy đủ. | Bản đầy đủ để người thực hiện gửi giảng viên trước/hết 08/11. |
| 17 | 09/11–15/11 | Đề xuất | Nhận phản hồi 09–13/11, sửa báo cáo, demo fallback/diễn tập. | Bản gần cuối; lịch giảng viên cần xác nhận. |
| 18 | 16/11–20/11 | Đề xuất | Rà citation/format, kiểm gói bàn giao và nộp. | Chốt bản cuối 19/11, nộp 20/11. |

## 6. Các mốc nghiệm thu quan trọng

| Hạn nội bộ | Mốc | Điều kiện đạt |
|---|---|---|
| 13/09 | Audit/R2 hiện hành và protocol | Kiểm/khóa Tree v1.1, Graph v4.2, index/config; có phê duyệt rõ ràng |
| 27/09 | Vertical slice/SFT pilot | Standard QA có verifier; biết khả thi 2B/4B |
| 04/10 | Checkpoint B1 | Benchmark khoảng 150 câu được review, leakage check và khóa hash |
| 11/10 | Checkpoint A1 | Adaptive workflow chạy đủ năm hành vi bằng fake provider |
| 18/10 | Checkpoint M1/P1 | Hai QLoRA adapter có manifest; API/web demo chạy được |
| 25/10 | Code/config freeze | Dry run dev đạt; không dùng test để tune |
| 01/11 | Result freeze A/B/C | Có ba report và kiểm completeness/hash |
| 08/11 | Bản báo cáo đầy đủ | Có kết quả, phân tích lỗi, giới hạn, tài liệu tham khảo |
| 15/11 | Reproduction/defense rehearsal | Tái lập được và diễn tập đầy đủ ít nhất một lần |
| 19–20/11 | Chốt bản cuối và nộp | Báo cáo viết, sản phẩm, kết quả và demo fallback sẵn sàng |

## 7. Đầu ra dự kiến khi kết thúc

1. Clean Tree v1.1, Graph v4.2, mapping, redirect và quality reports có hash.
2. Standard RAG và Hierarchical RAG dùng chung Evidence contract.
3. Benchmark khoảng 150 câu có reference answer, gold evidence và manifest.
4. Adaptive workflow có route/clarification/verification trace máy đọc được.
5. API và web chat hiển thị answer, citation, nguồn, clarification và abstention.
6. Hai adapter QLoRA Qwen 2B/4B, lưu ngoài Git cùng checksum/run manifest.
7. Báo cáo ba thí nghiệm:
   - A: Standard RAG so với Hierarchical RAG;
   - B: `(2B, 4B) × (Base, SFT)` trên fixed evidence;
   - C: Semantic/retrieval/answer của S3 và verifier challenge, chỉ Tầng 2/3.
8. Phân tích lỗi, giới hạn nghiên cứu, reproduction guide và kịch bản bảo vệ.

## 8. Rủi ro và phương án kiểm soát

| Rủi ro | Mức ảnh hưởng | Phương án kiểm soát |
|---|---|---|
| Review 150 câu benchmark tốn nhiều thời gian | Cao | Chia ba batch theo tuần; LLM chỉ hỗ trợ soạn, mọi gold evidence phải đối chiếu nguồn canonical |
| Adaptive workflow/provider không ổn định | Cao | Fake provider và typed schema trước; live API chỉ là smoke test có opt-in |
| QLoRA 2B/4B vượt compute hoặc lỗi giữa chừng | Cao | Pilot tháng 9; kiểm khả thi cả 4B; checkpoint/resume; chỉ một cấu hình final/model |
| Dùng benchmark để vô tình tune hệ thống | Cao | Khóa R2 bộ hiện hành trước benchmark; manifest/hash; benchmark test-only |
| Citation đúng ID nhưng không hỗ trợ kết luận | Cao | Deterministic validity kết hợp semantic verifier và human audit mẫu |
| API/web chiếm quá nhiều thời gian | Trung bình | Làm giao diện tối giản; ưu tiên non-streaming answer; giảm polish/animation trước khi giảm chất lượng evidence |
| Provider lỗi ngày demo | Cao | Có fake/offline scenario, timeout rõ ràng và kịch bản video/screenshot dự phòng |
| Phát sinh ý tưởng sửa Graph hoặc mở rộng corpus | Cao | Đóng băng bộ hiện hành và ba document sau R2; đưa mở rộng sang phần hướng phát triển |
| Không đủ thời gian viết và diễn tập | Cao | Viết hàng tuần; code freeze 25/10, bản đầy đủ 08/11; xác nhận lịch phản hồi giảng viên |

## 9. Phạm vi ưu tiên nếu tiến độ chậm

### Bắt buộc giữ

- Ba-document clean corpus, Tree, Graph và provenance.
- Standard và Hierarchical RAG.
- Clarification, Router, General LLM, grounded answer và citation verifier.
- Benchmark khóa, ba thí nghiệm A/B/C và QLoRA đủ 2B/4B.
- API/web tối thiểu để demo và reproduction guide.

### Có thể đơn giản hóa

- Bỏ UI nâng cao, animation và lịch sử hội thoại dài hạn.
- SSE streaming có thể chuyển thành mục phụ nếu non-streaming API đã đủ demo.
- Chỉ chạy một cấu hình QLoRA final cho mỗi kích thước, không tìm kiếm nhiều bộ
  hyperparameter.
- Giữ graph traversal một hop mặc định; không thêm Neo4j hoặc ontology mới.
- Không mở rộng corpus hoặc thêm model ngoài hai kích thước đã khóa.

## 10. Nội dung cần xin ý kiến giảng viên

1. Có chấp thuận khóa Tree–Graph/Retrieval bộ hiện hành để bắt đầu benchmark
   test-only hay không?
2. Phân bố 150 câu, nhãn semantic và bộ verifier challenge riêng có đủ cho hai
   tầng đánh giá đã chốt không; ngân sách review và calibration có khả thi không?
3. Có cần một người thứ hai review mẫu benchmark hoặc output cuối để giảm thiên lệch
   của tác giả không?
4. Mức độ giao diện demo tối thiểu nào được kỳ vọng: non-streaming có đủ hay bắt buộc
   phải có streaming?
5. Khi trình bày QLoRA, các bảng Base/SFT trên fixed evidence có đủ để tách ảnh hưởng
   của model khỏi retrieval không?

## 11. Tiêu chí hoàn thành ngày 20/11/2026

Dự án được xem là hoàn thành khi đồng thời đạt các điều kiện sau:

- Luồng hỏi → route → retrieval → answer → citation/verification chạy end-to-end.
- General LLM không sử dụng corpus và không sinh citation ĐHQGHN.
- Câu trong phạm vi thiếu evidence phải abstain, không chuyển sang kiến thức chung.
- Benchmark, config, model run và report đều có version/hash và không bị leakage.
- Ba thí nghiệm có kết quả, kể cả khi kết quả âm, cùng phân tích lỗi trung thực.
- Qwen 2B/4B Base/SFT được so sánh bằng cùng fixed evidence context.
- Báo cáo viết đã được rà soát, xử lý phản hồi và hoàn tất đúng quy cách nộp.
- Demo chạy được trên trình duyệt và có phương án dự phòng khi live provider lỗi.
- Toàn bộ test/lint/type/build/E2E liên quan đạt; không commit secret hoặc model
  checkpoint lớn.
