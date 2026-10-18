# Hướng tiếp theo: Adaptive, BookRAG-only và ACD

Ngày 05/10/2026. **PROPOSAL_ONLY** theo yêu cầu phân tích của người dùng.
Không đổi runtime/ADR/Specification, không gọi Modal hoặc triển khai ACD/QLoRA.

## Khuyến nghị

Giữ Adaptive trong một vòng thử nghiệm có giới hạn để sửa đúng clarification
và kiểm tra giá trị thật của router. Dùng BookRAG-only làm đối chứng chính về
coverage và ứng viên kiến trúc đơn giản hơn. Không cam kết Adaptive phải thắng;
nếu không có lợi ích chất lượng/chi phí sau đánh giá công bằng, chuyển BookRAG
là một quyết định hợp lý. ACD là thí nghiệm generation riêng cho cả hai hướng.

## Bằng chứng hiện có

| Dataset / final-context recall | Hybrid-only | BookRAG-only | Adaptive |
| --- | ---: | ---: | ---: |
| Pilot 181, T84 | 94,77% | 98,73% | 97,91% |
| Scenario 50 v6, T85 | 98,00% | 98,67% | 64,67% |

[T84](evidence-first-adaptive-improvement-20261004.md),
[T85](scenario-50-retrieval-20261005.md). Đây là candidate/development retrieval,
không phải answer accuracy, reviewed held-out hoặc matched Graph comparison.

Đối chiếu lại saved cases trong lần phân tích này:

- T85: 17 câu Adaptive bị clarification hỏi PROGRAM. Trên **cùng 33 câu READY**,
  Adaptive và Book-only có final recall bằng nhau ở từng câu; trung bình cùng
  subset là 97,9798%. Không dùng số conditional này thay điểm toàn hệ thống.
  Chênh 34 điểm phần trăm Adaptive–Book nằm hoàn toàn ở 17 trường hợp bị chặn.
- Đây không phải phép đo nhân quả của một phiên bản đã sửa clarification.
  Không được cộng kết quả Book vào các câu bị chặn rồi báo đó là Adaptive mới.
- T84 không có clarification cuối: Book tốt hơn Adaptive ở pilot-060/072/139/143;
  Adaptive tốt hơn Book ở pilot-021. Cả năm câu Adaptive chọn Hybrid.
  Vì vậy router có lựa chọn hữu ích nhưng cũng có lựa chọn làm mất căn cứ.
- Book đứng đầu final coverage nhưng không đứng đầu mọi metric. T85 Hybrid
  MRR@5=0,9340, Book=0,8807; median latency quan sát khoảng 0,205 s/10,068 s.
  Run có thứ tự/cache/cold-start khác nhau, chưa là load test độc lập.
- Book vẫn thiếu ở pilot-244: family cần thiết xếp 37 ngoài cutoff 24 dù còn
  budget. Chuyển tất cả câu sang Book không tự giải quyết lỗi này.

## Hai lựa chọn kiến trúc

| Lựa chọn | Lợi ích kỳ vọng | Điều phải xác nhận |
| --- | --- | --- |
| BookRAG làm retriever duy nhất | Bỏ quyết định Hybrid/Book, giảm số tầng và một nguồn sai; coverage tốt trên hai bộ đã đo | Answer/citation chất lượng, độ trễ/cost thực tế, refusal ngoài phạm vi và clarification cần thiết; vẫn phải sửa selection |
| Adaptive được sửa gate và selection | Hybrid có thể tiết kiệm chi phí/latency cho tra cứu trực tiếp; Book phục vụ nhu cầu căn cứ phức tạp | Router có tạo lợi ích thực sau khi giữ các guard công bằng hay chỉ thêm overhead/lỗi |

Nếu chuyển Book-only production, **không bê nguyên ablation T85 thành chatbot**:
ablation đã bỏ clarification/router và chỉ gồm grounded cases. Chatbot vẫn cần
guard phạm vi ba quy chế/GENERAL refusal, provenance/citation/verifier, trả có
điều kiện hoặc hỏi dữ kiện thực sự cần. Chi phí production vì vậy không tự bằng
50 planner calls của phép đo retrieval-only.

Bỏ router Hybrid/Book thay đổi ranh giới đề tài hiện khóa theo intent/ADR-0053.
Nếu chọn hướng đó sau thực nghiệm, cập nhật intent/Specification/ADR và mô tả
đề tài trước triển khai. Adaptive Contrastive Decoding thích ứng ở **decoder**;
nó không tự duy trì đóng góp thích ứng ở **retrieval routing** của kiến trúc cũ.
Giữ nhánh QLoRA Qwen 2B/4B theo ADR-0020; ACD không thay thế thí nghiệm đó.

## Vòng cải tiến được đề xuất

### A. Tách gate khỏi router để chẩn đoán

Thêm ablation question → scope → LLM router → retriever → final context, bỏ
clarification trong diagnostic. Đối chứng với Book-only và Hybrid-only cùng
budget/scorer. Đây là ablation, không thay điểm Adaptive production. Router
GENERAL sai ở grounded case vẫn tính mất retrieval, không loại khỏi mẫu.

Dùng hai bộ đã xem làm development. Lưu riêng route errors, clarification,
candidate misses, cutoff/packing misses và service errors. Không dùng case ID,
referenceAnswer hoặc gold evidence để quyết định query/route/selection.

### B. Sửa clarification theo bằng chứng

Hướng nghiên cứu: quyết định hỏi lại phải chỉ ra dữ kiện nào thay đổi kết luận
đang được hỏi và điều khoản nào cần dữ kiện đó. Cho phép truy xuất trước khi
chốt câu hỏi làm rõ; nếu thiếu cohort có thể tìm nhiều bản rồi trả điều kiện áp
dụng. Khi thật sự thiếu dữ kiện để kết luận cá nhân thì vẫn hỏi/abstain.

Thử nghiệm slot extraction từ question; tránh hỏi lại chương trình đã nêu hoặc
đòi toàn hồ sơ cho câu chỉ kiểm một điều kiện. Regex chỉ là tín hiệu phụ, không
tự có quyền quyết định intent phủ định/hỗn hợp. Test minimal pairs, paraphrase,
ngoài phạm vi, dữ kiện thật sự thiếu, mâu thuẫn và câu có nhiều ý.

Đây là thay đổi cần thiết kế contract/ADR và regression tests trước code.
Không chỉ tăng danh sách từ khóa cho đúng 17 câu T85.

### C. Sửa chọn căn cứ ở cả hai retriever

Xét độ phủ từng nhu cầu bằng chứng và ngân sách còn lại, thay vì chỉ cắt toàn
candidate union ở một số family cố định. Thử selection bảo toàn đa dạng subquery,
nhóm khoản/điểm nguyên vẹn, ưu tiên direct proof và cho phép xét candidate phía
sau khi còn budget. Giới hạn số vòng, call/token và text budget vẫn phải rõ.

Không tăng K đồng loạt hoặc nhét hết nguồn chỉ để tăng recall: context thêm có
thể gây nhiễu. Đo cả coverage, context relevance/noise và downstream answer.
Một gate coverage theo facet vẫn là giả thuyết chưa triển khai; không coi entropy
hay confidence của LLM là bằng chứng đầy đủ về pháp lý.

### D. Đánh giá trước quyết định kiến trúc

Đối chứng production có guard tương đương: Hybrid, Book và Adaptive đã sửa,
cùng model/revision/prompt/decoding/schema/verifier, corpus/index và budget.
Chấm answer correctness, citation support, scope/cohort, ngoại lệ, tính toán,
clarification cần/không cần và từ chối ngoài phạm vi. Báo latency/token và lỗi
riêng; human review được ghi khác automated judgment.

Thiết kế ngưỡng chất lượng và chi phí chấp nhận trước khi nhìn kết quả cuối;
không đặt thành công là phải thắng đúng một con số trên pilot. Nếu Adaptive
không có lợi ích rõ về chất lượng hoặc chi phí, ưu tiên kiến trúc đơn giản hơn.
Vòng sửa này kết thúc bằng quyết định go/no-go, không kéo dài để ép thắng.

Hai bộ đã xem đều không còn độc lập nếu dùng kết quả chọn phương án sửa.
Khóa code/prompt/config/metric, dùng tập mới được duyệt với question-family
separation cho đánh giá cuối. Chia lại câu đã xem không khôi phục held-out.

## ACD: thí nghiệm tách riêng

ACD phối hợp dự đoán có/không context theo entropy tại từng token; paper giới
hạn ở base models/short-form QA và ghi chi phí inference cao hơn greedy.
[Paper, Methodology và Limitations](https://aclanthology.org/2024.findings-emnlp.136.pdf).

Đề xuất của tôi: kiểm tra riêng trên Qwen3.5-4B với context được đóng băng.
Không suy từ entropy thấp thành nguồn đúng; mô hình có thể tự tin với quy định
khác phiên bản. Nếu viện dẫn không đủ nguồn thì verifier vẫn phải fail/abstain.
ACD không tạo lại căn cứ bị retrieval bỏ sót và không sửa gate clarification.

Backend hiện tại chỉ chuyển completion request sang vLLM; contract không có
ACD. Cần một backend nghiên cứu kiểm soát logits từng bước. Code tác giả dùng
generation wrapper riêng, nên không coi đây là một flag API sẵn có.
[Implementation](https://github.com/younanna/ACD/blob/main/generation/gen_wrapper.py).

Port phải kiểm chứng tokenizer/template/EOS, prefix chung giữa hai luồng,
numerical entropy, schema/citation constraints, cache và FP8 trên Qwen. Dùng
cùng model weights khi có thể; không suy rằng ACD bắt buộc hai bản weights.
Đo VRAM/latency trên L4, không suy single-stream 262K fit thành ACD 262K fit.

Thử từ context retrieval thực tế, không coi 262K là mục tiêu phải dùng hết.
Các biến thể noise là artifact nghiên cứu tách riêng: đoạn không liên quan,
đoạn gần chủ đề của phiên bản khác, context thiếu bằng chứng; nguồn canonical
bất biến không sửa. Thiếu căn cứ phải được ghi riêng với nhiễu khi vẫn đủ căn cứ.

| Retrieval/context cố định | Greedy hiện hành | ACD nghiên cứu |
| --- | --- | --- |
| BookRAG | B0 | B1 |
| Adaptive sau sửa | A0 | A1 |

So B0–B1/A0–A1 để đo decoder; so B0–A0 và B1–A1 để đo retrieval/workflow với
cùng decoder. Nếu gọi là ablation retrieval thuần thì dùng cùng evidence cho
so decoder và tách gate; nếu chạy workflow đầy đủ thì báo đó là so hệ thống.
Không so Book+ACD với Hybrid/Adaptive greedy rồi quy toàn bộ lợi ích cho Book.
Giữ Hybrid+greedy làm baseline và thêm Hybrid+ACD nếu kết luận liên quan ACD
so với Hybrid. QLoRA giữ thí nghiệm riêng, không trộn đồng thời ba thay đổi.

## Thứ tự ưu tiên

1. Gate clarification và ablation router-only để xác định lợi ích router.
2. Selection/cutoff/facet coverage của Book và Hybrid.
3. Full answer/citation comparison với greedy hiện hành và guard tương đương.
4. Pilot ACD trên fixed evidence và L4, rồi quyết định có mở rộng hay không.
5. Đánh giá độc lập cuối và chốt kiến trúc theo kết quả, không theo mong muốn.

Đây là hướng đề xuất, chưa có implementation hoặc kết quả ACD.
