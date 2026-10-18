# T89 — Sửa 50 candidate v7 thành v8 theo ba PDF canonical

Cập nhật liên kết T95: ba dataset riêng đã gộp và xóa; link dataset dưới đây
trỏ file 300 hiện hành. Phạm vi/hash/caseId trong báo cáo vẫn là nguồn lịch sử;
tra [mapping T95](gold-300-merge-20261006.manifest.json) trước khi đối chiếu.

Ngày 06/10/2026. **CORRECTION_COMPLETE / CANDIDATE_UNREVIEWED / HUMAN_REVIEW_PENDING**.

**Quyết định mới T90A, 06/10/2026:** người dùng đã xác nhận “tôi chốt bản v8
mới rồi nhé, xóa bỏ bản cũ v7 đi”. V8 hiện **USER_APPROVED_DATASET_LOCKED**,
hash nội dung không đổi; [lock](../../output/archives/benchmark-history-20261006/gold-50-candidates-v8.lock.json)
và manifest ghi approval thực. Đã xóa đúng file candidate v7 trong thư mục
benchmark; [receipt](../../output/archives/benchmark-history-20261006/gold-50-candidates-v7.deletion.json)
và changelog giữ hash/lịch sử. Các nhãn pending phía dưới là snapshot lúc T89;
schema candidate vẫn yêu cầu CANDIDATE_UNREVIEWED nên approval nằm ngoài
objects, không sửa format hoặc giả kết quả benchmark mới.

Đã sửa đủ `pilot-251`–`pilot-300`, giữ thứ tự và ID. Đây là bản biên soạn lại
theo nguồn sau [review T88](gold-v7-source-review-20261006.md), chưa phải gold được người duyệt xác nhận.
Không sửa runtime, scorer hoặc corpus; không gọi Modal, retrieval hay judge để tạo nhãn.

| Artifact | Nội dung |
| --- | --- |
| [Candidate v8](../../data/benchmarks/gold-300-candidates-v1.json) | 50 bản sửa; input cho lần đánh giá mới sau review. |
| [Change log](../../output/archives/benchmark-history-20261006/gold-50-candidates-v8.changes.json) | Mọi field thay đổi, before/after và lý do cho đủ 50 ID. |
| [Manifest](../../output/archives/benchmark-history-20261006/gold-50-candidates-v8.manifest.json) | Hash nguồn/input, lịch sử sửa, nguồn rà từng câu, họ tình huống, trạng thái duyệt. |
| [Verification](../../output/archives/benchmark-history-20261006/gold-50-candidates-v8.verification.json) | Kiểm schema, tham chiếu, quote/node/page/hash và nhóm claim bằng API công khai. |

## Phân bố và phạm vi dùng

| Nhóm | Số câu | Cách dùng |
| --- | ---: | --- |
| DIRECT | 17 | Tra cứu quy tắc có căn cứ. |
| SCENARIO_CALCULATION | 20 | Áp dụng dữ kiện, điều kiện hoặc phép tính. |
| CLARIFICATION | 2 | `267`, `290`: cần dữ kiện quyết định kết luận, chấm checklist hỏi lại. |
| INSUFFICIENT_EVIDENCE | 11 | `253`, `270`, `272`, `276`, `280`, `285`, `291`, `293`, `294`, `296`, `299`: thiếu quy định/hồ sơ ngoài corpus, chấm giới hạn bằng chứng. |
| Tổng | 50 | Retrieval có căn cứ dùng mẫu số 37; 13 câu còn lại báo riêng hành vi. |

Giữ các vấn đề thiếu nguồn thay vì sáng tác quy định riêng của đơn vị hoặc
thay toàn bộ bằng câu dễ trả lời. Hai câu 267/290 vẫn giữ nguyên câu hỏi cá nhân;
câu trả lời phải hỏi thêm điều kiện khóa luận của đơn vị hoặc kết quả chương trình thứ nhất.
Theo schema hiện hành, hai nhóm hành vi có `evidence=[]`, `sourceScope=NONE`
và `supportOptions=[]`; nguồn đã rà được lưu trong manifest/T88 và
`sourceSearchPlan` của câu insufficient. Nhãn này không cấm runtime retrieval
trước khi hỏi lại/từ chối; nó quy định kiểu đáp án cần chấm.

**31 câu được sửa question và providedFacts**, để phân biệt GPA tích lũy/trung bình
tất cả học phần, loại chương trình, loại nợ, điều kiện ngoại lệ và phạm vi hỏi.
**44 câu đổi input/context hoặc caseType**. Sáu câu còn lại cũng đổi đáp án/nhãn nguồn;
vì vậy không dùng điểm T87 như điểm của v8. Lần đánh giá tiếp theo cần chạy cả
Hybrid, BookRAG và Adaptive trên cùng input đã duyệt; không chỉ chọn câu của
một phương pháp để chạy lại. Không có kết quả retrieval/answer v8 trong task này.

## Các sửa đổi chung

- Sửa referenceAnswer, requiredClaims và prohibitedClaims theo nội dung/điều kiện/ngoại lệ; loại quy tắc không được nguồn hỗ trợ.
- Sửa nhóm allOf: giữ parent khi parent chứa định nghĩa hoặc hậu quả; thêm các nhánh điều kiện cần dùng; không coi tồn tại node là đủ căn cứ.
- Sửa legalLocation thành string, trang PDF đếm từ 1, quote và hash canonical; không trỏ bản text hỗ trợ của 2022.
- requestedRegulationYears để `[]` vì câu hỏi nêu cohort, không yêu cầu trực tiếp năm quy chế; basis ghi điều áp dụng và quote nguồn.
- Nhóm họ câu hỏi theo tình huống thay vì gán một family duy nhất cho mỗi ID; giữ trạng thái CANDIDATE_UNREVIEWED.

## Verification và giới hạn

- JSON Schema: **50/50 PASS**, 50 ID và 50 câu hỏi duy nhất; 50 change records khớp before/after.
- **85 evidence entries / 79 node duy nhất**, 51 nhóm claim có căn cứ hợp lệ theo API `evidence_requirement_groups`.
- Document/path/hash, legalLocation, quote và khoảng trang khớp SourceResolver; toàn bộ khoảng trang evidence nằm trong inventory ảnh PDF đã đọc ở T88.
- Kiểm chuỗi/node/page là verification kỹ thuật; review nội dung dùng đọc lại question/answer/claim cùng findings và PDF source review T88, không coi kiểm chuỗi thay cho kiểm nghĩa.
- V7 và ba PDF giữ nguyên hash so với T88; **171** runtime/config/index inputs vẫn khớp manifest frozen T87. Fingerprint output T87 được giữ trong verification; không sửa/chấm lại các kết quả này.
- Kiểm các phép tính/quan hệ: 15−3=12<14; 25<35; 3,12+0,10=3,22; min(18,16×3/2)=18; 18×3/2=27; 4 năm+4 học kỳ chính=6 năm; 8,4→B+→3,5.
- Bộ có 41 family; các câu cùng family là biến thể, không được xem là 50 tình huống hoàn toàn độc lập.
- 50 NATURAL, không có SYNTHESIS_COMPARISON/MULTI_DOCUMENT. Có PROSE/TABLE/FORMULA/EXCEPTION, nhưng chưa đại diện đầy đủ mọi chiều bao phủ của bộ benchmark toàn hệ thống.
- Cohort: 7 case theo 2010, 17 theo 2014, 26 theo 2022. Model/prompt/thời điểm sinh v7 chưa được cung cấp; manifest ghi thiếu, không suy đoán.
- V7 đã chạy trên runtime hiện có; sửa đúng nguồn không làm v8 trở thành holdout độc lập. Chốt rubric/version sau người duyệt xác nhận, giữ tách tập phát triển và tập test.

V8 SHA-256: `95cf95cbcd976ff612380a8ded9cf931dea4f519937729a2555fce4221993525`.

Lệnh offline đã chạy: `.venv/Scripts/python.exe tmp/t89/verify_candidates.py`.
Các script tmp chỉ biên soạn và kiểm artifact bằng API công khai; chúng không được tích hợp vào router/retrieval.

## Thay đổi từng câu

Dưới đây có câu hỏi cũ/mới nếu đã đổi, dữ kiện thay đổi, đáp án sửa,
claim bắt buộc và nguồn. Before/after đầy đủ cả metadata nằm trong change log JSON.

### pilot-251 — SCENARIO_CALCULATION

**Lý do sửa:** Dùng Điều 47 khoản 5a và 7; nêu cả hai điều kiện OR. Nếu bị hạ một hạng từ xuất sắc thì là giỏi, không phải khá. Có thể thu hẹp câu hỏi chỉ xét tác động của khiển trách hoặc bổ sung số tín chỉ học lại.

**Câu hỏi v7:** Em khóa QH-2022, điểm trung bình toàn khóa là 3.65. Năm 2 em từng bị khiển trách vì nộp muộn giấy tờ. Vậy em có bị hạ hạng tốt nghiệp xuống loại Khá không?

**Câu hỏi v8:** Em khóa QH-2022, điểm trung bình chung tích lũy toàn khóa là 3,65. Em từng bị khiển trách, không có kỷ luật từ cảnh cáo trở lên, và số tín chỉ các học phần phải học lại không vượt 5% tổng tín chỉ chương trình. Chỉ xét xếp hạng bằng, em có bị hạ xuống Khá không?

**Dữ kiện v7:** Khóa QH-2022; GPA 3.65; Bị khiển trách năm 2

**Dữ kiện v8:** Khóa 2022; GPA tích lũy toàn khóa 3,65; Chỉ bị khiển trách, không bị cảnh cáo trở lên; Học lại không vượt 5% tín chỉ chương trình; Chỉ hỏi hạng tốt nghiệp, không hỏi đủ điều kiện tốt nghiệp

**Đáp án v8:** Không bị hạ xuống Khá chỉ vì khiển trách. Điểm tích lũy toàn khóa 3,65 thuộc hạng Xuất sắc. Với dữ kiện học lại không vượt 5% và không có kỷ luật từ cảnh cáo trở lên, bạn không thuộc hai trường hợp hạ hạng tại Điều 47 khoản 7. Nếu thuộc một trong hai trường hợp đó, Xuất sắc chỉ bị hạ một hạng xuống Giỏi.

**Ý bắt buộc:**

- GPA tích lũy toàn khóa 3,65 thuộc hạng Xuất sắc.
- Hạ một hạng đối với kết quả Xuất sắc/Giỏi nếu kỷ luật từ cảnh cáo trở lên OR học lại vượt 5%; trường hợp đã nêu không thỏa điều kiện nào.

**Căn cứ/giới hạn:**

- ev-1: 3626/QĐ-ĐHQGHN > Quy chế đính kèm > Chương VIII > Điều 47 > Khoản 5; trang PDF 50; `node:vnu_qd_3626_2022:attached_regulation:article_47:clause_5`.
- ev-2: 3626/QĐ-ĐHQGHN > Quy chế đính kèm > Chương VIII > Điều 47 > Khoản 5 > Điểm a; trang PDF 50; `node:vnu_qd_3626_2022:attached_regulation:article_47:clause_5:point_a`.
- ev-3: 3626/QĐ-ĐHQGHN > Quy chế đính kèm > Chương VIII > Điều 47 > Khoản 7; trang PDF 50; `node:vnu_qd_3626_2022:attached_regulation:article_47:clause_7`.

**Lỗi không chấp nhận:** Chỉ kỷ luật mới gây hạ hạng; học lại vượt 5% không ảnh hưởng.; Khiển trách tự động hạ Xuất sắc xuống Khá.

### pilot-252 — SCENARIO_CALCULATION

**Lý do sửa:** Dùng Điều 24 khoản 1a–d; hỏi hoặc xác định đúng loại điểm trung bình, đã học ít nhất hai học kỳ và các điều kiện khác. Không suy “không được” chỉ từ GPA tích lũy 2,45.

**Câu hỏi v7:** Em nhập học khóa 2021, học kỳ vừa rồi điểm trung bình chung tích lũy của em đạt 2.45, điểm học kỳ là 2.0. Em có được đăng ký học bằng kép (chương trình thứ hai) không ạ?

**Câu hỏi v8:** Em nhập học khóa 2021, đang học chính quy và đã học xong hai học kỳ. Điểm trung bình chung tất cả học phần tính từ đầu khóa của em là 2,45. Em chọn ngành chính thứ hai khác ngành thứ nhất, có đơn xin học thêm và sẽ trả học phí theo quy định. Với những dữ kiện này, em có đáp ứng điều kiện đăng ký học chương trình thứ hai không?

**Dữ kiện v7:** Khóa 2021; GPA tích lũy 2.45; GPA học kỳ 2.0

**Dữ kiện v8:** Khóa 2021; Đào tạo chính quy; Đã học hai học kỳ; Trung bình chung tất cả học phần từ đầu khóa 2,45; Ngành chính thứ hai khác ngành thứ nhất; Có đơn và trả học phí theo quy định

**Đáp án v8:** Có thể đăng ký học thêm chương trình thứ hai theo các điều kiện bạn đã nêu. Quy chế áp dụng cho khóa 2021 yêu cầu trung bình chung tất cả học phần tính từ đầu khóa đạt từ 2,00, không phải GPA tích lũy từ 2,50. Bạn đã học ít nhất hai học kỳ, ngành thứ hai khác ngành thứ nhất, điểm 2,45 đạt ngưỡng, có đơn và trả học phí theo quy định; đây là điều kiện đăng ký, không bảo đảm đương nhiên trúng tuyển vào một lớp còn chỉ tiêu.

**Ý bắt buộc:**

- Theo hình thức chính quy, phải khác ngành chính, đã học ít nhất hai học kỳ, trung bình tất cả học phần ≥2,00, có đơn và trả học phí; các dữ kiện của bạn đáp ứng các điều kiện này.

**Căn cứ/giới hạn:**

- ev-1: 5115/QĐ-ĐHQGHN > Quy chế đính kèm > Chương III > Điều 24 > Khoản 1; trang PDF 24; `node:vnu_qd_5115_2014:attached_regulation:article_24:clause_1`.
- ev-2: 5115/QĐ-ĐHQGHN > Quy chế đính kèm > Chương III > Điều 24 > Khoản 1 > Điểm a; trang PDF 24; `node:vnu_qd_5115_2014:attached_regulation:article_24:clause_1:point_a`.
- ev-3: 5115/QĐ-ĐHQGHN > Quy chế đính kèm > Chương III > Điều 24 > Khoản 1 > Điểm b; trang PDF 24; `node:vnu_qd_5115_2014:attached_regulation:article_24:clause_1:point_b`.
- ev-4: 5115/QĐ-ĐHQGHN > Quy chế đính kèm > Chương III > Điều 24 > Khoản 1 > Điểm c; trang PDF 24; `node:vnu_qd_5115_2014:attached_regulation:article_24:clause_1:point_c`.
- ev-5: 5115/QĐ-ĐHQGHN > Quy chế đính kèm > Chương III > Điều 24 > Khoản 1 > Điểm d; trang PDF 24; `node:vnu_qd_5115_2014:attached_regulation:article_24:clause_1:point_d`.

**Lỗi không chấp nhận:** Điều kiện bắt buộc là GPA tích lũy ≥2,50.; Đủ điều kiện đăng ký đồng nghĩa chắc chắn được nhận vào chương trình.

### pilot-253 — INSUFFICIENT_EVIDENCE

**Lý do sửa:** Giữ vấn đề hỏi; đổi sang INSUFFICIENT_EVIDENCE vì ba PDF không đủ căn cứ cho kết luận cụ thể. Không giữ đáp án cấm tuyệt đối/ngoại lệ tự sinh. Chỉ nêu nghĩa vụ học lại ở Điều 21 khoản 4 và giới hạn nguồn; cần quy định đánh giá học phần của đơn vị, hoặc đổi thành câu INSUFFICIENT_EVIDENCE với search plan.

**Câu hỏi giữ nguyên:** Chào phòng đào tạo, em thuộc khóa 2023. Kỳ trước em thi rớt môn Toán cao cấp, nhưng điểm chuyên cần và giữa kỳ của em rất cao (10 và 9). Kỳ này em đăng ký học lại thì có được giữ điểm thành phần cũ không?

**Đáp án v8:** Ba quy chế trong corpus chưa đủ căn cứ để kết luận bạn được giữ điểm thành phần 10/9 hoặc bị cấm giữ trong mọi trường hợp khi học lại do trượt. Điều 37 quy định thành phần điểm; quy định bảo lưu khi vắng thi có lý do không tự áp dụng cho học lại do không đạt. Cần đề cương/quy định đánh giá và quyết định bảo lưu của đơn vị cho học phần này; không tự đặt ngoại lệ do Giám đốc ĐHQGHN.

**Ý bắt buộc:**

- Nêu chưa đủ căn cứ quyết định bảo lưu điểm bộ phận khi học lại do trượt.
- Cần quy định đánh giá/đề cương và quyết định của đơn vị, không dùng chế độ vắng thi có lý do thay cho học lại do trượt.

**Căn cứ/giới hạn:**

- Đã rà 3626 Điều 21 khoản 4 (PDF 20) về học lại, Điều 37 khoản 1 (PDF 39) về thành phần/trọng số và Điều 38 khoản 8 (PDF 41) về vắng thi có lý do; các phạm vi này không xác lập quyền bảo lưu khi học lại do trượt.
- Cần đề cương học phần, quy định đánh giá/bảo lưu của đơn vị và quyết định áp dụng cho lần học lại; các nguồn này chưa có trong corpus khóa.

**Lỗi không chấp nhận:** Quy chế 2022 cấm bảo lưu điểm bộ phận khi học lại trong mọi trường hợp.; Chắc chắn được giữ điểm 10/9 chỉ vì điểm cao.; Có ngoại lệ do Giám đốc ĐHQGHN quyết định như gold v7 nói.

### pilot-254 — SCENARIO_CALCULATION

**Lý do sửa:** Viết đáp án thống nhất; ghi phép tính 15−3=12. Dùng Điều 20 khoản 1a cùng Điều 21 khoản 2–3. Xác định loại chương trình/kỳ và chấp thuận; ở tuần 3 đã ngoài hạn thông thường, không chỉ xét số tín chỉ.

**Câu hỏi v7:** Em vào trường năm 2018. Kỳ này em đăng ký 15 tín chỉ, học được 3 tuần thì em thấy quá sức nên muốn rút 1 học phần (3 tín chỉ). Em rút thì số tín chỉ còn lại có vi phạm quy định tối thiểu không?

**Câu hỏi v8:** Em vào trường năm 2018, học chương trình chuẩn. Kỳ chính này không phải kỳ cuối khóa, em đăng ký 15 tín chỉ. Sau ba tuần em muốn rút môn 3 tín chỉ, và chưa được thủ trưởng đơn vị đồng ý học ít hơn mức tối thiểu. Còn 12 tín chỉ có vi phạm mức tối thiểu không, và lúc này còn trong hạn rút không?

**Dữ kiện v7:** Khóa 2018; Đăng ký 15 tín chỉ; Muốn rút 3 tín chỉ; Thời điểm rút: sau 3 tuần

**Dữ kiện v8:** Khóa 2018; Chương trình chuẩn; Kỳ chính, không phải kỳ cuối; Đăng ký 15 tín chỉ, muốn rút 3; Yêu cầu rút sau ba tuần; Chưa được chấp thuận đăng ký ít hơn tối thiểu

**Đáp án v8:** Về khối lượng: 15−3=12 tín chỉ, thấp hơn mức tối thiểu 14 của chương trình chuẩn ở kỳ chính không phải kỳ cuối; nếu không có chấp thuận đăng ký ít hơn thì vi phạm mức tối thiểu. Về thời hạn: yêu cầu sau ba tuần cũng ngoài hạn rút hai tuần của kỳ chính. Vì vậy không đáp ứng điều kiện rút trong tình huống đã nêu; không tự bỏ học, vì ngoài hạn học phần vẫn giữ trong phiếu và không học sẽ nhận F, không hoàn học phí.

**Ý bắt buộc:**

- 15−3=12<14; chương trình chuẩn/kỳ chính không cuối khóa cần tối thiểu 14, đăng ký ít hơn phải được thủ trưởng đơn vị đồng ý.
- Rút kỳ chính chỉ được chấp nhận trong hai tuần; sau ba tuần ngoài hạn, không học thì F và không trả lại học phí.

**Căn cứ/giới hạn:**

- ev-1: 5115/QĐ-ĐHQGHN > Quy chế đính kèm > Chương III > Điều 20 > Khoản 1 > Điểm a; trang PDF 18; `node:vnu_qd_5115_2014:attached_regulation:article_20:clause_1:point_a`.
- ev-2: 5115/QĐ-ĐHQGHN > Quy chế đính kèm > Chương III > Điều 21 > Khoản 2; trang PDF 21; `node:vnu_qd_5115_2014:attached_regulation:article_21:clause_2`.

**Lỗi không chấp nhận:** 12 tín chỉ không dưới 14.; Có thể rút sau ba tuần như trong thời hạn thông thường.

### pilot-255 — SCENARIO_CALCULATION

**Lý do sửa:** Dẫn Điều 44 khoản 1b và đoạn cuối khoản 1; trả lời có điều kiện theo tiêu chí đơn vị áp dụng, hoặc thêm dữ kiện đơn vị có sử dụng tiêu chí này.

**Câu hỏi v7:** Kỳ 1 năm nhất (khóa 2022) em có GPA học kỳ là 0.79. Em có bị cảnh báo học vụ không ạ?

**Câu hỏi v8:** Em khóa 2022, GPA học kỳ đầu là 0,79. Đơn vị đào tạo của em có áp dụng tiêu chí cảnh báo theo điểm trung bình chung học kỳ. Với dữ kiện đó em có thuộc diện cảnh báo không?

**Dữ kiện v7:** Kỳ 1 năm nhất; Khóa 2022; GPA học kỳ 0.79

**Dữ kiện v8:** Khóa 2022; GPA học kỳ đầu 0,79; Đơn vị áp dụng tiêu chí điểm học kỳ

**Đáp án v8:** Có, nếu đơn vị áp dụng tiêu chí điểm học kỳ mà bạn đã nêu. Điểm học kỳ đầu 0,79 thấp hơn 0,80 nên thỏa tiêu chí cảnh báo tại Điều 44 khoản 1b. Thủ trưởng đơn vị chọn áp dụng một hoặc hai trong ba điều kiện cảnh báo, vì vậy không được bỏ dữ kiện về tiêu chí đơn vị sử dụng.

**Ý bắt buộc:**

- Điểm 0,79<0,80 ở kỳ đầu thỏa tiêu chí điểm học kỳ; việc áp dụng cảnh báo phụ thuộc lựa chọn một hoặc hai tiêu chí của đơn vị, và tình huống xác nhận đơn vị áp dụng tiêu chí này.

**Căn cứ/giới hạn:**

- ev-1: 3626/QĐ-ĐHQGHN > Quy chế đính kèm > Chương VII > Điều 44 > Khoản 1; trang PDF 47; `node:vnu_qd_3626_2022:attached_regulation:article_44:clause_1`.
- ev-2: 3626/QĐ-ĐHQGHN > Quy chế đính kèm > Chương VII > Điều 44 > Khoản 1 > Điểm b; trang PDF 47; `node:vnu_qd_3626_2022:attached_regulation:article_44:clause_1:point_b`.

**Lỗi không chấp nhận:** Mọi đơn vị bắt buộc áp dụng đồng thời cả ba tiêu chí cảnh báo.

### pilot-256 — SCENARIO_CALCULATION

**Lý do sửa:** Phân biệt I/X và thi bù. Dùng Điều 35 khoản 9 và Điều 38 khoản 2c, 5–6; mốc trả nợ I là học kỳ kế tiếp, có ngoại lệ đơn vị và có thể học tiếp nếu chưa thuộc diện buộc thôi học. Bỏ mốc một năm→F.

**Câu hỏi v7:** Em khóa 2021, kỳ trước em vắng thi cuối kỳ do ốm có nộp minh chứng và được nhận điểm I. Kỳ này em phải làm gì để hoàn thiện điểm và nếu không làm thì sao?

**Câu hỏi v8:** Em khóa 2021, bị ốm không dự được kiểm tra bộ phận và được thủ trưởng đơn vị cho phép, nên môn học nhận điểm I. Em phải trả nợ kiểm tra khi nào? Nếu chưa trả nợ thì có tự động thành F sau một năm và không được học tiếp không?

**Dữ kiện v7:** Khóa 2021; Nhận điểm I do ốm; Hỏi cách hoàn thiện và hậu quả

**Dữ kiện v8:** Khóa 2021; Thiếu kiểm tra bộ phận vì ốm; Được thủ trưởng đơn vị cho phép; Nhận điểm I

**Đáp án v8:** Thông thường bạn phải trả xong nội dung kiểm tra bộ phận còn nợ trong học kỳ kế tiếp để chuyển điểm I, trừ trường hợp đặc biệt do thủ trưởng đơn vị quy định. Nếu chưa trả nợ/chuyển điểm nhưng không thuộc diện buộc thôi học, vẫn được học tiếp các kỳ kế tiếp. Quy định này không nói I tự động thành F sau một năm. I là thiếu điểm bộ phận, khác X là chưa có kết quả thi kết thúc.

**Ý bắt buộc:**

- I là chưa đủ điểm đánh giá bộ phận, X là chưa có kết quả thi kết thúc.
- Vắng kiểm tra do ốm được thủ trưởng cho phép thuộc trường hợp I; phải trả nợ kỳ kế tiếp trừ ngoại lệ đơn vị, và chưa trả nợ nhưng chưa bị buộc thôi học vẫn được học tiếp.

**Căn cứ/giới hạn:**

- ev-1: 5115/QĐ-ĐHQGHN > Quy chế đính kèm > Chương VII > Điều 38 > Khoản 2 > Điểm c; trang PDF 39; `node:vnu_qd_5115_2014:attached_regulation:article_38:clause_2:point_c`.
- ev-2: 5115/QĐ-ĐHQGHN > Quy chế đính kèm > Chương VII > Điều 38 > Khoản 5; trang PDF 39; `node:vnu_qd_5115_2014:attached_regulation:article_38:clause_5`.
- ev-3: 5115/QĐ-ĐHQGHN > Quy chế đính kèm > Chương VII > Điều 38 > Khoản 5 > Điểm a; trang PDF 39; `node:vnu_qd_5115_2014:attached_regulation:article_38:clause_5:point_a`.

**Lỗi không chấp nhận:** I tự động chuyển F sau một năm.; I và X là cùng một ký hiệu.

### pilot-257 — SCENARIO_CALCULATION

**Lý do sửa:** Làm rõ GPA là loại nào; nếu chính là trung bình chung các học phần thì chưa đạt ngưỡng. Dùng Điều 28 khoản 1a–f, khoản 2 để giữ các điều kiện năm học/chỉ tiêu/đầu vào/chấp thuận.

**Câu hỏi v7:** Em khóa QH-2023, vừa học xong năm nhất và đạt GPA 2.4. Điểm tuyển sinh vào trường của em cao hơn điểm trúng tuyển của ngành B cùng năm. Em có được chuyển sang ngành B không?

**Câu hỏi v8:** Em khóa QH-2023, vừa học xong năm nhất. Điểm trung bình chung các học phần tính đến thời điểm xét là 2,40. Điểm tuyển sinh của em cao hơn điểm trúng tuyển ngành B cùng năm. Riêng với mức điểm học tập này, em đã đủ điều kiện để được xem xét chuyển sang ngành B chưa?

**Dữ kiện v7:** Khóa 2023; Hoàn thành năm nhất; GPA 2.4; Điểm trúng tuyển cao hơn ngành chuyển đến

**Dữ kiện v8:** Khóa 2023; Đã hoàn thành năm nhất; Trung bình chung các học phần 2,40; Đạt điểm tuyển sinh ngành B

**Đáp án v8:** Chưa đạt điều kiện điểm để được xem xét chuyển ngành: Điều 28 khoản 1c yêu cầu trung bình chung các học phần từ 2,50, trong khi bạn là 2,40. Điểm tuyển sinh cao hơn ngành B không thay được điều kiện điểm này. Đây là trung bình chung các học phần, không được tự đổi thành GPA tích lũy.

**Ý bắt buộc:**

- Chuyển ngành yêu cầu điểm trung bình chung các học phần ≥2,50; 2,40 thấp hơn ngưỡng nên chưa đủ điều kiện xét, dù đạt yêu cầu đầu vào.

**Căn cứ/giới hạn:**

- ev-1: 3626/QĐ-ĐHQGHN > Quy chế đính kèm > Chương III > Điều 28 > Khoản 1 > Điểm c; trang PDF 29; `node:vnu_qd_3626_2022:attached_regulation:article_28:clause_1:point_c`.

**Lỗi không chấp nhận:** Chỉ cần đạt điểm tuyển sinh là được chuyển ngành.; Ngưỡng này dùng GPA tích lũy thay vì trung bình chung các học phần.

### pilot-258 — SCENARIO_CALCULATION

**Lý do sửa:** Viết lại một kết luận rõ: chưa đáp ứng ngưỡng điểm; giữ các điều kiện đã học ít nhất một học kỳ và không thuộc diện buộc thôi học. Không cần thay node hiện có.

**Câu hỏi v7:** Em là sinh viên khóa 2019, em muốn xin nghỉ học tạm thời 1 năm để giải quyết việc gia đình. Em chưa bị cảnh báo học vụ lần nào và GPA là 1.8. Như vậy em có đủ điều kiện xin bảo lưu không?

**Câu hỏi v8:** Em khóa 2019, đã học ít nhất một học kỳ và không thuộc diện buộc thôi học. Em muốn nghỉ học tạm thời một năm vì việc gia đình, nhưng điểm trung bình chung tích lũy hiện là 1,80. Em đã đủ điều kiện nghỉ vì nhu cầu cá nhân chưa, và thời gian nghỉ này có tính vào thời gian học tối đa không?

**Dữ kiện v7:** Khóa 2019; Nghỉ học tạm thời vì việc gia đình; GPA 1.8; Chưa bị cảnh báo học vụ

**Dữ kiện v8:** Khóa 2019; Đã học ít nhất một học kỳ; Không thuộc diện buộc thôi học; GPA tích lũy 1,80; Muốn nghỉ một năm vì nhu cầu cá nhân

**Đáp án v8:** Chưa đủ điều kiện nghỉ học tạm thời vì nhu cầu cá nhân: GPA tích lũy 1,80 thấp hơn mức không dưới 2,00. Ngoài mức điểm này còn phải đã học ít nhất một học kỳ và không bị buộc thôi học. Thời gian nghỉ vì nhu cầu cá nhân được tính vào thời gian tối đa được phép học.

**Ý bắt buộc:**

- Nghỉ vì nhu cầu cá nhân cần đã học ít nhất một học kỳ, không bị buộc thôi học và tích lũy ≥2,00; 1,80 chưa đạt, và thời gian nghỉ loại này vẫn tính vào thời gian tối đa.

**Căn cứ/giới hạn:**

- ev-1: 5115/QĐ-ĐHQGHN > Quy chế đính kèm > Chương VI > Điều 33 > Khoản 3 > Điểm c; trang PDF 34; `node:vnu_qd_5115_2014:attached_regulation:article_33:clause_3:point_c`.

**Lỗi không chấp nhận:** Chỉ học xong một học kỳ là đủ dù GPA tích lũy 1,80.

### pilot-259 — SCENARIO_CALCULATION

**Lý do sửa:** Thay nhóm căn cứ bằng Điều 5 khoản 2d và Điều 46 khoản 2a–b nếu cần chứng minh F là không đạt. Ghi đủ quan hệ môn tiên quyết và trạng thái chưa tích lũy.

**Câu hỏi giữ nguyên:** Em khóa 2012, em đã đăng ký học môn A (tiên quyết của môn B) nhưng bị điểm F. Sang kỳ sau em có được đăng ký học môn B không?

**Đáp án v8:** Không được học môn B khi chưa hoàn thành môn tiên quyết A. Điểm F thuộc loại không đạt, nên đăng ký và học A nhưng bị F chưa đáp ứng yêu cầu hoàn thành môn A trước khi học B.

**Ý bắt buộc:**

- Môn tiên quyết phải được hoàn thành trước; F là không đạt nên chưa đáp ứng để học B.

**Căn cứ/giới hạn:**

- ev-1: 3079/QĐ-ĐHQGHN > Quy chế đính kèm > Chương I > Điều 5 > Khoản 2 > Điểm d; trang PDF 5; `node:vnu_qd_3079_2010:attached_regulation:article_5:clause_2:point_d`.
- ev-2: 3079/QĐ-ĐHQGHN > Quy chế đính kèm > Chương VIII > Điều 46 > Khoản 2 > Điểm b; trang PDF 46; `node:vnu_qd_3079_2010:attached_regulation:article_46:clause_2:point_b`.

**Lỗi không chấp nhận:** Chỉ cần đã đăng ký A, không cần hoàn thành A.

### pilot-260 — SCENARIO_CALCULATION

**Lý do sửa:** Nhóm support phải bao gồm giới hạn tại cuối khoản 1 và hậu quả khoản 2a. Không chỉ dẫn ngưỡng rồi coi đã có bằng chứng cho hậu quả.

**Câu hỏi giữ nguyên:** Em vào trường năm 2022. Em đã bị cảnh báo học vụ 2 lần liên tiếp. Kỳ này em tính toán lại thì vẫn tiếp tục bị cảnh báo học vụ lần 3 do kết quả kém. Nhà trường sẽ xử lý như thế nào với em?

**Đáp án v8:** Không được coi lần cảnh báo liên tiếp thứ ba là vẫn trong giới hạn. Thủ trưởng đơn vị quy định số lần cảnh báo nhưng không quá hai lần liên tiếp; số lần vượt giới hạn là một trường hợp buộc thôi học tại Điều 44 khoản 2a.

**Ý bắt buộc:**

- Giới hạn đơn vị đặt không quá hai cảnh báo liên tiếp; lần thứ ba liên tiếp vượt giới hạn và thuộc trường hợp buộc thôi học.

**Căn cứ/giới hạn:**

- ev-1: 3626/QĐ-ĐHQGHN > Quy chế đính kèm > Chương VII > Điều 44 > Khoản 1; trang PDF 47; `node:vnu_qd_3626_2022:attached_regulation:article_44:clause_1`.
- ev-2: 3626/QĐ-ĐHQGHN > Quy chế đính kèm > Chương VII > Điều 44 > Khoản 2; trang PDF 47; `node:vnu_qd_3626_2022:attached_regulation:article_44:clause_2`.
- ev-3: 3626/QĐ-ĐHQGHN > Quy chế đính kèm > Chương VII > Điều 44 > Khoản 2 > Điểm a; trang PDF 47; `node:vnu_qd_3626_2022:attached_regulation:article_44:clause_2:point_a`.

**Lỗi không chấp nhận:** Ba lần cảnh báo liên tiếp chưa vượt giới hạn tối đa.

### pilot-261 — SCENARIO_CALCULATION

**Lý do sửa:** Thay con số trong answer/claims; nêu phạm vi chương trình và loại tín chỉ được tính. Gắn TABLE cho bảng ngưỡng; 25 dưới cả ba ngưỡng vào năm hai.

**Câu hỏi v7:** Em là sinh viên khóa 2023, vừa hoàn thành năm học đầu tiên và tích lũy được 25 tín chỉ. Nhà trường sẽ xếp em vào năm thứ mấy ở năm học tới?

**Câu hỏi v8:** Em khóa 2023, học chương trình chuẩn. Sau học kỳ vừa rồi em tích lũy được 25 tín chỉ dùng xét năm đào tạo, đã loại trừ tự chọn tự do, GDTC, GDQP-AN và kỹ năng bổ trợ. Theo quy chế, em được xếp năm thứ mấy?

**Dữ kiện v7:** Khóa 2023; Tích lũy 25 tín chỉ

**Dữ kiện v8:** Khóa 2023; Chương trình chuẩn; 25 tín chỉ hợp lệ xét năm đào tạo sau kỳ học

**Đáp án v8:** Bạn vẫn xếp năm đào tạo thứ nhất: với chương trình chuẩn, dưới 35 tín chỉ là năm thứ nhất, từ 35 đến 70 là năm thứ hai. 25<35. Số tín chỉ xét năm đào tạo không tính tự chọn tự do, GDTC, GDQP-AN và kỹ năng bổ trợ.

**Ý bắt buộc:**

- Chương trình chuẩn: 25 tín chỉ được tính xét năm đào tạo thấp hơn 35, nên vẫn năm thứ nhất; loại trừ các nhóm tín chỉ nêu trong khoản 2.

**Căn cứ/giới hạn:**

- ev-1: 3626/QĐ-ĐHQGHN > Quy chế đính kèm > Chương III > Điều 17 > Khoản 2; trang PDF 15; `node:vnu_qd_3626_2022:attached_regulation:article_17:clause_2`.

**Lỗi không chấp nhận:** Năm thứ hai chương trình chuẩn bắt đầu từ 30 tín chỉ.

### pilot-262 — SCENARIO_CALCULATION

**Lý do sửa:** Ghi mục đích điều chỉnh điểm và số đồng tác giả. Nếu chỉ một tác giả và dùng xét quyền lợi thì 3,12+0,10=3,22; không sửa GPA tốt nghiệp thành 3,22. Dùng khoản 1, 2a và 3.

**Câu hỏi v7:** Em sinh viên khóa 2014, vừa đạt giải Ba nghiên cứu khoa học sinh viên cấp ĐHQGHN. GPA tích lũy của em đang là 3.12. Giải thưởng này có giúp em tăng điểm trung bình tích lũy không?

**Câu hỏi v8:** Em khóa 2014, điểm trung bình chung tích lũy trước thưởng là 3,12. Em là tác giả duy nhất của công trình đạt giải ba nghiên cứu khoa học cấp ĐHQGHN, không có giải khác. Khi xét học bổng em được cộng bao nhiêu và điểm dùng xét là bao nhiêu? Điểm thưởng này có dùng xếp hạng tốt nghiệp không?

**Dữ kiện v7:** Khóa 2014; Giải Ba NCKH cấp ĐHQGHN; GPA tích lũy 3.12

**Dữ kiện v8:** Khóa 2014; Điểm tích lũy trước thưởng 3,12; Giải ba NCKH cấp ĐHQGHN; Một tác giả, không có giải khác; Hỏi điểm xét học bổng và hạng tốt nghiệp

**Đáp án v8:** Khi xét học bổng/quyền lợi, giải ba cấp ĐHQGHN được thưởng 0,10; với một tác giả và không có giải khác, điểm dùng xét quyền lợi là 3,12+0,10=3,22. Không dùng điểm thưởng này để xếp loại học lực hoặc hạng tốt nghiệp, nên không biến GPA tốt nghiệp thành 3,22. Nếu nhiều tác giả thì chia đều điểm thưởng; nếu nhiều giải thì chỉ cộng một lần theo giải cao nhất.

**Ý bắt buộc:**

- Giải ba cấp ĐHQGHN có mức thưởng 0,10; một tác giả/không giải khác thì 3,12+0,10=3,22 dùng xét học bổng/quyền lợi, không dùng xếp học lực/tốt nghiệp; nhiều tác giả chia đều, nhiều giải chỉ lấy mức cao nhất một lần.

**Căn cứ/giới hạn:**

- ev-1: 5115/QĐ-ĐHQGHN > Quy chế đính kèm > Chương IV > Điều 29 > Khoản 1; trang PDF 29; `node:vnu_qd_5115_2014:attached_regulation:article_29:clause_1`.
- ev-2: 5115/QĐ-ĐHQGHN > Quy chế đính kèm > Chương IV > Điều 29 > Khoản 2 > Điểm a; trang PDF 29; `node:vnu_qd_5115_2014:attached_regulation:article_29:clause_2:point_a`.
- ev-3: 5115/QĐ-ĐHQGHN > Quy chế đính kèm > Chương IV > Điều 29 > Khoản 2 > Điểm b; trang PDF 29; `node:vnu_qd_5115_2014:attached_regulation:article_29:clause_2:point_b`.
- ev-4: 5115/QĐ-ĐHQGHN > Quy chế đính kèm > Chương IV > Điều 29 > Khoản 3; trang PDF 29; `node:vnu_qd_5115_2014:attached_regulation:article_29:clause_3`.

**Lỗi không chấp nhận:** Điểm thưởng làm GPA dùng xếp hạng tốt nghiệp tăng lên 3,22.; Mọi đồng tác giả đều được cộng đủ 0,10.

### pilot-263 — SCENARIO_CALCULATION

**Lý do sửa:** Giữ nội dung, sửa metadata chung. Đây là câu có tình huống áp dụng quy tắc, không cần thêm phép tính giả.

**Câu hỏi giữ nguyên:** Kỳ trước (khóa 2022) em có học môn Hóa đại cương và được điểm C. Nay em muốn đăng ký học lại để cải thiện điểm. Em có được đăng ký học cải thiện không?

**Đáp án v8:** Không. Quy chế áp dụng cho khóa 2022 cho đăng ký học cải thiện đối với học phần đạt D hoặc D+. Điểm C không thuộc nhóm đó.

**Ý bắt buộc:**

- Điểm C không thuộc nhóm D/D+ được đăng ký học cải thiện.

**Căn cứ/giới hạn:**

- ev-1: 3626/QĐ-ĐHQGHN > Quy chế đính kèm > Chương III > Điều 21 > Khoản 5; trang PDF 20; `node:vnu_qd_3626_2022:attached_regulation:article_21:clause_5`.

**Lỗi không chấp nhận:** Mọi điểm đạt, bao gồm C, đều được đăng ký cải thiện theo quy chế 2022.

### pilot-264 — SCENARIO_CALCULATION

**Lý do sửa:** Bổ sung thời điểm bị phát hiện và quyết định xử lý; tách bài thi khỏi học phần. Dùng Điều 35 khoản 4c, Điều 37 khoản 1 và Điều 41 khoản 2/4 khi thật sự cần kết luận điểm học phần.

**Câu hỏi v7:** Trong kỳ thi cuối kỳ vừa rồi, bạn em (khóa 2023) bị phát hiện mang điện thoại vào phòng thi dù chưa sử dụng. Môn đó có 3 tín chỉ. Môn đó bạn ấy sẽ bị điểm F hay bị đình chỉ thi?

**Câu hỏi v8:** Bạn em khóa 2023 bị phát hiện mang điện thoại không được phép vào phòng thi sau khi bóc đề, dù chưa sử dụng, và bị quyết định đình chỉ thi. Bạn bị điểm 0 cho bài thi hay tự động điểm F cho cả học phần?

**Dữ kiện v7:** Khóa 2023; Mang điện thoại vào phòng thi; Chưa sử dụng

**Dữ kiện v8:** Khóa 2023; Điện thoại là vật dụng không được phép; Phát hiện sau khi bóc đề; Đã có quyết định đình chỉ thi; Chưa có dữ kiện về quyết định nhận F học phần

**Đáp án v8:** Sinh viên bị đình chỉ thi và nhận 0 cho bài thi học phần khi bị phát hiện mang vật dụng không được phép sau khi bóc đề. Phải ra khỏi phòng thi ngay sau quyết định đình chỉ. Đây là điểm bài thi, không tự động là 0/F cho cả học phần: điểm học phần còn được tổng hợp theo trọng số; F do kỷ luật cần quyết định phải nhận F.

**Ý bắt buộc:**

- Vật dụng không được phép bị phát hiện sau khi bóc đề dẫn đình chỉ thi, 0 bài thi và ra khỏi phòng thi sau quyết định.
- Không tự đồng nhất 0 bài thi với 0/F học phần; điểm học phần được tổng hợp theo trọng số, còn F do vi phạm cần quyết định nhận F.

**Căn cứ/giới hạn:**

- ev-1: 3626/QĐ-ĐHQGHN > Quy chế đính kèm > Chương VI > Điều 35 > Khoản 4 > Điểm c; trang PDF 37; `node:vnu_qd_3626_2022:attached_regulation:article_35:clause_4:point_c`.
- ev-2: 3626/QĐ-ĐHQGHN > Quy chế đính kèm > Chương VII > Điều 41 > Khoản 2; trang PDF 43; `node:vnu_qd_3626_2022:attached_regulation:article_41:clause_2`.
- ev-3: 3626/QĐ-ĐHQGHN > Quy chế đính kèm > Chương VII > Điều 41 > Khoản 4; trang PDF 44; `node:vnu_qd_3626_2022:attached_regulation:article_41:clause_4`.

**Lỗi không chấp nhận:** Đình chỉ thi luôn tự động đồng nghĩa F cả học phần.

### pilot-265 — DIRECT

**Lý do sửa:** Làm rõ học văn bằng hai hay công nhận kết quả cho chương trình đang học; dùng Điều 22 khoản 1–3 hoặc Điều 25 khoản 1–3 tương ứng. Không trộn hai chế độ hay tự thêm ngưỡng C.

**Câu hỏi v7:** Em trúng tuyển năm 2022 và trước đó đã có bằng Đại học một trường khác. Các học phần đại cương của em có được chuyển đổi và miễn học tại VNU không, hay phải học lại từ đầu?

**Câu hỏi v8:** Em đã có bằng đại học và nhập học văn bằng thứ hai theo hình thức vừa làm vừa học khóa 2022. Các học phần trong chương trình thứ nhất được xét bảo lưu theo mức tương đương nội dung và mức điểm nào? Ai quyết định kết quả công nhận cụ thể?

**Dữ kiện v7:** Khóa 2022; Đã có bằng đại học khác; Xin chuyển đổi và miễn học đại cương

**Dữ kiện v8:** Đã có bằng đại học; Nhập học văn bằng thứ hai VLVH khóa 2022; Hỏi nguyên tắc bảo lưu và thẩm quyền

**Đáp án v8:** Với đào tạo văn bằng thứ hai theo hình thức vừa làm vừa học, học phần của chương trình thứ nhất có từ 80% nội dung tương đương với học phần mới và điểm đạt D trở lên được bảo lưu theo nguyên tắc tại Điều 25 khoản 2. Tương đương 50% đến dưới 80% thì không bảo lưu, có thể tự học và dự thi; dưới 50% hoặc chưa học thì phải dự học. Thủ trưởng đơn vị quyết định cụ thể căn cứ phụ lục văn bằng; không tự đặt ngưỡng C.

**Ý bắt buộc:**

- Văn bằng hai VLVH dành cho người đã có bằng; bảo lưu học phần có nội dung tương đương ≥80% và điểm ≥D; mức 50%–<80% có thể tự học/thi, dưới 50% hoặc chưa học phải dự học; đơn vị quyết định cụ thể.

**Căn cứ/giới hạn:**

- ev-1: 3626/QĐ-ĐHQGHN > Quy chế đính kèm > Chương III > Điều 25 > Khoản 1; trang PDF 24; `node:vnu_qd_3626_2022:attached_regulation:article_25:clause_1`.
- ev-2: 3626/QĐ-ĐHQGHN > Quy chế đính kèm > Chương III > Điều 25 > Khoản 2; trang PDF 24; `node:vnu_qd_3626_2022:attached_regulation:article_25:clause_2`.
- ev-3: 3626/QĐ-ĐHQGHN > Quy chế đính kèm > Chương III > Điều 25 > Khoản 3; trang PDF 24; `node:vnu_qd_3626_2022:attached_regulation:article_25:clause_3`.

**Lỗi không chấp nhận:** Điều 25 yêu cầu đạt C trở lên mới được bảo lưu.; Nội dung tương đương 50% đủ để tự động bảo lưu.

### pilot-266 — SCENARIO_CALCULATION

**Lý do sửa:** Thu hẹp câu hỏi về nguyên tắc có căn cứ, không yêu cầu quyết định hồ sơ hoặc con số phụ thuộc dữ kiện chưa cho. Nêu cần công nhận phù hợp chương trình và điều kiện học tại đơn vị khác; dùng Điều 5 khoản 2c, Điều 28 khoản 2a/d. Không hứa “bất cứ đơn vị/học phần” sẽ được tính.

**Câu hỏi v7:** Em khóa 2011, trong chương trình học của em có yêu cầu 6 tín chỉ tự chọn tự do. Em có thể đăng ký các học phần ngoài chương trình đào tạo của ngành mình ở các trường khác trong ĐHQGHN để tính vào số tín chỉ này không?

**Câu hỏi v8:** Em khóa 2011, chương trình có yêu cầu sáu tín chỉ tự chọn tự do. Quyền học và thi ở đơn vị khác trong ĐHQGHN có đồng nghĩa em được chọn bất cứ môn ngoài chương trình nào để tự động tính vào sáu tín chỉ này không? Môn tự chọn tự do được ghi bảng điểm và tính GPA thế nào?

**Dữ kiện v7:** Khóa 2011; Yêu cầu tự chọn tự do

**Dữ kiện v8:** Khóa 2011; Chương trình yêu cầu sáu tín chỉ tự chọn tự do; Hỏi phạm vi quyền học khác đơn vị, không yêu cầu công nhận một môn cụ thể

**Đáp án v8:** Không thể khẳng định bất cứ môn ngoài chương trình ở đơn vị khác đều được tính vào sáu tín chỉ của chương trình bạn. Quy chế có môn tự chọn tự do theo nhu cầu cá nhân; kết quả đạt được ghi bảng điểm và không tính GPA. Quyền đăng ký/thi ở đơn vị khác nói về môn học trong chương trình đào tạo. Việc đáp ứng sáu tín chỉ cụ thể phải theo chương trình và cách tổ chức đăng ký của đơn vị, không chỉ theo điều kiện không trùng môn.

**Ý bắt buộc:**

- Tự chọn tự do theo nhu cầu cá nhân, không tính GPA và được ghi bảng điểm; môn tự chọn tự do đạt D trở lên được ghi nhận theo quy định.
- Đơn vị tổ chức đăng ký; quyền học/thi tại bất kỳ đơn vị ĐHQGHN áp dụng với môn trong chương trình đào tạo, nên không suy mọi môn ngoài chương trình đều hoàn thành sáu tín chỉ.

**Căn cứ/giới hạn:**

- ev-1: 3079/QĐ-ĐHQGHN > Quy chế đính kèm > Chương I > Điều 5 > Khoản 2 > Điểm c; trang PDF 5; `node:vnu_qd_3079_2010:attached_regulation:article_5:clause_2:point_c`.
- ev-2: 3079/QĐ-ĐHQGHN > Quy chế đính kèm > Chương IV > Điều 28 > Khoản 2 > Điểm d; trang PDF 27; `node:vnu_qd_3079_2010:attached_regulation:article_28:clause_2:point_d`.
- ev-3: 3079/QĐ-ĐHQGHN > Quy chế đính kèm > Chương IV > Điều 28 > Khoản 2 > Điểm a; trang PDF 26; `node:vnu_qd_3079_2010:attached_regulation:article_28:clause_2:point_a`.

**Lỗi không chấp nhận:** Bất kỳ môn ngoài chương trình đều được tính đủ yêu cầu sáu tín chỉ chỉ cần không trùng.

### pilot-267 — CLARIFICATION

**Lý do sửa:** Giữ câu hỏi cá nhân; chuyển CLARIFICATION vì thiếu dữ kiện quyết định kết luận. Dùng Điều 20 khoản 8a; nếu muốn quyết định trường hợp cá nhân, cần điều kiện của đơn vị. Có thể giữ kiểu trả lời có giới hạn hoặc đổi CLARIFICATION tùy mục đích câu.

**Câu hỏi giữ nguyên:** Em khóa QH-2015, hiện đang học năm cuối. Điểm trung bình chung tích lũy của em là 2.2. Vậy em có được đăng ký làm khóa luận tốt nghiệp không?

**Đáp án v8:** Bạn học đơn vị và chương trình nào, và đơn vị quy định điều kiện đăng ký khóa luận ra sao? Chỉ từ GPA tích lũy 2,2 chưa thể kết luận được đăng ký. Quy chế giao thủ trưởng đơn vị quy định điều kiện; không có một ngưỡng GPA chung trong điều khoản này để quyết định thay quy định của đơn vị.

**Ý bắt buộc:**

- Hỏi đơn vị/chương trình và điều kiện đăng ký khóa luận áp dụng.
- Không kết luận đủ hoặc không đủ điều kiện chỉ từ GPA 2,2; không tự đặt ngưỡng chung.

**Căn cứ/giới hạn:**

- Thông tin cần hỏi: Đơn vị và chương trình đào tạo cụ thể; Điều kiện đăng ký khóa luận do đơn vị quy định cho chương trình.
- Nguồn đã rà: 5115, Điều 20 khoản 8a, c; trang PDF 20, 21.

**Lỗi không chấp nhận:** Toàn ĐHQGHN có một GPA tối thiểu cố định do Điều 20 quy định cho mọi khóa luận.

### pilot-268 — DIRECT

**Lý do sửa:** Thu hẹp câu hỏi về nguyên tắc có căn cứ, không yêu cầu quyết định hồ sơ hoặc con số phụ thuộc dữ kiện chưa cho. Dùng Điều 24 khoản 6 và Điều 16 khoản 1đ nếu cần tính thời gian cụ thể; chưa biết loại/độ dài chương trình thứ nhất thì không tự đưa một số năm.

**Câu hỏi v7:** Em khóa 2018 đang học bằng kép. Thời gian tối đa để em hoàn thành cả bằng thứ 1 và bằng thứ 2 là bao lâu? Có được cộng thời gian của 2 bằng lại không?

**Câu hỏi v8:** Em khóa 2018 đang học đồng thời hai chương trình. Giới hạn thời gian hoàn thành cả hai căn cứ theo chương trình nào? Có được cộng thời gian tối đa của hai chương trình lại không?

**Dữ kiện v7:** Khóa 2018; Học cùng lúc 2 chương trình; Hỏi thời gian tối đa

**Dữ kiện v8:** Khóa 2018; Học đồng thời hai chương trình; Hỏi nguyên tắc giới hạn thời gian, không hỏi một số năm cụ thể

**Đáp án v8:** Không cộng thời gian của hai chương trình. Thời gian khóa học đồng thời hai chương trình không vượt quá thời gian đào tạo tối đa của chương trình thứ nhất. Số năm cụ thể tùy độ dài/loại chương trình thứ nhất; không tự gán chung sáu năm cho mọi người.

**Ý bắt buộc:**

- Học đồng thời hai chương trình không được vượt thời gian đào tạo tối đa của chương trình thứ nhất.

**Căn cứ/giới hạn:**

- ev-1: 5115/QĐ-ĐHQGHN > Quy chế đính kèm > Chương III > Điều 16 > Khoản 1 > Điểm đ; trang PDF 15; `node:vnu_qd_5115_2014:attached_regulation:article_16:clause_1:point_dd`.

**Lỗi không chấp nhận:** Được cộng thời gian tối đa của hai chương trình.

### pilot-269 — DIRECT

**Lý do sửa:** Bỏ khẳng định “hủy/xóa khỏi lịch sử”. Dùng Điều 23 khoản 2–3, phân biệt kỳ chính/kỳ phụ và xét các điều kiện thực tế; không tạo thêm hai chế độ xử lý không có căn cứ.

**Câu hỏi v7:** Chào thầy cô, em là sinh viên khóa 2022. Hiện đang trong tuần học thứ 2 của học kỳ, em phát hiện môn A trùng lịch làm thêm nên không theo được. Em có thể hủy đăng ký học phần này không, hay bắt buộc phải xin rút học phần (có lưu trong bảng điểm)?

**Câu hỏi v8:** Em khóa 2022, đang ở tuần thứ hai của học kỳ chính và muốn rút một học phần vì lịch làm thêm. Em phải làm thủ tục gì, khi nào được ngừng lên lớp và có được hoàn học phí không?

**Dữ kiện v7:** Khóa 2022; Tuần học thứ 2; Muốn hủy đăng ký học phần

**Dữ kiện v8:** Khóa 2022; Tuần thứ hai kỳ chính; Muốn rút một học phần do lịch làm thêm

**Đáp án v8:** Trong tuần thứ hai của kỳ chính còn trong hạn rút hai tuần. Bạn phải tự viết đơn, được thủ trưởng đơn vị chấp thuận và không vi phạm khối lượng theo Điều 21 khoản 1; chỉ được không lên lớp sau khi giảng viên nhận giấy báo của Phòng Đào tạo. Rút được chấp nhận trong hạn thì trả lại học phí. Không có căn cứ từ quy định này để hứa xóa mọi lịch sử hay đổi tên thành hủy không lưu dấu vết.

**Ý bắt buộc:**

- Tuần hai kỳ chính còn trong hạn rút được hoàn học phí; phải có đơn/chấp thuận/không vi phạm khối lượng, và giảng viên nhận giấy báo trước khi ngừng lên lớp.

**Căn cứ/giới hạn:**

- ev-1: 3626/QĐ-ĐHQGHN > Quy chế đính kèm > Chương III > Điều 23 > Khoản 2; trang PDF 22; `node:vnu_qd_3626_2022:attached_regulation:article_23:clause_2`.
- ev-2: 3626/QĐ-ĐHQGHN > Quy chế đính kèm > Chương III > Điều 23 > Khoản 3; trang PDF 22; `node:vnu_qd_3626_2022:attached_regulation:article_23:clause_3`.
- ev-3: 3626/QĐ-ĐHQGHN > Quy chế đính kèm > Chương III > Điều 23 > Khoản 3 > Điểm a; trang PDF 22; `node:vnu_qd_3626_2022:attached_regulation:article_23:clause_3:point_a`.
- ev-4: 3626/QĐ-ĐHQGHN > Quy chế đính kèm > Chương III > Điều 23 > Khoản 3 > Điểm b; trang PDF 22; `node:vnu_qd_3626_2022:attached_regulation:article_23:clause_3:point_b`.
- ev-5: 3626/QĐ-ĐHQGHN > Quy chế đính kèm > Chương III > Điều 23 > Khoản 3 > Điểm c; trang PDF 22; `node:vnu_qd_3626_2022:attached_regulation:article_23:clause_3:point_c`.

**Lỗi không chấp nhận:** Quy chế bảo đảm xóa học phần khỏi mọi lịch sử đăng ký.; Có thể tự bỏ học ngay khi nộp đơn.

### pilot-270 — INSUFFICIENT_EVIDENCE

**Lý do sửa:** Giữ vấn đề hỏi; đổi sang INSUFFICIENT_EVIDENCE vì ba PDF không đủ căn cứ cho kết luận cụ thể. Nêu cần quy định coi thi/đơn vị và quyết định xác nhận lý do. Điều 35 khoản 5 giao quy trình cho đơn vị; khoản 2/9 xử lý vắng có lý do. Chuyển INSUFFICIENT_EVIDENCE nếu vẫn hỏi ngưỡng phút cụ thể.

**Câu hỏi giữ nguyên:** Kỳ thi cuối kỳ môn Kinh tế vi mô (em khóa 2016), em đến phòng thi trễ 20 phút do kẹt xe. Cán bộ coi thi không cho vào. Vậy em có được thi bù không, hay phải học lại?

**Đáp án v8:** Chưa đủ căn cứ trong ba quy chế để quyết định trường hợp đến muộn 20 phút do kẹt xe được thi bù hay phải học lại. Quy chế 2014 giao quy trình tổ chức thi cho đơn vị và quy định xử lý vắng thi tùy lý do được xác nhận/chấp thuận. Cần quy định coi thi và quyết định của đơn vị về lý do, quyền dự thi kỳ phụ; không tự đặt ngưỡng đi muộn hoặc mặc định kẹt xe luôn bị bác.

**Ý bắt buộc:**

- Không tự đưa ngưỡng 15 phút từ nguồn chưa có.
- Nêu cần quy trình coi thi và quyết định về lý do/chấp thuận, chưa đủ căn cứ quyết định trường hợp cụ thể.

**Căn cứ/giới hạn:**

- Đã rà 5115 Điều 35 khoản 2, 5, 9 (PDF 35–36) về kỳ phụ, quy trình thi và vắng thi; Điều 32 khoản 4c (PDF 33) là đình chỉ vì vi phạm, không chứng minh ngưỡng phút đi muộn.
- Cần quy định coi thi của đơn vị và thông tin xử lý/cho phép ở buổi thi cụ thể; chưa nằm trong corpus.

**Lỗi không chấp nhận:** Ba quy chế khẳng định đến muộn trên 15 phút luôn bị cấm thi.; Tắc đường trong mọi trường hợp không thể là lý do chính đáng.

### pilot-271 — SCENARIO_CALCULATION

**Lý do sửa:** Sửa 14 thành giới hạn 18 theo điều kiện học lực, đồng thời kiểm cap chung/kế hoạch chương trình; dẫn Điều 45 khoản 2đ nếu cần chứng minh 1,8 là yếu. Không coi 18 luôn là giới hạn duy nhất.

**Câu hỏi v7:** Em vừa kết thúc học kỳ 1 năm nhất (khóa 2022). Do gia đình có việc buồn, em chểnh mảng nên GPA kỳ 1 chỉ đạt 1.8. Như vậy kỳ 2 em được đăng ký tối đa bao nhiêu tín chỉ?

**Câu hỏi v8:** Em khóa 2022, GPA học kỳ vừa rồi là 1,80 nhưng chưa thuộc diện buộc thôi học. Kỳ chính tới không phải kỳ cuối khóa; khối lượng trung bình một kỳ theo kế hoạch chuẩn là 16 tín chỉ. Chỉ tính các học phần thuộc giới hạn đăng ký, em được đăng ký tối đa bao nhiêu tín chỉ?

**Dữ kiện v7:** Khóa 2022; Kỳ 1 năm nhất; GPA 1.8

**Dữ kiện v8:** Khóa 2022; GPA học kỳ 1,80; Chưa thuộc diện buộc thôi học; Kỳ chính, không phải kỳ cuối; Trung bình kế hoạch chuẩn 16 tín chỉ/kỳ; Chỉ tính tín chỉ nằm trong cap Điều 21 khoản 1

**Đáp án v8:** Theo điều kiện điểm học kỳ dưới 2,00 và chưa thuộc diện buộc thôi học, được đăng ký không quá 18 tín chỉ trong kỳ chính. Còn phải thỏa cap chung không vượt 3/2 khối lượng trung bình kỳ theo kế hoạch chuẩn, với phạm vi loại trừ ở Điều 21 khoản 1. Ở đây trung bình 16 cho cap 24; kết hợp hai giới hạn lấy min(18,24)=18 tín chỉ được tính trong giới hạn. Không phải 14.

**Ý bắt buộc:**

- Điểm học kỳ 1,80<2,00 và chưa bị buộc thôi học thuộc giới hạn 18 tín chỉ kỳ chính.
- Cap chung là 3/2 trung bình kế hoạch, loại trừ các nhóm nêu trong khoản 1; 16×3/2=24, nên kết hợp với cap 18 được tối đa 18 trong tình huống.

**Căn cứ/giới hạn:**

- ev-1: 3626/QĐ-ĐHQGHN > Quy chế đính kèm > Chương III > Điều 23 > Khoản 1 > Điểm c; trang PDF 22; `node:vnu_qd_3626_2022:attached_regulation:article_23:clause_1:point_c`.
- ev-2: 3626/QĐ-ĐHQGHN > Quy chế đính kèm > Chương III > Điều 21 > Khoản 1; trang PDF 18; `node:vnu_qd_3626_2022:attached_regulation:article_21:clause_1`.

**Lỗi không chấp nhận:** Học lực yếu bị giới hạn 14 tín chỉ theo quy chế 2022.; 18 luôn là cap duy nhất bất kể kế hoạch chương trình.

### pilot-272 — INSUFFICIENT_EVIDENCE

**Lý do sửa:** Giữ vấn đề hỏi; đổi sang INSUFFICIENT_EVIDENCE vì ba PDF không đủ căn cứ cho kết luận cụ thể. Dùng câu INSUFFICIENT_EVIDENCE về quy định tuyển sinh cụ thể, hoặc viết câu mới về nghỉ tạm thời của sinh viên đang học. Không sử dụng nghĩa vụ sinh viên để chứng minh bảo lưu tuyển sinh.

**Câu hỏi giữ nguyên:** Em vừa nhận giấy báo trúng tuyển năm 2023 nhưng ngay sau đó em nhận lệnh đi nghĩa vụ quân sự. Em có thể xin bảo lưu kết quả tuyển sinh được không và thời gian bảo lưu tối đa là bao lâu?

**Đáp án v8:** Corpus chưa đủ căn cứ xác nhận quyền bảo lưu kết quả trúng tuyển và thời hạn tối đa cho người mới nhận giấy báo rồi đi nghĩa vụ. Không đồng nhất với quyền nghỉ tạm thời/bảo lưu kết quả đã học của sinh viên đang học được động viên vào lực lượng vũ trang. Cần quy chế tuyển sinh/hướng dẫn nhập học và quyết định của đơn vị áp dụng cho năm tuyển sinh 2023.

**Ý bắt buộc:**

- Phân biệt bảo lưu trúng tuyển với nghỉ tạm thời/bảo lưu kết quả học tập của sinh viên đã học.
- Nêu thiếu quy định tuyển sinh về quyền/thời hạn và cần hướng dẫn, quyết định đơn vị cho năm 2023.

**Căn cứ/giới hạn:**

- Đã rà 3626 Điều 9 (PDF 9) về tuyển sinh và Điều 36 khoản 3a (PDF 38) về nghỉ tạm thời/bảo lưu kết quả đã học; chưa có quy tắc và thời hạn bảo lưu kết quả trúng tuyển cho tình huống này.
- Cần quy chế tuyển sinh/hướng dẫn tuyển sinh 2023, hướng dẫn nhập học và quyết định bảo lưu của đơn vị; không tự thêm nguồn vào corpus.

**Lỗi không chấp nhận:** Điều về nghỉ tạm thời tự động chứng minh bảo lưu trúng tuyển bằng thời gian nghĩa vụ.; Dùng nghĩa vụ sinh viên để chứng minh thời hạn bảo lưu tuyển sinh.

### pilot-273 — SCENARIO_CALCULATION

**Lý do sửa:** Làm rõ đã đạt/được miễn hay chỉ chưa nhận giấy. Dùng Điều 51 khoản 1g, 3 (cùng Điều 30 khi xét miễn). Không khẳng định mọi trường hợp thiếu chứng chỉ đều không được xét.

**Câu hỏi v7:** Bạn em khóa 2012, đã hoàn thành đủ số tín chỉ và có điểm bảo vệ khóa luận nhưng chưa có chứng chỉ giáo dục quốc phòng. Vậy bạn ấy có được cấp bằng tốt nghiệp tạm thời để đi xin việc không?

**Câu hỏi v8:** Em khóa 2012, đã hoàn thành các điều kiện tốt nghiệp khác nhưng chưa được đánh giá đạt môn GDQP-AN và không thuộc diện miễn. Em đã đạt GDTC. Em có được xét cấp bằng tốt nghiệp ngay không? Nếu chưa thì có thể xin giấy chứng nhận những môn đã học không?

**Dữ kiện v7:** Khóa 2012; Thiếu chứng chỉ GDQP

**Dữ kiện v8:** Khóa 2012; Các điều kiện khác đã hoàn thành; Chưa được đánh giá đạt GDQP-AN, không được miễn; Đã đạt GDTC; Hỏi cấp bằng và chứng nhận môn đã học

**Đáp án v8:** Chưa đủ điều kiện xét tốt nghiệp vì chưa được đánh giá đạt GDQP-AN và không thuộc diện miễn. Điều 51 khoản 1g yêu cầu đạt GDQP-AN và GDTC; chưa đủ điều kiện thì chưa được cấp bằng tốt nghiệp. Sinh viên chưa tốt nghiệp vẫn được cấp giấy chứng nhận các môn đã học trong chương trình. Không đồng nhất thiếu bản chứng chỉ giấy với chưa đạt nếu tình huống khác đã đạt/được miễn.

**Ý bắt buộc:**

- Chưa đạt GDQP-AN và không thuộc diện miễn thì chưa đáp ứng Điều 51 khoản 1g để xét tốt nghiệp.
- Sinh viên chưa tốt nghiệp được cấp giấy chứng nhận các môn đã học trong chương trình.

**Căn cứ/giới hạn:**

- ev-1: 3079/QĐ-ĐHQGHN > Quy chế đính kèm > Chương IX > Điều 51 > Khoản 1; trang PDF 49; `node:vnu_qd_3079_2010:attached_regulation:article_51:clause_1`.
- ev-2: 3079/QĐ-ĐHQGHN > Quy chế đính kèm > Chương IX > Điều 51 > Khoản 1 > Điểm g; trang PDF 49; `node:vnu_qd_3079_2010:attached_regulation:article_51:clause_1:point_g`.
- ev-3: 3079/QĐ-ĐHQGHN > Quy chế đính kèm > Chương IX > Điều 51 > Khoản 3; trang PDF 50; `node:vnu_qd_3079_2010:attached_regulation:article_51:clause_3`.

**Lỗi không chấp nhận:** Chỉ thiếu bản giấy chứng chỉ luôn đồng nghĩa không đạt GDQP-AN.; Có thể cấp bằng tốt nghiệp dù chưa đạt điều kiện GDQP-AN và không được miễn.

### pilot-274 — DIRECT

**Lý do sửa:** Dùng Điều 26 khoản 1b/c và các điều kiện liên quan; giữ đầy đủ OR/AND. Phân biệt học đồng thời với văn bằng hai dành cho người đã tốt nghiệp.

**Câu hỏi giữ nguyên:** Em học khóa 2022, em đang học năm thứ 2 chương trình thứ nhất. Em có thể đăng ký học chương trình thứ hai để lấy bằng kép không, hay phải học xong mới được đăng ký văn bằng 2?

**Đáp án v8:** Không phải học xong chương trình thứ nhất mới được đăng ký học đồng thời chương trình thứ hai. Đào tạo chính quy cần ngành chính khác, đã học ít nhất hai học kỳ, có đơn và trả học phí; điều kiện điểm là trung bình tất cả học phần ≥2,50 AND đáp ứng ngưỡng bảo đảm chất lượng đầu vào, OR ≥2,00 AND đáp ứng điều kiện trúng tuyển chương trình thứ hai trong năm tuyển sinh. Văn bằng hai là chế độ khác dành cho người đã có bằng, theo hình thức vừa làm vừa học.

**Ý bắt buộc:**

- Được đăng ký học đồng thời theo hình thức chính quy khi đủ khác ngành, hai học kỳ, đơn/học phí và một trong hai nhánh điều kiện điểm + đầu vào, không phải chỉ GPA ≥2,50.
- Văn bằng thứ hai VLVH dành cho người đã có bằng đại học, khác học đồng thời hai chương trình.

**Căn cứ/giới hạn:**

- ev-1: 3626/QĐ-ĐHQGHN > Quy chế đính kèm > Chương III > Điều 26 > Khoản 1; trang PDF 24; `node:vnu_qd_3626_2022:attached_regulation:article_26:clause_1`.
- ev-2: 3626/QĐ-ĐHQGHN > Quy chế đính kèm > Chương III > Điều 26 > Khoản 1 > Điểm a; trang PDF 24; `node:vnu_qd_3626_2022:attached_regulation:article_26:clause_1:point_a`.
- ev-3: 3626/QĐ-ĐHQGHN > Quy chế đính kèm > Chương III > Điều 26 > Khoản 1 > Điểm b; trang PDF 24; `node:vnu_qd_3626_2022:attached_regulation:article_26:clause_1:point_b`.
- ev-4: 3626/QĐ-ĐHQGHN > Quy chế đính kèm > Chương III > Điều 26 > Khoản 1 > Điểm c; trang PDF 24; `node:vnu_qd_3626_2022:attached_regulation:article_26:clause_1:point_c`.
- ev-5: 3626/QĐ-ĐHQGHN > Quy chế đính kèm > Chương III > Điều 26 > Khoản 1 > Điểm d; trang PDF 25; `node:vnu_qd_3626_2022:attached_regulation:article_26:clause_1:point_d`.
- ev-6: 3626/QĐ-ĐHQGHN > Quy chế đính kèm > Chương III > Điều 25 > Khoản 1; trang PDF 24; `node:vnu_qd_3626_2022:attached_regulation:article_25:clause_1`.

**Lỗi không chấp nhận:** Mọi trường hợp học chương trình thứ hai phải có điểm ≥2,50, không có nhánh ≥2,00 kèm điều kiện trúng tuyển.; Phải tốt nghiệp chương trình thứ nhất mới được học đồng thời.

### pilot-275 — SCENARIO_CALCULATION

**Lý do sửa:** Sửa tập đối tượng kỳ phụ; dẫn Điều 35 khoản 2. Nếu giải thích cách cải thiện D thì thêm Điều 20 khoản 5 về học lại D/D+; không coi thi phụ là thi lại cho mọi người trượt.

**Câu hỏi v7:** Em khóa QH-2015, môn Xã hội học điểm thi cuối kỳ của em bị 3 (điểm tổng kết môn là D). Em muốn đăng ký thi lại ở kỳ thi phụ của học kỳ này để cải thiện lên điểm C có được không?

**Câu hỏi v8:** Em khóa QH-2015, đã dự kỳ thi chính môn Xã hội học và được điểm thi cuối kỳ 3, nhưng điểm học phần tổng hợp là D. Em có được thi lại ở kỳ phụ cùng học kỳ để nâng lên C không? Nếu muốn cải thiện điểm D thì theo hình thức nào?

**Dữ kiện v7:** Khóa 2015; Điểm tổng kết D; Muốn thi lại ở kỳ thi phụ để cải thiện

**Dữ kiện v8:** Khóa 2015; Đã dự kỳ thi chính; Điểm thi cuối kỳ 3; Điểm học phần tổng hợp D; Muốn thi lại kỳ phụ để cải thiện

**Đáp án v8:** Không. Kỳ phụ chỉ dành cho sinh viên chưa dự kỳ chính vì lý do chính đáng được cơ quan có thẩm quyền xác nhận và được thủ trưởng đơn vị cho phép; bạn đã thi kỳ chính nên không thuộc nhóm này. Nếu muốn cải thiện điểm học phần D, có thể đăng ký học lại theo Điều 20 khoản 5, không dùng kỳ phụ như kỳ thi lại chung cho môn trượt.

**Ý bắt buộc:**

- Đã dự kỳ thi chính không thuộc đối tượng kỳ phụ chỉ dành cho người chưa dự vì lý do chính đáng được xác nhận và cho phép.
- Điểm học phần D thuộc nhóm D/D+ được đăng ký học cải thiện; đó là đăng ký học lại, không tự chuyển thành thi phụ.

**Căn cứ/giới hạn:**

- ev-1: 5115/QĐ-ĐHQGHN > Quy chế đính kèm > Chương VII > Điều 35 > Khoản 2; trang PDF 35; `node:vnu_qd_5115_2014:attached_regulation:article_35:clause_2`.
- ev-2: 5115/QĐ-ĐHQGHN > Quy chế đính kèm > Chương III > Điều 20 > Khoản 5; trang PDF 20; `node:vnu_qd_5115_2014:attached_regulation:article_20:clause_5`.

**Lỗi không chấp nhận:** Kỳ thi phụ dành cho mọi người có điểm học phần không đạt.

### pilot-276 — INSUFFICIENT_EVIDENCE

**Lý do sửa:** Giữ vấn đề hỏi; đổi sang INSUFFICIENT_EVIDENCE vì ba PDF không đủ căn cứ cho kết luận cụ thể. Chỉ nêu cơ chế công nhận chung Điều 22 và yêu cầu quy định quy đổi/hiệu lực chứng chỉ của đơn vị. Chuẩn đầu ra Điều 13 không tự động là miễn học phần. Nếu yêu cầu kết quả miễn cụ thể thì dùng INSUFFICIENT_EVIDENCE.

**Câu hỏi giữ nguyên:** Em K67 (vào năm 2022). Em vừa thi được IELTS 6.5. Với bằng này em có được miễn các môn tiếng Anh cơ sở trong chương trình không?

**Đáp án v8:** Chưa thể xác định IELTS 6,5 có đủ để miễn các học phần tiếng Anh của bạn. Chuẩn đầu ra ngoại ngữ và cơ chế công nhận tín chỉ chung không tự là bảng quy đổi IELTS thành học phần/điểm. Cần quy định của đơn vị và chương trình về loại chứng chỉ, hiệu lực, mức điểm, học phần được miễn/công nhận và hồ sơ quyết định.

**Ý bắt buộc:**

- Không khẳng định IELTS 6,5 tự động miễn học phần ngoại ngữ.
- Phân biệt chuẩn đầu ra với công nhận/miễn học phần; cần quy định quy đổi và quyết định của đơn vị/chương trình.

**Căn cứ/giới hạn:**

- Đã rà 3626 Điều 13 khoản 3 (PDF 11–12) về chuẩn đầu ra và Điều 22 (PDF 21) về công nhận/chuyển đổi tín chỉ; không đủ bảng điều kiện IELTS/miễn học phần cho chương trình cụ thể.
- Cần quy định chứng chỉ/quy đổi học phần ngoại ngữ của đơn vị, hồ sơ chứng chỉ còn hiệu lực và quyết định công nhận.

**Lỗi không chấp nhận:** IELTS 6,5 được miễn tiếng Anh toàn ĐHQGHN theo ba quy chế.; Điều bảo vệ khóa luận quy định miễn ngoại ngữ.

### pilot-277 — SCENARIO_CALCULATION

**Lý do sửa:** Xác định thời gian được tính, ba môn còn nợ là loại nào và đã vượt hay mới chạm hạn. Dùng Điều 16 khoản 1d, Điều 33 khoản 3a/b, Điều 41 khoản 2b, Điều 44 khoản 10; sửa claim hai lần và không mô tả 1,5 lần là công thức chung mọi độ dài chương trình.

**Câu hỏi v7:** Em khóa 2018 (cử nhân 4 năm). Tính đến hết học kỳ 2 năm học 2023-2024 (tức là 6 năm học) em vẫn còn nợ 3 môn. Trường có cho em thêm 1 kỳ nữa để hoàn thành không?

**Câu hỏi v8:** Em khóa 2018, học cử nhân chính quy bốn năm. Em đã dùng đủ sáu năm được tính vào thời gian học, không có thời gian nghỉ quân đội hay điều trị được loại trừ. Em còn nợ ba môn chuyên môn, đã hoàn thành GDQP-AN, GDTC và kỹ năng bổ trợ. Em có quyền học thêm một kỳ thông thường sau giới hạn này để hoàn thành ba môn đó không?

**Dữ kiện v7:** Khóa 2018; Chương trình 4 năm; Đã học 6 năm; Vẫn nợ môn

**Dữ kiện v8:** Khóa 2018; Cử nhân chính quy bốn năm; Đã dùng đủ sáu năm được tính; Không có thời gian nghỉ được loại trừ; Nợ ba môn chuyên môn; Đã hoàn thành các học phần điều kiện

**Đáp án v8:** Không được cộng thêm một kỳ học thông thường sau giới hạn trong tình huống đã nêu. Chương trình chính quy bốn năm có thời gian tối đa bằng thời gian thiết kế cộng bốn học kỳ chính: 4+2=6 năm. Nếu chưa hoàn thành các môn chuyên môn và vượt thời gian tối đa thì thuộc trường hợp buộc thôi học. Ngoại lệ trở lại trong năm năm cho người chỉ còn GDQP-AN/GDTC/kỹ năng bổ trợ không áp dụng cho ba môn chuyên môn của bạn. Thời gian nghỉ quân đội/điều trị có xác nhận không tính vào hạn, nhưng tình huống đã loại trừ.

**Ý bắt buộc:**

- Chương trình chính quy bốn năm cộng bốn học kỳ chính có giới hạn sáu năm; thời gian nghỉ theo các trường hợp quân đội/điều trị đủ điều kiện được loại trừ, nhưng không có ở đây.
- Vượt thời gian tối đa thuộc diện buộc thôi học; quyền trở lại năm năm chỉ cho các học phần điều kiện nêu tại Điều 44 khoản 10, không phải ba môn chuyên môn.

**Căn cứ/giới hạn:**

- ev-1: 5115/QĐ-ĐHQGHN > Quy chế đính kèm > Chương III > Điều 16 > Khoản 1 > Điểm d; trang PDF 15; `node:vnu_qd_5115_2014:attached_regulation:article_16:clause_1:point_d`.
- ev-2: 5115/QĐ-ĐHQGHN > Quy chế đính kèm > Chương VI > Điều 33 > Khoản 3 > Điểm a; trang PDF 33; `node:vnu_qd_5115_2014:attached_regulation:article_33:clause_3:point_a`.
- ev-3: 5115/QĐ-ĐHQGHN > Quy chế đính kèm > Chương VI > Điều 33 > Khoản 3 > Điểm b; trang PDF 34; `node:vnu_qd_5115_2014:attached_regulation:article_33:clause_3:point_b`.
- ev-4: 5115/QĐ-ĐHQGHN > Quy chế đính kèm > Chương VII > Điều 41 > Khoản 2; trang PDF 42; `node:vnu_qd_5115_2014:attached_regulation:article_41:clause_2`.
- ev-5: 5115/QĐ-ĐHQGHN > Quy chế đính kèm > Chương VII > Điều 41 > Khoản 2 > Điểm b; trang PDF 43; `node:vnu_qd_5115_2014:attached_regulation:article_41:clause_2:point_b`.
- ev-6: 5115/QĐ-ĐHQGHN > Quy chế đính kèm > Chương VIII > Điều 44 > Khoản 10; trang PDF 46; `node:vnu_qd_5115_2014:attached_regulation:article_44:clause_10`.

**Lỗi không chấp nhận:** Quy chế 2014 cho mọi chương trình học tối đa hai lần thời gian thiết kế.; Ngoại lệ quay lại năm năm áp dụng cho mọi môn chuyên môn.

### pilot-278 — DIRECT

**Lý do sửa:** Nêu học phí theo mức/hệ số đơn vị và chế độ miễn/giảm; không suy mức tăng hoặc mọi sinh viên đều trả đủ. Sửa cohort trong claim. Đổi nhãn sourceScope vì chỉ một đoạn được dùng.

**Câu hỏi v7:** Em khóa 2023, do chểnh mảng nên bị rớt 2 môn. Kỳ này em phải học lại. Trường có tính thêm học phí cho các môn học lại này không?

**Câu hỏi v8:** Em khóa 2023, không thuộc diện miễn hay giảm học phí. Em trượt hai môn và kỳ này đăng ký học lại. Học phí có tính cho những môn học lại không, và có thể kết luận đơn giá luôn cao hơn học lần đầu không?

**Dữ kiện v7:** Khóa 2023; Học lại 2 môn; Hỏi về học phí

**Dữ kiện v8:** Khóa 2023; Đăng ký học lại hai môn; Không thuộc diện miễn/giảm học phí

**Đáp án v8:** Có học phí học lại theo quy định: công thức học phí có hệ số h2 cho học phần học lại; định mức/hệ số cụ thể do thủ trưởng đơn vị xây dựng. Bạn không thuộc diện miễn giảm nên phải nộp theo mức áp dụng. Không thể suy học lại luôn có đơn giá cao hơn học lần đầu vì chưa biết các hệ số.

**Ý bắt buộc:**

- Học phí có hệ số h2 cho học lại và mức do đơn vị quy định; trừ đối tượng miễn/giảm, sinh viên trong tình huống phải trả phí học lại.

**Căn cứ/giới hạn:**

- ev-1: 3626/QĐ-ĐHQGHN > Quy chế đính kèm > Chương I > Điều 8 > Khoản 1 > Điểm b; trang PDF 7; `node:vnu_qd_3626_2022:attached_regulation:article_8:clause_1:point_b`.

**Lỗi không chấp nhận:** Tất cả sinh viên đều phải đóng đủ phí bất kể miễn giảm.; Học lại chắc chắn có đơn giá cao hơn học lần đầu.

### pilot-279 — SCENARIO_CALCULATION

**Lý do sửa:** Làm rõ hoặc đổi thành điểm tổng kết học phần 8,4; nhóm allOf cần Điều 41 khoản 2a và Điều 43 khoản 1. Nếu là điểm thi riêng thì cần các thành phần/trọng số Điều 37.

**Câu hỏi v7:** Môn triết học kỳ này (khóa 2022) em thi được 8.4 điểm (hệ 10). Vậy sang hệ 4, điểm môn này của em là bao nhiêu?

**Câu hỏi v8:** Em khóa 2022, điểm học phần sau khi tổng hợp các điểm thành phần theo trọng số và làm tròn là 8,4/10. Điểm học phần này tương ứng điểm chữ nào và bao nhiêu trên thang bốn điểm?

**Dữ kiện v7:** Khóa 2022; Điểm hệ 10: 8.4

**Dữ kiện v8:** Khóa 2022; Điểm học phần đã tổng hợp/làm tròn 8,4/10; Không phải riêng điểm thi cuối kỳ

**Đáp án v8:** Điểm học phần đã tổng hợp/làm tròn 8,4 thuộc B+ (8,0–8,4), quy đổi thành 3,5 trên thang bốn điểm khi tính các điểm trung bình. Không lấy riêng điểm thi cuối kỳ để quy đổi thành điểm học phần nếu chưa tổng hợp các thành phần/trọng số.

**Ý bắt buộc:**

- Điểm học phần tổng hợp/làm tròn 8,4 thuộc B+.
- B+ được quy đổi thành 3,5 trên thang bốn điểm khi tính điểm trung bình.

**Căn cứ/giới hạn:**

- ev-1: 3626/QĐ-ĐHQGHN > Quy chế đính kèm > Chương VII > Điều 41 > Khoản 2; trang PDF 43; `node:vnu_qd_3626_2022:attached_regulation:article_41:clause_2`.
- ev-2: 3626/QĐ-ĐHQGHN > Quy chế đính kèm > Chương VII > Điều 41 > Khoản 2 > Điểm a; trang PDF 43; `node:vnu_qd_3626_2022:attached_regulation:article_41:clause_2:point_a`.
- ev-3: 3626/QĐ-ĐHQGHN > Quy chế đính kèm > Chương VII > Điều 43 > Khoản 1; trang PDF 45; `node:vnu_qd_3626_2022:attached_regulation:article_43:clause_1`.

**Lỗi không chấp nhận:** B+ tương ứng 3,0.; Điểm thi cuối kỳ riêng luôn chính là điểm học phần.

### pilot-280 — INSUFFICIENT_EVIDENCE

**Lý do sửa:** Giữ vấn đề hỏi; đổi sang INSUFFICIENT_EVIDENCE vì ba PDF không đủ căn cứ cho kết luận cụ thể. Cần quyết định chuyển tiếp/chương trình và danh mục môn thay thế của đơn vị; trả lời có giới hạn hoặc INSUFFICIENT_EVIDENCE. Rà Điều 14, Điều 19 khoản 1c, Điều 20 khoản 4/6 thay vì suy từ thay khóa luận.

**Câu hỏi giữ nguyên:** Em là sinh viên K62 (khóa 2017). Môn Cơ sở dữ liệu là môn em bị rớt năm 2, nhưng hiện nay trường đã thay đổi chương trình và bỏ môn này. Vậy em phải làm sao để trả nợ môn?

**Đáp án v8:** Chưa đủ căn cứ để chỉ định môn thay thế cho học phần bạn trượt nhưng nay không còn trong chương trình. Quy tắc về học lại, công nhận tương đương hoặc thay khóa luận không tự xác định danh mục chuyển tiếp khi chương trình thay đổi. Cần quyết định chương trình/áp dụng chuyển tiếp và danh mục học phần tương đương của đơn vị cho khóa của bạn.

**Ý bắt buộc:**

- Nêu không đủ quyết định chương trình/danh mục để xác định cách thay môn cụ thể.
- Không suy việc thay mọi môn đã bỏ từ quy định thay khóa luận; cần quyết định chuyển tiếp/tương đương của đơn vị.

**Căn cứ/giới hạn:**

- Đã rà 5115 Điều 14 (PDF 14) về thiết kế/cập nhật chương trình, Điều 19 khoản 1c (PDF 17) về chương trình khi quay lại sau nghỉ, Điều 20 khoản 4, 6, 8c (PDF 19–21) về học lại/tương đương/thay khóa luận; chưa có danh mục chuyển tiếp áp dụng cho môn bị bỏ.
- Cần chương trình cũ/mới, quyết định áp dụng chuyển tiếp và danh mục môn thay thế/tương đương cho khóa 2017.

**Lỗi không chấp nhận:** Mọi môn bị bỏ được thay tự động theo Điều 20 khoản 8c/2014.

### pilot-281 — DIRECT

**Lý do sửa:** Bỏ nhánh 5% khỏi answer/claims năm 2010; dẫn Điều 52 khoản 4. ev-2 Điều 12 khoản 2e về chương trình ngành kép không hỗ trợ hạ hạng. Giữ bài toán phản biệt quy chế nếu tạo biến thể 2022 phải thành case/version riêng.

**Câu hỏi v7:** Em khóa 2013, GPA toàn khóa của em đạt loại giỏi. Tuy nhiên, em có bị kỷ luật khiển trách 1 lần và thi rớt phải thi lại 10 tín chỉ (tổng số tín chỉ của khóa học là 130). Em có bị hạ mức xếp hạng tốt nghiệp không?

**Câu hỏi v8:** Em khóa 2013, kết quả toàn khóa đạt Giỏi. Em chỉ bị khiển trách, không có kỷ luật từ cảnh cáo trở lên, và đã học lại 10 tín chỉ trong chương trình 130 tín chỉ. Chỉ xét các dữ kiện này theo quy chế áp dụng cho khóa em, có phải hạ Giỏi xuống Khá không?

**Dữ kiện v7:** Khóa 2013; GPA giỏi; Bị khiển trách 1 lần; Rớt 10/130 tín chỉ

**Dữ kiện v8:** Khóa 2013; Kết quả toàn khóa Giỏi; Chỉ khiển trách, không cảnh cáo trở lên; Học lại 10/130 tín chỉ; Chỉ hỏi hạ hạng từ các dữ kiện nêu

**Đáp án v8:** Không bị hạ hạng vì các dữ kiện đó theo quy chế áp dụng cho khóa 2013. Điều 52 khoản 4/2010 quy định hạ một hạng đối với Xuất sắc/Giỏi khi kỷ luật từ cảnh cáo trở lên; khiển trách không đạt mức đó. Điều khoản này không đặt tiêu chí học lại vượt 5%, nên không được nhập điều kiện của 2022 để hạ Giỏi xuống Khá cho trường hợp này.

**Ý bắt buộc:**

- Kết quả Giỏi chỉ xét hạ hạng theo điều kiện kỷ luật từ cảnh cáo trở lên trong Điều 52 khoản 4/2010; khiển trách và 10/130 tín chỉ học lại không tạo căn cứ hạ hạng theo điều khoản này.

**Căn cứ/giới hạn:**

- ev-1: 3079/QĐ-ĐHQGHN > Quy chế đính kèm > Chương IX > Điều 52 > Khoản 4; trang PDF 50; `node:vnu_qd_3079_2010:attached_regulation:article_52:clause_4`.

**Lỗi không chấp nhận:** Quy chế 2010 hạ hạng vì học lại vượt 5%.

### pilot-282 — DIRECT

**Lý do sửa:** Thu hẹp câu hỏi về nguyên tắc có căn cứ, không yêu cầu quyết định hồ sơ hoặc con số phụ thuộc dữ kiện chưa cho. Bỏ khẳng định một lần/50% cho cohort 2021; dùng Điều 20 khoản 6, Điều 26 khoản 4 theo đúng tình huống và quyết định công nhận trước kế hoạch học mới. Không nhập cap 2022.

**Câu hỏi v7:** Mình nhập học năm 2021, học tại một trường đại học ngoài VNU, nay muốn chuyển đến học tại một trường thuộc VNU. Thủ tục xét công nhận tín chỉ cũ của mình diễn ra khi nào và giới hạn khối lượng tín chỉ được bảo lưu là bao nhiêu?

**Câu hỏi v8:** Mình nhập học năm 2021 tại một trường đại học ngoài VNU và muốn chuyển đến một trường thuộc VNU. Việc công nhận tín chỉ đã học căn cứ vào đâu và hoàn thiện hồ sơ trước hay sau khi bắt đầu kế hoạch học mới? Quy định công nhận này có đặt mức bảo lưu tối đa 50% không?

**Dữ kiện v7:** Khóa 2021; Chuyển từ trường ngoài VNU đến VNU; Hỏi thủ tục và giới hạn tín chỉ bảo lưu

**Dữ kiện v8:** Khóa 2021; Chuyển từ trường ngoài ĐHQGHN vào ĐHQGHN; Hỏi quy định chung về căn cứ, thời điểm và mức 50%, không yêu cầu quyết định công nhận một hồ sơ cụ thể

**Đáp án v8:** Học phần đã tích lũy có cùng nội dung/thời lượng được xem xét công nhận; các học phần khác căn cứ chương trình và nội dung, thủ trưởng đơn vị quyết định bảo lưu hoặc tương đương. Điểm và tín chỉ được công nhận để lập hồ sơ trước kế hoạch học mới. Điều 26 khoản 4 dẫn việc bảo lưu của sinh viên chuyển trường về Điều 20 khoản 6. Hai điều này không đặt quy tắc một lần duy nhất kỳ đầu hay giới hạn 50%; không nhập cap của quy chế 2022.

**Ý bắt buộc:**

- Công nhận/bảo lưu căn cứ nội dung, thời lượng và quyết định đơn vị, hoàn thiện hồ sơ trước kế hoạch học mới; sinh viên chuyển trường được bảo lưu theo Điều 20 khoản 6, không suy cap 50% hay một lần duy nhất từ các điều khoản này.

**Căn cứ/giới hạn:**

- ev-1: 5115/QĐ-ĐHQGHN > Quy chế đính kèm > Chương III > Điều 20 > Khoản 6; trang PDF 20; `node:vnu_qd_5115_2014:attached_regulation:article_20:clause_6`.
- ev-2: 5115/QĐ-ĐHQGHN > Quy chế đính kèm > Chương III > Điều 26 > Khoản 4; trang PDF 27; `node:vnu_qd_5115_2014:attached_regulation:article_26:clause_4`.

**Lỗi không chấp nhận:** Quy chế 2014 đặt cap công nhận 50% và chỉ xét một lần kỳ đầu.

### pilot-283 — SCENARIO_CALCULATION

**Lý do sửa:** Yêu cầu khối lượng trung bình kế hoạch và loại kỳ/chương trình để tính; không giữ con số 25 hay quyền duyệt vượt cap. Dẫn Điều 21 khoản 1, 3a.

**Câu hỏi v7:** Em khóa QH-2023, học kỳ này em đang xếp hạng học lực Khá. Em muốn học vượt chương trình để ra trường sớm. Trong một học kỳ em được đăng ký tối đa bao nhiêu tín chỉ và nếu đăng ký quá khối lượng quy định bình thường thì cần điều kiện gì?

**Câu hỏi v8:** Em khóa QH-2023, học lực Khá. Kỳ tới là kỳ chính, không phải kỳ cuối khóa; trung bình theo kế hoạch chuẩn là 18 tín chỉ/kỳ. Chỉ tính các học phần thuộc giới hạn đăng ký, cap tối đa theo quy chế là bao nhiêu? Tư vấn của cố vấn có tự cho phép em vượt cap đó không?

**Dữ kiện v7:** Khóa 2023; Học lực Khá; Muốn học vượt

**Dữ kiện v8:** Khóa 2023; Học lực Khá; Kỳ chính không cuối khóa; Trung bình kế hoạch 18 tín chỉ/kỳ; Chỉ tính học phần thuộc cap

**Đáp án v8:** Không có cap cố định 25 tín chỉ trong quy định này. Với kỳ chính không phải cuối khóa, cap chung là 3/2 khối lượng trung bình kế hoạch chuẩn, nên 18×3/2=27 tín chỉ thuộc phạm vi tính cap; có các nhóm học phần bị loại khỏi phép tính theo khoản 1. Sinh viên tham khảo tư vấn cố vấn trước đăng ký; đó không phải quyền của cố vấn duyệt vượt cap. Quy định cho đăng ký ít hơn tối thiểu cần thủ trưởng đồng ý, không được đổi thành quyền vượt tối đa.

**Ý bắt buộc:**

- Cap kỳ chính không cuối khóa là 3/2 trung bình kế hoạch, có loại trừ; 18×3/2=27, không mặc định 25.
- Tham khảo tư vấn cố vấn trước đăng ký không đồng nghĩa cố vấn có quyền duyệt vượt cap tối đa.

**Căn cứ/giới hạn:**

- ev-1: 3626/QĐ-ĐHQGHN > Quy chế đính kèm > Chương III > Điều 21 > Khoản 1; trang PDF 18; `node:vnu_qd_3626_2022:attached_regulation:article_21:clause_1`.
- ev-2: 3626/QĐ-ĐHQGHN > Quy chế đính kèm > Chương III > Điều 21 > Khoản 3 > Điểm a; trang PDF 19; `node:vnu_qd_3626_2022:attached_regulation:article_21:clause_3:point_a`.

**Lỗi không chấp nhận:** Mọi sinh viên từ trung bình trở lên có cap cố định 25 tín chỉ.; Cố vấn có thể cho phép vượt cap tối đa chỉ bằng đồng ý.

### pilot-284 — DIRECT

**Lý do sửa:** Đổi support của claim tín chỉ sang Điều 39 khoản 2; giữ Điều 5 khoản 2f/Điều 40 khoản 2 cho không tính GPA. Không đánh đồng việc chấp nhận chứng chỉ với tự động công nhận mười tín chỉ.

**Câu hỏi v7:** Em K66 (khóa 2021). Em có chứng chỉ IELTS được quy đổi thành điểm 10 môn Tiếng Anh 1, 2, 3 và được miễn học. Số tín chỉ ngoại ngữ này có được tính vào tổng số tín chỉ tích lũy không, và điểm của chúng có tính vào GPA không?

**Câu hỏi v8:** Em khóa 2021. Đơn vị đào tạo đã ra quyết định công nhận kết quả đạt cho 10 tín chỉ học phần tiếng Anh trong chương trình của em dựa trên hồ sơ chứng chỉ. Chỉ xét sau khi đã được công nhận như vậy: 10 tín chỉ có vào khối lượng tích lũy, và điểm ngoại ngữ có vào GPA không?

**Dữ kiện v7:** Khóa 2021; Có chứng chỉ IELTS; Được miễn học Ngoại ngữ; Hỏi về tín chỉ tích lũy và GPA

**Dữ kiện v8:** Khóa 2021; Đã có quyết định công nhận đạt 10 tín chỉ ngoại ngữ trong chương trình; Không hỏi quyền tự động quy đổi IELTS

**Đáp án v8:** Theo tiền đề đơn vị đã công nhận kết quả đạt cho mười tín chỉ ngoại ngữ trong chương trình, chúng được tính vào tổng tín chỉ tích lũy. Nhưng ngoại ngữ là học phần điều kiện của quy chế 2014, không tính điểm vào trung bình học kỳ, trung bình các học phần hoặc trung bình tích lũy; vẫn là điều kiện xét tốt nghiệp. Không suy chỉ có IELTS là tự động được công nhận mười tín chỉ.

**Ý bắt buộc:**

- Mười tín chỉ ngoại ngữ trong chương trình đã được công nhận đạt được tính vào khối lượng tích lũy.
- Ngoại ngữ là học phần điều kiện, không tính điểm vào ba loại trung bình nêu trong quy chế nhưng là điều kiện tốt nghiệp.

**Căn cứ/giới hạn:**

- ev-1: 5115/QĐ-ĐHQGHN > Quy chế đính kèm > Chương VII > Điều 39 > Khoản 2; trang PDF 40; `node:vnu_qd_5115_2014:attached_regulation:article_39:clause_2`.
- ev-2: 5115/QĐ-ĐHQGHN > Quy chế đính kèm > Chương I > Điều 5 > Khoản 2 > Điểm f; trang PDF 6; `node:vnu_qd_5115_2014:attached_regulation:article_5:clause_2:point_f`.

**Lỗi không chấp nhận:** Có IELTS tự động được công nhận mười tín chỉ.; Ngoại ngữ được tính GPA tích lũy theo quy chế 2014.

### pilot-285 — INSUFFICIENT_EVIDENCE

**Lý do sửa:** Giữ vấn đề hỏi; đổi sang INSUFFICIENT_EVIDENCE vì ba PDF không đủ căn cứ cho kết luận cụ thể. Nêu cần quyết định hủy/khôi phục và quy định học phí đơn vị. Chỉ khẳng định điều kiện dự thi có trong Điều 38 khoản 1; dùng INSUFFICIENT_EVIDENCE cho hậu quả phục hồi đăng ký.

**Câu hỏi giữ nguyên:** Năm nhất (khóa 2023) em nợ học phí nên bị hủy kết quả đăng ký học phần, em tính sẽ nộp bổ sung muộn vào giữa kỳ. Nếu em nộp muộn sau khi bị hủy thì số tín chỉ đó xử lý ra sao, và em có tiếp tục học không?

**Đáp án v8:** Không đủ căn cứ trong corpus để quyết định nộp bổ sung học phí giữa kỳ có khôi phục được đăng ký đã bị hủy hay phải chờ kỳ sau. Nghĩa vụ học phí và điều kiện đủ học phí trước thi không tự thiết lập thủ tục hủy/khôi phục hoặc cấm đăng ký kỳ sau. Cần quy định thu/nợ học phí và quyết định hủy, khôi phục của đơn vị.

**Ý bắt buộc:**

- Nêu chưa đủ căn cứ quyết định khôi phục đăng ký sau nộp phí bổ sung.
- Phân biệt nghĩa vụ học phí/điều kiện dự thi với thủ tục hủy/khôi phục và cần quy định, quyết định của đơn vị.

**Căn cứ/giới hạn:**

- Đã rà 3626 Điều 8 khoản 1b (PDF 7–8), Điều 21 khoản 6 (PDF 20), Điều 38 khoản 1 (PDF 39–40) về học phí và dự thi; chưa đủ thủ tục/hậu quả khôi phục đăng ký sau khi đã hủy.
- Cần quy định thu/nợ học phí, thông báo và quyết định hủy/khôi phục áp dụng ở đơn vị.

**Lỗi không chấp nhận:** Ba quy chế cấm mọi khôi phục giữa kỳ sau hủy vì nợ phí.; Chắc chắn phải chờ kỳ sau hoặc bị cấm đăng ký tiếp mà không có quy định đơn vị.

### pilot-286 — DIRECT

**Lý do sửa:** Dùng Điều 5 khoản 2e và Điều 28 khoản 8a; hỏi tên/loại chương trình chính thức và điều kiện đơn vị. Bỏ suy luận “bắt buộc nên không xét GPA”. Sửa cohort claim 2010 thành trường hợp khóa 2012, không nhầm với năm quy chế.

**Câu hỏi v7:** Chào trường, em vào trường năm 2012, thuộc chương trình Nhiệm vụ chiến lược. Kỳ tới là học kỳ cuối. Để được làm khóa luận tốt nghiệp, em có bắt buộc phải đạt điểm GPA nhất định không và số tín chỉ của khóa luận với chương trình này là bao nhiêu?

**Câu hỏi v8:** Em nhập học năm 2012, thuộc chương trình chất lượng cao. Khóa luận hoặc đồ án tốt nghiệp có bắt buộc không, khối lượng bao nhiêu tín chỉ? Việc bắt buộc có đồng nghĩa không cần đáp ứng điều kiện đăng ký do đơn vị đặt ra không?

**Dữ kiện v7:** Khóa 2012; Chương trình NVCL; Hỏi GPA và số tín chỉ khóa luận

**Dữ kiện v8:** Khóa 2012; Chương trình chất lượng cao; Hỏi nghĩa vụ khóa luận, khối lượng và điều kiện đăng ký

**Đáp án v8:** Chương trình chất lượng cao thuộc nhóm bắt buộc làm khóa luận/đồ án, khối lượng từ 5 đến 10 tín chỉ tùy chương trình. Bắt buộc làm không đồng nghĩa được miễn điều kiện đăng ký: thủ trưởng đơn vị vẫn quy định điều kiện được đăng ký. Quy chế này không cho một GPA chung để kết luận thay quy định đơn vị.

**Ý bắt buộc:**

- Chương trình chất lượng cao bắt buộc khóa luận/đồ án với khối lượng 5–10 tín chỉ tùy chương trình.
- Thủ trưởng đơn vị quy định điều kiện được đăng ký khóa luận; không suy bắt buộc thì miễn mọi điều kiện GPA.

**Căn cứ/giới hạn:**

- ev-1: 3079/QĐ-ĐHQGHN > Quy chế đính kèm > Chương I > Điều 5 > Khoản 2 > Điểm e; trang PDF 5; `node:vnu_qd_3079_2010:attached_regulation:article_5:clause_2:point_e`.
- ev-2: 3079/QĐ-ĐHQGHN > Quy chế đính kèm > Chương IV > Điều 28 > Khoản 8 > Điểm a; trang PDF 28; `node:vnu_qd_3079_2010:attached_regulation:article_28:clause_8:point_a`.

**Lỗi không chấp nhận:** Bắt buộc làm khóa luận có nghĩa không phải đáp ứng điều kiện GPA nào của đơn vị.; Tự đồng nhất mọi chương trình Nhiệm vụ chiến lược với chất lượng cao.

### pilot-287 — DIRECT

**Lý do sửa:** Sửa tiền đề/đáp án theo Điều 20 khoản 5; không dùng Điều 40 khoản 2 công thức để suy max. Điều 35 khoản 8 không hỗ trợ lịch sử bảng điểm mọi lần.

**Câu hỏi v7:** Em khóa 2019, em thi rớt môn Vi mô điểm F, kỳ sau em học lại điểm C. Kỳ sau nữa em học cải thiện môn đó được điểm A. Vậy trong bảng điểm tích lũy của em môn này sẽ tính như thế nào?

**Câu hỏi v8:** Em khóa 2019, một học phần trước đây được D. Đơn vị đã chấp nhận đăng ký học lại để cải thiện, nhưng lần cải thiện em bị F. Theo quy định thay điểm của việc học cải thiện, em được giữ điểm D cao hơn hay điểm cũ bị thay bằng F?

**Dữ kiện v7:** Khóa 2019; Rớt lần 1 (F); Học lại lần 2 (C); Học cải thiện lần 3 (A)

**Dữ kiện v8:** Khóa 2019; Điểm cũ D; Đăng ký cải thiện đã được chấp nhận; Điểm lần cải thiện F; Hỏi quy tắc thay điểm, không hỏi GPA tích lũy

**Đáp án v8:** Khi đăng ký học lại để cải thiện được chấp nhận, điểm cũ D bị hủy và thay bằng điểm của lần cải thiện. Với lần cải thiện F, không được giữ D chỉ vì D cao hơn; không có quy tắc lấy max mọi lần ở Điều 20 khoản 5. Đây là thay điểm do học cải thiện, khác quy tắc tính GPA đối với học phần đã được đánh giá đạt.

**Ý bắt buộc:**

- D/D+ được đăng ký cải thiện; khi được chấp nhận, điểm cũ hủy và thay điểm lần cải thiện, nên trong tình huống dùng điểm F thay D, không giữ điểm cao nhất.

**Căn cứ/giới hạn:**

- ev-1: 5115/QĐ-ĐHQGHN > Quy chế đính kèm > Chương III > Điều 20 > Khoản 5; trang PDF 20; `node:vnu_qd_5115_2014:attached_regulation:article_20:clause_5`.

**Lỗi không chấp nhận:** Luôn giữ điểm cao nhất mọi lần học cải thiện.; Điểm C thuộc nhóm được phép đăng ký cải thiện theo quy chế 2014.

### pilot-288 — DIRECT

**Lý do sửa:** Giữ nội dung; gộp evidence trùng và sửa sourceScope thành SINGLE_PASSAGE cùng metadata. Không gắn MULTI_PASSAGE chỉ vì có hai evidence IDs.

**Câu hỏi giữ nguyên:** Môn Tin học cơ sở em đang học (em khóa 2023), giảng viên thông báo chỉ có 2 cột điểm: Điểm đánh giá thường xuyên (50%) và điểm thi cuối kỳ (50%). Vậy việc phân bổ điểm như thế có đúng quy chế không?

**Đáp án v8:** Không đúng yêu cầu trọng số: điểm thi kết thúc học phần bắt buộc và phải chiếm không dưới 60% điểm học phần. Chia điểm bộ phận 50% và thi kết thúc 50% không thỏa điều kiện này.

**Ý bắt buộc:**

- Điểm kết thúc bắt buộc có trọng số ≥60%; 50% thấp hơn 60% nên phương án 50/50 không phù hợp.

**Căn cứ/giới hạn:**

- ev-1: 3626/QĐ-ĐHQGHN > Quy chế đính kèm > Chương VII > Điều 37 > Khoản 1; trang PDF 39; `node:vnu_qd_3626_2022:attached_regulation:article_37:clause_1`.

**Lỗi không chấp nhận:** Quy chế 2022 cho phép điểm kết thúc chỉ chiếm 50%.

### pilot-289 — DIRECT

**Lý do sửa:** Thêm số lần vi phạm vào question/answer; giữ Điều 40 khoản 10d. Chỉ kết luận F khi có quyết định F theo Điều 46 khoản 4; không dùng điều khoản vắng thi thay cho chế tài thi hộ.

**Câu hỏi v7:** Em khóa 2011, kỳ thi vừa rồi em có hành vi nhờ người thi hộ. Em chưa bị lập biên bản ngay tại phòng thi nhưng sau đó bị phát hiện. Em sẽ chịu mức kỷ luật nào và điểm thi bị xử lý sao?

**Câu hỏi v8:** Em nhập học khóa 2011. Theo quy chế áp dụng cho khóa em, hành vi nhờ người khác thi hộ bị xử lý thế nào ở lần vi phạm thứ nhất và lần thứ hai? Em chỉ hỏi hình thức kỷ luật, không hỏi điểm học phần.

**Dữ kiện v7:** Khóa 2011; Nhờ thi hộ; Hỏi mức kỷ luật và xử lý điểm

**Dữ kiện v8:** Khóa 2011; Nhờ người khác thi hộ; Hỏi riêng chế tài lần thứ nhất và thứ hai

**Đáp án v8:** Theo Điều 40 khoản 10d/2010, nhờ người khác thi hộ lần thứ nhất bị đình chỉ học tập một năm; lần thứ hai bị buộc thôi học. Chế tài không phải lựa chọn tùy mức độ giữa hai hình thức bỏ qua số lần. Không dùng điều về vắng thi không lý do để tự suy điểm cả học phần trong hành vi thi hộ.

**Ý bắt buộc:**

- Thi hộ hoặc nhờ thi hộ lần thứ nhất đình chỉ học tập một năm, lần thứ hai buộc thôi học.

**Căn cứ/giới hạn:**

- ev-1: 3079/QĐ-ĐHQGHN > Quy chế đính kèm > Chương VII > Điều 40 > Khoản 10 > Điểm d; trang PDF 39; `node:vnu_qd_3079_2010:attached_regulation:article_40:clause_10:point_d`.

**Lỗi không chấp nhận:** Lần đầu nhờ thi hộ mặc nhiên buộc thôi học theo điều khoản này.; Hai chế tài được lựa chọn tùy ý không cần xét số lần.

### pilot-290 — CLARIFICATION

**Lý do sửa:** Giữ câu hỏi cá nhân; chuyển CLARIFICATION vì thiếu dữ kiện quyết định kết luận. Hỏi tình trạng chương trình thứ nhất và cảnh báo đó thuộc chương trình nào. Không suy tự động dừng chỉ từ GPA chương trình thứ hai 1,8; sửa claim và support đúng Điều 26 khoản 6.

**Câu hỏi giữ nguyên:** Em K67 (khóa 2022). Em đang học bằng kép nhưng kỳ vừa rồi em bị điểm trung bình chung học kỳ của chương trình thứ hai là 1.8 và rơi vào diện cảnh báo học vụ của chương trình 2. Em có bị dừng học bằng thứ 2 không, hay em vẫn được học tiếp để gỡ điểm?

**Đáp án v8:** Điểm trung bình chung tích lũy và tình trạng cảnh báo của chương trình thứ nhất hiện thế nào? Chưa thể kết luận dừng chương trình thứ hai chỉ từ GPA học kỳ 1,8/cảnh báo của chính chương trình thứ hai. Quy chế 2022 gắn điều kiện dừng với kết quả chương trình thứ nhất; nếu chương trình thứ nhất có điểm tích lũy dưới trung bình hoặc thuộc diện cảnh báo thì phải dừng chương trình thứ hai ở kỳ tiếp theo và bị loại khỏi danh sách.

**Ý bắt buộc:**

- Hỏi GPA tích lũy và tình trạng cảnh báo của chương trình thứ nhất.
- Không khẳng định dừng hoặc được tiếp tục chỉ từ kết quả chương trình thứ hai; điều kiện dừng gắn với chương trình thứ nhất.

**Căn cứ/giới hạn:**

- Thông tin cần hỏi: GPA tích lũy của chương trình thứ nhất; Tình trạng cảnh báo kết quả học tập của chương trình thứ nhất.
- Nguồn đã rà: 3626, Điều 26 khoản 6; trang PDF 25.
- Nguồn đã rà: 5115, Điều 24 khoản 5 — đối chiếu nhầm chế độ; trang PDF 25.

**Lỗi không chấp nhận:** Điều 26 khoản 6/2022 nói cảnh báo ở bất kỳ chương trình nào cũng tự động dừng chương trình thứ hai.

### pilot-291 — INSUFFICIENT_EVIDENCE

**Lý do sửa:** Giữ vấn đề hỏi; đổi sang INSUFFICIENT_EVIDENCE vì ba PDF không đủ căn cứ cho kết luận cụ thể. Cần quy định học bổng khuyến khích học tập của đơn vị/nguồn khác được phê duyệt. Trong corpus đã khóa nên đổi INSUFFICIENT_EVIDENCE, không gán căn cứ miễn GDQP cho ngưỡng rèn luyện.

**Câu hỏi giữ nguyên:** Chào các anh chị phòng Đào tạo, điểm rèn luyện của em kỳ này được loại khá thì em có đủ điều kiện để xét học bổng khuyến khích học tập không ạ (em sinh viên khóa 2022)?

**Đáp án v8:** Ba quy chế hiện có chưa đủ căn cứ xác nhận ngưỡng rèn luyện Khá là điều kiện cần để xét học bổng khuyến khích học tập trong trường hợp bạn hỏi. Quy định quyền lợi và sử dụng GPA xét học bổng không thay tiêu chí của chế độ học bổng cụ thể. Cần quy định học bổng và rèn luyện áp dụng của đơn vị; không gán điều miễn GDQP làm căn cứ.

**Ý bắt buộc:**

- Nêu chưa đủ tiêu chí học bổng/rèn luyện trong corpus để kết luận ngưỡng cụ thể.
- Cần quy định học bổng khuyến khích học tập và rèn luyện của đơn vị, không dùng điều miễn GDQP.

**Căn cứ/giới hạn:**

- Đã rà 3626 Điều 36 khoản 1, 4c (PDF 37–38) về quyền lợi/học bổng và Điều 43 khoản 2 (PDF 46) về điểm dùng xét học bổng; chưa có ngưỡng rèn luyện cho chế độ học bổng được hỏi.
- Cần quy định học bổng khuyến khích học tập, tiêu chí rèn luyện và quyết định phân bổ áp dụng của đơn vị.

**Lỗi không chấp nhận:** Điều 24 khoản 1b/2022 quy định phải rèn luyện Khá để được học bổng.; Đủ điểm rèn luyện Khá đương nhiên được nhận học bổng.

### pilot-292 — DIRECT

**Lý do sửa:** Dùng Điều 28 khoản 1a/2010, nêu cơ chế chấp thuận thay vì miễn tự động. ev-1 Điều 25 khoản 4a về thời khóa biểu không hỗ trợ.

**Câu hỏi v7:** Khóa 2011, trường có quy định số tín chỉ tối thiểu sinh viên phải đăng ký học trong mỗi học kỳ. Vậy kỳ cuối của khóa học, em có bắt buộc phải đăng ký đủ tối thiểu 14 tín chỉ không?

**Câu hỏi v8:** Em khóa 2011, học chương trình chuẩn và đang ở kỳ chính cuối khóa, chỉ còn chín tín chỉ. Em chưa được thủ trưởng đơn vị đồng ý đăng ký dưới mức tối thiểu. Chỉ vì đây là kỳ cuối, em có tự động được miễn mức tối thiểu 14 tín chỉ theo quy chế áp dụng cho khóa em không?

**Dữ kiện v7:** Khóa 2011; Học kỳ cuối khóa; Hỏi giới hạn 14 tín chỉ

**Dữ kiện v8:** Khóa 2011; Chương trình chuẩn; Kỳ chính cuối khóa; Còn chín tín chỉ; Chưa có chấp thuận đăng ký dưới tối thiểu

**Đáp án v8:** Không được tự động miễn mức tối thiểu chỉ vì kỳ cuối. Quy chế 2010 đặt tối thiểu 14 tín chỉ cho chương trình chuẩn/kỳ chính, và cho đăng ký ít hơn nếu được thủ trưởng đơn vị đồng ý. Vì chưa có đồng ý, không thể coi chín tín chỉ tự đáp ứng quy định. Không nhập ngoại lệ kỳ cuối từ quy chế 2014.

**Ý bắt buộc:**

- Chương trình chuẩn/kỳ chính theo 2010 có tối thiểu 14; học ít hơn cần thủ trưởng đơn vị đồng ý, không có miễn tự động kỳ cuối trong điều khoản này.

**Căn cứ/giới hạn:**

- ev-1: 3079/QĐ-ĐHQGHN > Quy chế đính kèm > Chương IV > Điều 28 > Khoản 1 > Điểm a; trang PDF 26; `node:vnu_qd_3079_2010:attached_regulation:article_28:clause_1:point_a`.

**Lỗi không chấp nhận:** Quy chế 2010 tự động bỏ mức tối thiểu trong mọi kỳ cuối.

### pilot-293 — INSUFFICIENT_EVIDENCE

**Lý do sửa:** Giữ vấn đề hỏi; đổi sang INSUFFICIENT_EVIDENCE vì ba PDF không đủ căn cứ cho kết luận cụ thể. Rà quy định công tác sinh viên/đánh giá rèn luyện của đơn vị; đổi INSUFFICIENT_EVIDENCE hoặc viết câu mới về cảnh báo học vụ có đủ dữ kiện. Không dùng ngưỡng GPA cho rèn luyện.

**Câu hỏi giữ nguyên:** Em khóa QH-2018. Em nghe nói nếu điểm rèn luyện bị xếp loại Yếu liên tiếp nhiều kỳ thì sẽ bị buộc thôi học. Chính xác là bị Yếu mấy học kỳ liên tiếp thì em sẽ bị buộc thôi học ạ?

**Đáp án v8:** Chưa đủ căn cứ trong ba quy chế để kết luận điểm rèn luyện yếu hai học kỳ liên tiếp tự động bị buộc thôi học. Điều xử lý học vụ của quy chế 2014 dùng các điều kiện kết quả học tập/cảnh báo, không phải bảng xử lý điểm rèn luyện. Cần quy định công tác sinh viên, đánh giá rèn luyện và quyết định xử lý áp dụng của đơn vị.

**Ý bắt buộc:**

- Phân biệt rèn luyện với học lực/cảnh báo học vụ.
- Nêu thiếu quy định xử lý rèn luyện yếu để kết luận hậu quả buộc thôi học cụ thể.

**Căn cứ/giới hạn:**

- Đã rà 5115 Điều 32 (PDF 32–33) về nghĩa vụ/kỷ luật và Điều 41 khoản 1–2 (PDF 42–43) về học vụ; không được dùng ngưỡng học tập làm quy tắc điểm rèn luyện.
- Cần quy định đánh giá rèn luyện, công tác sinh viên và quyết định xử lý của đơn vị theo chế độ áp dụng cho khóa 2018.

**Lỗi không chấp nhận:** Điều 41/2014 quy định rèn luyện yếu hai kỳ thì tự động buộc thôi học.

### pilot-294 — INSUFFICIENT_EVIDENCE

**Lý do sửa:** Giữ vấn đề hỏi; đổi sang INSUFFICIENT_EVIDENCE vì ba PDF không đủ căn cứ cho kết luận cụ thể. Bỏ hạn năm ngày tự sinh; dùng Điều 38 khoản 8/Điều 41 khoản 5 để nêu phạm vi bảo lưu/trả nợ, cần quy trình đơn vị nếu hỏi deadline. Có thể chuyển INSUFFICIENT_EVIDENCE cho thời hạn cụ thể.

**Câu hỏi giữ nguyên:** Em nhập học năm 2022. Hôm qua nhà em có tang nên em không thể tham gia thi kết thúc môn. Em muốn xin điểm I để thi đợt sau, vậy em có thời hạn bao lâu để nộp đơn xin phép và minh chứng cho trường?

**Đáp án v8:** Ba quy chế chưa đủ căn cứ xác định hạn nộp đơn xin phép vắng thi và minh chứng trong trường hợp này. Quy định về vắng thi có lý do, ký hiệu I/X và trả nợ kiểm tra không thay quy trình nộp hồ sơ của đơn vị; thời hạn công bố điểm cũng không phải hạn xin thi bù. Cần quy định xin phép vắng thi, loại giấy tờ, thời hạn nộp và chấp thuận của đơn vị; nên liên hệ Phòng Đào tạo sớm, không tự khẳng định mốc năm ngày làm việc.

**Ý bắt buộc:**

- Nêu chưa có căn cứ xác định hạn năm ngày làm việc.
- Phân biệt hạn công bố điểm/trả nợ với hạn nộp đơn; cần quy trình và hạn hồ sơ của đơn vị.

**Căn cứ/giới hạn:**

- Đã rà 3626 Điều 38 khoản 6, 8 (PDF 40–41), Điều 41 khoản 2c, 5 (PDF 44–45) về công bố điểm/vắng thi/ký hiệu I-X/trả nợ; chưa có mốc nộp đơn năm ngày như v7.
- Cần quy trình xin phép vắng thi/thi bù, minh chứng và thời hạn nộp hồ sơ của đơn vị.

**Lỗi không chấp nhận:** Điều 38 khoản 6/2022 cho hạn nộp đơn năm ngày làm việc.; Có thể bỏ qua thủ tục xin phép chỉ vì lý do gia đình.

### pilot-295 — DIRECT

**Lý do sửa:** Giữ nội dung; sửa metadata chung và sourceForms để phản ánh bảng khoảng điểm thực tế.

**Câu hỏi giữ nguyên:** Em là K68 (khóa 2023), kỳ này điểm trung bình chung học kỳ của em là 2.30. Cho em hỏi GPA này thì xếp hạng học lực gì?

**Đáp án v8:** Điểm trung bình chung học kỳ 2,30 thuộc học lực Trung bình, trong khoảng 2,00–2,49 theo Điều 45 khoản 2d/2022. Đây là học lực học kỳ, không phải hạng tốt nghiệp.

**Ý bắt buộc:**

- GPA học kỳ 2,30 thuộc học lực Trung bình (2,00–2,49).

**Căn cứ/giới hạn:**

- ev-1: 3626/QĐ-ĐHQGHN > Quy chế đính kèm > Chương VII > Điều 45 > Khoản 2; trang PDF 48; `node:vnu_qd_3626_2022:attached_regulation:article_45:clause_2`.
- ev-2: 3626/QĐ-ĐHQGHN > Quy chế đính kèm > Chương VII > Điều 45 > Khoản 2 > Điểm d; trang PDF 48; `node:vnu_qd_3626_2022:attached_regulation:article_45:clause_2:point_d`.

**Lỗi không chấp nhận:** GPA học kỳ 2,30 được xếp học lực Khá.; Dùng hạng tốt nghiệp thay cho xếp học lực học kỳ.

### pilot-296 — INSUFFICIENT_EVIDENCE

**Lý do sửa:** Giữ vấn đề hỏi; đổi sang INSUFFICIENT_EVIDENCE vì ba PDF không đủ căn cứ cho kết luận cụ thể. Làm rõ trường đi/đến và quy định chuyển giữa đơn vị; không coi hết một học kỳ đã hết năm thứ nhất. Nêu giới hạn corpus/điều kiện áp dụng thay vì gắn một kỳ cho mọi chuyển trường.

**Câu hỏi v7:** Em khóa 2017, đang học trường Nhân văn, muốn chuyển sang trường Khoa học xã hội khác cùng trong VNU. Điều kiện chuyển trường cần em học xong ít nhất mấy kỳ ở trường cũ?

**Câu hỏi v8:** Em khóa 2017, đang học tại một đơn vị đào tạo trong ĐHQGHN và muốn chuyển sang một đơn vị khác cũng trong ĐHQGHN. Em cần học xong tối thiểu bao nhiêu học kỳ ở đơn vị cũ mới được xét chuyển?

**Dữ kiện v7:** Khóa 2017; Chuyển trường nội bộ VNU

**Dữ kiện v8:** Khóa 2017; Chuyển giữa hai đơn vị trong ĐHQGHN; Chưa nêu đơn vị/chương trình cụ thể; Hỏi số học kỳ tối thiểu

**Đáp án v8:** Chưa đủ căn cứ xác định số học kỳ tối thiểu để chuyển giữa hai đơn vị trong ĐHQGHN. Điều 26/2014 về chuyển sinh viên từ ngoài ĐHQGHN vào có điều kiện không phải năm thứ nhất/năm cuối, không tự chuyển thành quy tắc một học kỳ cho chuyển nội bộ. Cần xác định hai đơn vị, chương trình và quy định/quyết định chuyển áp dụng.

**Ý bắt buộc:**

- Phân biệt chuyển từ ngoài ĐHQGHN với chuyển giữa các đơn vị trong ĐHQGHN.
- Không tự gán ngưỡng một học kỳ cho chuyển nội bộ; cần quy định và đơn vị/chương trình cụ thể.

**Căn cứ/giới hạn:**

- Đã rà 5115 Điều 26 khoản 1–4 (PDF 26–27); phạm vi chuyển ngoài ĐHQGHN không đủ xác lập số kỳ tối thiểu cho chuyển nội bộ.
- Cần quy định chuyển giữa các đơn vị ĐHQGHN và quyết định áp dụng cho trường đi/đến, ngành/chương trình và khóa 2017.

**Lỗi không chấp nhận:** Quy chế 2014 quy định một học kỳ đủ cho mọi chuyển trường.; Hết một học kỳ luôn đồng nghĩa không còn là sinh viên năm thứ nhất.

### pilot-297 — DIRECT

**Lý do sửa:** Dùng Điều 13 khoản 2a và giới hạn kết luận theo chương trình chuẩn đã nêu; nếu cần loại văn bằng thực cấp cần thông tin chương trình. Bỏ suy diễn tổng quát mọi ngành khoa học tự nhiên/xã hội từ node ngành phụ.

**Câu hỏi v7:** Bạn em khóa QH-2015 học ngành Toán học với chương trình 120 tín chỉ. Ra trường bạn ấy sẽ được cấp bằng Cử nhân hay Kỹ sư?

**Câu hỏi v8:** Bạn em khóa QH-2015 học ngành Toán, chương trình chuẩn có khối lượng 120 tín chỉ và đã đủ các điều kiện tốt nghiệp. Theo quy định thiết kế chương trình, khối lượng này thuộc đào tạo cử nhân hay kỹ sư?

**Dữ kiện v7:** Khóa 2015; Ngành Toán học; Chương trình 120 tín chỉ; Hỏi loại bằng cấp

**Dữ kiện v8:** Khóa 2015; Ngành Toán; Chương trình chuẩn 120 tín chỉ; Đã đủ điều kiện tốt nghiệp; Hỏi loại thiết kế theo khối lượng

**Đáp án v8:** Chương trình chuẩn 120 tín chỉ phù hợp thiết kế đào tạo cử nhân 120–140 tín chỉ; thiết kế kỹ sư là 140–160. Vì vậy theo dữ kiện về loại chương trình/khối lượng và giả thiết đã đủ điều kiện tốt nghiệp, đây là chương trình cử nhân. Không suy mọi ngành khoa học tự nhiên hay mọi chương trình ≥120 tín chỉ đều là cử nhân.

**Ý bắt buộc:**

- Chương trình chuẩn 120 tín chỉ thuộc thiết kế cử nhân 120–140, khác kỹ sư 140–160; không khái quát theo toàn khối ngành.

**Căn cứ/giới hạn:**

- ev-1: 5115/QĐ-ĐHQGHN > Quy chế đính kèm > Chương II > Điều 13 > Khoản 2 > Điểm a; trang PDF 12; `node:vnu_qd_5115_2014:attached_regulation:article_13:clause_2:point_a`.

**Lỗi không chấp nhận:** Mọi chương trình từ 120 tín chỉ trở lên đều cấp cử nhân.

### pilot-298 — DIRECT

**Lý do sửa:** Dùng Điều 21 khoản 7c; trả lời học các học phần thay thế theo quy định đơn vị, không tự đặt số tín chỉ/tên môn. Phân biệt tiền đề khoa thông báo và nghĩa vụ theo chương trình; làm rõ nếu hỏi danh mục cụ thể.

**Câu hỏi v7:** Em khóa QH-2022 chương trình chuẩn, khoa em thông báo sinh viên không bắt buộc làm khóa luận tốt nghiệp. Nếu em không làm khóa luận thì phải làm gì để đủ tín chỉ tốt nghiệp?

**Câu hỏi v8:** Em khóa QH-2022, không đủ điều kiện làm khóa luận tốt nghiệp theo quy định của đơn vị. Để hoàn thành chương trình, em phải học gì thay thế và các học phần thay thế được tổ chức đánh giá thế nào?

**Dữ kiện v7:** Khóa 2022; Chương trình chuẩn; Không làm khóa luận; Hỏi học phần thay thế

**Dữ kiện v8:** Khóa 2022; Đơn vị xác định không đủ điều kiện làm khóa luận; Hỏi cơ chế học phần thay thế

**Đáp án v8:** Sinh viên không đủ điều kiện làm khóa luận/đồ án phải đăng ký các học phần thay thế do thủ trưởng đơn vị quy định. Các học phần thay thế được đào tạo, kiểm tra và đánh giá như học phần khác. Cần xem danh mục/quy định cụ thể của đơn vị; không tự đặt tên môn hoặc khối lượng từ công thức GPA.

**Ý bắt buộc:**

- Sinh viên không đủ điều kiện khóa luận phải đăng ký học phần thay thế do thủ trưởng đơn vị quy định, được đào tạo/kiểm tra/đánh giá như học phần khác.

**Căn cứ/giới hạn:**

- ev-1: 3626/QĐ-ĐHQGHN > Quy chế đính kèm > Chương III > Điều 21 > Khoản 7 > Điểm c; trang PDF 21; `node:vnu_qd_3626_2022:attached_regulation:article_21:clause_7:point_c`.

**Lỗi không chấp nhận:** Không làm khóa luận thì được bỏ luôn số học phần thay thế.; Điều 43 công thức GPA quy định tên/số tín chỉ học phần thay thế.

### pilot-299 — INSUFFICIENT_EVIDENCE

**Lý do sửa:** Giữ vấn đề hỏi; đổi sang INSUFFICIENT_EVIDENCE vì ba PDF không đủ căn cứ cho kết luận cụ thể. Cần quy định đánh giá rèn luyện/công tác sinh viên của đơn vị. Đổi INSUFFICIENT_EVIDENCE nếu vẫn hỏi quyền cộng điểm; không lấy nghĩa vụ giảng viên làm bằng chứng thưởng sinh viên.

**Câu hỏi giữ nguyên:** Em là K68 (khóa 2023), lớp em muốn cử 1 bạn làm lớp trưởng nhưng chưa biết quyền lợi. Lớp trưởng có được cộng thêm điểm gì không?

**Đáp án v8:** Chưa đủ căn cứ trong ba quy chế để khẳng định lớp trưởng hoàn thành nhiệm vụ được cộng điểm rèn luyện, hoặc cộng bao nhiêu. Quy định ban cán sự/cố vấn học tập và trách nhiệm giảng viên không tự là quy tắc thưởng điểm cho sinh viên. Cần bảng tiêu chí đánh giá rèn luyện và quyết định áp dụng của đơn vị.

**Ý bắt buộc:**

- Nêu chưa đủ tiêu chí/quy tắc cộng điểm rèn luyện cho lớp trưởng.
- Cần quy định rèn luyện của đơn vị, không lấy nhiệm vụ giảng viên làm bằng chứng thưởng sinh viên.

**Căn cứ/giới hạn:**

- Đã rà 3626 Điều 20 khoản 1a (PDF 17) về lớp sinh viên, Điều 33 khoản 1c (PDF 33) về giảng viên, Điều 34 khoản 3d (PDF 35) về hỗ trợ rèn luyện; chưa có quy tắc/mức thưởng điểm lớp trưởng.
- Cần bảng tiêu chí rèn luyện, quy định cán sự lớp và quyết định áp dụng tại đơn vị cho khóa 2023.

**Lỗi không chấp nhận:** Điều 33 khoản 1c/2022 quy định cộng điểm cho lớp trưởng.; Lớp trưởng được cộng GPA vì làm cán sự lớp.

### pilot-300 — DIRECT

**Lý do sửa:** Giữ nội dung; sửa metadata chung. Có thể thêm prohibited claim tránh dùng bảng học lực học kỳ thay bảng hạng tốt nghiệp.

**Câu hỏi giữ nguyên:** Chào phòng đào tạo, em sinh viên khóa 2023, kỳ này em sẽ làm thủ tục tốt nghiệp. Điểm trung bình chung tích lũy toàn khóa của em là 3.0. Vậy em sẽ được bằng hạng gì?

**Đáp án v8:** Điểm trung bình chung tích lũy toàn khóa 3,00 thuộc hạng tốt nghiệp Khá (2,50–3,19). Không dùng bảng học lực học kỳ thay cho bảng hạng tốt nghiệp.

**Ý bắt buộc:**

- GPA tích lũy toàn khóa 3,00 thuộc hạng tốt nghiệp Khá theo khoảng 2,50–3,19.

**Căn cứ/giới hạn:**

- ev-1: 3626/QĐ-ĐHQGHN > Quy chế đính kèm > Chương VIII > Điều 47 > Khoản 5; trang PDF 50; `node:vnu_qd_3626_2022:attached_regulation:article_47:clause_5`.
- ev-2: 3626/QĐ-ĐHQGHN > Quy chế đính kèm > Chương VIII > Điều 47 > Khoản 5 > Điểm c; trang PDF 50; `node:vnu_qd_3626_2022:attached_regulation:article_47:clause_5:point_c`.

**Lỗi không chấp nhận:** Điểm tích lũy 3,00 thuộc hạng tốt nghiệp Trung bình.; Dùng bảng học lực học kỳ để xác định hạng tốt nghiệp.

