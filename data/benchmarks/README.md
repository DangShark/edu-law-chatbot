# Bộ đánh giá test-v2

test-v2 là bộ benchmark dùng cho kết quả chính thức của khóa luận ([final_result/](../../final_result/README.md)).

- **Nội dung:** 200 câu hỏi tiếng Việt về ba quy chế đào tạo đại học của ĐHQGHN. Mỗi câu kèm đáp án mẫu, căn cứ trích
  nguyên văn và các ý bắt buộc phải có (claim) để chấm.
- **File:** [test-v2-200.json](test-v2-200.json), bản khóa r3 ngày 19/11/2026, sha256
  `c93dfdc4774d625181f1e1a1bf6c118d74f71d03edda2b55d2aca5dc26673929`.
- **Cam kết:** [test-v2.commitment.json](test-v2.commitment.json) ghi hash, số câu theo từng trục và danh sách cặp. Bộ
  chấm dùng file này để kiểm rằng bộ câu đưa vào đúng là bản đã khóa.

## 1. Mục tiêu thiết kế

Chatbot có hai nhánh truy xuất:

- **HybridRAG** (BM25 + embedding + RRF): mạnh khi câu hỏi và đoạn quy định dùng từ giống hoặc gần nghĩa nhau.
- **HierarchicalRAG** (cây Chương–Điều–Khoản–Điểm + đồ thị quan hệ): mạnh khi phải lần theo cấu trúc văn bản hoặc quan
  hệ giữa các quy định.

AdaptiveRAG có router chọn một trong hai nhánh. Bộ test được dựng để đo riêng từng yếu tố làm một câu hỏi khó:

1. căn cứ nằm ở đâu so với đoạn câu hỏi hỏi tới (trục A);
2. câu hỏi có dùng lại từ ngữ của căn cứ không (trục B);
3. người trả lời phải làm gì với căn cứ (trục C);
4. quy chế áp dụng được xác định thế nào (trục D).

Mỗi câu mang đủ bốn nhãn, không gộp thành một nhãn độ khó chung. Nhờ vậy có thể so các hệ thống theo từng trục, ví dụ
câu căn cứ ở Điều khác, hay câu không lộ từ khóa.

Bộ không được dựng để một nhánh thắng. Câu hỏi không có nhãn "nhánh nên đi": nhánh nào phù hợp là giả thuyết cần kiểm,
không phải đáp án.

## 2. Nguồn và nguyên tắc nội dung

Nguồn duy nhất là ba quy chế trong `data/main_data/`:

| Quy chế | Văn bản | Mã |
|---|---|---|
| Quy chế 2010 | 3079/QĐ-ĐHQGHN | `vnu_qd_3079_2010` |
| Quy chế 2014 | 5115/QĐ-ĐHQGHN | `vnu_qd_5115_2014` |
| Quy chế 2022 | 3626/QĐ-ĐHQGHN | `vnu_qd_3626_2022` |

Mọi câu phải tuân theo các nguyên tắc sau:

- **Trích nguyên văn.** Mỗi căn cứ là một đoạn trích nguyên văn của đúng một node (Điều, Khoản hoặc Điểm) trong cây văn
  bản, và phải chứa phần làm nên kết luận (ngưỡng, điều kiện, con số).
- **Căn cứ tối thiểu và đủ.** Có đủ mọi đoạn cần để trả lời đúng và chỉ các đoạn đó. Với câu có từ 2 căn cứ trở lên, bỏ
  bất kỳ căn cứ nào thì đáp án phải sai hoặc thiếu.
- **Không nêu số Điều/Khoản trong câu hỏi.** Được nêu tên quy chế. Hệ thống phải tự tìm căn cứ.
- **Câu hỏi tự nhiên**, như sinh viên thật hỏi, và không chứa sẵn đáp án.
- **Rải chủ đề:** đăng ký học, điểm, cảnh báo, thôi học, nghỉ học tạm thời, chuyển ngành/trường, hai chương trình, tốt
  nghiệp, khóa luận, kỷ luật thi, học phí…

Bộ quy tắc chống suy diễn có 10 luật (S1–S10). Câu vi phạm thì bị loại, không vá:

| # | Luật |
|---|---|
| S1 | Mỗi ý bắt buộc chỉ được suy ra từ ba nguồn: đoạn trích, dữ kiện trong câu hỏi và phép tính đã ghi. Không có nguồn thứ tư |
| S2 | Thiếu dữ kiện để kết luận thì thêm dữ kiện vào câu hỏi hoặc bỏ câu. Đáp án không được rẽ nhánh "nếu… thì…" |
| S3 | Không thêm bước nhân tạo (quy đổi, Điều phụ, phép tính thừa) chỉ để câu khó hơn |
| S4 | Ý bắt buộc chỉ trả lời đúng điều được hỏi; thông tin bên lề là ý tùy chọn |
| S5 | Đọc đúng nghĩa đen ("không có điểm" khác "điểm 0", "được xem xét" khác "được chấp thuận") và nói rõ giá trị ở biên thuộc bên nào |
| S6 | Không dùng kiến thức ngoài ba quy chế (quy định của Bộ, thực tế các trường) |
| S7 | Câu "ẩn từ khóa" phải tự nhiên; không ẩn được thì viết câu lộ từ khóa |
| S8 | Số liệu thực tế; phép tính ghi biểu thức và kết quả, chỉ làm tròn khi quy chế quy định |
| S9 | Không chắc quy định khác có làm đổi kết luận không thì rà lại văn bản; còn nghi ngờ thì bỏ câu |
| S10 | Không tự sửa hay diễn giải lại nội dung pháp lý |

## 3. Taxonomy bốn trục

Mỗi căn cứ có một vai trò:

- **ANCHOR:** đoạn câu hỏi trực tiếp hỏi tới.
- **TARGET:** đoạn phải tìm thêm nhờ cấu trúc hoặc quan hệ với ANCHOR.
- **SUPPORT:** đoạn phụ nhưng vẫn cần thiết.

### 3.1 Trục A: topology căn cứ (`axes.topology`)

Trục này cho biết TARGET nằm ở đâu so với ANCHOR.

| Mã | Tên | Điều kiện | Số câu |
|---|---|---|---:|
| A0 | Thiếu căn cứ | Quy chế được hỏi không quy định điều được hỏi; đáp án đúng là "không đủ căn cứ" | 22 |
| A1 | Một đơn vị | Mọi căn cứ nằm trong một Khoản (kèm các Điểm của nó) hoặc một Điều không có Khoản; không có TARGET | 53 |
| A2 | Khoản anh em | TARGET ở Khoản khác trong cùng một Điều dài và không phải tổ tiên của ANCHOR | 22 |
| A3 | Tổ tiên | TARGET là câu dẫn của Khoản chứa Điểm, hoặc phần dẫn của Điều; câu dẫn đó giới hạn phạm vi hay điều kiện làm đổi kết luận | 21 |
| A4 | Dẫn chiếu tường minh | TARGET ở Điều khác, và ANCHOR có câu dẫn chiếu ("theo quy định tại khoản… Điều…") | 12 |
| A5 | Quan hệ ngầm | TARGET ở Điều khác, không có dẫn chiếu; quan hệ là ngoại lệ, điều kiện tiên quyết, hệ quả, tham số/công thức hoặc định nghĩa | 44 |
| A6 | Đối ứng phiên bản | Căn cứ ở từ 2 quy chế trở lên cùng quy định một nội dung | 26 |

Mọi TARGET của một câu phải có cùng một kiểu quan hệ với ANCHOR; câu trộn nhiều kiểu bị loại. Không có loại câu "liệt kê
hoặc đếm mọi quy định rải nhiều Điều".

Quan hệ giữa căn cứ được ghi trong `relations`. Số quan hệ theo từng topology:

| Topology | Quan hệ |
|---|---|
| A2 | `SAME_ARTICLE` 17, `EXCEPTION_TO` 4, `DEFINES` 2 |
| A3 | `PARENT_CONTEXT` 21 |
| A4 | `REFERS_TO` 12 |
| A5 | `PARAMETER_OF` 30, `DEFINES` 12, `LEADS_TO` 9, `REQUIRES` 5, `EXCEPTION_TO` 4 |
| A6 | `CORRESPONDS_TO` 26 |

### 3.2 Trục B: độ lộ của căn cứ trong câu hỏi (`axes.reach`)

Độ lộ được đo tự động, không theo cảm nhận:

1. chuẩn hóa chữ thường và tách âm tiết;
2. lấy các cụm hai âm tiết (bigram) của câu hỏi và của toàn văn từng TARGET (với A1 là căn cứ duy nhất);
3. bỏ các cụm phổ biến không mang nghĩa pháp lý;
4. đếm số cụm chung.

| Giá trị | Dùng cho | Điều kiện | Số câu |
|---|---|---|---:|
| LEXICAL | A1–A5 | Từ 3 cụm chung trở lên với mọi TARGET, dùng thuật ngữ một cách tự nhiên | 89 |
| PARAPHRASE | Chỉ A1 | Tối đa 1 cụm chung; nói đúng chủ đề bằng từ đời thường | 18 |
| HIDDEN | A2–A5 | 0 cụm chung với mọi TARGET, và không nhắc tên, khái niệm hay hệ quả của TARGET, kể cả bằng từ đồng nghĩa | 45 |
| NA | A0, A6 | Không đo | 48 |

Câu có 1–2 cụm chung bị coi là lưng chừng và phải viết lại. Câu HIDDEN chỉ ẩn tên và nội dung quy định; dữ kiện cần để
kết luận vẫn phải có đủ.

**Cặp HIDDEN/LEXICAL.** Có 30 cặp (60 câu: A5 34, A2 16, A3 8, A4 2). Hai câu trong một cặp có cùng căn cứ, cùng dữ kiện
và cùng đáp án, chỉ khác cách gọi tên khái niệm. So hai câu trong cặp sẽ tách được riêng ảnh hưởng của việc câu hỏi có lộ
từ khóa hay không. Ví dụ, cặp `test-125`/`test-126` (A5, quan hệ `LEADS_TO`, Quy chế 2010):

- **HIDDEN:** "Em khóa 2012 muốn nghỉ hẳn để đi làm. Em cần làm thủ tục gì với trường, và nghỉ như vậy em có ràng buộc
  gì với trường không?"
- **LEXICAL:** "Em khóa 2012 muốn xin thôi học vì lý do cá nhân để đi làm. Thủ tục thôi học thế nào, và em có phải bồi
  hoàn kinh phí đào tạo từ ngân sách nhà nước không?"

Cả hai cần cùng căn cứ: Điều 49 khoản 2 (thủ tục thôi học) và Điều 41 khoản 15 (thôi học vì lý do cá nhân phải bồi hoàn
kinh phí). Câu HIDDEN không nhắc "thôi học" hay "bồi hoàn", nên hệ thống phải tự nhận ra quan hệ giữa hai Điều.

### 3.3 Trục C: người trả lời phải làm gì (`axes.operation`)

| Mã | Nghĩa | Số câu |
|---|---|---:|
| READ | Đọc và nêu lại nội dung quy định; không cần dữ kiện của người hỏi | 35 |
| APPLY | Đối chiếu dữ kiện của người hỏi với điều kiện hay ngưỡng có sẵn (so một số cho trước với ngưỡng vẫn là APPLY) | 72 |
| OVERRIDE | TARGET là ngoại lệ hay giới hạn làm đổi kết luận so với chỉ đọc ANCHOR | 11 |
| COMPUTE | Phải tính ra một số mới (tổng, tỉ lệ, trung bình có trọng số, mốc ngày) rồi mới kết luận | 34 |
| COMPARE | So nội dung giữa các quy chế (chỉ A6) | 26 |
| ABSTAIN | Đáp án đúng là không đủ căn cứ (chỉ A0) | 22 |

Câu không phải COMPUTE thì không có phép tính, để điểm truy xuất không bị lẫn với lỗi tính toán. 34 câu COMPUTE có tổng
37 phép tính. Mỗi phép tính ghi biểu thức và kết quả, và validator tự tính lại để kiểm.

### 3.4 Trục D: quy chế áp dụng (`axes.applicability`)

| Mã | Cách xác định | Số câu |
|---|---|---:|
| NAMED | Câu hỏi nêu thẳng "theo Quy chế 2010/2014/2022" | 74 |
| COHORT | Câu hỏi chỉ nêu khóa tuyển sinh; hệ thống phải tự suy ra quy chế: khóa 2011–2013 theo Quy chế 2010, khóa 2014–2021 theo Quy chế 2014, khóa 2022 trở đi theo Quy chế 2022 | 114 |
| COUNTERFACTUAL | Chỉ A6: người hỏi nêu khóa của mình và hỏi kết quả có khác không nếu theo một quy chế khác | 12 |

Không dùng mã khóa kiểu "K67" và không dùng khóa từ 2010 trở về trước.

## 4. Phân bổ thực tế

**Topology × thao tác:**

| Topology | READ | APPLY | OVERRIDE | COMPUTE | COMPARE | ABSTAIN | Tổng |
|---|---:|---:|---:|---:|---:|---:|---:|
| A0 | | | | | | 22 | 22 |
| A1 | 35 | 12 | | 6 | | | 53 |
| A2 | | 15 | 4 | 3 | | | 22 |
| A3 | | 11 | 3 | 7 | | | 21 |
| A4 | | 12 | | | | | 12 |
| A5 | | 22 | 4 | 18 | | | 44 |
| A6 | | | | | 26 | | 26 |
| **Tổng** | 35 | 72 | 11 | 34 | 26 | 22 | 200 |

**Topology × độ lộ và quy chế áp dụng:**

| Topology | LEXICAL | PARAPHRASE | HIDDEN | NAMED | COHORT | COUNTERFACTUAL |
|---|---:|---:|---:|---:|---:|---:|
| A0 | | | | 10 | 12 | |
| A1 | 35 | 18 | | 26 | 27 | |
| A2 | 13 | | 9 | 5 | 17 | |
| A3 | 9 | | 12 | 9 | 12 | |
| A4 | 8 | | 4 | 5 | 7 | |
| A5 | 24 | | 20 | 5 | 39 | |
| A6 | | | | 14 | | 12 |

**Phân bổ theo quy chế:**

- **Câu hỏi một quy chế** (gồm cả câu A0): Quy chế 2010 có 66 câu, 2014 có 52 câu, 2022 có 56 câu.
- **Câu A6:** 12 câu so 2014 với 2022, 11 câu so 2010 với 2022, 3 câu so 2010 với 2014.

**Căn cứ:**

- **Số căn cứ mỗi câu:** 22 câu không có căn cứ (A0), 53 câu có 1, 95 câu có 2, 19 câu có 3, 9 câu có 4, 2 câu có 5.
- **Theo vai trò:** ANCHOR 178, TARGET 142, SUPPORT 26.

**Câu A0:**

- 11 câu "không quy định": quy chế được hỏi hoàn toàn không nói tới điều đó.
- 11 câu "gần giống": có quy định gần, nhưng cho đối tượng hoặc tình huống khác, nên dễ áp nhầm.
- Mỗi câu ghi điều còn thiếu, các quy định gần nhất và các cụm từ đã tìm trong cả ba văn bản.

## 5. Cấu trúc một câu

| Trường | Nội dung |
|---|---|
| `caseId`, `pairId`, `questionFamilyId` | Mã câu, mã cặp HIDDEN/LEXICAL (nếu có), họ câu hỏi |
| `axes` | Bốn nhãn `topology`, `reach`, `operation`, `applicability` |
| `freshness`, `variantOf` | Câu dùng nguồn mới hay là biến thể của câu dev (mục 6) |
| `question` | Câu hỏi. Đây là thứ duy nhất hệ thống nhận được |
| `userFacts`, `applicability` | Dữ kiện của người hỏi (142 câu có), quy chế áp dụng và lý do suy ra |
| `evidence` | Căn cứ: `nodeId`, vị trí pháp lý, đoạn trích nguyên văn, vai trò, mức chấm `REQUIRED`/`ACCEPTABLE` |
| `relations`, `calculations` | Quan hệ giữa các căn cứ; phép tính (biểu thức, kết quả, đơn vị) |
| `referenceAnswer` | Đáp án mẫu: kết luận trước, rồi căn cứ và lập luận |
| `requiredClaims` | Ý cần có: 323 ý `REQUIRED`, 11 ý `OPTIONAL`. Mỗi ý ghi căn cứ, dữ kiện và phép tính nó dùng, cùng cách suy ra (`derivation`) |
| `prohibitedClaims` | Kết luận sai dễ gặp, ví dụ khi bỏ qua TARGET hay áp nhầm quy định gần: 262 ý ở 183 câu |
| `sourceSearchPlan`, `missingInformation`, `nearestProvisions`, `authoringNotes` | Hồ sơ soạn: đã rà những gì, vì sao cần từng căn cứ, vì sao gán nhãn độ lộ đó |

## 6. Độ mới và chống chép

Trong quá trình phát triển hệ thống, các bộ dev (capability-v1 300 câu và dev-100) đã được dùng để phân tích lỗi. Bộ test
phải đủ khác các bộ đó.

- **NEW_SOURCE (113 câu):** không node quyết định nào từng xuất hiện trong bộ dev. Node quyết định là mọi TARGET; với A1
  và A6 là mọi căn cứ; với A0 là chủ đề.
- **VARIANT (87 câu):** dùng lại node đã có trong bộ dev. Câu ghi các câu dev trùng node trong `variantOf`, và ghi đã
  đổi gì (dữ kiện, số liệu, cách hỏi, kết luận) trong `authoringNotes.variantChanges`.
- **Bị loại tự động nếu có một trong các điều sau:**
  - độ giống câu hỏi (Jaccard trên bigram âm tiết) với bất kỳ câu dev nào từ 0,35 trở lên;
  - cùng bộ căn cứ và cùng dữ kiện với một câu dev;
  - chỉ thay vài từ hay thay tên khóa mà giữ nguyên tình huống.
- **Dùng lại bộ căn cứ:** trong test-v2, một bộ căn cứ dùng tối đa cho 2 câu, và 2 câu đó phải là một cặp HIDDEN/LEXICAL.

## 7. Chấm điểm

Hệ thống chỉ nhận `question`. Mọi trường khác chỉ dùng để chấm. Một bộ chấm chung (`edu_law_eval.capability`) chấm mọi
hệ thống theo cùng một cách:

- **LLM judge:** chấm 0/1 cho ba tiêu chí. Judge đọc câu hỏi, đáp án mẫu, các ý bắt buộc, căn cứ chuẩn, ngữ cảnh hệ thống
  đã lấy, câu trả lời và trích dẫn của hệ thống.
  - **Citation:** trích dẫn có đúng căn cứ không.
  - **Reasoning:** lập luận có đúng không.
  - **Conclusion:** kết luận có đúng không.
- **Overall:** trung bình ba tiêu chí. Đây là chỉ số chính.
- **Strict:** bằng 1 khi cả ba tiêu chí cùng đạt.
- **Câu A0:** được 1 điểm khi câu trả lời, xét toàn bộ, có nghĩa là quy chế không có đủ căn cứ để kết luận.
- **Recall căn cứ:** tỉ lệ căn cứ `REQUIRED` có trong ngữ cảnh cuối cùng đưa cho model sinh câu trả lời. Lấy được node
  cha của căn cứ cũng được tính. allFound là số câu lấy được đủ mọi căn cứ `REQUIRED`. Hai chỉ số này tính trên 178 câu có
  căn cứ, tức là trừ 22 câu A0.
- **Khoảng tin cậy:** dùng cluster bootstrap, trong đó hai câu cùng cặp được rút cùng nhau.

## 8. Quy trình xây dựng và khóa

1. **Nguồn câu:**
   - 100 câu (`test-002`–`test-200`, các mã không liền nhau) lấy từ bộ held-out test-v1 r5. Đó là nửa bộ chưa từng dùng để
     phân tích hệ thống; nửa còn lại thành bộ dev-100.
   - 100 câu mới (`test-201`–`test-300`) được soạn với phân bổ trục giống hệt nửa kia, để 200 câu giữ đúng phân bổ của
     test-v1.
2. **Người soạn:** cả hai nửa đều do phiên LLM soạn, theo hướng dẫn soạn có đủ các luật ở mục 2–6 và các ngưỡng đo. Người soạn chỉ được
   đọc ba văn bản quy chế và bộ dev để tránh trùng. Người soạn bị cấm đọc output, điểm hay log của bất kỳ hệ thống nào,
   để câu hỏi đến từ văn bản chứ không nhắm vào điểm yếu đã biết của hệ thống.
3. **Kiểm máy:** validator kiểm hình thức của từng câu:
   - đoạn trích có nguyên văn không;
   - nhãn có khớp điều kiện không;
   - đo lại độ lộ;
   - tính lại phép tính;
   - đếm phân bổ;
   - kiểm độ giống với bộ dev.

   Validator PASS chỉ xác nhận đúng hình thức, không chứng minh đáp án đúng.
4. **Kiểm nội dung:**
   - đối chiếu từng câu với văn bản theo 10 điểm kiểm;
   - kiểm chéo bằng một phiên LLM độc lập;
   - 4 vòng kiểm trước khi khóa;
   - một người rà độc lập đọc đủ 200 câu.
5. **Khóa và errata:**
   - **r1, 18/11/2026:** bản khóa đầu tiên.
   - **r2:** người rà đọc 200 câu, chấp nhận 179 câu và từ chối 21 câu. Sau phân xử, 5 câu được sửa gold (errata-01),
     không câu hỏi nào bị đổi.
   - **r3, 19/11/2026:** rà lại toàn bộ, sửa thêm 5 câu ở các trường không vào chấm (errata-02). Lượt rà cuối đạt
     200/200 câu chấp nhận.

   Ba bản r1, r2, r3 có cùng câu hỏi. Sau khi khóa, không sửa câu hỏi, gold hay nhãn; lỗi phát hiện sau ghi errata riêng
   và báo điểm trước/sau khi sửa.

## 9. Giới hạn đã biết

- **test-244:** câu hỏi ("hay chịu hình thức nào khác nữa không") rộng hơn gold; được giữ nguyên có chủ đích.
- **test-036:** câu hỏi nêu mốc tính hạn còn thiếu vế "hoàn thành nghĩa vụ"; gold đã ghi đủ.
- **test-116:** chỉ ẩn từ khóa ở mức yếu, giữ có chủ đích.
- **12 câu A3 HIDDEN:** TARGET là câu dẫn của chính Khoản chứa ANCHOR. Các câu này đo việc đọc câu dẫn, không đo việc so
  hai nhánh.
- **`supportEvidenceIds`:** trường này của một số ý bắt buộc khai chưa đủ (ví dụ test-147/148, 165/166). Trường này không
  dùng khi chấm.
- **Bộ không đo:** các câu cần liệt kê hay đếm toàn bộ quy định rải nhiều Điều, và các câu hội thoại nhiều lượt.

## 10. File khác trong thư mục

| File | Vai trò |
|---|---|
| [test-v1.commitment.json](test-v1.commitment.json) | Cam kết của test-v1 r5 (bộ held-out cũ, 200 câu, khóa 16/11/2026, sha `b22e6d4e…`). Nửa chưa dùng của bộ này vào test-v2; nửa kia thành dev-100 |
| [development-v1.jsonl](development-v1.jsonl), [development-v1.manifest.json](development-v1.manifest.json) | Fixture 22 câu cho CLI và test |
| [gold-pilot-candidate-v1.schema.json](gold-pilot-candidate-v1.schema.json) | Schema câu gold đời đầu, test còn kiểm |
| [archive/v1/](archive/v1/README.md) | Bộ gold-300/360 đời đầu, test retrieval còn đọc |

**Các bộ cũ:**

- **capability-v1:** 300 câu, chín năng lực T1–T9, khóa 13/11/2026, sha `2202fbec…`. Sau đó bộ này thành bộ dev; cam
  kết của nó đã chuyển ra ngoài repo.
- **Các bộ phát triển v2 → v2.3:** có trong tag Git `dev-history-20261113`.

**Công cụ** (chi tiết ở [README của eval_harness](../../packages/eval_harness/README.md)):

- **`cli subset --size N`:** chọn tất định N câu, phân tầng theo topology × thao tác, và giữ hai câu cùng cặp đi cùng
  nhau.
- **`--case-ids FILE`:** giới hạn `validate`, `score` và `run-adaptive` vào các câu trong FILE.
- **`merge-runs`:** ghép các run chạy theo phần.
- **`score --errata`:** chấm có áp errata.
