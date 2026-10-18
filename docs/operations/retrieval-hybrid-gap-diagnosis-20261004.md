# Chẩn đoán chênh lệch Hybrid-only, BookRAG-only và Adaptive — 04/10/2026

## Kết luận và đính chính

BookRAG-only thấp hơn Hybrid-only ở Recall@5/MRR@5, nhưng **không thấp hơn ở
độ phủ toàn context**. Adaptive thấp hơn ở cả ba metric khi đối chiếu cùng chính
sách coverage của T82. Có ba vấn đề độc lập: phép chấm chưa đồng nhất, thứ tự/độ
hạt của BookRAG làm top-5 khó so sánh, và các lỗi clarification/selection thật.

Báo cáo T83 trước đây chưa nhận ra hai khác biệt: wrapper coverage mới dùng
substring toàn khoản, và hai retriever không tính ngân sách 36.000 byte giống
nhau. Vì vậy không nên so trực tiếp finalContextRecall T83 với bảng T82 hoặc gọi
hai ngân sách đó là cùng ngân sách text. Đây là đính chính cách diễn giải kết
quả; chưa sửa scorer hoặc retrieval production.

| Phương pháp, cùng 181 câu | Recall@5 | MRR@5 | finalContextRecall theo coverage T82 |
| --- | ---: | ---: | ---: |
| Hybrid-only T82 | 86,56% | 81,55% | 94,77% |
| BookRAG-only T83 | 58,53% | 30,73% | **95,10%** |
| Adaptive qua clarification/router T83 | 74,99% | 65,94% | 93,67% |

93,67% là **chấm lại offline các context đã lưu**, không phải kết quả retrieval
mới hoặc cải tiến runtime. BookRAG không đổi; Adaptive tăng từ snapshot 92,84%
do hai false negatives `pilot-011` và `pilot-153` ở coverage. 168/181 BookRAG và
166/181 Adaptive phủ đủ mọi group theo chính sách đối chiếu này.

Bảng vẫn có hạn chế độ hạt top-5; cần metric có contract/version rõ và kiểm
fragment trước khi coi đây là benchmark cuối. Tập hiện là
`CANDIDATE_UNREVIEWED`, không phải legal/answer accuracy đã được con người duyệt.

## 1. Coverage đã thay đổi dù cùng tên protocol

[Scorer gốc](../../packages/eval_harness/src/edu_law_eval/retrieval_scoring.py)
dùng excerpt visibility cho top-5, nhưng finalContextRecall dùng `coveredNodeIds`
của toàn context. T82 cấp coverage của article aggregate. T83 thêm
[`visible_context`](../../packages/eval_harness/src/edu_law_eval/retrieval_comparison.py)
lọc cả coverage toàn context bằng điều kiện: toàn excerpt của node con phải là
một substring liên tục trong text node cha.

Điều kiện này sai với một số khoản có `sourceFragments`: đoạn mở đầu của khoản,
các điểm a/b/c, rồi đoạn cuối khoản được xếp theo thứ tự nguồn trong toàn điều.
Excerpt riêng của khoản ghép đoạn đầu/cuối; nó không liên tục trong toàn điều,
mặc dù **mọi source fragment của khoản đều hiện diện**. Audit đã kiểm từng
fragment của tất cả các node gây thay đổi điểm dưới đây, không chỉ tin coverage ID.

| Case Hybrid-only | Coverage T82 | Wrapper substring T83 |
| --- | ---: | ---: |
| pilot-011 | 1 | 0,5 |
| pilot-037 | 1 | 0 |
| pilot-153 | 1 | 0 |
| pilot-154 | 1 | 0 |
| pilot-179 | 1 | 0,333333 |

Tái dựng context T82 từ source resolver đã khóa: tổng UTF-8 text bytes khớp
181/181. Áp wrapper T83 cho Hybrid, finalContextRecall giảm từ 94,7744% xuống
92,4724% **mà không thay bằng chứng**. Áp coverage T82 cho saved context T83,
Adaptive là 93,6694%; Recall@5/MRR@5 của cả 362 records không đổi.

Để minh bạch, bảng theo wrapper substring nguyên trạng là Hybrid 92,4724%,
BookRAG 95,0967%, Adaptive 92,8407%. Không dùng bảng này để tuyên bố Adaptive
thắng Hybrid ở độ phủ: kiểm fragment đã xác nhận false negatives của wrapper.
Giữ `report.json`/`cases.jsonl` gốc; kết quả đối chiếu nằm trong artifact audit riêng.

## 2. Top-5 đang đếm các đơn vị khác nhau và theo thứ tự đóng gói

Hybrid chọn các **toàn điều**, chứa cả khoản/điểm và coverage tương ứng. Một slot
có thể phủ nhiều group. BookRAG xuất ARTICLE/CLAUSE/POINT riêng; một slot thường
phủ ít nội dung hơn. Trung bình BookRAG có 36,36 selected units/câu, nhưng
Recall@5/MRR@5 chỉ nhìn năm unit đầu.

[`CoverageAwareSelector`](../../packages/rag_engine/src/edu_law_rag/retrieval/bookrag/selection.py)
ưu tiên family đại diện từng document, thêm ancestor liên quan trước, rồi root
và các member theo thứ tự family. [`evidence_for_result`](../../packages/rag_engine/src/edu_law_rag/retrieval/bookrag/retriever.py)
giữ thứ tự `context`, mặc dù có tính `score` từ `rankedNodeIds`; không sắp lại
evidence theo score. Đây là thứ tự chuẩn bị context, chưa phải thứ tự top-5
anchor có relevance cao nhất.

169/181 BookRAG contexts bắt đầu bằng ARTICLE. Trong 905 vị trí top-5 có 240
ARTICLE, 271 CLAUSE và 394 POINT. ARTICLE không mặc nhiên vô ích, nhưng có thể
đứng trước bằng chứng trực tiếp nằm ở khoản/điểm. Vì vậy MRR thấp không đồng
nghĩa toàn context thiếu bằng chứng: BookRAG finalContextRecall vẫn 95,10%.

Đây vừa là hạn chế phép so sánh top-5 giữa hai biểu diễn, vừa là vấn đề đưa
bằng chứng trực tiếp lên đầu. Không chỉ đổi metric để che lỗi xếp hạng.

## 3. Adaptive mất coverage chủ yếu vì clarification chặn nhầm

112 câu Adaptive chọn Hybrid có **cùng ordered node IDs và toàn text** với
Hybrid-only. Chênh lệch nằm ở 64 câu chọn BookRAG và 5 câu dừng ở clarification.
Phân rã paired theo cùng câu, delta tính bằng điểm phần trăm macro trên 181:

| Nhóm Adaptive | N | Delta Recall@5 | Delta MRR@5 | Delta finalContextRecall theo coverage T82 |
| --- | ---: | ---: | ---: | ---: |
| Hybrid | 112 | 0 | 0 | 0 |
| BookRAG | 64 | −8,8030 | −13,3978 | **+1,6575** |
| Clarification | 5 | −2,7624 | −2,2099 | **−2,7624** |
| Toàn Adaptive so với Hybrid-only | 181 | −11,5654 | −15,6077 | −1,1050 |

Với toàn context, các lựa chọn BookRAG có lợi ròng; clarification làm mất lợi
đó. Không thể quy cả chênh lệch cho router chọn sai nhánh.

| Case bị chặn | Câu hỏi/tình huống | Slot bị yêu cầu thêm |
| --- | --- | --- |
| pilot-016 | Rút một môn ở tuần 5, hỏi cách xử lý môn/học phí theo bản 2010 | SUBJECT |
| pilot-132 | So sánh khối lượng chương trình chuẩn kỹ sư 2014/2022 | PROGRAM |
| pilot-146 | Điều kiện/mốc xét tốt nghiệp chương trình thứ hai 2014/2022 | PROGRAM |
| pilot-184 | Chỉ xét điều kiện năm học để chuyển về VNU, đã nêu năm thứ nhất | SUBJECT/PROGRAM/COHORT/ADMISSION_YEAR/PERIOD |
| pilot-186 | Chỉ xét nhánh GPA + đầu vào tại điểm c khoản 1 Điều 26 bản 2022 | PROGRAM/COHORT/ADMISSION_YEAR/PERIOD |

Hybrid-only phủ đủ group ở cả năm câu. Các câu hỏi này có thể tra cứu quy định
hoặc xét riêng điều kiện đã nêu; không cần toàn bộ hồ sơ để bắt đầu retrieval.

Nguyên nhân trong code: [`question_scope.py`](../../packages/rag_engine/src/edu_law_rag/workflow/question_scope.py)
nhận biết rule lookup bằng regex hẹp (`rút học phần`, không có `rút một môn`;
không có `khối lượng chương trình`/`chuyển cơ sở`).
[`ClarificationAgent`](../../packages/rag_engine/src/edu_law_rag/workflow/clarification.py)
chỉ bypass nếu regulatory lookup và không program-sensitive. Cụm `chương trình
thứ hai` bật program-sensitive ngay cả khi hỏi quy định chung. Override sau LLM
không cho PROGRAM trong trường hợp đó; SUBJECT luôn ngoài các slot có thể
bypass. Schema kiểm dữ kiện đã có và slot hợp lệ, nhưng chưa đủ kiểm slot có
thật sự cần cho phạm vi câu hỏi, đặc biệt câu hỏi “riêng điều kiện...”.

## 4. BookRAG có lỗi chọn/đóng gói thật, ngoài vấn đề metric

Trong 13 BookRAG-only cases chưa phủ đủ có 28 unmet requirement groups:

| Vị trí của group còn thiếu | N |
| --- | ---: |
| Có đủ node trong candidate union, family ngoài top-24 | 5 |
| Có đủ node trong candidate union, family trong top-24, chưa chọn đủ | 20 |
| Không có đủ node trong candidate union | 3 |

25/28 groups đã được tìm tới trong candidate union. Điều này khoanh vùng phần
lớn miss sau bước tìm ứng viên, nhưng không chứng minh dense/graph ranking đã
tốt: năm group vẫn nằm dưới cutoff family. `candidateIds` gồm member của mọi
merged family; selector chỉ nhận tối đa 24 family theo
[`operators.py`](../../packages/rag_engine/src/edu_law_rag/retrieval/bookrag/operators.py).

Selector không mở toàn family trừ profile `exhaustive_family`; thông thường giữ
root/anchors và tối đa bốn POINT có BM25 dương. Khi không đủ byte budget, có thể
rút còn anchors hoặc defer. Giữ một family từ mỗi document không bảo đảm đủ
từng vế hỏi/điều kiện/ngoại lệ. Ví dụ `pilot-012` về phạm vi khóa áp dụng và
`pilot-064` về công bố kế hoạch/thời khóa biểu: BookRAG coverage 0, Hybrid 1.

**Ngân sách bất đối xứng:**

- [`select_hybrid_context`](../../packages/rag_engine/src/edu_law_rag/workflow/hybrid_context.py)
  chỉ cộng UTF-8 **text** đến 36.000 byte.
- BookRAG `_encoded_size` cộng JSON chứa **nodeId, path, text, provenance** của
  từng batch family. Context JSON tái dựng của 181 câu trung bình 35.636,30 byte,
  gồm 9.571,72 byte text và 26.064,59 byte metadata/cú pháp JSON, khoảng 73,1%.
  Selector cộng từng batch nên còn có overhead ngoặc/phân cách giữa các batch;
  con số tái dựng không thay `contextBytes` nội bộ.

Vì vậy cùng config 36.000 không đồng nghĩa cùng dung lượng nội dung pháp lý.
Đây là điểm nghẽn có thể làm mất khoản/điểm cần thiết. Tỷ lệ trên là accounting
của selected JSON, **không phải tỷ lệ token metadata trong generator prompt**.
T83 chưa lưu raw planner và selectionTrace theo case; chưa thể tách chính xác
20 groups còn lại do top-4 POINT, budget hay các tương tác profile.

## 5. Router fallback và escalation còn hạn chế quan sát/khôi phục

Trong 64 lựa chọn BookRAG, 46 có reason MULTI_PROVISION và 18 có reason
LOW_CONFIDENCE_FALLBACK. [`routing.py`](../../packages/rag_engine/src/edu_law_rag/workflow/routing.py)
có thể tạo fallback do output không hợp lệ, confidence thấp hoặc reason/route
không tương thích. Trace đã lưu chỉ có quyết định sau fallback; không đủ căn cứ
để nói cả 18 đều do model confidence thấp hoặc đổ nguyên nhân cho Qwen 4B.

Trong bốn BookRAG-route cases có coverage thấp hơn Hybrid counterfactual,
`pilot-031`, `pilot-074`, `pilot-149` là fallback; `pilot-012` là MULTI_PROVISION.
Không có route labels đã duyệt nên không báo “router accuracy”.

Escalation hiện xét thiếu candidates/evidence hoặc thiếu document coverage,
chưa xét đủ từng vế/provision. Không có lượt escalation nào trong run và không
có cơ chế BookRAG → Hybrid phục hồi theo facet coverage. Nhiều units/đủ ba
document không có nghĩa đủ bằng chứng. Ví dụ `pilot-060` chọn Hybrid có đủ
document nhưng vẫn thiếu group, không escalation.

## Hướng khắc phục theo thứ tự

1. Chốt scorer fragment-aware, version cả coverage profile và định nghĩa ranking
   unit. Test khoản có mở đầu/kết thúc xen các điểm và context bị cắt thật; áp
   cùng scorer cho mọi baseline. Chấm lại saved contexts trước khi tốn GPU.
2. Tách tra cứu quy định, đánh giá một điều kiện và áp dụng toàn hồ sơ trong
   clarification. Chỉ hỏi dữ kiện ảnh hưởng trực tiếp vế đang hỏi; test cả câu
   vẫn phải clarification, không bỏ gate toàn hệ thống.
3. Tách thứ tự relevance của anchor/family khỏi thứ tự trình bày cây. Đặt ngân
   sách có cùng ý nghĩa giữa hai retriever; giữ provenance riêng cho citation,
   giữ nhóm điều kiện/ngoại lệ cần thiết khi packing. Audit cutoff/top-4 và
   selectionTrace trước khi tăng budget hoặc thay model.
4. Lưu plan, nguyên nhân fallback, family ranks và selected/partial/deferred
   trace; đánh giá đủ từng facet bằng tín hiệu runtime. Giữ router và hai
   nhánh, không ép theo gold hoặc tự ghép context để lấy điểm tốt nhất.
5. Sau sửa, chạy ba biến thể trên cùng contract; dùng development cases để
   debug và tập held-out đã review để kết luận so với baseline. Retrieval và
   answer/citation quality phải đo riêng.

Các mục trên là đề xuất sau chẩn đoán, **chưa triển khai**. Không thay model,
corpus, index, QLoRA/ACD hoặc policy production trong lượt phân tích này. Không
có provider errors/OOM trong T83; prompt retrieval lớn nhất 380/1.166 tokens.
262K context/VRAM không giải thích chênh lệch đo được; giới hạn 36KB/cutoff và
logic gate/packing mới là các giới hạn thấy trong code và artifact.

## Bằng chứng và verification offline

[Audit JSON](../../tmp/t83/retrieval-bookrag-adaptive-20261004/hybrid-diagnosis.json),
[script tái lập chẩn đoán](../../tmp/t83/compare_hybrid_diagnosis.py),
[T82 input](../../tmp/t82/retrieval-paired.json),
[T83 per-case](../../tmp/t83/retrieval-bookrag-adaptive-20261004/cases.jsonl),
[manifest](../../tmp/t83/retrieval-bookrag-adaptive-20261004/manifest.json).
Artifact sinh tự động trong tmp, không commit; artifact gốc giữ nguyên.

```powershell
$env:PYTHONUTF8='1'
uv run --locked --offline python tmp/t83/compare_hybrid_diagnosis.py
```

PASS: SHA-256 benchmark khớp; 181 context Hybrid khớp text bytes; 112 Hybrid
contexts của Adaptive khớp cả thứ tự node và nguyên text; 362 records chấm lại;
Recall@5/MRR@5 giữ nguyên; từng source fragment của các khoản gây false negative
hiện diện; mọi selected BookRAG JSON tái dựng ≤36.000 byte. Phân tích không gọi
LLM/network hoặc khởi động Modal, không phát sinh lượt GPU mới.
