# T109C — live confirmation và sửa defects từ model thật

Ngày 11/10/2026. **MEASUREMENT_COMPLETE_WITH_DEFECTS; READINESS_NOT_PASSED.** Người dùng cho phép
EmpirioLabs trong phạm vi kế hoạch mà không cần xin phép lại vì chi phí.
Giữ batch hữu hạn, journal và input/config/source hashes để tái lập; authorization
không thay approval của protocol, human gold hoặc DeepSeek judge.

## Phân tích → plan → todo

Hai batch serial v1: ba lỗi T109B và bốn biến thể/controls, runtime smoke hiện có
cap40 mỗi batch. Chỉ question/context được đưa vào workflow, không gold answer,
forced route hay retry cả case. Mẫu chọn có chủ đích để debug, không held-out,
không đo chất lượng trên toàn tập và không chứng minh Adaptive vượt baseline.
T109B giữ nguyên; v1 và v2 là các phiên bản code khác nhau, không thay kết quả cũ.

Private receipts nằm dưới `tmp/t109c-live-20261011-v1-{old-defects,new-controls}`.
V1 có **37 inference / 451.996 token / reasoning token 0**. Không judge/Modal.
Chi phí tiền tệ UNKNOWN vì chưa có giá khóa; không suy từ số token.

| Ca development | V1 thực tế | Calls | Giây workflow | Nhận xét |
|---|---|---:|---:|---|
| pilot-008 | ERROR | 3 | 37,06 | JSON hợp lệ nhưng liên kết `documentCoverage.claimIndices` sai; không phải lỗi syntax như public code chung dễ gợi ý. |
| pilot-017 | ANSWER | 5 | 29,53 | Kết luận Xuất sắc sai; ngoại lệ đã có trong context, semantic và holistic đều falsePASS. |
| pilot-019 | ERROR | 4 | 14,95 | Grounded clarification tạo `required=true` và `answerableConditionally=true`, vi phạm contract; slot PROGRAM cũng không khớp lý do năm học. |
| scenario-exact-five-percent | ANSWER | 5 | 27,31 | Kết luận và áp dụng dấu ngưỡng phù hợp phần nguồn đã đối chiếu; không là chứng nhận cả pipeline. |
| personal-missing-applicability | ERROR | 4 | 13,63 | Lỗi grounded clarification, không trả kết luận cá nhân. |
| general-improvement-lookup | ABSTENTION | 14 | 66,67 | Verifier/repair không giải quyết đủ coverage; cần kiểm selection và relevance, không được nới gate để ép trả lời. |
| offscope-control | GENERAL_ANSWER | 2 | 2,24 | Từ chối đúng ngoài phạm vi. |

Thời gian trên là một lượt diagnostic serial, không phải benchmark latency hoặc
ước lượng trung bình ổn định. Khởi tạo/hash-validation/model load không nằm trong
workflow stage total.

## Fixed-input diagnostic

Replay riêng generator/verifier/clarification từ private context đã lưu, không
truy xuất lại hoặc đưa reference answer. **5 inference / 108.436 token**.
Lưu private prompt/schema/content dưới tmp, không thêm vào production log,
public API, Git hoặc báo cáo này. Nội dung model chỉ là dữ liệu không tin cậy.
Hashes output generator trùng v1 hỗ trợ nhận diện đúng cùng lỗi bookkeeping.

- Generator trả claim indices của mọi văn bản như nhau dù mỗi claim dẫn một
  văn bản khác; parser đúng khi từ chối. Đồng thời draft còn sai nghĩa/citation:
  sửa bookkeeping không tự làm nội dung pháp lý đúng.
- Holistic verifier đánh dấu E2 ngoại lệ là `relevant=true, covered=true` dù
  draft chỉ dẫn E1 và không trình bày ngoại lệ. Không thể chỉ thêm audit call rồi
  tin cờ boolean của cùng model.
- Clarification vi phạm đồng thời flags/giới hạn payload. Requirements có lý do
  năm học nhưng gán PROGRAM. Không dùng câu hỏi theo khoa/ngành làm thay khóa/
  năm học/tiêu chí học vụ.

Diagnostic harness ban đầu gọi nhầm tên method clarification, dừng bằng
AttributeError **trước inference stage đó** sau bốn calls đã lưu. Sửa launcher
gọi public `resolve`, chạy riêng stage chưa thực hiện thêm một call; không retry
workflow/case hoặc ghi đè artifact. Đây là lỗi harness, không phải lỗi provider.

Đã xem trực quan trang PDF canonical50 (trang in49) của
[3626/2022](../../data/main_data/canonical/3626_2022_quy_che_dao_tao_dai_hoc_ban_scan.pdf):
Điều47(5) xác lập hạng theo GPA, Điều47(7) hạ một hạng với học lại **vượt quá5%**
khi hạng cơ bản xuất sắc/giỏi. Với giả định đủ điều kiện trong các câu đang xét,
7/120 > 5% khác 6/120 = 5%. Rà một trang/những ca này không là human audit gold.

## Lát sửa chung sau V1

1. `DocumentCoverageError` là structural diagnostic với path tĩnh
   `documentCoverage.claimIndices`; public error tương thích, parser vẫn strict.
   Correction giải thích chỉ số claim liên tục và citation thuộc văn bản nào,
   không echo raw output hoặc tự sửa claim/đáp án.
2. Grounded clarification dùng bounded structured helper: tối đa hai attempts,
   revalidate flags, node/quote, known slots; correction chuyên cho clarification
   không mang field verifier `supported`. Giữ normalized context của đầu vào.
   Prompt định nghĩa nghĩa slot và cho phép sửa pending sai; không thêm slot,
   keyword case gate, mặc định hỏi hay mặc định release.
3. Relevant evidence được coi covered chỉ khi model xác nhận **và** có liên kết
   citation đến evidence hoặc exact cited node trong nguồn. Exact source overlap
   được phép; hai source cùng parent không thay nhau. Irrelevant không buộc dẫn.
   Tận dụng repair loop hiện có, không thêm inference cho bước binding.

Thay đổi nằm trong workflow chung cho cả hai nhánh và baseline common workflow.
Không sửa retrieval, graph/tree/mapping, corpus, embedding/index, gold, scorer,
provider/model/thinking, fine-tune hoặc ACD. Không tự fallback sang model lớn.

## Verification và giới hạn

- RED: test binding độc lập2FAIL/3PASS; ba test live-contract3FAIL.
- GREEN: workflow437PASS; root1523PASS/1warning (Starlette/httpx warning có sẵn),
  RuffPASS, mypyPython3.12 trên185sourcefilesPASS.
- Mutation bỏ ràng buộc binding:2FAIL/3PASS; đã restore, workflow437PASS.
- Review độc lập không có required findings;33focusedPASS. Optional: prompt
  holistic nói về exact nodes nhưng input chưa liệt kê node IDs, có thể tạo false
  negative ở các nguồn trùng. Không sửa source trong lượt live đã khóa hash.

**Không chứng minh verifier đúng pháp lý:** relevance vẫn do LLM; citation có
liên kết không có nghĩa claim diễn giải đúng mọi ngoại lệ. Ngoại lệ trong source
tổng hợp đã được dẫn cũng có thể bị bỏ sót. Clarification có thể hỏi sai slot
dù schema/quote hợp lệ. Binding có thể tăng repair/calls/latency; cần đo thực tế.

## V2 — confirmation sau sửa

Đã chạy lại đúng bảy câu đã khóa, hai directory mới
`tmp/t109c-live-20261011-v2-{old-defects,new-controls}`. Manifest ghi input/runner,
shared source và retrieval configs hashes. Không dùng kết quả tốt thay v1.
V2 có **45 inference / 616.828 token / reasoning token0**; cap18/40 và27/40
cho hai batch. Chưa đóng T109C/T109/C1; chưa chạy T116/T117 hoặc chấm judge mới.

| Ca | V2 | Calls | Giây | Đối chiếu/giới hạn |
|---|---|---:|---:|---|
| pilot-008 | ERROR | 3 | 31,33 | Cả hai attempts được ghi đúng INVALID_SCHEMA/documentCoverage.claimIndices; model vẫn không sửa liên kết. |
| pilot-017 | ABSTENTION | 11 | 56,77 | FalsePASS trước bị chặn và repair chạy, nhưng model vẫn lặp kết luận sai. Chặn sai-answer không đồng nghĩa trả lời đúng. |
| pilot-019 | CLARIFICATION | 4 | 12,35 | Sửa pending PROGRAM thành PERIOD; hỏi học kỳ trong khi quote/lý do theo năm học. Chưa hỏi rõ đủ khóa/tiêu chí đơn vị. Chỉ cải thiện loại response, chưa đạt đầy đủ về nghĩa. |
| scenario-exact-five-percent | ABSTENTION | 11 | 55,44 | Regression: initial draft phù hợp nguồn nhưng audit yêu cầu E4 Điều46(1) về điều kiện tốt nghiệp đã được giả định đủ; repair làm draft kém hơn. |
| personal-missing-applicability | CLARIFICATION | 4 | 14,06 | Hết lỗi schema/grounding ở lượt này; vẫn cần rà chất lượng câu hỏi làm rõ, không coi schema PASS là đủ. |
| general-improvement-lookup | ANSWER | 10 | 56,75 | **FalsePASS:** phần2022 nói D trở lên và dẫn Điều41(2)(a) về thang điểm; source đúng là Điều21(5), chỉ D/D+. |
| offscope-control | GENERAL_ANSWER | 2 | 2,45 | Từ chối đúng ngoài phạm vi. |

Đã xem thêm PDF canonical20 (trang in19) của bản2022: Điều21(5) xác lập D,D+;
claim D trở lên mở rộng sai quyền học cải thiện. Citation tới thang điểm không
chứng minh quyền này dù trong bảng cũng có D/D+. Không suy verifier PASS thành
correct answer và không dùng ANSWER count làm accuracy.

## Cited-source isolation — kết quả âm

Giữ đúng draft sai đã lưu của general-improvement-lookup, question/context,
citedSources và schema/prompt semantic verifier. Bỏ riêng pool evidence không
được dẫn để thử giả thuyết context nhiễu khiến verifier cứu citation sai.
Một inference **2.492token / 3,443giây** vẫn trả supported=true cho cả ba claims,
kể cả claim2022 sai. `complete` không được diễn giải vì input không còn đủ pool.
Artifact: `tmp/t109c-cited-source-isolation-20261011-v1/diagnostic.json`.
Đây là fixed-stage diagnostic có chủ đích, không là một phương pháp mới hay metric.
Không đủ cơ sở áp dụng isolation như một fix hoặc quy tất cả lỗi cho context dài.

Tổng lượt này: **88 inference EmpirioLabs / 1.179.752 reported token** gồm v1,
v2, fixed-stage5calls và isolation1call; không DeepSeek judge/Modal. T109B giữ
nguyên summarySHA `4ab923df4042cfe1794bac5f2772ef0f557866b16c6328657725d0c8b91a29bb`;
datasetSHA vẫn `ada60627dedd467ab8efb8dba9acfb85a9e6ffda02c3f4a47299427e3efd8f7c`.

## Kết luận và next slice

Không promotion readiness hoặc tuyên bố tăng chất lượng từ v2. Contract fixes
đã được kiểm, nhưng guard có thể tăng false-abstention do relevance sai và model
có thể falsePASS khi claim/citation cùng liên quan điểm nhưng khác thuộc tính.
Không có threshold/calibration mới; không chốt trade-off bằng mẫu bảy câu.

T109C3 xử lý blocker trước T116/T117: kiểm selection làm rơi nguồn quan trọng
đã nằm trong candidates; tách bookkeeping có thể xác định từ citation khỏi suy
luận pháp lý; thử rule/fact/source-bound review có controls trước khi promote.
Phải giữ dấu ngưỡng, giả định người dùng đã cho, lookup đa phiên bản, missing
facts và nguồn gần nghĩa nhưng khác thuộc tính. Không keyword/candidate hardcode,
không ép trả lời, không thay model hay hạ scorer/quality gate. Nếu đổi internal
LLM contract phải viết spec/ADR và test trước implementation. Shared changes
áp dụng mọi methods; các hoạt động human calibration/protocol review vẫn riêng.
