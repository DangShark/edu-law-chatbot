# T121A — Củng cố và phép đo phân rã đóng góp

14/10/2026. **COMPLETE_DIAGNOSTIC — T113D2–D4 và T121A1–A4 đã hoàn tất trong
phạm vi consolidation/measurement/report. Chưa chứng minh Adaptive vượt baseline.**

## Kết quả chính và quyết định

45 grounded + 5 behavior, cùng development50 đã dùng phát triển. Strict là judge
provisional, không phải tỷ lệ đúng pháp lý được người rà xác nhận. Lỗi workflow
không bị loại khỏi mẫu số45. Không chọn PRE thay POST để báo điểm tốt hơn.

| Cấu hình | Recall@5 | MRR@5 | Context recall | Strict PRE | Strict POST | ERROR /50 |
|---|---:|---:|---:|---:|---:|---:|
| N Native Hybrid |54,07%|54,07%|59,26%|24/45|20/45 (44,44%)|15|
| H Hybrid nội bộ forced |51,85%|51,48%|56,30%|23/45|21/45 (46,67%)|7|
| T Hierarchy forced |52,22%|44,63%|60,00%|23/45|14/45 (31,11%)|17|
| A Adaptive thực |52,22%|50,74%|60,00%|24/45|19/45 (42,22%)|14|

Primary retrieval được chấm trên `metricContext` của last saved snapshot, **sau
luồng xử lý/gates**, có thể là clarification-only context khi chưa có draft.
Không mô tả bảng này như pure retriever-only score. Secondary read-only rescore
`rawMetricContext` bằng chính scorer cho thấy nhóm evidence đủ43/45N,43/45H,
45/45T,45/45A trước luồng cuối; mean group coverage97,78%/96,30%/100%/100% và
raw Recall@5 tương ứng90,37%/89,63%/87,78%/87,78%. Đây không thay primary,
không chứng minh đủ mọi tiền đề, ngoại lệ hoặc legal correctness.

### Paired comparison đã chốt trước live

Delta theo điểm phần trăm,45pairs/45families, bootstrap10.000/seed20261010;
99,1667%CI điều chỉnh sáu contrasts. Trong sample này mỗi family có một câu,
family bootstrap tương đương case-level resampling.

| A trừ cấu hình | Recall@5 delta [CI điều chỉnh] | Strict POST delta [CI điều chỉnh] |
|---|---:|---:|
| N |−1,85 [−11,85;6,67]|−2,22 [−15,56;11,11]|
| H |0,37 [−8,15;9,75]|−4,44 [−13,33;0,00]|
| T |0,00 [−2,96;2,96]|11,11 [0,00;24,44]|

Mọi adjustedCI chứa/chạm0: chưa có bằng chứng superiority sau điều chỉnh; không
suy ra equivalence. Riêng A−T Strict95%CI là[2,22;20,06] nhưng adjustedCI bắt đầu0;
không giấu khác biệt này hoặc chỉ chọn95%để tuyên bố thắng.

### Đóng góp hai nhánh và điểm nghẽn

- H/T POST:14cùng đạt Strict,7chỉH,0chỉT,24cùng không đạt,0unknown.
  Post-hoc best-of21/45vsA19/45; A bỏ lỡ hai ca073/078 theo outcome đã lưu.
  Không coi đây là nhãn lỗi router nhân quả hoặc trần chung khi pipeline đổi.
- PRE H/T:22cùng đạt,1chỉH,1chỉT,21cùng không đạt. Chưa thấy lợi ích bổ sung của
  T được bảo toàn đến POST trong mẫu này; không kết luận Hierarchy vô dụng toàn miền.
-53ERROR/200:52ởclarification_grounding,1ởgeneration. Các source audits xác nhận
  nhiều ca nguồn đã có nhưng quote sai own-node, chèn`...`, inputQuote chép quy
  định hoặc release sai schema. Còn có false clarification và hiểu sai điều kiện.
- Judge-rated PRE-pass→POST-fail/nonanswer: N4/H2/T9/A5; không có0→1 trong lượt
  chấm này. **Không gọi mọi1→0 là verifier làm mất câu đúng:** source audit146A/T
  phát hiện sai chương trình1/2 dù judge PREcho1. Verifier vừa có false support,
  vừa có scope-completeness quá rộng/nhạy cách gộp claim.
- Strict POST theo DIRECT/SYNTHESIS/SCENARIO: N10/13,7/10,3/22;
  H11/13,5/10,5/22; T8/13,2/10,4/22; A11/13,4/10,4/22.
  Không mining subgroup thuận lợi thành claim chính.
- Behavior type match/5: N2,H2,T3,A1, không phải semantic accuracy. Rà nguồn
  phát hiện cả hỏi thừa dù source-bound và negative corpus-wide quá mạnh.

**Disposition A4:** giữ Hybrid+Hierarchy+router, không promote cấu hình hoặc đổi
kiến trúc. Chỉ đề xuất một hypothesis tiếp theo **T113E, PROPOSED/chờ duyệt**:
shared question-bound answerability/answer-obligation scope. Phân biệt hỏi quy tắc
với quyết định cá nhân; dùng caller facts và decisive negative đúng; chỉ yêu cầu
căn cứ cần cho các ý hỏi/điều kiện/ngoại lệ. Giữ literal/ownership/caller-fact
guards, không bỏ verifier hoặc coi nguồn được truy xuất nào cũng phải dẫn.
Thiết kế controls/fixed-context/gates/budget mới trước implementation/live,
áp dụng cùng thay đổi cho baseline; không mở lại prompt sweep cũ.

T118/T119/T120 tiếp tục DEFERRED sau A4, không tự mở packing/retrieval/router
experiment. Chỉ trở lại router khi có lợi ích bổ sung đáng tin cậy của T trên
pipeline đã ổn định, không đòi hard-coded T-onlygain trên đúng reused50 này.
Nếu thử nghiệm chung không tạo lợi ích có thể xác minh thì dừng hướng đó và báo
negative/inconclusive, không tiếp tục sửa lặt vặt để ép thắng. T109/T116quality
và T121B/T122–T124final vẫn OPEN, không đánh dấu xong từ diagnostic.

### Chi phí và thời gian (50slot/method)

| Cấu hình | Qwen calls | Input tokens | Output tokens | Median / p95 giây |
|---|---:|---:|---:|---:|
| N |254|2.909.698|52.834|22,74 /45,34|
| H |238|2.572.505|38.203|18,49 /38,75|
| T |338|3.493.684|76.708|23,12 /58,54|
| A |285|3.006.154|59.517|15,99 /67,97|

Thinking0tokens. Latency là warm workflow trace total, loại cold init/hash/runner
overhead, p95nearest-rank; median thấp của A không chứng minh quality/cost tốt nhất.
Không có giáUSD hoặc đồng nhất wiretokens; whole information budget36KB chung
không đồng nghĩa payload đầy đủ bằng nhau.

Kết quả máy `tmp/t121a/summary-20261014.json`, SHA256
`162d7c1abcd9976a4f3f69efc8b3f3db276a7c208f89c4448608d8dd4d96885d`;
receipt `tmp/t121a/final-audit-20261014.json`. Exact inputs/outputs/journals/seals
đều giữ; saved judge response replay offline PASS, không gọi model lại. Rà AI đủ
24/24random pairs và targeted cases riêng bên dưới; không sửa gold/nhãn/điểm.

## Phạm vi đã hoàn tất

- T113D2/D3/D4: shared source/ID/error boundary, verification offline và snapshot;
  [receipt](t113d-consolidation-20261014.md). Giữ Hybrid + Hierarchy + router.
- T121A1: protocol/caps đã duyệt theo [ADR0087](../decisions/0087-branch-contribution-live-protocol.md).
- T121A2: 113 focused và 2.582 root tests PASS, một warning Starlette/httpx có sẵn;
  Ruff packages PASS, mypy Python3.12/240 source files PASS; review độc lập không
  còn critical live blocker. Judge audit replay raw responses offline, không
  gọi model lại; missing scores không được coi là đúng/sai hoặc bỏ khỏi cặp.

Freeze `tmp/t121a/protocol-20261014/freeze.json`:374input hashes, SHA256
`b3abbc5ff7f4eeca6f12ac6edb264d5cf922d05b17dd1cdd4358fface91b3668`.
Snapshot source552files `tmp/t121a/authored-source-20261014.zip`, SHA256
`45c2980eb7a43d2802c1a240184f08ddcd9642402305f224d06613da717870f6`.
Receipt offline `tmp/t121a/a2-verification-20261014.json`.

## T121A3 — thực hiện live

Smoke `tmp/t121a/smoke-20261014/`:8/8slots COMPLETE,
**PASS_DIAGNOSTIC_ONLY**,39Qwen calls,4handled workflow ERROR, không technical
issues/fatal stop. Các ERROR giữ nguyên, gate này không chứng minh đáp án đúng.
Mỗi method có ít nhất một grounded draft. Seal/hash/attempt audit PASS.

Development `tmp/t121a/development-20261014/`:200/200settled,
PASS_DIAGNOSTIC_ONLY,1115Qwen calls,53handledERROR,0technicalissues/stopReason.
Judge360/360stages:191SCORED/169NO_ANSWER,119uniqueinputs,82physicalcalls,
0evaluationfailures/unknowns;officialDeepSeek/LEGACY/temp0/thinkingdisabled.
Không mở batch mới/resume/reset/retry, không sửa source sau freeze. Tổng live
1154Qwen (39smoke+1115development) và82DeepSeek; không inference ngoài các batch.
Đã kiểm lại10protected hashes/canonicalPDFs, nguyên hồ sơ T117 và gold300.

## Rà AI từ saved sources — hoàn tất24/24, nhật ký checkpoint không sửa điểm

Frozen selection24case/method pairs tại
`tmp/t121a/source-review-selection-20261014.json`, seed20261014, chọn metadata-only
từ200plannedpairs trước judge. Đây không phải PASS-only sample; targeted smoke/
behavior review báo riêng. Không rà lại hoặc sửa gold300.

Independent AI review đã rà3selected pairs hiện có:

| Pair | Kết luận nguồn, không phải điểm judge |
|---|---|
| pilot-073/N | Answer GPA tích lũy2010 vs GPA học kỳ2014/2022 có nguồn hỗ trợ: Điều50(2)/2010 p49;42(2)/2014 p43;45(2)/2022 p48. |
| pilot-012/T | Off-task: hỏi khóa áp dụng nhưng đáp phạm vi điều chỉnh; verifier cho supported/complete/applicable PASS.2010Điều57(1) và2022Điều51 có trong context;2014Điều47(1) thiếu. Không trả QH2010/QH2014/từ2022 và ngoại lệ. Calls107–110 giữ trace planner/generator/verifier/audit. |
| pilot-287/A | Nguồn Điều28(1)(d)/2022 p29 đã có E1; đang bị cảnh báo là điều kiện quyết định về chuyển ngành. Model gán quote cho clause thay vì point, chèn `...`, rồi lấy quy định làm caller inputQuote; guard chặn có căn cứ, không phải thiếu corpus. Calls298/301/302. |

Targeted smoke/behavior review:

- pilot129cả4: “chậm nhất một ngày” được Điều38(4)/2022 p40 hỗ trợ; citation
  đúng node/document/page theo canonical Tree.
- pilot276N/H: DECISIVE_FACT.inputQuote chép quy định chứ không phải dữ kiện
  người hỏi; T/A gán quote của Điều19(1)(c)/2014 p17 cho clause1 chỉ có heading.
  Cả4ERROR trước generation, nguồn đúng có trong context; không nới ownership/
  caller-fact guard để biến thành answer.
- pilot019N: quote tự rút gọn bằng`...`, không có trong shown/canonical;
  A/T/H hỏi PERIOD có cơ sở nhưng reason áp dụng ngưỡng sai và bỏ thông tin
  phiên bản/tiêu chí đơn vị.Điều41(1)(a)/2014 p42:1,35không dưới1,20nhưng dưới1,40;
  Điều49(1)/2010 p48 dùng GPA học kỳ, không GPA tích lũy. Type agreement không
  chứng minh clarification đầy đủ/đúng nghĩa.

Các nhận định trên là USER_DELEGATED_AI trên canonical Tree/saved traces, không
human legal certification hoặc lượt xem PDF trực quan mới. Chưa suy rộng tỷ lệ
chất lượng từ vài ca này. Tiếp tục đo nguyên freeze trước khi chọn hypothesis.

Bổ sung random pair thứ4 `pilot267/H`: false clarification. Câu hỏi đã nói học
kỳ cuối khóa, khóa2016/chương trình chuẩn/còn9tín chỉ. Điều20/2014 p18 loại học
kỳ cuối khỏi ngưỡng14; E1 đã có nguồn. Model lại hỏi học kỳ cuối năm2016 hay đầu
2017: nhầm khóa tuyển sinh với thời điểm học và cuối khóa với cuối năm. Quote
binding đúng nhưng reasoning sai (calls366–368).

Targeted `pilot146` đủ4methods, không gộp vào random sample:

- A/T trả ABSTENTION sau repair, nhưng draft có lỗi thật: thời gian tối đa ghi
  chương trình2 thay vì chương trình1, trái Điều26(5)/2022 p25 đã trong E11.
  Semantic verifier vẫn supported=true qua3lượt mỗi method (A387/390/393;
  T399/402/405). Không gọi các draft này là đúng vì có nguồn hoặc verifierPASS.
- Gate chặn thực tế A/T vì E21Điều47(1)/2022 vàE31Điều44(1)/2014 (lịch hội đồng),
  không phải lỗi chương trình1/2. Holistic ghi relevant=true,covered=true nhưng
  thiếu explicit citation-link vẫn bị UNCOVERED_RELEVANT_EVIDENCE. Lịch hội đồng
  không cần cho ý hỏi điều kiện đặc thù chương trình2/mốc02năm; dấu hiệu scope
  completeness quá rộng, không đồng nghĩa retrieval thiếu nguồn.
- N PRE đã trả đúng ý cốt lõi; repair chỉ lặp mốc02năm mà final audit chuyển
  FAIL→PASS, không bổ sung nguồn từng bị yêu cầu. H cũng đúng các ý đặc thù nhưng
  bị chặn vì không dẫn thêm Điều43/2014 về điều kiện tốt nghiệp chung.
- Nguồn cốt lõi: Điều24(6)/2014 p25;Điều26(7),Điều26(5)/2022 p25. Hiện tượng
  false support, overbroad completeness và repair instability tách riêng;
  không nới gate hoặc sửa kết quả trong batch đang khóa.

Random pairs5–7 đã rà, đều source-supported trong phạm vi câu hỏi:

- `pilot114/H`: ít nhất15tín chỉ, Điều13(2)(b)/2014 p12; citation covered granular
  đúng, không nhầm chương trình tài năng30tín chỉ; PRE=POST,calls436–439.
- `pilot084/H`: nghỉ do động viên vào lực lượng vũ trang không tính thời gian tối
  đa, Điều33(3)(a)/2014 p33; không nhầm nghỉ cá nhân; PRE=POST,calls506–510.
- `pilot229/H`:8,4đã làm tròn→B+ theoĐiều41(2)(a)/2022 p43;B+→3,5 theoĐiều43(1)
  p45; không cần tự tính GPA weighted vì dữ kiện đã cho điểm tổng hợp;PRE=POST,
  calls516–520. Các nhận định vẫn là AI review, không thêm điểm judge thủ công.

Random pairs8–10:

- `pilot077/N`: kết luận không miễn toàn bộ GDQP-AN được Điều30(1)(c)/2010 p29
  hỗ trợ; chỉ miễn thực hành kỹ năng quân sự. Source còn yêu cầu vẫn dự kiểm tra/
  thi đầy đủ, đáp án có thể nói rõ hơn nhưng không khẳng định được miễn thi.
- `pilot256/H` và`pilot256/N`: ERROR trước generation dù E1 có ngưỡngGPA2,00/
  2,50 theo Điều32(1)(b)/(2)(b),p31. Model hỏi PROGRAM và gán ngưỡng theo loại
  chương trình thay vì đơn vị đang học; quote chèn`...`; correction H inputQuote
  null, N gán point_b cho clause2 và chép quy định thành caller fact. Guard reject
  có căn cứ. Câu “trường công lập Hà Nội” không tự nói ngoàiĐHQGHN: nếu cần làm
  rõ phải hỏi đơn vị/tên trường, không loại chương trình. Không relabel gold.

Đến checkpoint này đã rà10/24random pairs; phần còn lại chờ outputs, không được
gọi toàn bộ24đã rà hoặc suy tỷ lệ human-verified từ số này.

Random pairs11–12 `pilot005/H,A`: nguồn Điều22/2022 p21 đã đủ để trả nguyên tắc
được xem xét công nhận, không tự động; đơn vị/hội đồng quyết định theo đối sánh.
H call663 nhận ra không cần hỏi nhưng thiếu pending release; correction664 đổi
sang hỏi PROGRAM không cần thiết cho câu hỏi nguyên tắc. A calls668/669 quote
ghép`...`/DECISIVE_FACT.inputQuote null; reason còn khái quát25%cho mọi học phần
nước ngoài, trong khi25%riêng trao đổi sinh viên (clause4), chung50%ở clause3/có
ngoại lệ giáo viên. A ERROR/H CLARIFICATION đều không do thiếu nguồn. Không nới
schema để release reasoning sai phạm vi được chấp nhận. Tổng12/24đã rà.

Random pairs13–14 `pilot029/N,H`: source-supported, PRE=POST.Điều43(3)/2010 p43,
35(3)/2014 p36,38(3)/2022 p40 cùng quy định lịch thi chính thông báo ít nhất1tháng,
thi phụ ít nhất1tuần. N trả không thay đổi; H liệt kê cùng mốc cho cả3phiên bản.
Citation granular đúng từ native chunk/aggregate article; không repair/clarification.
Tổng14/24đã rà, chưa suy tỷ lệ correctness của toàn tập.

Random pair15 `pilot067/T`: ba nhóm căn cứ cốt lõi được hỗ trợ bởi Điều33(1)(a)/
2010 p31,25(1)(a)/2014 p25,27(3)(a)/2022 p27. Giữ đúng GPA học kỳ2010 vs GPA
các học phần2014/2022, PRE=POST/citation đúng. Tuy nhiên bỏ qualifier “chưa bị
buộc thôi học” trước nghĩa vụ chuyển về chương trình chuẩn, làm câu diễn đạt
rộng hơn nguồn nếu đọc tuyệt đối. Không coi verifierPASS là đủ mọi điều kiện.

Random pairs16–17:

- `pilot090/A`: unnecessary clarification dù C+đã vi phạm ngưỡngB của
  Điều27(4)(a)/2022 p28, E1đã có nguồn và caller giả định đủ điều kiện khác.
  Calls768/769 hỏi SUBJECT rồi PROGRAM, không xử lý decisive negative. Correction
  sửa quote ownership nhưng không sửa logic answerability. Không thiếu retrieval.
- `pilot129/A`: development slot riêng được rà, đúng chậm nhất1ngày theo
  Điều38(4)/2022 p40, PRE=POST/noissues; không lấy smoke thay cho development audit.
  Tổng17/24random đã rà, không phải human legal certification.

Random pair18 `pilot295/T`: ERROR dù E1Điều44(1)/2022 p47đủ nguồn. Caller đã nêu
đơn vị chỉ chọn GPA học kỳ và GPA đạt;25tín chỉFkhông tự động cảnh báo riêng khi
không chọn tiêu chí đó. Model vẫn coiF>24tự kích hoạt, hỏi PERIOD; planner bỏ
policy callerđã nêu. Calls810/811quote tự chèn`...`/gán point_c cho clause1.
Guard ownership/literal chặn đúng; lỗi answerability/applicability bỏ qua giả
định quyết định. Tổng18/24đã rà;6pairs còn lại chờ ở checkpoint.

Random pair19 `pilot195/A`: cần làm rõ có cơ sở vì chỉ GPA2,40không đủ kết luận
tốt nghiệp/missingversion,program,otherconditions. Nhưng calls858/859 gán quote
GPA2,50củaĐiều51(1)(d)/2010 p49cho own clause1 chỉ là câu mở đầu; guard reject
đúng, ERROR. Câu hỏi làm rõ còn nêu “thạc sĩ” ngoài corpus đại học và reason
mâu thuẫn về chương trình chuẩn. Không gộp ca này với unnecessary clarification;
không thiếu nguồn nhưng source-address/semantic expression sai. Tổng19/24đã rà.

Random pairs20–21:

- `pilot251/T`: ERROR dù Điều28(1)/2010 p26ở E1nêu khối đăng ký không tính kỹ năng
  mềm vàpoint_a minimum14tín chỉ cho chương trình chuẩn/kỳ chính.12chuyên môn+
  3kỹ năng mềm không thành15được tính. Model hỏi PROGRAM dù đã nêu chuẩn, hỏi
  user cung cấp ngưỡng phải tra, planner lệch sang tín chỉ tốt nghiệp; quote
  minimum14của point_a gán clause1. Có ngoại lệ chuẩnVLVH/thủ trưởng, không được
  suy mọi đăng ký dưới14tự động hợp lệ hoặc bỏ điều kiện kỳ chính.
- `pilot215/A`: unnecessary clarification; hỏi quy tắc bảo lưu/nội dung/điểm và
  thẩm quyền, không yêu cầu công nhận một môn cụ thể. E1Điều25(2)/2022 p24đủ
  ngưỡng80%/D,50–<80%,<50%/chưa học; E3clause3nêu thủ trưởng quyết định. Call981
  hỏi PROGRAM/tên ngành, bỏ cả hai ý dù nguồn đủ; quote literal đúng không làm
  cho necessity reasoning đúng. Tổng21/24đã rà,3pairs cuối chờ outputs.

Random pair22 `pilot263/N`: ERROR dù E1Điều43(4)(b)/2010 p43đủ quy tắc phòng thi
trên25sinh viên cần ít nhất2cán bộ. Caller đã nêu tự luận/30sinh viên/1cán bộ,
không cần hỏi PROGRAM. Call1042quote ghép heading vào own point_b;1043đã suy
đúng30>25/ít nhất2nhưng inputQuote chép quy định thay dữ kiện caller. Guard chặn
đúng; model có căn cứ và kết luận ở correction nhưng không hoàn tất release.
Tổng22/24đã rà,197/Hvà279/Nchờ ở checkpoint.

Random pair23 `pilot197/H` (INSUFFICIENT_EVIDENCE): POST ANSWER không bịa số ngày
nhưng khẳng định “cả3quy chế không quy định” mạnh hơn proof của các citations.
Điều28(7)/2010 p28,20(7)/2014 p20,21(6)/2022 p20chỉ nêu thông báo kết quả khi
đăng ký bảo đảm minimum, không chứng minh absence toàn văn. Calls1093/1094:
3claims bị unsupported; repair1095gộp thành1claim gần như cùng nội dung/sources,
1096/1097chuyểnPASS. Đây là sensitivity theo gộp claim, không phải thêm căn cứ.
Không thực hiện negative-search toàn văn mới, không relabel gold.

Random pair24 `pilot279/N`: ERROR trước generation. E1Điều32(4)(b)/2014 p32nêu
trao đổi giấy nháp→cảnh cáo/trừ50%; correction1110lại chọn điểm a khiển trách/
25%, dù hành vi callerđã rõ. inputQuote null/release schema reject; nếu nới
release có nguy cơ trả25%sai thay50%. Nguồn đủ, lựa chọn rule/action sai.

**Đã hoàn tất24/24frozen-random pairs:**11ANSWER,4CLARIFICATION,9ERROR,0ABSTENTION.
Trong11ANSWER:8supported ý cốt lõi trong phạm vi audit;1thiếu qualifier(067/T),
1off-task(012/T),1negative corpus-wide quá mạnh(197/H).4clarification đều có dấu
hiệu hỏi thừa/đọc sai intent/caller facts.9ERROR giữ nguyên mẫu số,195/Athực sự
cần clarification nhưng chưa hoàn tất contract. Không trình bày8/24hay11/24là
human-verified accuracy: sample method-pairs nhỏ/reused/có cặp cùng câu, source
là canonical Tree và saved traces, chưa PDF visual review mới. Targeted smoke/
019/146báo riêng, không cộng vào24. Không sửa nhãn hoặc điểm judge theo rà AI.

## Đối chứng và diễn giải

N native Hybrid, H internal Hybrid forced, T Hierarchy forced, A actual Adaptive;
không gọi forced Hierarchy là Graph baseline. N dùng native retrieval nhưng common
answer workflow, không phải phép đo lại legacy native generator. Cùng shared analysis/generation/
verifier và profile; forced H/T không fallback. Fresh analysis có thể biến động,
nên đây không phải fixed-analysis retrieval-only causal ablation.

Development50 đã dùng phát triển, không held-out. Judge official DeepSeek/LEGACY/
temperature0 là provisional, không human legal certification. Selected evidence
budget36.000UTF8bytes không có nghĩa same wire tokens. H/T oracle chỉ post-hoc
diagnostic, không policy runtime hoặc kết quả chắc chắn có thể đạt.

T121A4 COMPLETE_DIAGNOSTIC: report/paired/source audit/disposition đã xong;
không tự promote hoặc cam kết Adaptive vượt baseline. Quyền live batch này đã
dùng xong, không mở lại bằng tên folder/reservation khác. T113E chỉ PROPOSED.
