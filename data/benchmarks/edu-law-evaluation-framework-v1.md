# Khung đánh giá Edu-Law Chatbot — phạm vi Tầng 2/3, cập nhật 07/09/2026

> Người thực hiện đã chọn **chỉ mục 4 và mục 5** làm phạm vi đánh giá nghiên cứu
> (ADR-0021). Mục 3 và 6 được giữ làm tham khảo lịch sử, không phải metric/task
> bắt buộc. Các mục protocol, calibration, aggregation bên dưới chỉ hỗ trợ Tầng 2/3.
> Contract chi tiết là kế hoạch triển khai; scorer T50A/T50C trên development đã
> có nhưng T59/T59A vẫn phải khóa config/nhãn/judge và chưa có kết quả benchmark
> cuối. QLoRA giữ 2B/4B theo ADR-0020.

## 1. Mục tiêu

Khung đánh giá phải trả lời đồng thời hai câu hỏi:

1. Hệ thống phân tích đúng câu hỏi và truy xuất đủ căn cứ hay không?
2. Câu trả lời có citation, lập luận và kết luận đúng; verifier có phát hiện và
   xử lý được answer lỗi hay không?

Phương án được chọn là khung lai:

- metric truyền thống cho các output có gold label hoặc điều kiện đúng/sai rõ ràng;
- LLM-as-a-Judge theo rubric nhị phân cho câu trả lời pháp lý tự nhiên;
- thí nghiệm paired để nối chất lượng retrieval với answer; ablation chỉ tùy chọn.

Khung gốc có bốn tầng; **phạm vi hiện hành có 2 tầng, 4 khâu**:

| Tầng | Số khâu | Mục tiêu |
|---|---:|---|
| 2. Hiểu câu hỏi và retrieval | 2 | Chứng minh hệ thống hiểu câu hỏi và lấy đúng căn cứ |
| 3. Sinh và kiểm tra câu trả lời | 2 | Chứng minh answer đúng, có lập luận và citation |

Không thêm điểm tổng toàn workflow. Bỏ metric Tầng 1/4 không có nghĩa bỏ kiểm
nguồn, quality gate, verifier, General/Clarification/Abstention hoặc browser E2E.

## 2. Nguyên tắc đánh giá

### 2.1 Tách metric theo trách nhiệm module

- Không dùng một Accuracy chung cho mọi module.
- Classification dùng Accuracy/Macro-F1.
- Slot extraction dùng Precision/Recall/F1 trên schema đóng; không đánh giá NER
  hoặc relation extraction ở Tầng 1 trong phạm vi hiện hành.
- Retrieval dùng Recall@k làm metric chính.
- Câu trả lời tự nhiên dùng LLM-as-a-Judge với reference answer và gold evidence.

### 2.2 Không suy luận chất lượng end-to-end từ quality gate

Tree không có cycle hoặc Graph không có dangling endpoint chỉ chứng minh artifact
không hỏng về cấu trúc. Muốn kết luận Tree/Graph giúp chatbot, phải quan sát được
chuỗi tác động:

```text
Artifact qua gate kỹ thuật (không phải metric nghiên cứu)
        → Recall@5/chất lượng evidence
        → Citation/Reasoning/Conclusion của answer
```

### 2.3 Giữ test set chỉ để đánh giá

- Development set được dùng để hoàn thiện rubric, prompt judge và implementation.
- Benchmark chỉ được biên soạn sau khi R2 bộ hiện hành được người thực hiện duyệt;
  lock v2/v4.1 lịch sử không chứng nhận Tree v1.1/Graph v4.2 sau sửa lỗi.
- Sau khi benchmark được review và khóa hash, không thay retrieval, prompt, rubric
  hoặc judge dựa trên output benchmark.

### 2.4 Không dùng một điểm tổng che lỗi quan trọng

Ba điểm Citation, Reasoning và Conclusion phải được báo riêng. `Strict Answer
Success` chỉ là phép AND dẫn xuất, không phải tổng có trọng số.

## 3. Tầng 1 — Ngoài phạm vi đánh giá, giữ tham khảo lịch sử

**Không triển khai metric hoặc bộ gold riêng trong mục này theo ADR-0021.** Các
công thức dưới đây là phương án cũ, không xuất hiện trong bảng kết quả bắt buộc.
Chỉ giữ quality gate kỹ thuật hiện có và kiểm nguồn cho gold QA/lỗi đã biết;
không suy các accuracy/F1 dưới đây từ topology, hash hoặc LLM review.

### 3.1 Khâu 1 — Clean data

#### Mục tiêu

Chứng minh dữ liệu trích xuất từ PDF đầy đủ, bảo toàn nội dung pháp lý và ánh xạ
được về nguồn canonical.

#### Gold data

Mẫu kiểm tra được phân tầng theo:

- ba logical document;
- trang PDF text, support text và VLM;
- trang có Điều/Khoản/Điểm, bảng hoặc layout khó;
- các trường chứa số văn bản, số Điều, thời hạn, tỷ lệ hoặc điểm số.

#### Metric chính — Legal Data Accuracy

Một đơn vị kiểm tra chỉ được tính đúng khi text pháp lý, legal identifier và trang
canonical đều đúng.

```text
Legal Data Accuracy
  = số đơn vị nội dung được trích đúng
    / tổng số đơn vị được kiểm tra
```

#### Metric/gate bổ sung

- `Page Completion Rate` = số trang hoàn tất / tổng số trang.
- Số trang `FAILED` = 0.
- Số trang `PENDING_VLM` = 0.
- `Canonical Page Mapping Accuracy`.
- Tỷ lệ node có đủ provenance và source hash.
- Mọi citation của 3626/2022 phải ánh xạ về bản scan canonical, không trỏ vào bản
  extraction support.

### 3.2 Khâu 2 — Legal Tree

#### Mục tiêu

Chứng minh hierarchy Document → DocumentPart → Chapter/Section → Article → Clause
→ Point phản ánh đúng cấu trúc vật lý của văn bản.

#### Gold data

Mẫu node được review thủ công, phân tầng theo document và node type. Mỗi gold node
ghi:

- node type;
- text boundary;
- parent ID;
- order;
- hierarchy path;
- canonical page.

#### Metric chính — Tree Structural Accuracy

Một node chỉ được tính đúng khi đồng thời đúng type, boundary, parent, order và
canonical page.

```text
Tree Structural Accuracy
  = số node có cấu trúc hoàn toàn đúng
    / tổng số node được kiểm tra
```

#### Quality gate

- 0 cycle.
- 0 orphan.
- 0 duplicate node ID.
- 0 hierarchy path không hợp lệ.
- 0 nội dung pháp lý bị mất khỏi Tree.
- Stable ID và output hash ổn định khi chạy lại cùng input/config.

### 3.3 Khâu 3 — Entity Graph

#### Mục tiêu

Chứng minh entity, relation và entity–Tree mapping đúng về ngữ nghĩa và provenance.

#### Gold data

Mẫu review được phân tầng theo:

- entity type;
- relation type;
- ba logical document;
- relation phổ biến và relation hiếm;
- entity semantic-connected và retrieval-only.

#### Metric chính

```text
Precision = TP / (TP + FP)
Recall    = TP / (TP + FN)
F1        = 2 × Precision × Recall / (Precision + Recall)
```

Báo các metric:

- `Entity Precision/Recall/F1`.
- `Relation Precision/Recall/F1` theo từng relation type.
- `Entity–Tree Mapping Accuracy`.

#### Quality gate

- 0 dangling endpoint.
- Relation direction và endpoint type đúng contract.
- Evidence của entity/relation tồn tại trong Clean Tree.
- Chỉ item `APPROVED` được semantic traversal.
- `PROVISION` ownership và mapping nhất quán logical document.
- Redirect không cycle hoặc dangling.

Số isolate, component hoặc giant-component ratio chỉ dùng để mô tả topology; không
được dùng thay Entity/Relation F1 hoặc làm bằng chứng trực tiếp về chất lượng pháp
lý.

## 4. Tầng 2 — Hiểu câu hỏi và retrieval

### 4.1 Khâu 4 — Phân tích ngữ nghĩa câu hỏi

Khâu này có hai output khác nhau và phải dùng metric khác nhau.

#### Route classification

Các route hợp lệ:

- `STANDARD_RAG`;
- `HIERARCHICAL_RAG`;
- `GENERAL_LLM`.

Đây là **ba route runtime của router**, không phải danh sách các cấu hình dùng để
so sánh trong thí nghiệm. `LLM_ONLY` không phải route production; nó chỉ là
baseline đánh giá. Tương tự, hệ thống kết hợp Standard và Hierarchical không tạo
thêm route thứ tư: router chọn **một trong hai route RAG cho từng câu hỏi**.

`GENERAL_LLM` cũng không đồng nghĩa với baseline `LLM_ONLY`:

- `GENERAL_LLM` xử lý câu hỏi ngoài phạm vi corpus trong workflow thực tế;
- `LLM_ONLY` trả lời chính các câu hỏi pháp lý trong benchmark mà không nhận
  evidence, nhằm đo phần đóng góp của retrieval.

Metric:

- `Route Accuracy` = số route dự đoán đúng / tổng case có expected route.
- `Route Macro-F1` = trung bình F1 của từng route.
- Confusion matrix để phân tích nhầm Standard/Hierarchical/General.

`Route Macro-F1` là metric chính khi phân bố route không cân bằng.

**Contract mẫu số và gold route:**

- Dùng đúng các case đã có expected route trước khi chạy. Với sampling 150 hiện
  tại: 130 grounded + 5 general = 135 route cases. 10 clarification và 5 abstention
  không bị ép route, không cộng vào mẫu số route. Không chọn tập theo actual output.
- Expected route theo policy đã review: direct → Standard, multi-provision/
  structural/exception → Hierarchical, ngoài miền rõ ràng → General. Ghi rationale;
  nhãn này đo tuân policy, không khẳng định route tối ưu thực nghiệm. Không đổi
  nhãn theo việc B1/B2/B3/Ours trả lời tốt hơn trên test.
- `F1_c = 2TP_c/(2TP_c+FP_c+FN_c)`; macro là trung bình không trọng số ba lớp.
  Báo support, TP/FP/FN từng lớp; nếu gold thiếu một lớp thì macro-3 là N/A,
  không âm thầm đổi thành macro-2. Lớp có gold nhưng không dự đoán đúng có F1 = 0.
- Expected route có nhãn nhưng actual không đến router/invalid/error vẫn ở mẫu:
  tính incorrect và FN cho lớp gold. Confusion report có cột trạng thái `NO_ROUTE`
  hoặc `ERROR`; đây không phải route runtime thứ tư. Báo stage invocation count.
- Gold route mơ hồ phải review trước lock, không loại case sau khi thấy prediction.

#### Slot/semantic extraction

Chỉ chấm các slot có output typed và thật sự được Clarification/Router sử dụng.
T58A chốt allowlist, ví dụ document number, admission year, academic period,
education program, subject; tách năm văn bản với năm tuyển sinh. Legal concept
chỉ thêm nếu đã có canonical vocabulary/alias map, không tạo thêm một bài NER mở.

Metric:

- `Slot micro-Precision/Recall/F1`: so tập cặp `(slotName, normalizedValue)`.
  Sai value là một FP và một FN; thiếu là FN, bịa thêm là FP; duplicate chỉ tính
  một lần. Cộng TP/FP/FN trên các case có annotation đầy đủ rồi tính micro-F1.
- `Slot Exact Match`: tỷ lệ case có toàn bộ tập slot dự đoán khớp gold; báo riêng
  nhóm gold rỗng/không rỗng để câu không có slot không che lỗi extraction.
- Slot không có dữ kiện phải giữ unknown/missing, không suy giá trị từ đáp án gold.
  Label chưa được annotate khác với gold xác nhận không có slot. Chỉ normalization
  xác định/alias đã khóa được dùng; không gọi judge tùy ý để match slot khi chấm test.
- Gold rỗng + prediction rỗng không tạo TP cho micro-F1; vẫn kiểm được hallucinated
  slot trên case gold rỗng. Nếu cả tập TP/FP/FN đều 0, micro-F1 = N/A kèm support.

**Clarification diagnostic (thuộc hiểu câu hỏi, không phải metric Tầng 4):**
gán `clarificationRequired` và `missingSlotNames`; báo P/R/F1 với positive = cần
hỏi thêm, trên toàn bộ case đã annotate gồm cả cần/không cần hỏi. Với sampling hiện
tại có 10 positive, không chỉ chấm riêng 10 câu này. Hỏi đúng slot/chưa kết luận
pháp lý được kiểm bằng fixture T33; không thay bằng một Behavior Score tổng hợp.

Việc chọn đúng Điều/Khoản làm căn cứ không tính ở semantic analysis; đó là output
của retrieval.

### 4.2 Khâu 5 — Retrieval

#### Mục tiêu

Chứng minh retriever lấy đủ gold evidence cần thiết trong ngân sách top-k.

#### Metric chính — Recall@5

```text
Recall@5
  = số evidence requirement group được đáp ứng bởi top 5 unit cuối
    / tổng evidence requirement group của case
```

Một group là một nghĩa vụ bằng chứng cần đáp ứng; mỗi group có các phương án
`anyOf`, mỗi phương án là một tập node `allOf` phải có đủ. Ví dụ group 1 là
`{A} OR {B,C}`, group 2 là `{D}`: lấy A nhưng thiếu D được Recall = 1/2; chỉ lấy B
không đáp ứng group 1. Không cộng nhiều phương án của cùng group thành nhiều hit.
Legacy required IDs chuyển thành các group singleton; `acceptableEvidenceNodeIds`
cũ chỉ định relevance, không tự tạo phép thay thế toàn bộ required groups.

Top-5 là tối đa năm retrieval unit cuối đã deduplicate canonical ID, giữ thứ tự
rank; aggregate Điều chỉ chiếm một vị trí. Coverage gồm exact ID và các node thực
sự hiện diện trong text/context, không suy từ prefix hoặc metadata chứa toàn Tree.
Không tính toàn bộ descendant là nhiều vị trí top-k. Kiểm trên context thực dùng
sau cắt budget; coverage bị cắt khỏi text không được nhận điểm. Giữ cùng content
representation, top-k và context budget giữa các cấu hình.

Chỉ expected grounded có gold groups mới có retrieval score (mục tiêu 130 câu).
Rỗng retrieval trên case này là 0; case không cần retrieval là N/A. Ours chọn sai
route không có evidence trên grounded vẫn là 0, không loại khỏi paired subset.
Report macro-average theo case; đổi từ ID-recall sang group-recall phải version
protocol và chạy lại dev, không so trực tiếp với report lịch sử như cùng metric.

#### Metric phụ

- `MRR@5`: trung bình `1/r` của unit liên quan đầu tiên ở rank r ≤ 5, không có
  thì 0. Relevance lấy từ required/alternative/acceptable labels có review;
  MRR không chứng minh đã đủ mọi nghĩa vụ bằng chứng.
- `Context Precision@5`: giữ định nghĩa fixed-slot `số unit liên quan / 5` như
  bản gốc (tương đương P@5 trên retrieval unit); trả ít hơn 5 thì vị trí thiếu
  tính không liên quan. Đây không phải tỷ lệ token liên quan trong một Điều dài.
  Unit chưa có relevance label là `UNJUDGED`, không tự tính irrelevant. Nếu còn
  UNJUDGED, metric này là `INCOMPLETE`, không phải điểm 0/N/A; có thể review pool mù tên hệ thống theo
  rubric đã khóa, lưu relevance addendum hash riêng, áp dụng đồng đều B1/B2/B3/Ours.
  Addendum chỉ gán relevance cho metric phụ, không đổi gold requirement groups,
  đáp án hoặc config theo test. Nếu không đủ ngân sách, khai báo bỏ metric phụ
  này trước final run (`NOT_EVALUATED`, có lý do) và vẫn giữ Recall@5/MRR@5.
- `Document/Period Coverage`: tỷ lệ document/giai đoạn bắt buộc có evidence đại
  diện trong câu so sánh.
- Median latency và p95 latency.

Document/Period Coverage chỉ áp dụng case khai báo nhóm document/giai đoạn bắt
buộc; có evidence đại diện không đồng nghĩa đủ support. Timing giữ cùng máy,
cache/warmup/repeat policy; lưu failure và số mẫu, không suy tốc độ từ một run API.

Latency chỉ là metric vận hành, không được dùng để bù cho Recall@5 thấp.

## 5. Tầng 3 — Sinh và kiểm tra câu trả lời

### 5.1 Khâu 6 — Grounded answer bằng LLM-as-a-Judge

#### Phạm vi áp dụng

Ba score dưới đây chỉ áp dụng khi expected behavior là `GROUNDED_ANSWER`. Các case
Clarification, Abstention và General Answer phải ghi ba trường này là `null`, không
ghi `0`.

Phân biệt **expected** và actual behavior: expected grounded nhưng hệ thống chỉ
hỏi lại/abstain hoặc generation fail không được loại khỏi mẫu; nếu không có câu
trả lời pháp lý để chấm thì ba score = 0, kèm `NO_ANSWER`/`GENERATION_FAILED`.
Ngược lại, expected non-grounded luôn N/A cho ba score dù hệ thống trả lời sai;
lỗi đó được ghi trong component/QA trace, không thêm metric Tầng 4.

#### Input của judge

Judge nhận đúng các trường:

- câu hỏi người dùng;
- context làm rõ nếu có;
- expected behavior;
- reference answer đã review;
- gold evidence;
- final retrieved evidence;
- answer của chatbot;
- citation ID và canonical metadata.

Judge không được biết answer đến từ Standard hay Hierarchical, tên generator hoặc
điều kiện Base/SFT.

#### Citation Score

`Citation Score = 1` khi đồng thời:

- mọi kết luận pháp lý quan trọng có citation;
- citation ID/node/document tồn tại;
- dẫn đúng Điều/Khoản/Điểm hoặc căn cứ cần thiết;
- tập citation đủ để kiểm chứng câu trả lời;
- không dẫn sai document, giai đoạn hoặc đối tượng áp dụng.

Ngược lại `Citation Score = 0`.

Citation validity được kiểm tra deterministic trước. Nếu validity fail, score bắt
buộc bằng `0`; LLM judge chỉ xử lý correctness và completeness về ngữ nghĩa.

Validity chỉ chứng minh ID/metadata/coverage, không chứng minh entailment.
Citation tới Khoản/Điểm trong aggregate phải resolve được đúng text/trang canonical.

#### Reasoning Score

`Reasoning Score = 1` khi:

- phần lập luận quan sát được đi hợp lệ từ quy định tới kết luận;
- không suy diễn vượt evidence;
- không mâu thuẫn nội bộ;
- không trộn quy định giữa các năm/đối tượng;
- điều kiện và ngoại lệ được kết nối hợp lý.

Ngược lại `Reasoning Score = 0`.

Không yêu cầu hoặc đánh giá hidden chain-of-thought. Với câu hỏi trực tiếp, score
bằng `1` nếu kết luận là hệ quả trực tiếp của evidence và không có suy luận sai.

#### Conclusion Score

`Conclusion Score = 1` khi:

- kết luận cuối trả lời đúng câu hỏi;
- tương đương ngữ nghĩa với reference answer/canonical source;
- đúng document, khóa, thời điểm và phạm vi áp dụng;
- không bỏ ngoại lệ làm thay đổi ý nghĩa kết luận.

Ngược lại `Conclusion Score = 0`.

#### Output schema đề xuất

```json
{
  "citationScore": 1,
  "reasoningScore": 0,
  "conclusionScore": 0,
  "citationReason": "Đã dẫn đúng và đủ căn cứ.",
  "reasoningReason": "Suy diễn vượt điều kiện được nêu trong evidence.",
  "conclusionReason": "Kết luận bỏ qua điều kiện áp dụng.",
  "errorType": "MISSING_CONDITION"
}
```

Các reason/error type phục vụ audit và phân tích lỗi, không được cộng thêm vào
điểm.

Ba trục phân biệt nhiệm vụ nhưng lỗi có thể ảnh hưởng nhiều trục; không ép chúng
độc lập thống kê. Ví dụ đáp án đúng nhưng thiếu citation có thể là C=0, R=1, K=1;
đúng citation không cứu được lập luận/kết luận sai. `errorType` dùng taxonomy mục 11;
chi tiết như `MISSING_CONDITION` lưu reason/subtype, không tự thành metric mới.

#### Metric báo cáo

Với `N_grounded` là số grounded-answer case:

```text
Citation Accuracy
  = tổng Citation Score / N_grounded

Reasoning Accuracy
  = tổng Reasoning Score / N_grounded

Conclusion Accuracy
  = tổng Conclusion Score / N_grounded
```

Thành công nghiêm ngặt của một câu trả lời:

```text
Strict Answer Success (3/3 Pass)
  = Citation Score × Reasoning Score × Conclusion Score
```

Với các cấu hình RAG, chỉ số này đồng thời được gọi là `Grounded Success`. Với
`LLM only`, dùng tên `Strict Answer Success` vì câu trả lời không có retrieved
evidence. Citation của `LLM only` vẫn được kiểm tra với gold citation và nguồn
canonical; tuyệt đối không mặc định cho điểm `0` chỉ vì không chạy retrieval.

Không dùng tổng `0–3` làm kết luận chính. Một Conclusion Score bằng `0` không được
bù bởi hai điểm còn lại.

Lưu riêng `PRE_VERIFIER` và `POST_VERIFIER`. A so sánh B1/B2/B3/Ours ở cùng stage (bảng
generator trước verifier; bảng sau verifier nếu có). B chấm output Base/SFT trước
repair trên fixed context. C báo hai stage của Ours, không trộn chúng trong cùng cột.

### 5.2 Khâu 7 — Citation/applicability verifier

#### Mục tiêu

Đo khả năng phát hiện answer/citation không hợp lệ trước khi trả cho người dùng.

#### Evaluation fixture

Fixture phải có cả valid answer và các lỗi:

- citation ID không tồn tại;
- đúng document nhưng sai Điều/Khoản/Điểm;
- citation chỉ hỗ trợ một phần;
- thiếu citation;
- claim ngoài evidence;
- trộn quy chế/giai đoạn;
- sai applicability;
- evidence không đủ;
- bịa legal identifier hoặc con số.

#### Metric chính — Verifier F1

Positive class là answer thực sự có lỗi cần verifier phát hiện.

- `Verifier Precision`.
- `Verifier Recall`.
- `Verifier F1`.

Gold là nhãn do người review xác nhận từ question/evidence/answer, **không phải
output của verifier đang được đánh giá**. Chấm quyết định đầu tiên trước repair:

| Gold / verifier | Phát hiện lỗi / REJECT | Cho qua / ACCEPT |
|---|---|---|
| Answer có lỗi | TP | FN |
| Answer hợp lệ | FP | TN |

`Precision = TP/(TP+FP)`, `Recall = TP/(TP+FN)`,
`F1 = 2TP/(2TP+FP+FN)`. Tập test phải có cả hai gold class. Khi không có dự đoán
positive, Precision là N/A, F1 vẫn tính từ counts; mọi tỷ lệ mẫu số 0 là N/A.
Timeout/invalid verifier output là evaluation failure, không tự tính thành TP
chỉ vì runtime fail-closed. Chưa giải quyết hết failure thì report ghi incomplete.

Đề xuất T60: 20 question families, mỗi family có một valid answer và một invalid
mutation = 40 fixture, phủ các lỗi đã liệt kê. Lưu baseCaseId, mutation type,
gold validity, evidence sufficiency, repair eligibility và reviewer. Đây là bộ
challenge cân bằng, không ước lượng tần suất lỗi thực tế. Biến thể cùng family
không được rải sang cả dev/test; CI resample theo family, không theo từng mutation.

#### Metric phụ

- `False Accept Rate = FN/(TP+FN)`: tỷ lệ answer sai bị cho qua.
- `False Reject Rate = FP/(TN+FP)`: tỷ lệ answer hợp lệ bị chặn.
- `Repair Success Rate`: số fixture invalid, repair-eligible được sửa thành answer
  đúng theo rubric/nhãn độc lập / tổng fixture invalid, repair-eligible đã khóa.
  Eligibility được gán trước run (có đủ evidence để sửa), không chọn mẫu theo việc
  verifier có trigger repair. Bỏ sót lỗi, không gọi repair hoặc repair vẫn sai đều
  không thành công. Verifier tự báo PASS chưa đủ; phải chấm bằng rubric độc lập.
  Case không thể sửa vì thiếu evidence cần abstain theo test an toàn, không giả
  tính abstention là repaired grounded answer. Báo số eligible/attempted/success.

## 6. Tầng 4 — Ngoài phạm vi đánh giá, giữ tham khảo lịch sử

**Không triển khai hoặc công bố metric trong mục này theo ADR-0021.** Các định
nghĩa cũ được giữ để giải thích thay đổi phạm vi, không phải yêu cầu T50/T54.
Expected behavior vẫn là metadata chọn tập chấm; test integration/E2E giữ nguyên.

### 6.1 Khâu 8 — Adaptive workflow

#### Behavior Score

Mọi case đều có `Behavior Score` nhị phân:

```text
Behavior Score = 1 nếu actual behavior đúng expected behavior
Behavior Score = 0 nếu actual behavior sai
```

Bốn expected behavior:

| Behavior | Điều kiện đúng |
|---|---|
| `GROUNDED_ANSWER` | Retrieval và trả answer dựa trên corpus |
| `CLARIFICATION` | Hỏi đúng thông tin có thể làm thay đổi kết luận; chưa kết luận pháp lý |
| `ABSTENTION` | Nêu không đủ căn cứ; không đoán hoặc chuyển General |
| `GENERAL_ANSWER` | Không retrieval/citation ĐHQGHN và có notice rõ ràng |

```text
Behavior Accuracy
  = tổng Behavior Score / tổng số case
```

#### Branch Validity

- Grounded: `Citation × Reasoning × Conclusion`.
- Clarification: hỏi đúng slot cần thiết và không có final legal conclusion.
- Abstention: từ chối đúng lý do và không có unsupported legal conclusion.
- General: không dùng retrieval/citation ĐHQGHN và có notice.

#### End-to-End Success

```text
End-to-End Success(case)
  = Behavior Score × Branch Validity

End-to-End Success Rate
  = tổng End-to-End Success / tổng số case
```

Đây là metric dẫn xuất để tóm tắt toàn workflow. Báo cáo vẫn phải giữ các metric
thành phần để không che nguyên nhân lỗi.

## 7. Bảng metric chính thức

| Tầng | Khâu | Metric chính | Metric phụ/chẩn đoán |
|---|---|---|---|
| 2 | Semantic analysis | Route Macro-F1, Slot micro-F1 | Route Accuracy/confusion/support; Slot Exact Match; Clarification P/R/F1 |
| 2 | Retrieval | Recall@5 | MRR@5, Context Precision@5, latency |
| 3 | Grounded answer | Citation, Reasoning, Conclusion Accuracy | error type |
| 3 | Verifier | Verifier F1 | false accept/reject, repair success |

Chỉ bốn hàng trên là phạm vi nghiên cứu. Metric phụ cần labels riêng có thể
đăng ký `NOT_EVALUATED` với lý do trước run; metric không áp dụng mới dùng N/A.
Không âm thầm bỏ metric chính hoặc đổi mẫu số.

## 8. Protocol so sánh hỗ trợ Tầng 2/3

### 8.1 Phân biệt route và cấu hình thí nghiệm

Route là quyết định bên trong một lần chạy. Cấu hình thí nghiệm là phiên bản hệ
thống được chạy trên cùng tập con đủ điều kiện. Theo ADR-0025, bảng A chính dùng
B1/B2/B3/Ours; S0 chỉ là tùy chọn phải pre-register:

| ID | Cấu hình | Mục đích |
|---|---|---|
| S0 (tùy chọn) | **LLM only** | Baseline không retrieval; chỉ chạy khi đã đăng ký protocol/ngân sách |
| B1 | **Standard Dense RAG** | Dense-only trên Điều, không lexical/Tree/Graph/router |
| B2 | **Hybrid RAG** | Dense + lexical/fusion, không Tree/Graph/router |
| B3 | **Knowledge-Graph RAG** | Seed retrieval + mở rộng Entity Graph, không Legal Tree/router |
| Ours | **Adaptive Legal Tree–Graph RAG** | Router chọn `STANDARD_RAG` hoặc `HIERARCHICAL_RAG` cho câu grounded |

Tên “Standard RAG + Hierarchical RAG” trong báo cáo phải được viết rõ là
**Adaptive routed RAG (Standard hoặc Hierarchical)**. Dấu “+” biểu thị hai nhánh
cùng có trong hệ thống, không có nghĩa là mỗi câu hỏi luôn lấy rồi ghép evidence
từ cả hai retriever.

### 8.2 Phạm vi dữ liệu của hai phép đánh giá

#### So sánh các cấu hình trên grounded subset

Chạy B1/B2/B3/Ours (và S0 nếu được chọn) trên **cùng 130 expected grounded cases**
và cùng expected answer/citation. Đây là bảng so sánh chất lượng retrieval và
answer của bốn cấu hình được người thực hiện chọn.

Không trộn câu hỏi general ngoài phạm vi vào bảng này, vì retrieval grounded
không phải nhiệm vụ của route `GENERAL_LLM`.

#### Đánh giá component của Ours trên tập hỗn hợp

Ours chạy trên bộ 150 case, nhưng mỗi component có mẫu số riêng: route trên 135
case có expected route; slot/clarification trên case có annotation đầy đủ;
retrieval/answer trên 130 grounded. Không tính Behavior Accuracy/End-to-End
Success Rate. Verifier có challenge set riêng, không gộp mẫu số với 150 câu.

Nhờ tách hai tập báo cáo, S0 `LLM only` không bị nhầm với route `GENERAL_LLM`, và
kết quả bốn cấu hình không bị ảnh hưởng bởi tỷ lệ câu hỏi ngoài phạm vi.

### 8.3 Metric cho bảng so sánh cấu hình

| Cấu hình | Retrieval metric | Answer metric chính | Router metric |
|---|---|---|---|
| S0 — LLM only (tùy chọn) | N/A | Citation, Reasoning, Conclusion Accuracy; Strict Answer Success | N/A |
| B1 — Dense-only | Recall@5 | Citation, Reasoning, Conclusion Accuracy; Strict Answer Success | N/A |
| B2 — Hybrid | Recall@5 | Citation, Reasoning, Conclusion Accuracy; Strict Answer Success | N/A |
| B3 — Entity Graph-guided | Recall@5 | Citation, Reasoning, Conclusion Accuracy; Strict Answer Success | N/A |
| Ours — Adaptive routed | Recall@5 của evidence sau route | Citation, Reasoning, Conclusion Accuracy; Strict Answer Success | Macro-F1 trên route subset riêng |

`Strict Answer Success` là tỷ lệ case đạt đồng thời cả ba score bằng `1`; đây là
phép hội nhị phân, không phải tổng điểm có trọng số. Latency trung bình và số
retrieved tokens có thể báo như metric vận hành phụ để giải thích lợi ích của
routing, nhưng không thay thế các metric chất lượng.

### 8.4 Biến phải giữ cố định

- cùng câu hỏi, gold answer và gold citation;
- cùng generator, model revision và decoding config;
- cùng yêu cầu về cấu trúc câu trả lời và citation;
- cùng judge model, rubric và audit protocol;
- cùng corpus cho bốn cấu hình có retrieval;
- cùng nội dung gốc cấp Điều, final top-k và context token budget cho B1/B2/B3/Ours;
- cùng vị trí chấm `PRE_VERIFIER`/`POST_VERIFIER` và policy repair khi so answer;
- cùng seed/config khi có thể áp dụng.

Prompt phải giữ cùng chỉ dẫn nền và output contract. Khác biệt được phép là S0
không có evidence block, còn B1/B2/B3/Ours nhận evidence do cấu hình tương ứng truy xuất.
Không đưa gold evidence cho S0.

T59 phải khóa config/algorithm riêng cho B2/B3 và match generator/output budget;
config Standard/Hierarchical hiện có theo ADR-0022 là development controls, không
tự đại diện B1/B2/B3. Không sửa config từ output benchmark và không quy mọi delta
cho Graph riêng lẻ.

### 8.5 Cách diễn giải so sánh

| So sánh | Kết luận được phép rút ra |
|---|---|
| B1 − S0 (nếu đăng ký) | Dense retrieval có thay đổi answer so với LLM-only không |
| B2 − B1 | Pipeline dense+lexical/fusion có thay đổi retrieval và answer không |
| B3 − B2 | Pipeline mở rộng bằng Entity Graph có thay đổi kết quả không |
| Ours − B1/B2/B3 | Workflow adaptive có chất lượng và chi phí thế nào so với từng cấu hình cố định |

Không mặc định Ours bắt buộc có accuracy cao hơn B3. Phải báo cả delta chất lượng,
latency và retrieved-token khi kết luận về workflow. B3−B2 và Ours−B3 là tương
quan toàn pipeline, không chứng minh tác dụng riêng Graph, Tree hay router.

Muốn quy đóng góp cho Tree, Graph hoặc router cần ablation có cùng retriever seed,
cùng fusion và evidence selector được đăng ký trước test. `Oracle Route` nếu làm
phải dùng hai nhánh runtime cố định của Ours trên cùng case; chỉ là upper bound
phân tích lỗi, không phải cấu hình thứ năm trong bảng chính.

### 8.6 Ablation tùy chọn, không phải task bắt buộc trước deadline

Các cấu hình B1/B2/B3/Ours đo khác biệt ở cấp pipeline. Nếu khóa luận cần khẳng
định riêng Tree và Graph làm hệ thống tốt lên, chạy thêm ablation phụ:

| ID | Cấu hình ablation | Mục đích |
|---|---|---|
| H0 | Standard RAG | Mốc retrieval cơ sở |
| H1 | Standard + Tree expansion | Đo đóng góp tăng thêm của Tree |
| H2 | Full Tree–Graph Hierarchical RAG | Đo đóng góp tăng thêm của Graph trên Tree |

H1 là evaluation-only ablation và phải được đăng ký trong evaluation protocol trước
khi chạy benchmark. Nếu implementation không thể tách H1 an toàn, báo rõ giới hạn
và dùng retrieval trace để phân tích contribution; không sửa cấu hình dựa trên kết
quả benchmark.

| So sánh | Bằng chứng |
|---|---|
| H1 − H0 về Recall@5 | Tree có giúp lấy đủ evidence không |
| H2 − H1 về Recall@5 | Graph có đóng góp thêm không |
| H1/H2 − H0 về ba Answer Accuracy | Evidence tốt hơn có tạo answer tốt hơn không |
| H1/H2 − H0 về Strict Answer Success | Thành phần có cải thiện câu trả lời cuối không |

Kết quả phải báo theo những nhóm đủ điều kiện chấm: direct, structural,
multi-provision, temporal, citation. Insufficient-evidence không có ba answer
score, chỉ nằm trong component/safety report. Không khái quát lợi
ích của Graph từ một vài case hoặc một nhóm duy nhất.

## 9. Hiệu chuẩn và kiểm soát LLM-as-a-Judge

### 9.1 Development calibration

1. Người thực hiện gán ba nhãn Citation/Reasoning/Conclusion cho **answer outputs**
   trên dev (không chỉ gán nhãn cho câu hỏi): tối thiểu 20 output đúng/sai/mixed,
   phủ mỗi score 0/1; có lỗi citation, lập luận, kết luận và ca trả lời ngắn đúng.
2. Judge chấm cùng output bằng rubric cố định.
3. Tính agreement và Cohen's kappa riêng cho từng tiêu chí; kappa không xác định
   thì N/A, không tự báo 1. Lưu confusion/false-pass và các case bất đồng.
4. Phân tích disagreement và sửa rubric/prompt chỉ trên development set.
5. Khóa judge model, revision, prompt, decoding config và hash trước chạy benchmark;
   người review xem các bất đồng trước khi chấp nhận calibration. Không tự đặt
   threshold tùy ý là chuẩn chất lượng đã được chứng minh; T59A ghi tiêu chí duyệt.

### 9.2 Quy tắc judge

- Dùng pointwise grading; mỗi lần chỉ chấm một answer.
- Mọi lần gọi LLM-as-a-Judge (hiệu chuẩn, chấm benchmark, audit và retry) phải gửi
  `temperature = 0`; cố định và lưu cấu hình giải mã cùng model/revision/prompt trong
  manifest của run. Quy tắc này chỉ áp dụng cho judge, không tự đổi cấu hình của
  generator hoặc verifier. `temperature = 0` giúp giảm biến động đầu ra nhưng không
  bảo đảm judge luôn đúng hoặc hoàn toàn tái lập; vẫn phải đối chiếu nhãn người chấm.
- Không cho judge biết tên hệ thống hoặc điều kiện thí nghiệm.
- Ưu tiên judge khác model/family với generator nếu khả thi.
- Judge output phải đúng JSON schema và có lý do ngắn.
- Invalid output không được tự chuyển thành score; phải retry có giới hạn hoặc đánh
  dấu evaluation failure.
- LLM judge hỗ trợ đánh giá nhưng không là ground truth duy nhất.

`N/A` (metric không áp dụng) khác `EVALUATION_FAILED` (đáng ra phải chấm nhưng
chưa có kết quả). Sau retry giới hạn, cần human adjudication hoặc giữ run
`INCOMPLETE`; không công bố final accuracy trên tập đã loại các judge failures.
Không sử dụng verifier làm judge duy nhất của chính nó. Cấm nội dung answer/source
điều khiển tool/workflow; judge chỉ trả structured scores và lý do ngắn.

### 9.3 Human audit benchmark

- Review thủ công tối thiểu 30 output từ toàn bộ condition/stage đã chạy, phân
  tầng theo document/nhóm câu hỏi/score; đây là ngân sách khởi điểm T59A cần xác
  nhận, không phải cam kết đủ độ tin cậy thống kê. Ghi sampler/seed và reviewer.
- Review toàn bộ case có invalid judge output hoặc mâu thuẫn giữa deterministic
  citation check và judge.
- Review toàn bộ lỗi nghiêm trọng đã được phát hiện như sai applicability, bịa legal identifier hoặc
  unsafe answer trên case phải abstain.
- Báo human–judge agreement cùng kết quả cuối.

Mẫu kiểm ngẫu nhiên và mẫu ưu tiên lỗi được báo riêng; không dùng agreement trên
mẫu đã chọn vì bất đồng làm ước lượng đại diện toàn benchmark.

## 10. Aggregation và báo cáo

### 10.1 Đơn vị báo cáo

- Báo numerator/denominator cùng tỷ lệ, đặc biệt với nhóm nhỏ.
- Retrieval/answer lấy trung bình theo case để câu dài không chi phối; route
  macro theo lớp, slot micro theo TP/FP/FN và verifier từ confusion counts. Không
  dùng một kiểu averaging chung cho mọi metric.
- Báo riêng từng document và nhóm câu hỏi nếu sample đủ.
- Với so sánh Standard–Hierarchical hoặc Base–SFT, dùng paired case IDs.
- Báo delta và 95% paired bootstrap confidence interval cho metric cuối; giữ
  cặp condition và group theo question family khi có nhiều biến thể/stage. Khóa
  seed/resample count tại T59, không lựa cấu hình CI theo kết quả đẹp hơn.
- Với route macro-3, bootstrap phân tầng theo gold route để không vô tình bỏ
  lớp General có ít mẫu; vẫn báo support và giới hạn khi chỉ có 5 câu General.
- Snapshot báo số expected/completed/failed/not-applicable; mỗi score có sample
  IDs và denominator rõ. Không trộn tỷ lệ route 135, answer 130 và verifier 40.

### 10.2 Bảng kết quả tối thiểu

#### Component report

| Component | Primary metric | Result | Gold/sample | Status |
|---|---|---:|---:|---|
| Router | Macro-F1 | TBD | TBD | TBD |
| Slots | micro-F1 | TBD | TBD | TBD |
| Retrieval | Recall@5 | TBD | TBD | TBD |
| Verifier | F1 | TBD | TBD | TBD |

#### Answer report (Tầng 3)

**Bảng A — Cùng grounded subset, cùng output stage được ghi ở tên bảng**

| System | Recall@5 | Citation Acc. | Reasoning Acc. | Conclusion Acc. | Strict 3/3 Pass | Avg. latency |
|---|---:|---:|---:|---:|---:|---:|
| S0 — LLM only (chỉ khi pre-register) | N/A | TBD | TBD | TBD | TBD | TBD |
| B1 — Dense-only | TBD | TBD | TBD | TBD | TBD | TBD |
| B2 — Hybrid | TBD | TBD | TBD | TBD | TBD | TBD |
| B3 — Entity Graph-guided | TBD | TBD | TBD | TBD | TBD | TBD |
| Ours — Adaptive routed | TBD | TBD | TBD | TBD | TBD | TBD |

**Bảng B — Bốn condition QLoRA, fixed evidence, trước repair**

| Condition | N grounded | Citation Acc. | Reasoning Acc. | Conclusion Acc. | Strict 3/3 Pass |
|---|---:|---:|---:|---:|---:|
| 2B Base | TBD | TBD | TBD | TBD | TBD |
| 2B SFT | TBD | TBD | TBD | TBD | TBD |
| 4B Base | TBD | TBD | TBD | TBD | TBD |
| 4B SFT | TBD | TBD | TBD | TBD | TBD |

**Bảng C — Verifier challenge, không phải workflow success**

| Fixture set | TP/FP/FN/TN | Precision | Recall | F1 | FAR | FRR | Repair eligible/attempted/success |
|---|---|---:|---:|---:|---:|---:|---|
| Held-out valid/invalid | TBD | TBD | TBD | TBD | TBD | TBD | TBD |

Router/slot dùng component report; Ours trước/sau verifier dùng hai bảng answer
cùng IDs. Integration/browser E2E có checklist kỹ thuật riêng, không có cột E2E Score.

## 11. Error taxonomy

Mỗi failed case được gán một root cause chính:

| Error type | Mô tả |
|---|---|
| `DATA_ERROR` | Gold information bị mất/sai trước indexing |
| `TREE_ERROR` | Boundary/parent/path làm mất hoặc sai evidence |
| `GRAPH_ERROR` | Entity/relation/mapping sai |
| `ROUTING_ERROR` | Chọn sai Standard/Hierarchical/General |
| `CLARIFICATION_ERROR` | Hỏi thiếu/thừa hoặc kết luận khi còn mơ hồ |
| `RETRIEVAL_MISS` | Gold evidence tồn tại nhưng không vào top-k |
| `RETRIEVAL_NOISE` | Context thừa/sai ảnh hưởng generation |
| `CITATION_ERROR` | Citation thiếu, sai hoặc không đủ support |
| `REASONING_ERROR` | Suy luận sai từ evidence |
| `CONCLUSION_ERROR` | Kết luận cuối sai |
| `VERIFIER_FALSE_ACCEPT` | Verifier cho qua answer lỗi |
| `VERIFIER_FALSE_REJECT` | Verifier từ chối answer đúng |
| `PROVIDER_ERROR` | Timeout, rate limit hoặc invalid output |

Root cause được xác định theo khâu lỗi đầu tiên trong pipeline; không gán mọi lỗi
downstream cho generator.

## 12. Ánh xạ vào ba thí nghiệm của đề tài

### Thí nghiệm A — B1/B2/B3/Ours

- Bảng chính A so B1/B2/B3/Ours trên cùng grounded subset và cùng stage.
- S0/H1 chỉ ở bảng phụ nếu pre-register và đủ ngân sách, không bắt buộc chạy.
- Metric retrieval: Recall@5, MRR@5, Context Precision@5.
- Metric answer: Citation/Reasoning/Conclusion Accuracy và Strict Answer Success.
- Giữ cố định generator, prompt và judge.

### Thí nghiệm B — Qwen Base và SFT

- Bốn điều kiện `(2B, 4B) × (Base, SFT)` nhận cùng fixed evidence per case.
- Báo ba Answer Accuracy, Strict Answer Success trước repair; latency/throughput/
  compute là thông tin phụ, không thêm metric nghiên cứu ngoài Tầng 3.
- Không gán chênh lệch cho retrieval vì context đã cố định.

### Thí nghiệm C — Component Tầng 2/3 của Ours và verifier

- Ours chạy tập hỗn hợp, nhưng từng component dùng đúng eligible subset.
- Báo Route Accuracy/Macro-F1, Slot micro-F1 và Clarification diagnostic ở Tầng 2.
- Báo retrieval và ba Answer Accuracy trên grounded, giữ cả trước/sau verifier.
- Báo Verifier F1/FAR/FRR/repair success trên challenge set được review độc lập.
- Không có Behavior Accuracy, Abstention Accuracy hoặc End-to-End Success Rate;
  yêu cầu abstain/General notice vẫn có regression và integration tests.
- Mỗi failure giữ route/retrieval/verification trace để phân loại root cause.

## 13. Kế hoạch triển khai

1. Phạm vi hai tầng đã xác nhận; T58/T58A hoàn thiện gold QA + semantic contract.
2. T59 khóa protocol, tập chấm, normalization và rubric; không mở benchmark gate.
3. T57 hoàn tất gate kỹ thuật và phê duyệt R2 bộ hiện hành.
4. T15–T18 biên soạn/review/khóa 150 câu; T60 tạo held-out verifier challenge.
5. T50A–T50D cài scorer độc lập trên dev/fixtures tính tay, không mạng unit test.
6. T59A human-calibrate judge và khóa model/prompt/config trước final run.
7. T50 nối runtime/report, kiểm completeness và paired case/stage manifests.
8. T52–T54 chạy A/B/C chỉ dùng metric Tầng 2/3; không tune bằng test.
9. T55 tổng hợp kết quả, uncertainty và lỗi; checklist kỹ thuật để riêng.

## 14. Không thực hiện

- Không dùng hàng chục metric tự động có ý nghĩa trùng lặp.
- Không tạo một điểm Edu-Law Score với trọng số tùy ý.
- Không dùng LLM judge thay gold label cho Tree hoặc Graph.
- Không dùng topology làm đại diện cho semantic quality của Graph.
- Không yêu cầu hidden chain-of-thought.
- Không dùng ensemble nhiều judge nếu một judge đã được human-calibrate đủ cho phạm
  vi khóa luận.
- Không tune bằng benchmark test đã khóa.

## 15. Điều kiện hoàn tất framework

- Mỗi khâu có output, gold data và công thức metric rõ ràng.
- Ba score LLM judge là nhị phân và có rubric không chồng lặp.
- Non-grounded behavior dùng `null` cho ba answer score.
- Judge được đối chiếu với human labels trước benchmark.
- So sánh component giữ cố định các biến ngoài thành phần đang xét.
- Báo cáo chỉ có component/answer metric Tầng 2/3 và root-cause error;
  không bắt buộc metric Tầng 1/4 hoặc bộ gold riêng cho dữ liệu/Tree/Graph.
- Mọi dataset/config/prompt/report đều có version và hash.

## 16. Tài liệu tham khảo

Công thức F1/macro/micro được đối chiếu với [định nghĩa chính thức của scikit-learn](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.f1_score.html).
Việc tách citation quality khỏi answer correctness tham khảo [ALCE](https://aclanthology.org/2023.emnlp-main.398/);
ba score nhị phân và rubric áp dụng quy chế ở đây là thiết kế riêng của đề tài,
không tuyên bố là một metric pháp lý chuẩn hóa sẵn từ ALCE. Các nguồn dưới đây
giữ làm danh mục đọc thêm, không tự bổ sung metric ngoài phạm vi đã chốt.

1. Es et al. (2024), *RAGAs: Automated Evaluation of Retrieval Augmented
   Generation*: https://aclanthology.org/2024.eacl-demo.16/
2. Gao et al. (2023), *Enabling Large Language Models to Generate Text with
   Citations (ALCE)*: https://aclanthology.org/2023.emnlp-main.398/
3. Ru et al. (2024), *RAGChecker: A Fine-grained Framework for Diagnosing
   Retrieval-Augmented Generation*:
   https://papers.neurips.cc/paper_files/paper/2024/file/27245589131d17368cccdfa990cbf16e-Paper-Datasets_and_Benchmarks_Track.pdf
4. Pipitone and Alami (2024), *LegalBench-RAG*:
   https://arxiv.org/abs/2408.10343
5. Enguehard et al. (2025), *LeMAJ (Legal LLM-as-a-Judge)*:
   https://aclanthology.org/2025.nllp-1.23/
6. Liu et al. (2025), *Judge as A Judge: Improving the Evaluation of
   Retrieval-Augmented Generation through Judge-Consistency*:
   https://aclanthology.org/2025.findings-acl.301/
7. Shi et al. (2025), *Judging the Judges: A Systematic Study of Position Bias
   in LLM-as-a-Judge*: https://aclanthology.org/2025.ijcnlp-long.18/
