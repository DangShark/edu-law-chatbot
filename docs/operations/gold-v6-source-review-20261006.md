# T90 — Review chất lượng 50 scenario v6 theo ba quy chế

Cập nhật liên kết T95: ba dataset riêng đã gộp và xóa; link dataset dưới đây
trỏ file 300 hiện hành. Phạm vi/hash/caseId trong báo cáo vẫn là nguồn lịch sử;
tra [mapping T95](gold-300-merge-20261006.manifest.json) trước khi đối chiếu.

Ngày 06/10/2026. **AUDIT_COMPLETE / NOT_READY_FOR_GOLD_AS_IS / V6_HUMAN_REVIEW_PENDING**.

**Follow-up T91:** theo yêu cầu sửa của người dùng, đã tạo
[scenario candidate v9 riêng](../../data/benchmarks/gold-300-candidates-v1.json).
[Báo cáo sửa 50 ID và verification](gold-scenario-v9-corrections-20261006.md).
V6 và các thống kê review trước sửa bên dưới giữ nguyên; chưa có benchmark
v9 mới hoặc user approval cho scenario v9.

**V6 cần sửa trước khi chốt làm gold.** Đã kiểm đủ `pilot-201`–`pilot-250`:
question/dữ kiện, referenceAnswer, requiredClaims, prohibitedClaims, evidence
và từng phương án allOf. Không sửa v6, không chạy retrieval/generation/judge
hay Modal; không dùng output RAG để quyết định nhãn.

| Mức review nội dung | Đạt | Cần sửa |
| --- | ---: | ---: |
| Riêng referenceAnswer | 43 PASS | 7 PARTIAL |
| C1: đáp án + claims + bằng chứng đủ nghĩa | 29 PASS | 21 REPAIR |
| Bản ghi nguyên trạng, gồm metadata | 0 | 50: tất cả cần sửa requestedRegulationYears |

PASS là chưa thấy lỗi nội dung trọng yếu trong phạm vi hỏi theo review của
assistant, không phải Accuracy chatbot, Recall hay đồng thuận nhiều người.
Bảy PARTIAL chủ yếu thiếu tiền đề/ngoại lệ để chốt kết luận; không đồng nghĩa
bảy quy tắc hay bảy phép tính số học đều sai.

## T90A — V8 đã chốt, v7 đã xóa

Đã ghi nguyên văn xác nhận người dùng “tôi chốt bản v8 mới rồi nhé, xóa bỏ
bản cũ v7 đi” vào [manifest v8](../../output/archives/benchmark-history-20261006/gold-50-candidates-v8.manifest.json)
và [dataset lock](../../output/archives/benchmark-history-20261006/gold-50-candidates-v8.lock.json).
V8 hiện USER_APPROVED_DATASET_LOCKED; SHA-256 vẫn
`95cf95cbcd976ff612380a8ded9cf931dea4f519937729a2555fce4221993525`.
Approval này áp dụng toàn phiên bản v8; không suy người dùng đã review từng
câu riêng hay đã có điểm benchmark mới. Schema candidate vẫn giữ nhãn cố định
CANDIDATE_UNREVIEWED; approval và khóa hash nằm ở record bên ngoài.

Đã xóa đúng `data/benchmarks/gold-50-candidates-v7.json` theo yêu cầu.
[Deletion receipt](../../output/archives/benchmark-history-20261006/gold-50-candidates-v7.deletion.json)
giữ hash trước xóa. Changelog T89 và snapshot/results T87/T88/T89 được giữ
làm lịch sử; không xóa file ở workspace D:\KLTN hoặc sửa các kết quả cũ.

## Input, nguồn và cách đọc

Input: [gold-scenario-50-candidates-v6.json](../../output/archives/benchmark-history-20261006/gold-scenario-50-candidates-v6.json).
SHA-256 `55372c5306080dc7db4bfaa1deb7467658b251f17fc05d60b213857e7684034c`; sau review không đổi.

Theo yêu cầu người dùng, dùng Markdown hiện có để đọc 40 trang tương ứng
qua các PAGE markers. Front matter của từng Markdown trỏ đúng PDF canonical
và hash đang khóa. Markdown là artifact trích xuất, không phải quy chế thứ tư
và không phải căn cứ để thay trang/citation canonical. Các bảng, scope, công
thức và ngoại lệ còn cần xác nhận được kiểm bằng 7 ảnh trang PDF gốc.

| Quy chế | Markdown đã đọc | PDF đã kiểm thêm |
| --- | --- | --- |
| 3079/2010 | [Markdown](../../data/interim_markdown/documents/vnu_qd_3079_2010.md): 11 trang | [Canonical](../../data/main_data/canonical/3079_2010_quy_che_dao_tao_dai_hoc_trich_tu_phan_I.pdf): trang 32, 35 |
| 5115/2014 | [Markdown](../../data/interim_markdown/documents/vnu_qd_5115_2014.md): 15 trang | [Canonical](../../data/main_data/canonical/5115_2014_quy_che_dao_tao_dai_hoc.pdf): trang 27, 38 |
| 3626/2022 | [Markdown](../../data/interim_markdown/documents/vnu_qd_3626_2022.md): 14 trang | [Canonical scan](../../data/main_data/canonical/3626_2022_quy_che_dao_tao_dai_hoc_ban_scan.pdf): trang 18, 38, 47 |

Trang là **PDF 1-based**, không phải số in. Inventory và hash nguồn đầy đủ
nằm trong verification; không tuyên bố đã đọc ảnh mọi trang của ba PDF.
[Tiêu chuẩn C1–C4](../../data/benchmarks/gold-pilot-standards-v1.md) và
[acceptance T90](../../tasks/gold-v6-source-review-plan.md) quyết định cách kiểm.

## Những vấn đề cần sửa

### 1. Bảy câu chưa đủ tiền đề hoặc thiếu giới hạn kết luận

| ID | Vấn đề quyết định | Hướng sửa |
| --- | --- | --- |
| 210 | Điểm trung bình dùng xét không xác định là trung bình học kỳ; nguồn yêu cầu loại này, cùng đạo đức/kỷ luật tốt. | Nêu loại điểm và điều kiện đạo đức/kỷ luật; giữ xét theo chỉ tiêu. |
| 218 | 20 là tổng tín chỉ, chưa biết có môn bị loại khỏi cap 18 không. | Nêu 20 đều thuộc phạm vi tính cap hoặc trả điều kiện theo số hợp lệ; thêm phạm vi Điều 20 khoản 1. |
| 224 | Kết luận Không chưa giới hạn diện chuyển trường thông thường; nguồn có trường hợp đặc biệt do Giám đốc quyết định. | Nêu chưa đủ diện thông thường; thêm khoản 2 chứa scope/ngoại lệ. |
| 233 | Học kỳ lịch thứ 13 chưa chắc đã vượt số kỳ tính vào hạn nếu có nghỉ quân đội/điều trị được loại trừ. | Nêu đã dùng đủ 12 kỳ được tính và không có thời gian loại trừ, hoặc trả có điều kiện. |
| 234 | Kế hoạch riêng kỳ này không tự là khối lượng trung bình một kỳ; còn thiếu kỳ chính/không cuối/phạm vi tín chỉ. | Nêu đủ tiền đề trước phép 2/3×18=12; chính prohibitedClaims đang loại kỳ cuối nhưng question chưa loại. |
| 235 | Tương tự nhầm kế hoạch riêng kỳ với trung bình; 28 tín chỉ chưa chắc đều được tính cap. | Nêu trung bình 18, kỳ chính không cuối và 28 thuộc phạm vi tính; khi đó 27 mới là cap xác định. |
| 243 | 34 là số chính xác chỉ khi không có nhóm loại trừ nào khác trong 40; kết luận năm nhất vẫn đúng vì số hợp lệ ≤34. | Bổ sung không có GDQP/kỹ năng bổ trợ khác, hoặc chấp nhận kết luận ≤34 và năm nhất. |

Không chấm một câu trả lời có điều kiện/hỏi thêm hợp lý thành sai chỉ vì
gold đã ngầm giả định các dữ kiện trên. Phép tính đúng chưa đủ khi biến đầu
vào hoặc phạm vi tín chỉ chưa được xác định.

### 2. Nhóm bằng chứng chưa luôn chứa phạm vi và hậu quả

Ví dụ **246**: điểm 44.2a chỉ nói số lần cảnh báo vượt giới hạn. Câu
“sinh viên bị buộc thôi học nếu thuộc một trong các trường hợp” nằm ở khoản
44.2. Gold đang chưa yêu cầu đoạn này, nên có thể credit tìm đủ nhóm dù
chưa có câu nối điều kiện với buộc thôi học.

Tương tự, **249/239** cần heading 27.2 để giữ phạm vi tài năng/chất lượng
cao; **250** cần câu mở 29.2 để biết ngưỡng 2,50 thuộc chiều chuyển vào;
**206** có khoản 2 trong evidence nhưng nhóm của claims ngưỡng vẫn chỉ
tham chiếu điểm b. Phải sửa cả supportOptions, không chỉ thêm evidence rời.

Đây là việc bổ sung **đoạn thực sự mang scope/điều kiện/hậu quả**, không
phải bắt lấy tất cả ancestors hoặc mọi cross-reference. Ví dụ 221 và 230
leaf đã tự chứa đủ phạm vi/hậu quả nên không cần thêm parent chỉ vì node
là một điểm. Câu 214 hỏi phân biệt vắng có lý do/không lý do; khoản 9 trực
tiếp đủ hỗ trợ ý hỏi đã giới hạn, bổ sung khoản 2 là hữu ích nhưng không
được tự biến mọi dẫn chiếu thành nhãn bắt buộc.

**242** có vấn đề locator: PDF xác nhận đoạn không tính thời gian cho
a/b/c là đoạn chung cuối khoản 3. Index hiện gắn đoạn đó vào point_d;
quote đúng nhưng tên điểm d có thể làm người đọc nhầm đây chỉ là nghỉ cá
nhân. Cần mô tả locator là đoạn cuối khoản 3 và giữ node/provenance trích
xuất rõ ràng; review này không tự sửa index hoặc corpus.

### 3. Metadata C2 và lịch sử sinh/duyệt

- Cả 50 câu nêu khóa tuyển sinh, không yêu cầu trực tiếp năm quy chế. `requestedRegulationYears` phải là `[]`, giữ cohort và basis theo điều hiệu lực.
- Phân văn bản theo cohort hiện đúng trong corpus khóa: 16 case/2010, 17/2014, 17/2022; nguồn hiệu lực là 57.1/3079 PDF54, 47.1/5115 PDF47, 51/3626 PDF53.
- Không có lỗi schema, hash/path/page hoặc quote so với index trong 61 entries. Kiểm này không thay việc đọc ý nghĩa/phạm vi legalLocation.
- V6 vẫn CANDIDATE_UNREVIEWED; chưa có quyết định người dùng chốt v6. Model/prompt/thời điểm sinh chưa được xác lập từ candidate file; cần ghi provenance thực khi chốt.

### 4. Phạm vi scenario và trùng họ

Phân bố hiện có: 50 SCENARIO_CALCULATION/NATURAL; 40 SINGLE_PASSAGE và
10 MULTI_PASSAGE_ONE_DOCUMENT; PROSE 48, TABLE 3, EXCEPTION 42 (tags có
thể chồng lấn), không có FORMULA tag hoặc MULTI_DOCUMENT. Đây có thể là
tập chuyên biệt đo vận dụng tình huống; không cần ép từng câu thành đủ mọi
dạng. Nó chưa thay bộ benchmark toàn diện có so sánh nhiều quy chế/hỏi
làm rõ/thiếu nguồn. Nhãn EXCEPTION cần được hiểu cùng nguồn, không có
nghĩa có 42 tình huống ngoại lệ hoàn toàn độc lập.

Không trùng question nguyên văn trong v6, với pilot200 hoặc v8. Tuy
nhiên có near-paraphrase/same-rule-family đã kiểm thủ công; cùng node
chỉ dùng tìm cặp nghi vấn, không tự là bằng chứng hai câu trùng nghĩa:

| V6 | Bộ/câu đối chiếu | Nhận xét |
| --- | --- | --- |
| v6 pilot-232 | pilot200 pilot-047 | NEAR_PARAPHRASE: Cùng hủy lớp dưới số lượng tối thiểu và đăng ký học phần khác khi chưa đủ khối lượng. |
| v6 pilot-240 | pilot200 pilot-056 | NEAR_PARAPHRASE: Cùng trần 0,20 điểm công bố và thẩm quyền quy định mức cụ thể. |
| v6 pilot-216 | v8 pilot-259 | NEAR_PARAPHRASE: Cùng khóa 2012, chưa qua A tiên quyết, muốn học B; F và trượt là hai diễn đạt cùng tiền đề. |
| v6 pilot-246 | v8 pilot-260 | NEAR_PARAPHRASE: Cùng ba cảnh báo liên tiếp vượt giới hạn tối đa hai; v6 nêu thêm giới hạn đơn vị. |
| v6 pilot-243 | v8 pilot-261 | RELATED_RULE_FAMILY_NOT_IDENTICAL_CASE: Cùng xét năm đào tạo chuẩn theo ngưỡng 35; v6 có thêm phép loại tín chỉ. |
| v6 pilot-234 | v6 pilot-235 | RELATED_RULE_FAMILY_NOT_IDENTICAL_CASE: Cùng mức trung bình 18 ở quy tắc 2/3–3/2, kiểm hai biên khác nhau. |

50 family IDs khác nhau chưa chứng minh 50 họ độc lập. Trước khi gộp/split
benchmark cần review các họ liên quan và không để biến thể sát nhau xuất
hiện ở cả development và test. Đây là các ví dụ đã xác nhận, không phải
kết quả review tương đồng ngữ nghĩa exhaustive mọi cặp.

V6 đã dùng trong T85/T86 để đánh giá và chẩn đoán cải tiến. Dù sửa nhãn
và được chốt đúng nguồn, nó phù hợp gold cho regression/development,
không tự trở thành held-out độc lập để chứng minh phương pháp vượt baseline.
Gold nội dung đúng và tập test độc lập là hai thuộc tính khác nhau.

## Verification và ảnh hưởng tới số cũ

- 50 ID/questions duy nhất, JSON Schema 50/50 PASS; evidence/claim IDs và tham chiếu hợp lệ, không có evidence mồ côi.
- 61 evidence entries/58 node duy nhất, 118 claim groups đọc được bằng API công khai; page trong source range, document/path/hash và normalized quote đều khớp.
- Input v6/schema/citation tree/ba Markdown/ba PDF giữ nguyên hash; 171 frozen runtime/config/index inputs vẫn khớp T87.
- 43 output files ở các run T85/T86/T87 được fingerprint, giữ nguyên qua đóng report; không chấm lại hoặc sửa kết quả cũ.
- V8 được user chốt và hash không đổi; active v7 đã xóa đúng file. Không có network/Modal/judge call.
- Số retrieval/answer T85/T86 vẫn là số theo nhãn v6 cũ; audit này chưa tính được điểm sau sửa hoặc mức giảm cụ thể. Nhóm căn cứ thiếu và tiền đề ngầm có thể làm điểm cũ không phản ánh đầy đủ chất lượng pháp lý.

Artifacts: [50 review records](../../output/archives/workspace-artifact-history-20261006/curation/t90/review-records.json),
[review manifest](../../output/archives/workspace-artifact-history-20261006/curation/t90/review-manifest.json),
[metadata audit](../../output/archives/workspace-artifact-history-20261006/curation/t90/metadata-audit.json),
[verification](../../output/archives/workspace-artifact-history-20261006/curation/t90/verification.json),
[overlap examples](../../output/archives/workspace-artifact-history-20261006/curation/t90/overlap-review.json).
Lệnh offline đã chạy: `.venv/Scripts/python.exe tmp/t90/prepare_review.py`,
`tmp/t90/author_review.py`, `tmp/t90/verify_review.py`.

Hướng xử lý: giữ v6 và scores lịch sử, sửa một phiên bản mới với change log;
chốt question/claims/groups/metadata và review họ câu trước khi chạy đồng
đều các hệ thống trên cùng phiên bản. Task này chỉ review, chưa sửa v6.

## Review từng câu

C1 PASS dưới đây chưa có nghĩa metadata đã đạt hoặc người dùng đã duyệt v6.

### pilot-201 — Answer PASS / C1 PASS

**Phát hiện:** Điều 28 khoản 1 loại kỹ năng mềm khỏi phép đếm; 12 tín chỉ không đạt mức thông thường 14. Câu hỏi chỉ hỏi cộng/đủ mức tối thiểu, không yêu cầu kết luận hồ sơ chắc chắn vi phạm.

**Hướng xử lý:** Giữ kết luận về phép đếm. Có thể nêu rõ ngoại lệ được thủ trưởng đồng ý học ít hơn; không biến đáp án thành lệnh cấm mọi đăng ký dưới 14.

**Nguồn đã đối chiếu:**

- Điều 28, Khoản 1; PDF 26; `node:vnu_qd_3079_2010:attached_regulation:article_28:clause_1`.
- Điều 28, Khoản 1, Điểm a; PDF 26; `node:vnu_qd_3079_2010:attached_regulation:article_28:clause_1:point_a`.

### pilot-202 — Answer PASS / C1 PASS

**Phát hiện:** 10 ngày nằm trong hai tuần đầu kỳ chính; Điều 28 khoản 3c cho đổi lớp, không dùng một tuần của kỳ phụ.

**Hướng xử lý:** Giữ nội dung và căn cứ hiện tại.

**Nguồn đã đối chiếu:**

- Điều 28, Khoản 3, Điểm c; PDF 27; `node:vnu_qd_3079_2010:attached_regulation:article_28:clause_3:point_c`.

### pilot-203 — Answer PASS / C1 PASS

**Phát hiện:** D+ đạt từ D; tự chọn tự do được ghi bảng điểm nhưng không tính trung bình học kỳ/tích lũy theo Điều 28 khoản 2d.

**Hướng xử lý:** Giữ nội dung và căn cứ hiện tại.

**Nguồn đã đối chiếu:**

- Điều 28, Khoản 2, Điểm d; PDF 27; `node:vnu_qd_3079_2010:attached_regulation:article_28:clause_2:point_d`.

### pilot-204 — Answer PASS / C1 PASS

**Phát hiện:** Quy chế 2010 cho cải thiện môn đạt D trở lên; đã chấp nhận đăng ký thì hủy điểm cũ và thay điểm lần cải thiện, nên C thay B. Không áp ngưỡng D/D+ của hai bản sau.

**Hướng xử lý:** Giữ tiền đề đăng ký đã được chấp nhận; nếu mở rộng hỏi quyền đăng ký thì phải thêm giới hạn một lần cho mỗi môn.

**Nguồn đã đối chiếu:**

- Điều 28, Khoản 5; PDF 27; `node:vnu_qd_3079_2010:attached_regulation:article_28:clause_5`.

### pilot-205 — Answer PASS / C1 REPAIR

**Phát hiện:** Kỳ hai chưa thuộc kỳ ba–bảy. Tuy nhiên node điểm a chỉ là một phần danh sách điều kiện; group chưa có khoản 1 xác lập đối tượng sinh viên đang học tại đơn vị ĐHQGHN và điều kiện đăng ký bằng kép.

**Hướng xử lý:** Thêm Điều 32 khoản 1 vào nhóm cùng khoản 1a; không tự thêm các điều kiện khác thành claims bắt buộc khi chỉ xét thời điểm.

**Nguồn đã đối chiếu:**

- Điều 32, Khoản 1, Điểm a; PDF 31; `node:vnu_qd_3079_2010:attached_regulation:article_32:clause_1:point_a`.

**Đoạn cần bổ sung/giữ phạm vi khi sửa:**

- `node:vnu_qd_3079_2010:attached_regulation:article_32:clause_1`.

### pilot-206 — Answer PASS / C1 REPAIR

**Phát hiện:** Loại điểm trong question đúng là trung bình học kỳ; 2,40<2,50. Evidence có khoản 2 nhưng claims ngưỡng/áp dụng chỉ liên kết điểm b, mất đoạn xác định nhóm công lập Hà Nội và nhánh điều kiện bổ sung.

**Hướng xử lý:** Với claims 2/3, nhóm allOf phải gồm khoản 2 + điểm b; không chỉ chấm có số 2,50.

**Nguồn đã đối chiếu:**

- Điều 32, Khoản 2; PDF 31; `node:vnu_qd_3079_2010:attached_regulation:article_32:clause_2`.
- Điều 32, Khoản 2, Điểm b; PDF 31; `node:vnu_qd_3079_2010:attached_regulation:article_32:clause_2:point_b`.

**Đoạn cần bổ sung/giữ phạm vi khi sửa:**

- `node:vnu_qd_3079_2010:attached_regulation:article_32:clause_2`.

### pilot-207 — Answer PASS / C1 PASS

**Phát hiện:** 2010: học lực yếu ở một trong hai chương trình thì dừng chương trình thứ hai ở học kỳ tiếp theo; node khoản 4 có đủ điều kiện và hậu quả.

**Hướng xử lý:** Giữ nội dung/căn cứ; không trộn điều kiện chương trình thứ nhất của 2022.

**Nguồn đã đối chiếu:**

- Điều 32, Khoản 4; PDF 31; `node:vnu_qd_3079_2010:attached_regulation:article_32:clause_4`.

### pilot-208 — Answer PASS / C1 PASS

**Phát hiện:** 2010 khoản 5 yêu cầu đủ điều kiện tốt nghiệp chương trình thứ nhất; câu hỏi nêu còn môn nên chưa đủ. Không đổi thành yêu cầu đã công nhận tốt nghiệp của 2014.

**Hướng xử lý:** Giữ sự phân biệt đủ điều kiện với đã có quyết định công nhận.

**Nguồn đã đối chiếu:**

- Điều 32, Khoản 5; PDF 31; `node:vnu_qd_3079_2010:attached_regulation:article_32:clause_5`.

### pilot-209 — Answer PASS / C1 PASS

**Phát hiện:** Khoản 1b có câu mở phạm vi chuyển về chuẩn và đoạn tiếp trang 32: giữ điểm môn nâng cao, quy đổi tín chỉ; không đánh đồng môn bổ sung.

**Hướng xử lý:** Giữ nội dung. Evidence bắt đầu trang 31 và tiếp trang 32; scalar page 31 đúng điểm bắt đầu range.

**Nguồn đã đối chiếu:**

- Điều 33, Khoản 1, Điểm b; PDF 31; `node:vnu_qd_3079_2010:attached_regulation:article_33:clause_1:point_b`.

### pilot-210 — Answer PARTIAL / C1 REPAIR

**Phát hiện:** Nhánh 3,00+C1 có thật, nhưng question chỉ nói điểm trung bình chung dùng để xét, không xác định là điểm trung bình chung học kỳ như quy chế. Hạnh kiểm tốt cũng chưa diễn đạt rõ cả tư cách đạo đức và ý thức tổ chức kỷ luật. Không khóa kết luận Có từ một loại GPA chưa xác định.

**Hướng xử lý:** Nêu rõ trung bình chung học kỳ 3,05 và cả hai điều kiện đạo đức/kỷ luật; giữ điều kiện chỉ tiêu/phương thức xét, không bảo đảm đương nhiên được nhận.

**Nguồn đã đối chiếu:**

- Điều 33, Khoản 4, Điểm a; PDF 32; `node:vnu_qd_3079_2010:attached_regulation:article_33:clause_4:point_a`.

### pilot-211 — Answer PASS / C1 REPAIR

**Phát hiện:** Kết luận Không đủ theo diện thông thường đúng khi điểm tuyển sinh dưới điểm trúng tuyển cùng khối/năm; đáp án đã giới hạn diện thông thường. Điểm 2b riêng lẻ chưa xác lập nhóm sinh viên công lập ngoài ĐHQGHN/chuyển về và điều kiện đủ.

**Hướng xử lý:** Thêm khoản 2 cùng điểm b để nối phạm vi chuyển về với điều kiện; không tự cấm diện đặc cách.

**Nguồn đã đối chiếu:**

- Điều 34, Khoản 2, Điểm b; PDF 33; `node:vnu_qd_3079_2010:attached_regulation:article_34:clause_2:point_b`.

**Đoạn cần bổ sung/giữ phạm vi khi sửa:**

- `node:vnu_qd_3079_2010:attached_regulation:article_34:clause_2`.

### pilot-212 — Answer PASS / C1 PASS

**Phát hiện:** Nguồn có 0,15/0,10, quy tắc chỉ lấy một mức cao nhất và chia đều cho đồng tác giả; 0,15/2=0,075. Chú thích chia đều đã nằm trong quote điểm b.

**Hướng xử lý:** Giữ ba evidence và nhóm tổng hợp; không bỏ chú thích chia đều.

**Nguồn đã đối chiếu:**

- Điều 37, Khoản 2, Điểm a; PDF 35; `node:vnu_qd_3079_2010:attached_regulation:article_37:clause_2:point_a`.
- Điều 37, Khoản 2, Điểm b; PDF 35; `node:vnu_qd_3079_2010:attached_regulation:article_37:clause_2:point_b`.
- Điều 37, Khoản 3; PDF 35; `node:vnu_qd_3079_2010:attached_regulation:article_37:clause_3`.

### pilot-213 — Answer PASS / C1 PASS

**Phát hiện:** Tự luận có 30>25 sinh viên phải ít nhất hai cán bộ; một cán bộ không đủ. Câu hỏi không ở biên đúng 25 nên không cần tự lấp khoảng chưa nêu của nguồn.

**Hướng xử lý:** Giữ nội dung và căn cứ; không suy quy tắc cho đúng 25 từ mẫu này.

**Nguồn đã đối chiếu:**

- Điều 43, Khoản 4, Điểm b; PDF 43; `node:vnu_qd_3079_2010:attached_regulation:article_43:clause_4:point_b`.

### pilot-214 — Answer PASS / C1 PASS

**Phát hiện:** Khoản 9 trực tiếp phân biệt vắng có/không lý do chính đáng và cho thi bổ sung theo khoản 2. Question đã nêu xác nhận/chấp thuận, đáp án không hứa tổ chức kỳ phụ bất kể điều kiện.

**Hướng xử lý:** Giữ kết luận. Có thể bổ sung khoản 2 để giải thích đầy đủ cơ quan xác nhận/cho phép và việc tổ chức kỳ phụ; không bắt mọi cross-reference thành gold bắt buộc khi không cần cho ý hỏi.

**Nguồn đã đối chiếu:**

- Điều 43, Khoản 9; PDF 44; `node:vnu_qd_3079_2010:attached_regulation:article_43:clause_9`.

### pilot-215 — Answer PASS / C1 PASS

**Phát hiện:** 2010 khoản 2 yêu cầu cùng thời gian/cùng đề cho nhiều lớp cùng môn trong cùng học kỳ; kế hoạch khác cả hai không phù hợp.

**Hướng xử lý:** Giữ nội dung và căn cứ.

**Nguồn đã đối chiếu:**

- Điều 43, Khoản 2; PDF 43; `node:vnu_qd_3079_2010:attached_regulation:article_43:clause_2`.

### pilot-216 — Answer PASS / C1 PASS

**Phát hiện:** Question đã nêu trượt/chưa hoàn thành A; định nghĩa tiên quyết yêu cầu hoàn thành A trước B, đủ để kết luận không học B trước.

**Hướng xử lý:** Giữ nội dung; không chỉ dựa vào việc đã đăng ký A.

**Nguồn đã đối chiếu:**

- Điều 5, Khoản 2, Điểm d; PDF 5; `node:vnu_qd_3079_2010:attached_regulation:article_5:clause_2:point_d`.

### pilot-217 — Answer PASS / C1 PASS

**Phát hiện:** 2014 điểm 1a ghi rõ không tính học kỳ cuối khóa; đáp án giới hạn riêng căn cứ này, không khẳng định mọi quy định đơn vị đều được miễn.

**Hướng xử lý:** Giữ cách diễn đạt có giới hạn, không suy được miễn mọi thủ tục/điều kiện.

**Nguồn đã đối chiếu:**

- Điều 20, Khoản 1, Điểm a; PDF 18; `node:vnu_qd_5115_2014:attached_regulation:article_20:clause_1:point_a`.

### pilot-218 — Answer PARTIAL / C1 REPAIR

**Phát hiện:** Cap 18 cho GPA học kỳ<2,00 là đúng, nhưng question nêu tổng 20 tín chỉ không xác định phạm vi tín chỉ tính vào giới hạn. Điều 20 khoản 1 loại ngoại ngữ/GDTC/GDQP/kỹ năng bổ trợ/cải thiện/tự chọn tự do; tổng 20 có thể chứa nhóm bị loại nên không luôn phải giảm tổng xuống 18.

**Hướng xử lý:** Nêu 20 đều là tín chỉ được tính trong cap, hoặc trả lời theo số tín chỉ hợp lệ. Nhóm bằng chứng cần Điều 21 khoản 1c và Điều 20 khoản 1 để giữ phạm vi loại trừ.

**Nguồn đã đối chiếu:**

- Điều 21, Khoản 1, Điểm c; PDF 21; `node:vnu_qd_5115_2014:attached_regulation:article_21:clause_1:point_c`.

**Đoạn cần bổ sung/giữ phạm vi khi sửa:**

- `node:vnu_qd_5115_2014:attached_regulation:article_20:clause_1`.

### pilot-219 — Answer PASS / C1 PASS

**Phát hiện:** Điểm a dùng từ phải khác ngành chính; hai ngành trùng nhau làm thiếu điều kiện này dù GPA đạt. Không cần tất cả điều kiện khác để chứng minh một điều kiện đã sai.

**Hướng xử lý:** Giữ nội dung; có thể ghi rõ chế độ chính quy trong question nếu bổ sung hồ sơ.

**Nguồn đã đối chiếu:**

- Điều 24, Khoản 1, Điểm a; PDF 24; `node:vnu_qd_5115_2014:attached_regulation:article_24:clause_1:point_a`.

### pilot-220 — Answer PASS / C1 REPAIR

**Phát hiện:** Một học kỳ<ít nhất hai nên chưa đủ điều kiện thời điểm. Điểm b là mảnh của khoản 1; group chưa chứa đoạn nêu quyền đăng ký chương trình thứ hai theo chính quy và danh sách điều kiện.

**Hướng xử lý:** Thêm khoản 1 cùng điểm b để chứng minh điều kiện đăng ký theo đúng chế độ; không nhập học kỳ ba–bảy của bản 2010.

**Nguồn đã đối chiếu:**

- Điều 24, Khoản 1, Điểm b; PDF 24; `node:vnu_qd_5115_2014:attached_regulation:article_24:clause_1:point_b`.

**Đoạn cần bổ sung/giữ phạm vi khi sửa:**

- `node:vnu_qd_5115_2014:attached_regulation:article_24:clause_1`.

### pilot-221 — Answer PASS / C1 PASS

**Phát hiện:** Điểm 1a tự chứa nhóm chương trình, trạng thái chưa buộc thôi học, điều kiện một học phần nâng cao/bổ sung F và hậu quả chuyển chuẩn; GPA 3,0 không bù điều kiện F.

**Hướng xử lý:** Giữ nội dung và nhóm hiện tại; parent không bắt buộc nếu leaf đã có đủ phạm vi/hậu quả.

**Nguồn đã đối chiếu:**

- Điều 25, Khoản 1, Điểm a; PDF 25; `node:vnu_qd_5115_2014:attached_regulation:article_25:clause_1:point_a`.

### pilot-222 — Answer PASS / C1 PASS

**Phát hiện:** Điểm 2a có đầy đủ phạm vi xét bổ sung và điều kiện năm hai hoặc ba; năm nhất không đáp ứng. Không cần xác nhận GPA/ngoại ngữ để bác riêng điều kiện năm học.

**Hướng xử lý:** Giữ nội dung và căn cứ.

**Nguồn đã đối chiếu:**

- Điều 25, Khoản 2, Điểm a; PDF 26; `node:vnu_qd_5115_2014:attached_regulation:article_25:clause_2:point_a`.

### pilot-223 — Answer PASS / C1 PASS

**Phát hiện:** 2014 khoản 3 cấm chuyển từ liên kết quốc tế sang các chương trình khác; đáp án giới hạn theo quy định này, không nhập phạm vi hẹp chỉ chuẩn quốc tế của 2010.

**Hướng xử lý:** Giữ nội dung và căn cứ.

**Nguồn đã đối chiếu:**

- Điều 25, Khoản 3; PDF 26; `node:vnu_qd_5115_2014:attached_regulation:article_25:clause_3`.

### pilot-224 — Answer PARTIAL / C1 REPAIR

**Phát hiện:** Điều kiện thông thường đạt bài thi đánh giá năng lực là đúng, nhưng khoản 2 có ngoại lệ trường hợp đặc biệt do Giám đốc quyết định; đáp án Không chưa giới hạn chế độ thông thường. Điểm c không chứa phạm vi chuyển vào/danh sách AND/ngoại lệ.

**Hướng xử lý:** Trả Không đủ theo diện thông thường và nêu trường hợp đặc biệt do Giám đốc quyết định nếu cần; nhóm allOf khoản 2 + điểm c, không cấm trả lời có ngoại lệ.

**Nguồn đã đối chiếu:**

- Điều 26, Khoản 2, Điểm c; PDF 27; `node:vnu_qd_5115_2014:attached_regulation:article_26:clause_2:point_c`.

**Đoạn cần bổ sung/giữ phạm vi khi sửa:**

- `node:vnu_qd_5115_2014:attached_regulation:article_26:clause_2`.

### pilot-225 — Answer PASS / C1 REPAIR

**Phát hiện:** Đáp án đã giới hạn điều kiện thông thường, đúng khi năm cuối. Điểm b chỉ nêu năm học/GPA, chưa có khoản 2 xác lập phạm vi chuyển từ trường ngoài và thẩm quyền trường hợp đặc biệt.

**Hướng xử lý:** Thêm khoản 2 + điểm b; giữ qualifier thông thường.

**Nguồn đã đối chiếu:**

- Điều 26, Khoản 2, Điểm b; PDF 26; `node:vnu_qd_5115_2014:attached_regulation:article_26:clause_2:point_b`.

**Đoạn cần bổ sung/giữ phạm vi khi sửa:**

- `node:vnu_qd_5115_2014:attached_regulation:article_26:clause_2`.

### pilot-226 — Answer PASS / C1 PASS

**Phát hiện:** Điểm 1c trực tiếp nêu được xếp lớp khóa phù hợp sau nghỉ tạm thời nhưng giữ mã sinh viên; không nhầm với công nhận môn khác chương trình.

**Hướng xử lý:** Giữ nội dung và căn cứ.

**Nguồn đã đối chiếu:**

- Điều 19, Khoản 1, Điểm c; PDF 17; `node:vnu_qd_5115_2014:attached_regulation:article_19:clause_1:point_c`.

### pilot-227 — Answer PASS / C1 PASS

**Phát hiện:** 2014 khoản 1 yêu cầu hội đồng ít nhất ba thành viên; hai<ba, thiếu giảng viên không được nêu là ngoại lệ cho mức tối thiểu.

**Hướng xử lý:** Giữ nội dung và căn cứ.

**Nguồn đã đối chiếu:**

- Điều 36, Khoản 1; PDF 37; `node:vnu_qd_5115_2014:attached_regulation:article_36:clause_1`.

### pilot-228 — Answer PASS / C1 PASS

**Phát hiện:** Khóa luận thang 10/quy đổi theo Điều 38; bảng 8,5–8,9→A và khoản 3 tính vào trung bình tích lũy. Đã có ba đoạn kết nối quy đổi và việc đưa vào GPA.

**Hướng xử lý:** Giữ ba evidence/claims; không lấy bảng học lực hoặc điểm thi thông thường thay điểm khóa luận.

**Nguồn đã đối chiếu:**

- Điều 36, Khoản 2; PDF 37; `node:vnu_qd_5115_2014:attached_regulation:article_36:clause_2`.
- Điều 38, Khoản 2, Điểm a; PDF 38; `node:vnu_qd_5115_2014:attached_regulation:article_38:clause_2:point_a`.
- Điều 36, Khoản 3; PDF 37; `node:vnu_qd_5115_2014:attached_regulation:article_36:clause_3`.

### pilot-229 — Answer PASS / C1 PASS

**Phát hiện:** Điểm 4b có lỗi trao đổi giấy nháp và hậu quả trừ 50% điểm bài thi; hậu quả nằm sang trang 33 nhưng quote chứa đầy đủ.

**Hướng xử lý:** Giữ nội dung. Canonical page 32 là bắt đầu range 32–33, không phải sai trang.

**Nguồn đã đối chiếu:**

- Điều 32, Khoản 4, Điểm b; PDF 32; `node:vnu_qd_5115_2014:attached_regulation:article_32:clause_4:point_b`.

### pilot-230 — Answer PASS / C1 PASS

**Phát hiện:** Điểm 4c chứa lỗi tiếp tục vi phạm sau cảnh cáo, đình chỉ, 0 bài thi và ra phòng ngay sau quyết định; không đồng nhất với F cả học phần.

**Hướng xử lý:** Giữ nội dung và căn cứ.

**Nguồn đã đối chiếu:**

- Điều 32, Khoản 4, Điểm c; PDF 33; `node:vnu_qd_5115_2014:attached_regulation:article_32:clause_4:point_c`.

### pilot-231 — Answer PASS / C1 PASS

**Phát hiện:** 15 ngày làm việc là hạn chấm/công bố điểm; 16>15. Question đã giới hạn không có tình huống đặc biệt khác và không nhầm với phúc khảo.

**Hướng xử lý:** Giữ nội dung và căn cứ.

**Nguồn đã đối chiếu:**

- Điều 35, Khoản 7; PDF 36; `node:vnu_qd_5115_2014:attached_regulation:article_35:clause_7`.

### pilot-232 — Answer PASS / C1 PASS

**Phát hiện:** Điểm 2c xác định hủy lớp dưới số lượng tối thiểu và yêu cầu đăng ký môn khác nếu khối lượng chưa đủ; question nêu đủ tiền đề.

**Hướng xử lý:** Giữ nội dung và căn cứ.

**Nguồn đã đối chiếu:**

- Điều 19, Khoản 2, Điểm c; PDF 18; `node:vnu_qd_5115_2014:attached_regulation:article_19:clause_2:point_c`.

### pilot-233 — Answer PARTIAL / C1 REPAIR

**Phát hiện:** 8+4=12 học kỳ và nhóm bốn năm đúng. Tuy nhiên số thứ tự học kỳ lịch không tự là số học kỳ tính vào hạn; Điều 33 khoản 3a/b loại thời gian quân đội/điều trị dài ngày. Chưa có dữ kiện loại trừ nên kết luận học kỳ 13 luôn vượt hạn chưa được khóa chắc.

**Hướng xử lý:** Nêu đã dùng đủ 12 học kỳ tính vào hạn và không có thời gian được loại trừ; hoặc trả điều kiện. Giữ Điều 16 khoản 1d và căn cứ ngoại lệ Điều 33 khoản 3a/b.

**Nguồn đã đối chiếu:**

- Điều 16, Khoản 1, Điểm d; PDF 15; `node:vnu_qd_5115_2014:attached_regulation:article_16:clause_1:point_d`.

**Đoạn cần bổ sung/giữ phạm vi khi sửa:**

- `node:vnu_qd_5115_2014:attached_regulation:article_33:clause_3:point_a`.
- `node:vnu_qd_5115_2014:attached_regulation:article_33:clause_3:point_b`.

### pilot-234 — Answer PARTIAL / C1 REPAIR

**Phát hiện:** 2/3×18=12 đúng nếu 18 là khối lượng trung bình một học kỳ theo kế hoạch chuẩn. Question chỉ cho kế hoạch kỳ này, không xác định trung bình, kỳ chính/không cuối khóa và phạm vi tín chỉ tính cap. ProhibitedClaims còn nói không áp kỳ cuối nhưng question chưa loại trừ nó.

**Hướng xử lý:** Nêu rõ trung bình kế hoạch chuẩn 18, kỳ chính không cuối, 11 tín chỉ được tính giới hạn và chưa có đồng ý; nếu thiếu thì trả theo điều kiện/hỏi thêm, không suy một kỳ bằng trung bình.

**Nguồn đã đối chiếu:**

- Điều 21, Khoản 1; PDF 18; `node:vnu_qd_3626_2022:attached_regulation:article_21:clause_1`.

### pilot-235 — Answer PARTIAL / C1 REPAIR

**Phát hiện:** 3/2×18=27 đúng về phép tính nhưng 18 trong question là kế hoạch riêng kỳ này, chưa chắc là khối lượng trung bình theo kế hoạch chuẩn. Chưa nói kỳ chính và 28 đều thuộc phạm vi tính giới hạn; có nhóm học phần bị loại ở khoản 1.

**Hướng xử lý:** Nêu rõ trung bình một kỳ là 18, kỳ chính không cuối và 28 tín chỉ đều được tính cap; không dùng tổng có môn loại trừ để bác đăng ký.

**Nguồn đã đối chiếu:**

- Điều 21, Khoản 1; PDF 18; `node:vnu_qd_3626_2022:attached_regulation:article_21:clause_1`.

### pilot-236 — Answer PASS / C1 REPAIR

**Phát hiện:** Thiếu chỉ tiêu là điều kiện sai nên không đủ xét chuyển. Điểm đ chỉ nêu còn chỉ tiêu; thiếu khoản 1 nối nó với danh sách điều kiện đầy đủ để được xem xét chuyển ngành.

**Hướng xử lý:** Group cần khoản 1 + điểm đ để không coi một dòng điều kiện là đủ mô tả cơ chế chuyển.

**Nguồn đã đối chiếu:**

- Điều 28, Khoản 1, Điểm đ; PDF 29; `node:vnu_qd_3626_2022:attached_regulation:article_28:clause_1:point_dd`.

**Đoạn cần bổ sung/giữ phạm vi khi sửa:**

- `node:vnu_qd_3626_2022:attached_regulation:article_28:clause_1`.

### pilot-237 — Answer PASS / C1 REPAIR

**Phát hiện:** Đang cảnh báo không thỏa điều kiện không bị cảnh báo, đủ bác điều kiện thông thường dù điểm/chỉ tiêu tốt. Cần câu mở khoản 1 để nối điểm d với điều kiện chuyển ngành.

**Hướng xử lý:** Thêm khoản 1 + điểm d, bảo toàn phủ định; không hiểu hoặc thành chỉ cần thoát một trong hai tình trạng.

**Nguồn đã đối chiếu:**

- Điều 28, Khoản 1, Điểm d; PDF 29; `node:vnu_qd_3626_2022:attached_regulation:article_28:clause_1:point_d`.

**Đoạn cần bổ sung/giữ phạm vi khi sửa:**

- `node:vnu_qd_3626_2022:attached_regulation:article_28:clause_1`.

### pilot-238 — Answer PASS / C1 REPAIR

**Phát hiện:** Nơi đến vượt năng lực không đáp ứng điểm d; đáp án đúng về điều kiện tiếp nhận, không khẳng định cá nhân tốt bù năng lực. Thiếu câu mở khoản 2 xác lập nhóm chuyển vào và danh sách AND.

**Hướng xử lý:** Thêm khoản 2 + điểm d. Nếu mở rộng thành quyết định hồ sơ tuyệt đối, phải nêu thẩm quyền trường hợp đặc biệt ở khoản 4.

**Nguồn đã đối chiếu:**

- Điều 29, Khoản 2, Điểm d; PDF 30; `node:vnu_qd_3626_2022:attached_regulation:article_29:clause_2:point_d`.

**Đoạn cần bổ sung/giữ phạm vi khi sửa:**

- `node:vnu_qd_3626_2022:attached_regulation:article_29:clause_2`.

### pilot-239 — Answer PASS / C1 REPAIR

**Phát hiện:** Điểm e cho tự học/không thường xuyên lên lớp khi được đồng ý nhưng vẫn phải thi; claim/answer cần giữ giới hạn chương trình tài năng/chất lượng cao nằm ở heading khoản 2, ngoài quote leaf hiện tại.

**Hướng xử lý:** Thêm Điều 27 khoản 2 cùng điểm e để chứng minh chế độ; không mở thành quyền chung mọi chương trình.

**Nguồn đã đối chiếu:**

- Điều 27, Khoản 2, Điểm e; PDF 27; `node:vnu_qd_3626_2022:attached_regulation:article_27:clause_2:point_e`.

**Đoạn cần bổ sung/giữ phạm vi khi sửa:**

- `node:vnu_qd_3626_2022:attached_regulation:article_27:clause_2`.

### pilot-240 — Answer PASS / C1 PASS

**Phát hiện:** 0,20 là trần cho công bố và mức cụ thể do đơn vị quy định bằng văn bản; paragraph này nằm đầy đủ trong quote điểm b, không chỉ có bảng giải cấp đơn vị.

**Hướng xử lý:** Giữ đủ đoạn về công bố, không chỉ giữ hàng bảng; nếu hỏi GPA/hạng tốt nghiệp thì cần thêm khoản 1 về mục đích điểm thưởng.

**Nguồn đã đối chiếu:**

- Điều 32, Khoản 2, Điểm b; PDF 32; `node:vnu_qd_3626_2022:attached_regulation:article_32:clause_2:point_b`.

### pilot-241 — Answer PASS / C1 REPAIR

**Phát hiện:** Đang xem xét kỷ luật là một điều kiện không đạt nên kết luận nghỉ cá nhân không đủ đúng, không phụ thuộc GPA nào. Tuy nhiên claim 1/reference chỉ nói GPA tối thiểu 2,0; nguồn dùng chính xác trung bình chung tích lũy.

**Hướng xử lý:** Ghi GPA tích lũy trong quy tắc chung. Không ép kết luận loại điểm 2,7 chưa được question xác định khi nhánh kỷ luật đã đủ bác.

**Nguồn đã đối chiếu:**

- Điều 36, Khoản 3, Điểm d; PDF 38; `node:vnu_qd_3626_2022:attached_regulation:article_36:clause_3:point_d`.

### pilot-242 — Answer PASS / C1 REPAIR

**Phát hiện:** Nội dung sức khỏe và không tính thời gian nghỉ đúng. Điểm c là một mảnh trong khoản 3, chưa tự nêu quyền nghỉ; đoạn miễn tính a/b/c là đoạn chung cuối khoản 3 nhưng hiện index/ev-2 gắn với điểm d. PDF xác nhận đoạn cuối áp dụng a/b/c, không phải chỉ lý do cá nhân.

**Hướng xử lý:** Thêm heading khoản 3 cho claim quyền nghỉ, ghi locator đoạn cuối khoản 3 cho ngoại lệ và giữ quote nguồn thực. Không sửa index/corpus trong review này; lưu rõ khác biệt locator pháp lý với node trích xuất.

**Nguồn đã đối chiếu:**

- Điều 36, Khoản 3, Điểm c; PDF 38; `node:vnu_qd_3626_2022:attached_regulation:article_36:clause_3:point_c`.
- Điều 36, Khoản 3, Điểm d; PDF 38; `node:vnu_qd_3626_2022:attached_regulation:article_36:clause_3:point_d`.

**Đoạn cần bổ sung/giữ phạm vi khi sửa:**

- `node:vnu_qd_3626_2022:attached_regulation:article_36:clause_3`.

### pilot-243 — Answer PARTIAL / C1 REPAIR

**Phát hiện:** Trừ hai nhóm đã nêu cho 34 và <35 đúng; năm thứ nhất vẫn đúng nếu còn nhóm khác bị loại vì số hợp lệ chỉ có thể ≤34. Nhưng question không nói 40 chỉ chứa hai nhóm loại trừ đó; gold bắt buộc đúng 34 có thể quá chặt nếu còn GDQP/kỹ năng bổ trợ.

**Hướng xử lý:** Nêu rõ không có nhóm bị loại nào khác trong 40 tín chỉ, hoặc chỉ kết luận số hợp lệ tối đa 34 và vẫn năm thứ nhất. Giữ cả intro trang 15 và bảng trang 16 của khoản 2.

**Nguồn đã đối chiếu:**

- Điều 17, Khoản 2; PDF 15; `node:vnu_qd_3626_2022:attached_regulation:article_17:clause_2`.

### pilot-244 — Answer PASS / C1 PASS

**Phát hiện:** Điều 42 khoản 3/5 phân biệt học kỳ tính cả đạt/không đạt với tích lũy chỉ học phần đạt; answer không dùng định nghĩa GPA thông thường ngoài corpus thay văn bản.

**Hướng xử lý:** Giữ các nhóm kết nối hai định nghĩa, không suy F vào nhóm đã tích lũy đạt.

**Nguồn đã đối chiếu:**

- Điều 42, Khoản 3; PDF 45; `node:vnu_qd_3626_2022:attached_regulation:article_42:clause_3`.
- Điều 42, Khoản 5; PDF 45; `node:vnu_qd_3626_2022:attached_regulation:article_42:clause_5`.

### pilot-245 — Answer PASS / C1 PASS

**Phát hiện:** Đã nêu đơn vị chỉ dùng GPA học kỳ và không dưới ngưỡng; khoản 1 cho chọn một hoặc hai tiêu chí, điểm c cho F>24. Cả phần lựa chọn và F đều có trong nhóm áp dụng.

**Hướng xử lý:** Giữ điều kiện lựa chọn tiêu chí của đơn vị và hai evidence; không biến >24 thành tự động mọi nơi.

**Nguồn đã đối chiếu:**

- Điều 44, Khoản 1; PDF 47; `node:vnu_qd_3626_2022:attached_regulation:article_44:clause_1`.
- Điều 44, Khoản 1, Điểm c; PDF 47; `node:vnu_qd_3626_2022:attached_regulation:article_44:clause_1:point_c`.

### pilot-246 — Answer PASS / C1 REPAIR

**Phát hiện:** Ba liên tiếp vượt giới hạn hai, kết luận đúng. Điểm 2a riêng chỉ nói có số lần vượt giới hạn; dòng sinh viên bị buộc thôi học nếu thuộc một trong các trường hợp nằm ở khoản 2 chưa được đưa vào nhóm.

**Hướng xử lý:** Thêm Điều 44 khoản 2 vào claims 2/3, cùng khoản 1 và điểm 2a theo ý; không credit hậu quả chỉ từ heading điểm a.

**Nguồn đã đối chiếu:**

- Điều 44, Khoản 1; PDF 47; `node:vnu_qd_3626_2022:attached_regulation:article_44:clause_1`.
- Điều 44, Khoản 2, Điểm a; PDF 47; `node:vnu_qd_3626_2022:attached_regulation:article_44:clause_2:point_a`.

**Đoạn cần bổ sung/giữ phạm vi khi sửa:**

- `node:vnu_qd_3626_2022:attached_regulation:article_44:clause_2`.

### pilot-247 — Answer PASS / C1 PASS

**Phát hiện:** Điểm 3a có thẩm quyền, quy định CNTT, giải pháp và minh chứng chất lượng không thấp hơn trực tiếp; thiếu phần đó là chưa đủ, không cần nêu mọi giới hạn khác để bác điều kiện đang thiếu.

**Hướng xử lý:** Giữ nội dung; không thêm cap 30% thành ý bắt buộc khi câu không hỏi khối lượng chương trình.

**Nguồn đã đối chiếu:**

- Điều 20, Khoản 3, Điểm a; PDF 18; `node:vnu_qd_3626_2022:attached_regulation:article_20:clause_3:point_a`.

### pilot-248 — Answer PASS / C1 PASS

**Phát hiện:** Điểm h giới hạn đơn xét tốt nghiệp sớm/muộn; đáp án chỉ nói điều khoản này không đặt đơn cho đúng tiến độ, không phủ nhận thủ tục riêng đơn vị.

**Hướng xử lý:** Giữ qualifier theo điều khoản này, không suy được miễn mọi hồ sơ tốt nghiệp.

**Nguồn đã đối chiếu:**

- Điều 46, Khoản 1, Điểm h; PDF 49; `node:vnu_qd_3626_2022:attached_regulation:article_46:clause_1:point_h`.

### pilot-249 — Answer PASS / C1 REPAIR

**Phát hiện:** 80%>70%, nội dung đúng. Điểm đ chỉ ghi thời gian trên lớp tối đa 70%; phạm vi chương trình tài năng/chất lượng cao mà claim 1 nói nằm ở heading khoản 2, ngoài gold leaf.

**Hướng xử lý:** Thêm Điều 27 khoản 2 cùng điểm đ; giữ phần tự học có kế hoạch, không nhầm cap online 30%.

**Nguồn đã đối chiếu:**

- Điều 27, Khoản 2, Điểm đ; PDF 27; `node:vnu_qd_3626_2022:attached_regulation:article_27:clause_2:point_dd`.

**Đoạn cần bổ sung/giữ phạm vi khi sửa:**

- `node:vnu_qd_3626_2022:attached_regulation:article_27:clause_2`.

### pilot-250 — Answer PASS / C1 REPAIR

**Phát hiện:** Chuyển đi khoản 1 cần đồng ý; ngưỡng 2,50 là cho chiều chuyển vào. Gold điểm 2b chưa tự xác định chiều chuyển vào/nhóm trường ngoài; claim 2/3 cần khoản 2. Loại điểm quy tắc là trung bình các học phần, không tự đổi thành GPA tích lũy.

**Hướng xử lý:** Thêm khoản 2 với điểm b cho claims hướng chuyển/ngưỡng; nêu đúng loại trung bình và giữ điều kiện cần đồng ý, không tuyên bố đủ mọi điều kiện tiếp nhận.

**Nguồn đã đối chiếu:**

- Điều 29, Khoản 1; PDF 29; `node:vnu_qd_3626_2022:attached_regulation:article_29:clause_1`.
- Điều 29, Khoản 2, Điểm b; PDF 29; `node:vnu_qd_3626_2022:attached_regulation:article_29:clause_2:point_b`.

**Đoạn cần bổ sung/giữ phạm vi khi sửa:**

- `node:vnu_qd_3626_2022:attached_regulation:article_29:clause_2`.

