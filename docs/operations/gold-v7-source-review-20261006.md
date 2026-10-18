# T88 — Review chất lượng 50 candidate v7 với ba PDF gốc

Ngày 06/10/2026. **AUDIT_COMPLETE / NOT_READY_FOR_GOLD / HUMAN_REVIEW_PENDING**.
[Task và verification](../../tasks/gold-v7-source-review-plan.md).

Follow-up T89: đã tạo [bản sửa v8 và thay đổi từng câu](gold-v8-corrections-20261006.md).
V7 và kết quả review dưới đây giữ nguyên theo lịch sử; v8 vẫn chờ human review.

Follow-up T90A: người dùng đã chốt v8; candidate v7 trong benchmark đã xóa
theo yêu cầu, hash/lịch sử giữ trong changelog T89 và deletion receipt. Các
nhãn pending/bảo toàn v7 dưới đây mô tả thời điểm review T88.

## Kết luận

**Chưa đủ chất lượng để dùng làm gold đã duyệt.** Đã đối chiếu đủ 50 câu
`pilot-251`–`pilot-300` (question, referenceAnswer, requiredClaims và các
supportOptions/evidence). Kiểm tra này là review của assistant đối chiếu nguồn;
không phải người duyệt cuối và không phải điểm pháp lý được một judge độc lập xác nhận.
File candidate giữ nguyên, cả 50 vẫn là `CANDIDATE_UNREVIEWED`.

| Review riêng referenceAnswer | Số câu | Diễn giải |
| --- | ---: | --- |
| PASS | 9 | Chưa thấy lỗi nội dung trọng yếu trong phạm vi câu hỏi; không có nghĩa metadata/nhóm bằng chứng đúng. |
| WRONG | 18 | Có quy tắc, con số hoặc suy luận áp dụng sai được chỉ rõ trong nguồn. |
| PARTIAL | 14 | Có phần đúng nhưng thiếu điều kiện, chưa đủ dữ kiện/căn cứ cho một phần, hoặc diễn đạt mâu thuẫn. |
| UNSUPPORTED | 9 | Chưa đủ căn cứ trong ba văn bản để khẳng định đáp án hiện tại; không đồng nghĩa quy tắc đó chắc chắn sai ngoài corpus. |
| Tổng | 50 | Mỗi câu thuộc đúng một nhóm review đáp án. |

Nếu xét thêm **requiredClaims và nhóm căn cứ đủ hỗ trợ**, chỉ bốn câu
`pilot-263`, `pilot-288`, `pilot-295`, `pilot-300` chưa thấy lỗi C1 trọng yếu.
**46 câu còn lại cần sửa nội dung/điều kiện hoặc nhãn căn cứ.** Cả bốn câu này
cũng phải sửa metadata chung; vì thế **0/50 dùng nguyên trạng làm gold**.
Các số trên là thống kê quyết định review của assistant, không phải Recall,
Accuracy hệ thống hay mức đồng thuận người duyệt.

## Input, nguồn và cách kiểm

Input lịch sử: `data/benchmarks/gold-50-candidates-v7.json` (active file đã xóa
theo T90A; [deletion receipt](../../output/archives/benchmark-history-20261006/gold-50-candidates-v7.deletion.json)).
SHA-256 `a626d702f8bd81df9fc798ce9eaac2b941b596b20a49d7b55e06451ccf795862`.

Nguồn duy nhất quyết định nội dung là ba PDF canonical sau. Text/index được dùng
để tìm vị trí; các trang liên quan được render bằng PyMuPDF và đọc ảnh PDF gốc,
đặc biệt hai văn bản scan. Bản text 3626 là EXTRACTION_SUPPORT, không phải
văn bản thứ tư và không được dùng thay citation bản scan.

| Quy chế | PDF nguồn | Số trang | SHA-256 |
| --- | --- | ---: | --- |
| 3079 | [Bản canonical](../../data/main_data/canonical/3079_2010_quy_che_dao_tao_dai_hoc_trich_tu_phan_I.pdf) | 55 | `aac7b9bb8bd0ce48d4fa15b27ea4698d8f1e595866d81a327570a93ea4953069` |
| 5115 | [Bản canonical](../../data/main_data/canonical/5115_2014_quy_che_dao_tao_dai_hoc.pdf) | 50 | `1693734a143ba9af5a810f54de45b0f3518c7efecad82fe5cef706e9848b45cf` |
| 3626 | [Bản canonical](../../data/main_data/canonical/3626_2022_quy_che_dao_tao_dai_hoc_ban_scan.pdf) | 53 | `b0f0a386357987dfc6610ebec504979ef998c1ca5dce03bfe579076fe1ddbf2f` |

Trang trong báo cáo là **trang PDF đếm từ 1**, khác số trang in trên tài liệu.
Ví dụ PDF 5115 trang 24 có số in 22; PDF 3079 trang 50 có số in 98.
Inventory ảnh đã đọc được lưu tại `output/archives/workspace-artifact-history-20261006/curation/t88/verification.json`; không tuyên bố
đã đọc ảnh mọi trang của cả ba PDF. Với câu thiếu nguồn, đã rà các điều về chủ đề,
định nghĩa, thẩm quyền, điều kiện/ngoại lệ liên quan; nhận xét là giới hạn căn cứ
hiện có, không phải kết luận tuyệt đối về mọi văn bản/đơn vị ngoài corpus.

Tiêu chuẩn dùng: [gold-pilot-standards-v1.md](../../data/benchmarks/gold-pilot-standards-v1.md),
C1 đáp án/claim/bằng chứng; C2 áp dụng quy chế; C3 bao phủ; C4 họ câu hỏi và
quản lý phiên bản. Kiểm schema bằng `jsonschema` Draft202012Validator;
node/path/page/quote kiểm qua API `SourceResolver` hiện có, không gọi retrieval,
router, LLM judge hoặc Modal. Không sửa runtime/scorer/corpus/nhãn v7 để làm điểm tăng.

## Lỗi chung của dữ liệu

| Kiểm tra | Kết quả | Ý nghĩa |
| --- | --- | --- |
| ID và câu hỏi | 50 ID duy nhất, 50 câu khác nguyên văn | Không thay kiểm độc lập theo họ tình huống. |
| JSON Schema | FAIL: 67 lỗi `evidence.legalLocation` | Array trong candidate, schema yêu cầu string. |
| Trang PDF | 67/67 ghi `canonicalPdfPage=1`, ngoài page range node | Không truy vết đúng vị trí nguồn; phải gán trang thật và kiểm ảnh. |
| Node | 67 entries / 56 node duy nhất đều tồn tại | Tồn tại không chứng minh hỗ trợ đúng claim. |
| Document/path/hash | 67/67 khớp corpus/node | Provenance file đúng nhưng điều khoản có thể sai. |
| Quote so với excerpt index | 66/67 khớp sau chuẩn hóa whitespace | Đây chỉ là kiểm chuỗi. Nhiều quote khớp hoàn toàn nhưng không chứng minh đáp án. |
| Quote chưa khớp | `pilot-272`, ev-2, Điều 35/2022 | Không chấp nhận nguyên quote này; phải sửa theo nguồn gốc và đúng mục đích. |
| `requestedRegulationYears` | 50/50 điền năm suy từ cohort | Câu hỏi chỉ nêu khóa tuyển sinh, không yêu cầu trực tiếp quy chế của năm đó. Theo contract phải để `[]`, giữ cohort và giải thích basis riêng. |
| `missingInformation` | 50/50 rỗng | Không phản ánh các tình huống thực sự thiếu dữ kiện quyết định kết luận. |
| `prohibitedClaims` | 50/50 rỗng | Không phải lỗi schema; nên ghi các nhầm lẫn quan trọng để khóa rubric, không sinh tùy tiện. |

Nguồn sinh model/prompt/thời điểm và quyết định người duyệt chưa có trong file
50 case; cần một manifest sinh/review đi kèm trước khi khóa benchmark. Không
suy provenance model từ tên file hoặc từ lời văn.

### C2 — Cohort đúng không có nghĩa quy tắc đã đúng

Điều khoản áp dụng đã đọc trực tiếp:

| Văn bản | Căn cứ | Trang PDF | Phạm vi khóa |
| --- | --- | ---: | --- |
| 3079/2010 | Điều 57 khoản 1 | 54 | QH-2010 trở đi |
| 5115/2014 | Điều 47 khoản 1 | 47 | QH-2014 trở đi |
| 3626/2022 | Điều 51 | 53 | Khóa tuyển sinh từ năm 2022 |

Trong ba phiên bản corpus khóa, lựa chọn văn bản ghi trong 50 case phù hợp
cohort cung cấp (7 case/2010, 17/2014, 26/2022). **Khóa 2014 dùng 5115**, không
phải mặc định đợi khóa 2015. Nhưng answer/claim vẫn có trộn quy tắc giữa chế độ:
`pilot-281` nhập 5% của 2022 vào 2010, `pilot-282` nhập cap 50% vào 2014,
`pilot-292` nhập ngoại lệ học kỳ cuối 2014 vào 2010, `pilot-290` nhập yếu ở
một trong hai chương trình/2014 vào căn cứ 2022 chỉ định chương trình thứ nhất.

`basis="Cohort 2023"` chưa đủ giải thích pháp lý; cần ghi điều áp dụng và
giới hạn/tiền đề liên quan. Không dùng `requestedRegulationYears` làm nhãn
oracle cho router vì người hỏi không trực tiếp yêu cầu phiên bản quy chế.

## C3 — Phân bố và nhãn mô tả

| Chiều | Phân bố hiện tại |
| --- | --- |
| Kiểu case | 20 DIRECT / 30 SCENARIO_CALCULATION; 0 SYNTHESIS_COMPARISON, 0 CLARIFICATION, 0 INSUFFICIENT_EVIDENCE |
| Cách hỏi | 50 NATURAL; phần lớn giọng sinh viên kèm cohort/số điểm |
| Dạng nguồn | 50 PROSE; 0 TABLE, FORMULA, EXCEPTION |
| Phạm vi nguồn | 40 MULTI_PASSAGE_ONE_DOCUMENT / 10 SINGLE_PASSAGE; 0 MULTI_DOCUMENT |
| Văn bản theo applicability | 7/2010, 17/2014, 26/2022 |

Bộ câu có nhiều chủ đề hữu ích: đăng ký/rút học phần, học lại/cải thiện, điểm,
cảnh báo, học hai chương trình, chuyển ngành/trường, tốt nghiệp, quyền lợi.
Nhưng chưa đủ làm benchmark tổng thể về ba quy chế: thiếu so sánh liên văn bản,
nhóm hỏi lại/thiếu bằng chứng và nhãn nguồn cấu trúc. Không áp một tỷ lệ cố định
không có trong tiêu chuẩn. Có thể dùng tập đã sửa như một **scenario set bổ sung**
nếu ghi rõ phạm vi, không gọi là đại diện mọi nhu cầu hỏi đáp sinh viên.

Một số nhãn phải kiểm lại: bảng năm đào tạo `261`, quy đổi điểm `279`, bảng học
lực `295`/hạng tốt nghiệp `300` không nên chỉ ghi PROSE. `278` chỉ một căn cứ;
`288` hai evidence IDs cùng node, không thành hai passage độc lập. Câu có
số điểm/khóa không mặc nhiên là phép tính; cần phân biệt tra cứu bảng với suy
luận và ghi phép tính thật khi cần (`254`: 15−3; `262`: cộng/chia điểm thưởng).

## C4 — Họ câu hỏi và ranh giới benchmark

Kiểm trùng nguyên văn/chuẩn hóa với pilot200 và scenario50-v6: **0 câu trùng**.
Đã tạo cặp nghi ngờ bằng so sánh chuỗi cục bộ, đọc và phân biệt nội dung. Điểm
SequenceMatcher chỉ giúp tìm cặp, không phải thước đo độc lập ngữ nghĩa.

| Cặp/họ đã rà | Quyết định review |
| --- | --- |
| v7 `252` và `274` | Cùng họ đăng ký chương trình thứ hai; khác cohort/quy tắc. Có thể giữ làm đối chiếu, không khai báo hai họ hoàn toàn không liên quan. |
| v7 `263`, `275`, `287` | Cùng nhóm cải thiện điểm nhưng khác quyền đăng ký, thi phụ và cách lấy điểm. Không trùng nguyên tình huống; nên quản lý họ/biến thể rõ. |
| v7 `295` và `300` | Cùng thao tác tra bảng GPA, nhưng học lực học kỳ khác hạng tốt nghiệp, phải giữ phân biệt nguồn. |
| v7 `257` với v6 `236`, `237` | Cùng họ chuyển ngành/2022; khác điều kiện GPA, chỉ tiêu, cảnh báo. Có thể giữ nhưng không coi là năng lực chưa từng xuất hiện ở tập phát triển. |
| v7 `295` với pilot200 `093` | Cùng bảng học lực/2022, đổi mức điểm. Là biến thể cùng năng lực, không phải kiểm một quy tắc mới. |
| Cặp chuỗi cao nhất v7 `252`–`267` | Giống cách hỏi GPA/đăng ký, nhưng đăng ký bằng kép khác khóa luận; không gộp chỉ vì tương đồng chuỗi. |

50 `questionFamilyId=family-pilot-N` duy nhất là cách đặt ID, **không chứng minh
50 họ độc lập**. Chưa có thiết kế split theo họ/người duyệt độc lập nên không
chứng nhận held-out độc lập từ kiểm tra này. Các trường hợp lỗi phải được giữ
lịch sử, không lựa chọn xóa dựa vào phương pháp nào thắng/thua.

V7 đã dùng trong [T87](scenario50-v7-retrieval-20261005.md). Số Book 84%,
Adaptive 82%, Hybrid 74% là final-context recall **đối với nhãn v7 cũ**; việc
chạy/scoring có thể đúng kỹ thuật nhưng nhãn pháp lý sai/thiếu khiến các số đó
không chứng minh đủ căn cứ trả lời đúng. Lỗi gold có thể làm điểm tăng hoặc giảm;
không suy hướng thay đổi hoặc xếp hạng sau sửa khi chưa chấm lại.

## Review từng case

Các lỗi chung ở trên áp dụng cho **mọi case**, không lặp lại trong từng mục.
`claimSupportReview=REPAIR` nghĩa là có claim sai, supportOptions sai/thiếu hoặc
thiếu điều kiện cần; không có nghĩa mọi evidence của câu đều sai. `PASS` ở đây
không phải trạng thái human approval. Đáp án gốc và toàn bộ claims nằm trong
file input khóa; bảng sau nối đủ 50 ID tới kết luận và nguồn kiểm.

### pilot-251 — Có phát biểu sai/áp dụng sai

**Câu hỏi:** Em khóa QH-2022, điểm trung bình toàn khóa là 3.65. Năm 2 em từng bị khiển trách vì nộp muộn giấy tờ. Vậy em có bị hạ hạng tốt nghiệp xuống loại Khá không?

**Review:** đáp án `WRONG`; claim/support `REPAIR`; C1 `REPAIR`.

**Đối chiếu:** Claim “chỉ” kỷ luật từ cảnh cáo mới hạ hạng bỏ mất nhánh học lại >5%. ev-1 dùng xếp loại học kỳ (Điều 45), không phải hạng tốt nghiệp. 3,65 thuộc xuất sắc, nhưng chưa đủ dữ kiện để khẳng định chắc chắn giữ xuất sắc; khiển trách riêng nó không gây hạ hạng.

**Hướng sửa:** Dùng Điều 47 khoản 5a và 7; nêu cả hai điều kiện OR. Nếu bị hạ một hạng từ xuất sắc thì là giỏi, không phải khá. Có thể thu hẹp câu hỏi chỉ xét tác động của khiển trách hoặc bổ sung số tín chỉ học lại.

**Nguồn PDF đã kiểm:**

- [3626 canonical](../../data/main_data/canonical/3626_2022_quy_che_dao_tao_dai_hoc_ban_scan.pdf), trang PDF 48, 50: Điều 45 khoản 2a; Điều 47 khoản 5a, 7.

**Node đang gắn trong v7:** `ev-1` → `node:vnu_qd_3626_2022:attached_regulation:article_45:clause_2:point_a`; `ev-2` → `node:vnu_qd_3626_2022:attached_regulation:article_47:clause_7`.

### pilot-252 — Có phát biểu sai/áp dụng sai

**Câu hỏi:** Em nhập học khóa 2021, học kỳ vừa rồi điểm trung bình chung tích lũy của em đạt 2.45, điểm học kỳ là 2.0. Em có được đăng ký học bằng kép (chương trình thứ hai) không ạ?

**Review:** đáp án `WRONG`; claim/support `REPAIR`; C1 `REPAIR`.

**Đối chiếu:** Ngưỡng 2,50 cho đăng ký chương trình thứ hai/2014 sai. Điều 24 yêu cầu điểm trung bình chung tất cả học phần từ đầu khóa ≥2,00, không đồng nhất với GPA tích lũy. ev-1 là điều kiện tốt nghiệp Điều 43, không phải đăng ký chương trình thứ hai.

**Hướng sửa:** Dùng Điều 24 khoản 1a–d; hỏi hoặc xác định đúng loại điểm trung bình, đã học ít nhất hai học kỳ và các điều kiện khác. Không suy “không được” chỉ từ GPA tích lũy 2,45.

**Nguồn PDF đã kiểm:**

- [5115 canonical](../../data/main_data/canonical/5115_2014_quy_che_dao_tao_dai_hoc.pdf), trang PDF 24, 44: Điều 24 khoản 1; Điều 43 khoản 1d.

**Node đang gắn trong v7:** `ev-1` → `node:vnu_qd_5115_2014:attached_regulation:article_43:clause_1:point_d`.

### pilot-253 — Chưa đủ căn cứ để khẳng định đáp án

**Câu hỏi:** Chào phòng đào tạo, em thuộc khóa 2023. Kỳ trước em thi rớt môn Toán cao cấp, nhưng điểm chuyên cần và giữa kỳ của em rất cao (10 và 9). Kỳ này em đăng ký học lại thì có được giữ điểm thành phần cũ không?

**Review:** đáp án `UNSUPPORTED`; claim/support `REPAIR`; C1 `REPAIR`.

**Đối chiếu:** Điều 37 khoản 1 chỉ định nghĩa các thành phần điểm/trọng số; không quy định việc không bảo lưu khi học lại, cũng không có ngoại lệ “Giám đốc ĐHQGHN quyết định” như đáp án. Điều 38 khoản 8 nói về vắng thi có lý do, khác học lại do không đạt.

**Hướng sửa:** Không giữ đáp án cấm tuyệt đối/ngoại lệ tự sinh. Chỉ nêu nghĩa vụ học lại ở Điều 21 khoản 4 và giới hạn nguồn; cần quy định đánh giá học phần của đơn vị, hoặc đổi thành câu INSUFFICIENT_EVIDENCE với search plan.

**Nguồn PDF đã kiểm:**

- [3626 canonical](../../data/main_data/canonical/3626_2022_quy_che_dao_tao_dai_hoc_ban_scan.pdf), trang PDF 20, 39, 41: Điều 21 khoản 4; Điều 37 khoản 1; Điều 38 khoản 8.

**Node đang gắn trong v7:** `ev-1` → `node:vnu_qd_3626_2022:attached_regulation:article_37:clause_1`.

### pilot-254 — Có phát biểu sai/áp dụng sai

**Câu hỏi:** Em vào trường năm 2018. Kỳ này em đăng ký 15 tín chỉ, học được 3 tuần thì em thấy quá sức nên muốn rút 1 học phần (3 tín chỉ). Em rút thì số tín chỉ còn lại có vi phạm quy định tối thiểu không?

**Review:** đáp án `WRONG`; claim/support `REPAIR`; C1 `REPAIR`.

**Đối chiếu:** ReferenceAnswer vừa nói không vi phạm vừa nói vi phạm (12<14). 14 chỉ là mức của chương trình chuẩn; chương trình khác có mức khác và có cơ chế xin đăng ký ít hơn. ev-2 lặp điều khoản khối lượng, không hỗ trợ điều kiện rút. Còn thiếu hạn rút hai tuần kỳ chính/một tuần kỳ phụ.

**Hướng sửa:** Viết đáp án thống nhất; ghi phép tính 15−3=12. Dùng Điều 20 khoản 1a cùng Điều 21 khoản 2–3. Xác định loại chương trình/kỳ và chấp thuận; ở tuần 3 đã ngoài hạn thông thường, không chỉ xét số tín chỉ.

**Nguồn PDF đã kiểm:**

- [5115 canonical](../../data/main_data/canonical/5115_2014_quy_che_dao_tao_dai_hoc.pdf), trang PDF 18, 21: Điều 20 khoản 1a; Điều 21 khoản 2–3.

**Node đang gắn trong v7:** `ev-1` → `node:vnu_qd_5115_2014:attached_regulation:article_20:clause_1:point_a`; `ev-2` → `node:vnu_qd_5115_2014:attached_regulation:article_20:clause_1:point_a`.

### pilot-255 — Thiếu điều kiện, chưa đủ hoặc mâu thuẫn

**Câu hỏi:** Kỳ 1 năm nhất (khóa 2022) em có GPA học kỳ là 0.79. Em có bị cảnh báo học vụ không ạ?

**Review:** đáp án `PARTIAL`; claim/support `REPAIR`; C1 `REPAIR`.

**Đối chiếu:** 0,79 thỏa tiêu chí điểm học kỳ đầu <0,80, nhưng câu khẳng định tự động bị cảnh báo bỏ quy định đơn vị lựa chọn một hoặc hai trong ba tiêu chí cảnh báo.

**Hướng sửa:** Dẫn Điều 44 khoản 1b và đoạn cuối khoản 1; trả lời có điều kiện theo tiêu chí đơn vị áp dụng, hoặc thêm dữ kiện đơn vị có sử dụng tiêu chí này.

**Nguồn PDF đã kiểm:**

- [3626 canonical](../../data/main_data/canonical/3626_2022_quy_che_dao_tao_dai_hoc_ban_scan.pdf), trang PDF 47: Điều 44 khoản 1b và đoạn cuối khoản 1.

**Node đang gắn trong v7:** `ev-1` → `node:vnu_qd_3626_2022:attached_regulation:article_44:clause_1:point_b`.

### pilot-256 — Có phát biểu sai/áp dụng sai

**Câu hỏi:** Em khóa 2021, kỳ trước em vắng thi cuối kỳ do ốm có nộp minh chứng và được nhận điểm I. Kỳ này em phải làm gì để hoàn thiện điểm và nếu không làm thì sao?

**Review:** đáp án `WRONG`; claim/support `REPAIR`; C1 `REPAIR`.

**Đối chiếu:** Quy tắc quá một năm điểm I chuyển F không có trong căn cứ dẫn. I là chưa đủ điểm bộ phận; X là chưa nhận kết quả thi kết thúc. Người vắng thi có lý do chính đáng được thi kỳ phụ/bảo lưu điểm bộ phận theo điều kiện. ev-2 về rút học phần không hỗ trợ kết luận.

**Hướng sửa:** Phân biệt I/X và thi bù. Dùng Điều 35 khoản 9 và Điều 38 khoản 2c, 5–6; mốc trả nợ I là học kỳ kế tiếp, có ngoại lệ đơn vị và có thể học tiếp nếu chưa thuộc diện buộc thôi học. Bỏ mốc một năm→F.

**Nguồn PDF đã kiểm:**

- [5115 canonical](../../data/main_data/canonical/5115_2014_quy_che_dao_tao_dai_hoc.pdf), trang PDF 36, 39, 40: Điều 35 khoản 9; Điều 38 khoản 2c, 5–6.

**Node đang gắn trong v7:** `ev-1` → `node:vnu_qd_5115_2014:attached_regulation:article_35:clause_9`; `ev-2` → `node:vnu_qd_5115_2014:attached_regulation:article_21:clause_2`.

### pilot-257 — Thiếu điều kiện, chưa đủ hoặc mâu thuẫn

**Câu hỏi:** Em khóa QH-2023, vừa học xong năm nhất và đạt GPA 2.4. Điểm tuyển sinh vào trường của em cao hơn điểm trúng tuyển của ngành B cùng năm. Em có được chuyển sang ngành B không?

**Review:** đáp án `PARTIAL`; claim/support `REPAIR`; C1 `REPAIR`.

**Đối chiếu:** Ngưỡng chuyển ngành ≥2,50 có trong Điều 28 khoản 1c, nhưng là điểm trung bình chung các học phần, không phải tùy ý thay bằng GPA tích lũy. Câu hỏi chỉ nói GPA 2,4. ev-1 lại là điều kiện tốt nghiệp Điều 46 khoản 1d.

**Hướng sửa:** Làm rõ GPA là loại nào; nếu chính là trung bình chung các học phần thì chưa đạt ngưỡng. Dùng Điều 28 khoản 1a–f, khoản 2 để giữ các điều kiện năm học/chỉ tiêu/đầu vào/chấp thuận.

**Nguồn PDF đã kiểm:**

- [3626 canonical](../../data/main_data/canonical/3626_2022_quy_che_dao_tao_dai_hoc_ban_scan.pdf), trang PDF 29, 49: Điều 28 khoản 1–2; Điều 46 khoản 1d.

**Node đang gắn trong v7:** `ev-1` → `node:vnu_qd_3626_2022:attached_regulation:article_46:clause_1:point_d`.

### pilot-258 — Thiếu điều kiện, chưa đủ hoặc mâu thuẫn

**Câu hỏi:** Em là sinh viên khóa 2019, em muốn xin nghỉ học tạm thời 1 năm để giải quyết việc gia đình. Em chưa bị cảnh báo học vụ lần nào và GPA là 1.8. Như vậy em có đủ điều kiện xin bảo lưu không?

**Review:** đáp án `PARTIAL`; claim/support `PASS`; C1 `REPAIR`.

**Đối chiếu:** Điều kiện nghỉ tạm thời vì nhu cầu cá nhân và ngưỡng tích lũy ≥2,00 được dẫn đúng. Kết luận cuối không được với 1,8 đúng, nhưng đáp án mở đầu “có thể ... nếu đã học ít nhất 1 học kỳ” mâu thuẫn với chính kết luận.

**Hướng sửa:** Viết lại một kết luận rõ: chưa đáp ứng ngưỡng điểm; giữ các điều kiện đã học ít nhất một học kỳ và không thuộc diện buộc thôi học. Không cần thay node hiện có.

**Nguồn PDF đã kiểm:**

- [5115 canonical](../../data/main_data/canonical/5115_2014_quy_che_dao_tao_dai_hoc.pdf), trang PDF 34: Điều 33 khoản 3c.

**Node đang gắn trong v7:** `ev-1` → `node:vnu_qd_5115_2014:attached_regulation:article_33:clause_3:point_c`.

### pilot-259 — Chưa thấy lỗi nội dung trọng yếu

**Câu hỏi:** Em khóa 2012, em đã đăng ký học môn A (tiên quyết của môn B) nhưng bị điểm F. Sang kỳ sau em có được đăng ký học môn B không?

**Review:** đáp án `PASS`; claim/support `REPAIR`; C1 `REPAIR`.

**Đối chiếu:** Không được học môn B khi chưa tích lũy môn tiên quyết A là kết luận đúng. Nhưng ev-1 Điều 31 nói về văn bằng thứ hai, không hỗ trợ môn tiên quyết.

**Hướng sửa:** Thay nhóm căn cứ bằng Điều 5 khoản 2d và Điều 46 khoản 2a–b nếu cần chứng minh F là không đạt. Ghi đủ quan hệ môn tiên quyết và trạng thái chưa tích lũy.

**Nguồn PDF đã kiểm:**

- [3079 canonical](../../data/main_data/canonical/3079_2010_quy_che_dao_tao_dai_hoc_trich_tu_phan_I.pdf), trang PDF 5, 45, 46: Điều 5 khoản 2d; Điều 46 khoản 2a–b.

**Node đang gắn trong v7:** `ev-1` → `node:vnu_qd_3079_2010:attached_regulation:article_31`.

### pilot-260 — Chưa thấy lỗi nội dung trọng yếu

**Câu hỏi:** Em vào trường năm 2022. Em đã bị cảnh báo học vụ 2 lần liên tiếp. Kỳ này em tính toán lại thì vẫn tiếp tục bị cảnh báo học vụ lần 3 do kết quả kém. Nhà trường sẽ xử lý như thế nào với em?

**Review:** đáp án `PASS`; claim/support `REPAIR`; C1 `REPAIR`.

**Đối chiếu:** Ba lần cảnh báo liên tiếp vượt giới hạn không quá hai lần của đơn vị, và thuộc trường hợp buộc thôi học. Đáp án đúng nhưng nhóm chỉ có Điều 44 khoản 1, thiếu khoản 2a về hậu quả buộc thôi học.

**Hướng sửa:** Nhóm support phải bao gồm giới hạn tại cuối khoản 1 và hậu quả khoản 2a. Không chỉ dẫn ngưỡng rồi coi đã có bằng chứng cho hậu quả.

**Nguồn PDF đã kiểm:**

- [3626 canonical](../../data/main_data/canonical/3626_2022_quy_che_dao_tao_dai_hoc_ban_scan.pdf), trang PDF 47: Điều 44 khoản 1 đoạn cuối, khoản 2a.

**Node đang gắn trong v7:** `ev-1` → `node:vnu_qd_3626_2022:attached_regulation:article_44:clause_1`.

### pilot-261 — Có phát biểu sai/áp dụng sai

**Câu hỏi:** Em là sinh viên khóa 2023, vừa hoàn thành năm học đầu tiên và tích lũy được 25 tín chỉ. Nhà trường sẽ xếp em vào năm thứ mấy ở năm học tới?

**Review:** đáp án `WRONG`; claim/support `REPAIR`; C1 `REPAIR`.

**Đối chiếu:** Kết luận 25 tín chỉ vẫn ở năm thứ nhất đúng, nhưng lý do năm hai từ 30–60 tín chỉ sai. Nguồn có ngưỡng chuẩn 35–70, chất lượng cao 40–80, tài năng 45–90. Đây là đáp án cuối đúng nhưng reasoning sai.

**Hướng sửa:** Thay con số trong answer/claims; nêu phạm vi chương trình và loại tín chỉ được tính. Gắn TABLE cho bảng ngưỡng; 25 dưới cả ba ngưỡng vào năm hai.

**Nguồn PDF đã kiểm:**

- [3626 canonical](../../data/main_data/canonical/3626_2022_quy_che_dao_tao_dai_hoc_ban_scan.pdf), trang PDF 15, 16: Điều 17 khoản 2.

**Node đang gắn trong v7:** `ev-1` → `node:vnu_qd_3626_2022:attached_regulation:article_17:clause_2`.

### pilot-262 — Thiếu điều kiện, chưa đủ hoặc mâu thuẫn

**Câu hỏi:** Em sinh viên khóa 2014, vừa đạt giải Ba nghiên cứu khoa học sinh viên cấp ĐHQGHN. GPA tích lũy của em đang là 3.12. Giải thưởng này có giúp em tăng điểm trung bình tích lũy không?

**Review:** đáp án `PARTIAL`; claim/support `REPAIR`; C1 `REPAIR`.

**Đối chiếu:** Giải ba cấp ĐHQGHN +0,10 đúng, nhưng điểm thưởng dùng xét học bổng/chuyển tiếp/quyền lợi, không dùng xếp học lực hoặc hạng tốt nghiệp. Có chia đều đồng tác giả và chỉ lấy giải cao nhất. Nhóm chỉ dẫn mức thưởng, bỏ phạm vi và điều kiện.

**Hướng sửa:** Ghi mục đích điều chỉnh điểm và số đồng tác giả. Nếu chỉ một tác giả và dùng xét quyền lợi thì 3,12+0,10=3,22; không sửa GPA tốt nghiệp thành 3,22. Dùng khoản 1, 2a và 3.

**Nguồn PDF đã kiểm:**

- [5115 canonical](../../data/main_data/canonical/5115_2014_quy_che_dao_tao_dai_hoc.pdf), trang PDF 29: Điều 29 khoản 1–3.

**Node đang gắn trong v7:** `ev-1` → `node:vnu_qd_5115_2014:attached_regulation:article_29:clause_2:point_a`.

### pilot-263 — Chưa thấy lỗi nội dung trọng yếu

**Câu hỏi:** Kỳ trước (khóa 2022) em có học môn Hóa đại cương và được điểm C. Nay em muốn đăng ký học lại để cải thiện điểm. Em có được đăng ký học cải thiện không?

**Review:** đáp án `PASS`; claim/support `PASS`; C1 `PASS`.

**Đối chiếu:** Không được đăng ký học cải thiện khi đã đạt C theo quy định này; Điều 21 khoản 5 chỉ cho mức D hoặc D+. Answer, claim và node hỗ trợ phù hợp.

**Hướng sửa:** Giữ nội dung, sửa metadata chung. Đây là câu có tình huống áp dụng quy tắc, không cần thêm phép tính giả.

**Nguồn PDF đã kiểm:**

- [3626 canonical](../../data/main_data/canonical/3626_2022_quy_che_dao_tao_dai_hoc_ban_scan.pdf), trang PDF 20: Điều 21 khoản 5.

**Node đang gắn trong v7:** `ev-1` → `node:vnu_qd_3626_2022:attached_regulation:article_21:clause_5`.

### pilot-264 — Có phát biểu sai/áp dụng sai

**Câu hỏi:** Trong kỳ thi cuối kỳ vừa rồi, bạn em (khóa 2023) bị phát hiện mang điện thoại vào phòng thi dù chưa sử dụng. Môn đó có 3 tín chỉ. Môn đó bạn ấy sẽ bị điểm F hay bị đình chỉ thi?

**Review:** đáp án `WRONG`; claim/support `REPAIR`; C1 `REPAIR`.

**Đối chiếu:** Mang vật dụng không được phép vào phòng thi sau khi bóc đề dẫn đình chỉ thi và điểm 0 cho bài thi. Không tự động suy điểm 0/F cho cả học phần. F cần căn cứ/quyết định tương ứng hoặc tính điểm học phần theo trọng số.

**Hướng sửa:** Bổ sung thời điểm bị phát hiện và quyết định xử lý; tách bài thi khỏi học phần. Dùng Điều 35 khoản 4c, Điều 37 khoản 1 và Điều 41 khoản 2/4 khi thật sự cần kết luận điểm học phần.

**Nguồn PDF đã kiểm:**

- [3626 canonical](../../data/main_data/canonical/3626_2022_quy_che_dao_tao_dai_hoc_ban_scan.pdf), trang PDF 37, 39, 43, 44: Điều 35 khoản 4c; Điều 37 khoản 1; Điều 41 khoản 2, 4.

**Node đang gắn trong v7:** `ev-1` → `node:vnu_qd_3626_2022:attached_regulation:article_35:clause_4:point_c`.

### pilot-265 — Thiếu điều kiện, chưa đủ hoặc mâu thuẫn

**Câu hỏi:** Em trúng tuyển năm 2022 và trước đó đã có bằng Đại học một trường khác. Các học phần đại cương của em có được chuyển đổi và miễn học tại VNU không, hay phải học lại từ đầu?

**Review:** đáp án `PARTIAL`; claim/support `REPAIR`; C1 `REPAIR`.

**Đối chiếu:** Có cơ chế công nhận/chuyển đổi tín chỉ và giới hạn 50% khối lượng tối thiểu chương trình tại Điều 22 khoản 3, nhưng không có ngưỡng ≥C chung như đáp án. ev-2 là cảnh báo số tín chỉ F, không phải giới hạn công nhận. Nếu học văn bằng hai, Điều 25 có tiêu chí riêng ≥D và mức tương đương.

**Hướng sửa:** Làm rõ học văn bằng hai hay công nhận kết quả cho chương trình đang học; dùng Điều 22 khoản 1–3 hoặc Điều 25 khoản 1–3 tương ứng. Không trộn hai chế độ hay tự thêm ngưỡng C.

**Nguồn PDF đã kiểm:**

- [3626 canonical](../../data/main_data/canonical/3626_2022_quy_che_dao_tao_dai_hoc_ban_scan.pdf), trang PDF 21, 24, 47: Điều 22 khoản 1–3; Điều 25 khoản 1–3; Điều 44 khoản 1c.

**Node đang gắn trong v7:** `ev-1` → `node:vnu_qd_3626_2022:attached_regulation:article_22`; `ev-2` → `node:vnu_qd_3626_2022:attached_regulation:article_44:clause_1:point_c`.

### pilot-266 — Thiếu điều kiện, chưa đủ hoặc mâu thuẫn

**Câu hỏi:** Em khóa 2011, trong chương trình học của em có yêu cầu 6 tín chỉ tự chọn tự do. Em có thể đăng ký các học phần ngoài chương trình đào tạo của ngành mình ở các trường khác trong ĐHQGHN để tính vào số tín chỉ này không?

**Review:** đáp án `PARTIAL`; claim/support `REPAIR`; C1 `REPAIR`.

**Đối chiếu:** Có học phần tự chọn tự do và học tại đơn vị khác, nhưng không bảo đảm mọi học phần ngoài chương trình/ngành đều được tính vào sáu tín chỉ chỉ cần không trùng nội dung. ev-1 là học phí, không hỗ trợ chuyển đổi/ghi nhận tín chỉ.

**Hướng sửa:** Nêu cần công nhận phù hợp chương trình và điều kiện học tại đơn vị khác; dùng Điều 5 khoản 2c, Điều 28 khoản 2a/d. Không hứa “bất cứ đơn vị/học phần” sẽ được tính.

**Nguồn PDF đã kiểm:**

- [3079 canonical](../../data/main_data/canonical/3079_2010_quy_che_dao_tao_dai_hoc_trich_tu_phan_I.pdf), trang PDF 5, 8, 26, 27: Điều 5 khoản 2c; Điều 8 khoản 1b; Điều 28 khoản 2a, d.

**Node đang gắn trong v7:** `ev-1` → `node:vnu_qd_3079_2010:attached_regulation:article_8:clause_1:point_b`.

### pilot-267 — Chưa thấy lỗi nội dung trọng yếu

**Câu hỏi:** Em khóa QH-2015, hiện đang học năm cuối. Điểm trung bình chung tích lũy của em là 2.2. Vậy em có được đăng ký làm khóa luận tốt nghiệp không?

**Review:** đáp án `PASS`; claim/support `REPAIR`; C1 `REPAIR`.

**Đối chiếu:** Không có GPA 2,2 đủ để kết luận được làm khóa luận; đơn vị quy định điều kiện. Đáp án nêu đúng giới hạn, nhưng ev-1 khoản 8c chỉ nói học phần thay thế, không phải thẩm quyền đặt điều kiện.

**Hướng sửa:** Dùng Điều 20 khoản 8a; nếu muốn quyết định trường hợp cá nhân, cần điều kiện của đơn vị. Có thể giữ kiểu trả lời có giới hạn hoặc đổi CLARIFICATION tùy mục đích câu.

**Nguồn PDF đã kiểm:**

- [5115 canonical](../../data/main_data/canonical/5115_2014_quy_che_dao_tao_dai_hoc.pdf), trang PDF 20, 21: Điều 20 khoản 8a, c.

**Node đang gắn trong v7:** `ev-1` → `node:vnu_qd_5115_2014:attached_regulation:article_20:clause_8:point_c`.

### pilot-268 — Chưa thấy lỗi nội dung trọng yếu

**Câu hỏi:** Em khóa 2018 đang học bằng kép. Thời gian tối đa để em hoàn thành cả bằng thứ 1 và bằng thứ 2 là bao lâu? Có được cộng thời gian của 2 bằng lại không?

**Review:** đáp án `PASS`; claim/support `REPAIR`; C1 `REPAIR`.

**Đối chiếu:** Thời gian tối đa học đồng thời hai chương trình theo chương trình thứ nhất, không cộng hai thời gian; kết luận đúng. ev-1 Điều 16 khoản 1c nói thiết kế đào tạo văn bằng thứ hai, khác học đồng thời.

**Hướng sửa:** Dùng Điều 24 khoản 6 và Điều 16 khoản 1đ nếu cần tính thời gian cụ thể; chưa biết loại/độ dài chương trình thứ nhất thì không tự đưa một số năm.

**Nguồn PDF đã kiểm:**

- [5115 canonical](../../data/main_data/canonical/5115_2014_quy_che_dao_tao_dai_hoc.pdf), trang PDF 15, 25: Điều 16 khoản 1đ; Điều 24 khoản 6.

**Node đang gắn trong v7:** `ev-1` → `node:vnu_qd_5115_2014:attached_regulation:article_16:clause_1:point_c`.

### pilot-269 — Có phát biểu sai/áp dụng sai

**Câu hỏi:** Chào thầy cô, em là sinh viên khóa 2022. Hiện đang trong tuần học thứ 2 của học kỳ, em phát hiện môn A trùng lịch làm thêm nên không theo được. Em có thể hủy đăng ký học phần này không, hay bắt buộc phải xin rút học phần (có lưu trong bảng điểm)?

**Review:** đáp án `WRONG`; claim/support `REPAIR`; C1 `REPAIR`.

**Đối chiếu:** Điều 21 khoản 3c nói đăng ký bổ sung/đổi lớp, không thiết lập quyền hủy đăng ký xóa lịch sử không dấu vết như answer. Quy trình rút ở Điều 23 có hạn, chấp thuận, hoàn phí và thông báo giảng viên.

**Hướng sửa:** Bỏ khẳng định “hủy/xóa khỏi lịch sử”. Dùng Điều 23 khoản 2–3, phân biệt kỳ chính/kỳ phụ và xét các điều kiện thực tế; không tạo thêm hai chế độ xử lý không có căn cứ.

**Nguồn PDF đã kiểm:**

- [3626 canonical](../../data/main_data/canonical/3626_2022_quy_che_dao_tao_dai_hoc_ban_scan.pdf), trang PDF 19, 22: Điều 21 khoản 3c; Điều 23 khoản 2–3.

**Node đang gắn trong v7:** `ev-1` → `node:vnu_qd_3626_2022:attached_regulation:article_21:clause_3:point_c`.

### pilot-270 — Chưa đủ căn cứ để khẳng định đáp án

**Câu hỏi:** Kỳ thi cuối kỳ môn Kinh tế vi mô (em khóa 2016), em đến phòng thi trễ 20 phút do kẹt xe. Cán bộ coi thi không cho vào. Vậy em có được thi bù không, hay phải học lại?

**Review:** đáp án `UNSUPPORTED`; claim/support `REPAIR`; C1 `REPAIR`.

**Đối chiếu:** Không tìm thấy ngưỡng 15 phút được phép vào thi trong quy định dẫn; ev-1 là chế tài mang vật dụng, không phải đi muộn. Không đủ căn cứ tự khẳng định tắc đường luôn không được xem là lý do chính đáng.

**Hướng sửa:** Nêu cần quy định coi thi/đơn vị và quyết định xác nhận lý do. Điều 35 khoản 5 giao quy trình cho đơn vị; khoản 2/9 xử lý vắng có lý do. Chuyển INSUFFICIENT_EVIDENCE nếu vẫn hỏi ngưỡng phút cụ thể.

**Nguồn PDF đã kiểm:**

- [5115 canonical](../../data/main_data/canonical/5115_2014_quy_che_dao_tao_dai_hoc.pdf), trang PDF 33, 35, 36: Điều 32 khoản 4c; Điều 35 khoản 2, 5, 9.

**Node đang gắn trong v7:** `ev-1` → `node:vnu_qd_5115_2014:attached_regulation:article_32:clause_4:point_c`; `ev-2` → `node:vnu_qd_5115_2014:attached_regulation:article_35:clause_9`.

### pilot-271 — Có phát biểu sai/áp dụng sai

**Câu hỏi:** Em vừa kết thúc học kỳ 1 năm nhất (khóa 2022). Do gia đình có việc buồn, em chểnh mảng nên GPA kỳ 1 chỉ đạt 1.8. Như vậy kỳ 2 em được đăng ký tối đa bao nhiêu tín chỉ?

**Review:** đáp án `WRONG`; claim/support `REPAIR`; C1 `REPAIR`.

**Đối chiếu:** Mức tối đa 14 tín chỉ cho học lực yếu/2022 sai. Điều 23 khoản 1c cho tối đa 18 tín chỉ kỳ chính nếu chưa buộc thôi học. Điều 21 khoản 1 còn có giới hạn 3/2 khối lượng trung bình kế hoạch học kỳ và phạm vi ngoại lệ.

**Hướng sửa:** Sửa 14 thành giới hạn 18 theo điều kiện học lực, đồng thời kiểm cap chung/kế hoạch chương trình; dẫn Điều 45 khoản 2đ nếu cần chứng minh 1,8 là yếu. Không coi 18 luôn là giới hạn duy nhất.

**Nguồn PDF đã kiểm:**

- [3626 canonical](../../data/main_data/canonical/3626_2022_quy_che_dao_tao_dai_hoc_ban_scan.pdf), trang PDF 18, 19, 22, 48: Điều 21 khoản 1; Điều 23 khoản 1c; Điều 45 khoản 2đ.

**Node đang gắn trong v7:** `ev-1` → `node:vnu_qd_3626_2022:attached_regulation:article_45:clause_2:point_dd`; `ev-2` → `node:vnu_qd_3626_2022:attached_regulation:article_21:clause_1`.

### pilot-272 — Chưa đủ căn cứ để khẳng định đáp án

**Câu hỏi:** Em vừa nhận giấy báo trúng tuyển năm 2023 nhưng ngay sau đó em nhận lệnh đi nghĩa vụ quân sự. Em có thể xin bảo lưu kết quả tuyển sinh được không và thời gian bảo lưu tối đa là bao lâu?

**Review:** đáp án `UNSUPPORTED`; claim/support `REPAIR`; C1 `REPAIR`.

**Đối chiếu:** Câu hỏi bảo lưu kết quả trúng tuyển của người mới nhập học khác bảo lưu kết quả học tập/nghỉ tạm thời của sinh viên được điều động vào quân đội. Điều 36 khoản 3a không xác lập bảo lưu trúng tuyển hay giới hạn thời gian như answer. Quote ev-2 cũng không khớp excerpt node Điều 35.

**Hướng sửa:** Dùng câu INSUFFICIENT_EVIDENCE về quy định tuyển sinh cụ thể, hoặc viết câu mới về nghỉ tạm thời của sinh viên đang học. Không sử dụng nghĩa vụ sinh viên để chứng minh bảo lưu tuyển sinh.

**Nguồn PDF đã kiểm:**

- [3626 canonical](../../data/main_data/canonical/3626_2022_quy_che_dao_tao_dai_hoc_ban_scan.pdf), trang PDF 9, 37, 38: Điều 9; Điều 35; Điều 36 khoản 3a.

**Node đang gắn trong v7:** `ev-1` → `node:vnu_qd_3626_2022:attached_regulation:article_36:clause_3:point_a`; `ev-2` → `node:vnu_qd_3626_2022:attached_regulation:article_35`.

### pilot-273 — Thiếu điều kiện, chưa đủ hoặc mâu thuẫn

**Câu hỏi:** Bạn em khóa 2012, đã hoàn thành đủ số tín chỉ và có điểm bảo vệ khóa luận nhưng chưa có chứng chỉ giáo dục quốc phòng. Vậy bạn ấy có được cấp bằng tốt nghiệp tạm thời để đi xin việc không?

**Review:** đáp án `PARTIAL`; claim/support `REPAIR`; C1 `REPAIR`.

**Đối chiếu:** Nguồn 2010 yêu cầu được đánh giá đạt GDQP-AN; không thể đồng nhất thiếu bản chứng chỉ với chưa đạt, và phải xét diện miễn. Điều 30 khoản 1a là miễn học, không phải điều kiện xét tốt nghiệp. Nguồn có chứng nhận các học phần đã học cho người chưa tốt nghiệp.

**Hướng sửa:** Làm rõ đã đạt/được miễn hay chỉ chưa nhận giấy. Dùng Điều 51 khoản 1g, 3 (cùng Điều 30 khi xét miễn). Không khẳng định mọi trường hợp thiếu chứng chỉ đều không được xét.

**Nguồn PDF đã kiểm:**

- [3079 canonical](../../data/main_data/canonical/3079_2010_quy_che_dao_tao_dai_hoc_trich_tu_phan_I.pdf), trang PDF 29, 49, 50: Điều 30 khoản 1a; Điều 51 khoản 1g, 3.

**Node đang gắn trong v7:** `ev-1` → `node:vnu_qd_3079_2010:attached_regulation:article_30:clause_1:point_a`.

### pilot-274 — Có phát biểu sai/áp dụng sai

**Câu hỏi:** Em học khóa 2022, em đang học năm thứ 2 chương trình thứ nhất. Em có thể đăng ký học chương trình thứ hai để lấy bằng kép không, hay phải học xong mới được đăng ký văn bằng 2?

**Review:** đáp án `WRONG`; claim/support `REPAIR`; C1 `REPAIR`.

**Đối chiếu:** Có thể học đồng thời mà chưa tốt nghiệp chương trình thứ nhất là đúng. Nhưng điều kiện ≥2,50 độc nhất sai: Điều 26 có nhánh ≥2,50 + ngưỡng chất lượng đầu vào OR ≥2,00 + điều kiện trúng tuyển; dùng điểm trung bình chung các học phần. ev-1 Điều 43 khoản 2 chỉ là công thức điểm.

**Hướng sửa:** Dùng Điều 26 khoản 1b/c và các điều kiện liên quan; giữ đầy đủ OR/AND. Phân biệt học đồng thời với văn bằng hai dành cho người đã tốt nghiệp.

**Nguồn PDF đã kiểm:**

- [3626 canonical](../../data/main_data/canonical/3626_2022_quy_che_dao_tao_dai_hoc_ban_scan.pdf), trang PDF 24, 25, 46: Điều 26 khoản 1; Điều 43 khoản 2.

**Node đang gắn trong v7:** `ev-1` → `node:vnu_qd_3626_2022:attached_regulation:article_43:clause_2`.

### pilot-275 — Có phát biểu sai/áp dụng sai

**Câu hỏi:** Em khóa QH-2015, môn Xã hội học điểm thi cuối kỳ của em bị 3 (điểm tổng kết môn là D). Em muốn đăng ký thi lại ở kỳ thi phụ của học kỳ này để cải thiện lên điểm C có được không?

**Review:** đáp án `WRONG`; claim/support `REPAIR`; C1 `REPAIR`.

**Đối chiếu:** Không được dùng kỳ phụ để nâng điểm D sau khi đã thi chính là kết luận đúng, nhưng answer/claim nói kỳ phụ dành cả cho học phần không đạt là sai. Điều 35 khoản 2 chỉ dành cho người chưa thi kỳ chính vì lý do chính đáng, xác nhận/chấp thuận.

**Hướng sửa:** Sửa tập đối tượng kỳ phụ; dẫn Điều 35 khoản 2. Nếu giải thích cách cải thiện D thì thêm Điều 20 khoản 5 về học lại D/D+; không coi thi phụ là thi lại cho mọi người trượt.

**Nguồn PDF đã kiểm:**

- [5115 canonical](../../data/main_data/canonical/5115_2014_quy_che_dao_tao_dai_hoc.pdf), trang PDF 20, 35, 36: Điều 20 khoản 5; Điều 35 khoản 2.

**Node đang gắn trong v7:** `ev-1` → `node:vnu_qd_5115_2014:attached_regulation:article_35:clause_2`.

### pilot-276 — Thiếu điều kiện, chưa đủ hoặc mâu thuẫn

**Câu hỏi:** Em K67 (vào năm 2022). Em vừa thi được IELTS 6.5. Với bằng này em có được miễn các môn tiếng Anh cơ sở trong chương trình không?

**Review:** đáp án `PARTIAL`; claim/support `REPAIR`; C1 `REPAIR`.

**Đối chiếu:** Có thể đề nghị xem xét công nhận, nhưng ba quy chế không cung cấp đủ căn cứ kết luận IELTS 6,5 được miễn học tiếng Anh của đơn vị cụ thể. ev-1 Điều 39 khoản 1 về bảo vệ khóa luận, không phải miễn ngoại ngữ.

**Hướng sửa:** Chỉ nêu cơ chế công nhận chung Điều 22 và yêu cầu quy định quy đổi/hiệu lực chứng chỉ của đơn vị. Chuẩn đầu ra Điều 13 không tự động là miễn học phần. Nếu yêu cầu kết quả miễn cụ thể thì dùng INSUFFICIENT_EVIDENCE.

**Nguồn PDF đã kiểm:**

- [3626 canonical](../../data/main_data/canonical/3626_2022_quy_che_dao_tao_dai_hoc_ban_scan.pdf), trang PDF 11, 12, 21, 41: Điều 13 khoản 3; Điều 22; Điều 39 khoản 1.

**Node đang gắn trong v7:** `ev-1` → `node:vnu_qd_3626_2022:attached_regulation:article_39:clause_1`.

### pilot-277 — Thiếu điều kiện, chưa đủ hoặc mâu thuẫn

**Câu hỏi:** Em khóa 2018 (cử nhân 4 năm). Tính đến hết học kỳ 2 năm học 2023-2024 (tức là 6 năm học) em vẫn còn nợ 3 môn. Trường có cho em thêm 1 kỳ nữa để hoàn thành không?

**Review:** đáp án `PARTIAL`; claim/support `REPAIR`; C1 `REPAIR`.

**Đối chiếu:** Bốn năm + bốn học kỳ chính ra sáu năm trong chế độ 2014, nhưng đáp án từ đó kết luận không được học tiếp mà chưa kiểm thời gian nghỉ không cộng và loại ba môn nợ. Chỉ buộc thôi học khi vượt thời hạn. requiredClaim-1 còn ghi “không quá hai lần”, khác quy tắc nguồn và khác cả referenceAnswer. Điều 44 khoản 10 có ngoại lệ hoàn thành GDQP/GDTC/kỹ năng trong năm năm sau.

**Hướng sửa:** Xác định thời gian được tính, ba môn còn nợ là loại nào và đã vượt hay mới chạm hạn. Dùng Điều 16 khoản 1d, Điều 33 khoản 3a/b, Điều 41 khoản 2b, Điều 44 khoản 10; sửa claim hai lần và không mô tả 1,5 lần là công thức chung mọi độ dài chương trình.

**Nguồn PDF đã kiểm:**

- [5115 canonical](../../data/main_data/canonical/5115_2014_quy_che_dao_tao_dai_hoc.pdf), trang PDF 15, 33, 34, 43, 46: Điều 16 khoản 1d; Điều 33 khoản 3a–b; Điều 41 khoản 2b; Điều 44 khoản 10.

**Node đang gắn trong v7:** `ev-1` → `node:vnu_qd_5115_2014:attached_regulation:article_16:clause_1:point_d`; `ev-2` → `node:vnu_qd_5115_2014:attached_regulation:article_44:clause_10`.

### pilot-278 — Thiếu điều kiện, chưa đủ hoặc mâu thuẫn

**Câu hỏi:** Em khóa 2023, do chểnh mảng nên bị rớt 2 môn. Kỳ này em phải học lại. Trường có tính thêm học phí cho các môn học lại này không?

**Review:** đáp án `PARTIAL`; claim/support `REPAIR`; C1 `REPAIR`.

**Đối chiếu:** Nguồn có hệ số học phí học lại h2, nên quy tắc trả phí nói chung đúng. Tuy nhiên answer/claim khẳng định vô điều kiện, bỏ diện miễn/giảm trong chính quote; claim còn viết khóa 2022 trong khi question là 2023.

**Hướng sửa:** Nêu học phí theo mức/hệ số đơn vị và chế độ miễn/giảm; không suy mức tăng hoặc mọi sinh viên đều trả đủ. Sửa cohort trong claim. Đổi nhãn sourceScope vì chỉ một đoạn được dùng.

**Nguồn PDF đã kiểm:**

- [3626 canonical](../../data/main_data/canonical/3626_2022_quy_che_dao_tao_dai_hoc_ban_scan.pdf), trang PDF 7, 8: Điều 8 khoản 1b.

**Node đang gắn trong v7:** `ev-1` → `node:vnu_qd_3626_2022:attached_regulation:article_8:clause_1:point_b`.

### pilot-279 — Thiếu điều kiện, chưa đủ hoặc mâu thuẫn

**Câu hỏi:** Môn triết học kỳ này (khóa 2022) em thi được 8.4 điểm (hệ 10). Vậy sang hệ 4, điểm môn này của em là bao nhiêu?

**Review:** đáp án `PARTIAL`; claim/support `REPAIR`; C1 `REPAIR`.

**Đối chiếu:** 8,4 là B+ rồi 3,5 nếu là điểm học phần đã tổng hợp/làm tròn. Question chỉ nói “thi được 8.4” có thể là điểm thi cuối kỳ, chưa đủ cho điểm học phần. ev-1 chỉ có bảng điểm chữ, thiếu Điều 43 bảng quy đổi bốn điểm.

**Hướng sửa:** Làm rõ hoặc đổi thành điểm tổng kết học phần 8,4; nhóm allOf cần Điều 41 khoản 2a và Điều 43 khoản 1. Nếu là điểm thi riêng thì cần các thành phần/trọng số Điều 37.

**Nguồn PDF đã kiểm:**

- [3626 canonical](../../data/main_data/canonical/3626_2022_quy_che_dao_tao_dai_hoc_ban_scan.pdf), trang PDF 39, 43, 44, 45, 46: Điều 37 khoản 1; Điều 41 khoản 2a; Điều 43 khoản 1.

**Node đang gắn trong v7:** `ev-1` → `node:vnu_qd_3626_2022:attached_regulation:article_41:clause_2:point_a`.

### pilot-280 — Chưa đủ căn cứ để khẳng định đáp án

**Câu hỏi:** Em là sinh viên K62 (khóa 2017). Môn Cơ sở dữ liệu là môn em bị rớt năm 2, nhưng hiện nay trường đã thay đổi chương trình và bỏ môn này. Vậy em phải làm sao để trả nợ môn?

**Review:** đáp án `UNSUPPORTED`; claim/support `REPAIR`; C1 `REPAIR`.

**Đối chiếu:** Không đủ căn cứ cho quy tắc tự động học môn tương đương khi môn bị bỏ khỏi chương trình. ev-1 Điều 20 khoản 8c chỉ là thay khóa luận, không phải mọi học phần đã bị loại. Quy định cập nhật khi quay lại sau nghỉ không áp dụng cho mọi tình huống.

**Hướng sửa:** Cần quyết định chuyển tiếp/chương trình và danh mục môn thay thế của đơn vị; trả lời có giới hạn hoặc INSUFFICIENT_EVIDENCE. Rà Điều 14, Điều 19 khoản 1c, Điều 20 khoản 4/6 thay vì suy từ thay khóa luận.

**Nguồn PDF đã kiểm:**

- [5115 canonical](../../data/main_data/canonical/5115_2014_quy_che_dao_tao_dai_hoc.pdf), trang PDF 14, 17, 19, 20, 21: Điều 14; Điều 19 khoản 1c; Điều 20 khoản 4, 6, 8c.

**Node đang gắn trong v7:** `ev-1` → `node:vnu_qd_5115_2014:attached_regulation:article_20:clause_8:point_c`.

### pilot-281 — Có phát biểu sai/áp dụng sai

**Câu hỏi:** Em khóa 2013, GPA toàn khóa của em đạt loại giỏi. Tuy nhiên, em có bị kỷ luật khiển trách 1 lần và thi rớt phải thi lại 10 tín chỉ (tổng số tín chỉ của khóa học là 130). Em có bị hạ mức xếp hạng tốt nghiệp không?

**Review:** đáp án `WRONG`; claim/support `REPAIR`; C1 `REPAIR`.

**Đối chiếu:** Quy tắc học lại >5% làm hạ hạng được nhập từ 2022 vào khóa 2013. Điều 52 khoản 4/2010 chỉ quy định kỷ luật từ cảnh cáo trở lên. Với các dữ kiện nêu (khiển trách, 10/130 tín chỉ) không có căn cứ hạ giỏi xuống khá vì tỷ lệ học lại.

**Hướng sửa:** Bỏ nhánh 5% khỏi answer/claims năm 2010; dẫn Điều 52 khoản 4. ev-2 Điều 12 khoản 2e về chương trình ngành kép không hỗ trợ hạ hạng. Giữ bài toán phản biệt quy chế nếu tạo biến thể 2022 phải thành case/version riêng.

**Nguồn PDF đã kiểm:**

- [3079 canonical](../../data/main_data/canonical/3079_2010_quy_che_dao_tao_dai_hoc_trich_tu_phan_I.pdf), trang PDF 50: Điều 52 khoản 4.
- [3626 canonical](../../data/main_data/canonical/3626_2022_quy_che_dao_tao_dai_hoc_ban_scan.pdf), trang PDF 50: Điều 47 khoản 7 — đối chiếu phát hiện nhầm năm, không dùng cho khóa 2013.

**Node đang gắn trong v7:** `ev-1` → `node:vnu_qd_3079_2010:attached_regulation:article_52:clause_4`; `ev-2` → `node:vnu_qd_3079_2010:attached_regulation:article_12:clause_2:point_e`.

### pilot-282 — Có phát biểu sai/áp dụng sai

**Câu hỏi:** Mình nhập học năm 2021, học tại một trường đại học ngoài VNU, nay muốn chuyển đến học tại một trường thuộc VNU. Thủ tục xét công nhận tín chỉ cũ của mình diễn ra khi nào và giới hạn khối lượng tín chỉ được bảo lưu là bao nhiêu?

**Review:** đáp án `WRONG`; claim/support `REPAIR`; C1 `REPAIR`.

**Đối chiếu:** Điều 20 khoản 6 và Điều 26 khoản 4/2014 nói công nhận tương đương/chuyển trường, không xác lập chỉ một lần kỳ đầu hoặc cap 50% như answer. Cap 50% thuộc Điều 22/2022. Hai node phí/thiết kế văn bằng hai không hỗ trợ claim.

**Hướng sửa:** Bỏ khẳng định một lần/50% cho cohort 2021; dùng Điều 20 khoản 6, Điều 26 khoản 4 theo đúng tình huống và quyết định công nhận trước kế hoạch học mới. Không nhập cap 2022.

**Nguồn PDF đã kiểm:**

- [5115 canonical](../../data/main_data/canonical/5115_2014_quy_che_dao_tao_dai_hoc.pdf), trang PDF 20, 27: Điều 20 khoản 6; Điều 26 khoản 4.
- [3626 canonical](../../data/main_data/canonical/3626_2022_quy_che_dao_tao_dai_hoc_ban_scan.pdf), trang PDF 21: Điều 22 khoản 3 — đối chiếu phát hiện nhầm năm.

**Node đang gắn trong v7:** `ev-1` → `node:vnu_qd_5115_2014:attached_regulation:article_8:clause_1:point_b`; `ev-2` → `node:vnu_qd_5115_2014:attached_regulation:article_16:clause_1:point_c`.

### pilot-283 — Có phát biểu sai/áp dụng sai

**Câu hỏi:** Em khóa QH-2023, học kỳ này em đang xếp hạng học lực Khá. Em muốn học vượt chương trình để ra trường sớm. Trong một học kỳ em được đăng ký tối đa bao nhiêu tín chỉ và nếu đăng ký quá khối lượng quy định bình thường thì cần điều kiện gì?

**Review:** đáp án `WRONG`; claim/support `REPAIR`; C1 `REPAIR`.

**Đối chiếu:** Không có mức tối đa cố định 25 tín chỉ cho học lực khá/2022 trong Điều 21 khoản 1. Giới hạn là 3/2 khối lượng trung bình kế hoạch mỗi học kỳ, có loại trừ/phạm vi. Tư vấn của cố vấn không đồng nghĩa quyền duyệt vượt cap.

**Hướng sửa:** Yêu cầu khối lượng trung bình kế hoạch và loại kỳ/chương trình để tính; không giữ con số 25 hay quyền duyệt vượt cap. Dẫn Điều 21 khoản 1, 3a.

**Nguồn PDF đã kiểm:**

- [3626 canonical](../../data/main_data/canonical/3626_2022_quy_che_dao_tao_dai_hoc_ban_scan.pdf), trang PDF 18, 19: Điều 21 khoản 1, 3a.

**Node đang gắn trong v7:** `ev-1` → `node:vnu_qd_3626_2022:attached_regulation:article_21:clause_1`; `ev-2` → `node:vnu_qd_3626_2022:attached_regulation:article_21:clause_3:point_a`.

### pilot-284 — Chưa thấy lỗi nội dung trọng yếu

**Câu hỏi:** Em K66 (khóa 2021). Em có chứng chỉ IELTS được quy đổi thành điểm 10 môn Tiếng Anh 1, 2, 3 và được miễn học. Số tín chỉ ngoại ngữ này có được tính vào tổng số tín chỉ tích lũy không, và điểm của chúng có tính vào GPA không?

**Review:** đáp án `PASS`; claim/support `REPAIR`; C1 `REPAIR`.

**Đối chiếu:** Theo tiền đề đã được công nhận mười tín chỉ ngoại ngữ, được tính khối lượng tích lũy nhưng không vào GPA là đúng trong chế độ 2014. Claim tính tín chỉ lại gắn Điều 40 khoản 2 (công thức GPA), không phải Điều 39 khoản 2 định nghĩa khối lượng tích lũy.

**Hướng sửa:** Đổi support của claim tín chỉ sang Điều 39 khoản 2; giữ Điều 5 khoản 2f/Điều 40 khoản 2 cho không tính GPA. Không đánh đồng việc chấp nhận chứng chỉ với tự động công nhận mười tín chỉ.

**Nguồn PDF đã kiểm:**

- [5115 canonical](../../data/main_data/canonical/5115_2014_quy_che_dao_tao_dai_hoc.pdf), trang PDF 6, 40, 41, 42: Điều 5 khoản 2f; Điều 39 khoản 2; Điều 40 khoản 2.

**Node đang gắn trong v7:** `ev-1` → `node:vnu_qd_5115_2014:attached_regulation:article_40:clause_2`; `ev-2` → `node:vnu_qd_5115_2014:attached_regulation:article_5:clause_2:point_f`.

### pilot-285 — Chưa đủ căn cứ để khẳng định đáp án

**Câu hỏi:** Năm nhất (khóa 2023) em nợ học phí nên bị hủy kết quả đăng ký học phần, em tính sẽ nộp bổ sung muộn vào giữa kỳ. Nếu em nộp muộn sau khi bị hủy thì số tín chỉ đó xử lý ra sao, và em có tiếp tục học không?

**Review:** đáp án `UNSUPPORTED`; claim/support `REPAIR`; C1 `REPAIR`.

**Đối chiếu:** Nghĩa vụ học phí/đủ học phí trước thi không thiết lập các hậu quả hủy đăng ký, cấm phục hồi giữa kỳ, phải chờ kỳ sau hay cấm đăng ký tiếp như answer. Node đăng ký học không phải quy định xử lý nợ phí của đơn vị.

**Hướng sửa:** Nêu cần quyết định hủy/khôi phục và quy định học phí đơn vị. Chỉ khẳng định điều kiện dự thi có trong Điều 38 khoản 1; dùng INSUFFICIENT_EVIDENCE cho hậu quả phục hồi đăng ký.

**Nguồn PDF đã kiểm:**

- [3626 canonical](../../data/main_data/canonical/3626_2022_quy_che_dao_tao_dai_hoc_ban_scan.pdf), trang PDF 7, 8, 19, 20, 39, 40: Điều 8 khoản 1b; Điều 21 khoản 2a, 6; Điều 38 khoản 1.

**Node đang gắn trong v7:** `ev-1` → `node:vnu_qd_3626_2022:attached_regulation:article_21:clause_2:point_a`; `ev-2` → `node:vnu_qd_3626_2022:attached_regulation:article_21:clause_1`.

### pilot-286 — Thiếu điều kiện, chưa đủ hoặc mâu thuẫn

**Câu hỏi:** Chào trường, em vào trường năm 2012, thuộc chương trình Nhiệm vụ chiến lược. Kỳ tới là học kỳ cuối. Để được làm khóa luận tốt nghiệp, em có bắt buộc phải đạt điểm GPA nhất định không và số tín chỉ của khóa luận với chương trình này là bao nhiêu?

**Review:** đáp án `PARTIAL`; claim/support `REPAIR`; C1 `REPAIR`.

**Đối chiếu:** 5–10 tín chỉ và bắt buộc với tài năng/đạt chuẩn quốc tế/chất lượng cao có căn cứ. Nhưng bắt buộc làm khóa luận không suy ra miễn điều kiện GPA do đơn vị đặt. Chưa có căn cứ ngay trong ba PDF để tự ánh xạ tên Nhiệm vụ chiến lược/tiên tiến sang mọi loại chương trình liệt kê.

**Hướng sửa:** Dùng Điều 5 khoản 2e và Điều 28 khoản 8a; hỏi tên/loại chương trình chính thức và điều kiện đơn vị. Bỏ suy luận “bắt buộc nên không xét GPA”. Sửa cohort claim 2010 thành trường hợp khóa 2012, không nhầm với năm quy chế.

**Nguồn PDF đã kiểm:**

- [3079 canonical](../../data/main_data/canonical/3079_2010_quy_che_dao_tao_dai_hoc_trich_tu_phan_I.pdf), trang PDF 5, 6, 7, 28: Điều 5 khoản 2e; Điều 6; Điều 28 khoản 8a.

**Node đang gắn trong v7:** `ev-1` → `node:vnu_qd_3079_2010:attached_regulation:article_5:clause_2:point_e`; `ev-2` → `node:vnu_qd_3079_2010:attached_regulation:article_5:clause_2:point_e`.

### pilot-287 — Có phát biểu sai/áp dụng sai

**Câu hỏi:** Em khóa 2019, em thi rớt môn Vi mô điểm F, kỳ sau em học lại điểm C. Kỳ sau nữa em học cải thiện môn đó được điểm A. Vậy trong bảng điểm tích lũy của em môn này sẽ tính như thế nào?

**Review:** đáp án `WRONG`; claim/support `REPAIR`; C1 `REPAIR`.

**Đối chiếu:** Điểm cao nhất trong mọi lần không phải quy tắc 2014: học cải thiện chỉ cho D/D+, điểm cũ bị hủy khi được chấp nhận đăng ký và thay bằng điểm học lại. Tiền đề C→A học cải thiện không phù hợp quy tắc này. Lưu trữ bài thi không đồng nghĩa bảng điểm phải hiện mọi lần.

**Hướng sửa:** Sửa tiền đề/đáp án theo Điều 20 khoản 5; không dùng Điều 40 khoản 2 công thức để suy max. Điều 35 khoản 8 không hỗ trợ lịch sử bảng điểm mọi lần.

**Nguồn PDF đã kiểm:**

- [5115 canonical](../../data/main_data/canonical/5115_2014_quy_che_dao_tao_dai_hoc.pdf), trang PDF 20, 36, 41, 42: Điều 20 khoản 5; Điều 35 khoản 8; Điều 40 khoản 2.

**Node đang gắn trong v7:** `ev-1` → `node:vnu_qd_5115_2014:attached_regulation:article_40:clause_2`; `ev-2` → `node:vnu_qd_5115_2014:attached_regulation:article_35:clause_8`.

### pilot-288 — Chưa thấy lỗi nội dung trọng yếu

**Câu hỏi:** Môn Tin học cơ sở em đang học (em khóa 2023), giảng viên thông báo chỉ có 2 cột điểm: Điểm đánh giá thường xuyên (50%) và điểm thi cuối kỳ (50%). Vậy việc phân bổ điểm như thế có đúng quy chế không?

**Review:** đáp án `PASS`; claim/support `PASS`; C1 `PASS`.

**Đối chiếu:** Thi kết thúc 50% không đạt yêu cầu trọng số không dưới 60% của Điều 37 khoản 1/2022. Answer/claims được hỗ trợ bởi đúng node; hai evidence IDs trỏ cùng một đoạn không tạo thành hai nguồn độc lập.

**Hướng sửa:** Giữ nội dung; gộp evidence trùng và sửa sourceScope thành SINGLE_PASSAGE cùng metadata. Không gắn MULTI_PASSAGE chỉ vì có hai evidence IDs.

**Nguồn PDF đã kiểm:**

- [3626 canonical](../../data/main_data/canonical/3626_2022_quy_che_dao_tao_dai_hoc_ban_scan.pdf), trang PDF 39: Điều 37 khoản 1.

**Node đang gắn trong v7:** `ev-1` → `node:vnu_qd_3626_2022:attached_regulation:article_37:clause_1`; `ev-2` → `node:vnu_qd_3626_2022:attached_regulation:article_37:clause_1`.

### pilot-289 — Có phát biểu sai/áp dụng sai

**Câu hỏi:** Em khóa 2011, kỳ thi vừa rồi em có hành vi nhờ người thi hộ. Em chưa bị lập biên bản ngay tại phòng thi nhưng sau đó bị phát hiện. Em sẽ chịu mức kỷ luật nào và điểm thi bị xử lý sao?

**Review:** đáp án `WRONG`; claim/support `REPAIR`; C1 `REPAIR`.

**Đối chiếu:** Điều 40 khoản 10d/2010 quy định lần thứ nhất đình chỉ học tập một năm, lần thứ hai buộc thôi học, không phải tùy mức độ chọn hai hậu quả. ev-2 về vắng thi không lý do không chứng minh điểm 0 học phần trong thi hộ.

**Hướng sửa:** Thêm số lần vi phạm vào question/answer; giữ Điều 40 khoản 10d. Chỉ kết luận F khi có quyết định F theo Điều 46 khoản 4; không dùng điều khoản vắng thi thay cho chế tài thi hộ.

**Nguồn PDF đã kiểm:**

- [3079 canonical](../../data/main_data/canonical/3079_2010_quy_che_dao_tao_dai_hoc_trich_tu_phan_I.pdf), trang PDF 39, 44, 46, 48: Điều 40 khoản 10d; Điều 43 khoản 9; Điều 46 khoản 4; Điều 49 khoản 3d.

**Node đang gắn trong v7:** `ev-1` → `node:vnu_qd_3079_2010:attached_regulation:article_40:clause_10:point_d`; `ev-2` → `node:vnu_qd_3079_2010:attached_regulation:article_43:clause_9`.

### pilot-290 — Có phát biểu sai/áp dụng sai

**Câu hỏi:** Em K67 (khóa 2022). Em đang học bằng kép nhưng kỳ vừa rồi em bị điểm trung bình chung học kỳ của chương trình thứ hai là 1.8 và rơi vào diện cảnh báo học vụ của chương trình 2. Em có bị dừng học bằng thứ 2 không, hay em vẫn được học tiếp để gỡ điểm?

**Review:** đáp án `WRONG`; claim/support `REPAIR`; C1 `REPAIR`.

**Đối chiếu:** Điều 26 khoản 6/2022 dùng điểm tích lũy/chế độ cảnh báo của chương trình thứ nhất làm điều kiện dừng chương trình thứ hai. Không viết yếu/cảnh báo ở bất kỳ chương trình nào như gold. Quy tắc “một trong hai” xuất hiện ở 2014 nhưng không dùng thay cho 2022.

**Hướng sửa:** Hỏi tình trạng chương trình thứ nhất và cảnh báo đó thuộc chương trình nào. Không suy tự động dừng chỉ từ GPA chương trình thứ hai 1,8; sửa claim và support đúng Điều 26 khoản 6.

**Nguồn PDF đã kiểm:**

- [3626 canonical](../../data/main_data/canonical/3626_2022_quy_che_dao_tao_dai_hoc_ban_scan.pdf), trang PDF 25: Điều 26 khoản 6.
- [5115 canonical](../../data/main_data/canonical/5115_2014_quy_che_dao_tao_dai_hoc.pdf), trang PDF 25: Điều 24 khoản 5 — đối chiếu nhầm chế độ.

**Node đang gắn trong v7:** `ev-1` → `node:vnu_qd_3626_2022:attached_regulation:article_26:clause_6`.

### pilot-291 — Chưa đủ căn cứ để khẳng định đáp án

**Câu hỏi:** Chào các anh chị phòng Đào tạo, điểm rèn luyện của em kỳ này được loại khá thì em có đủ điều kiện để xét học bổng khuyến khích học tập không ạ (em sinh viên khóa 2022)?

**Review:** đáp án `UNSUPPORTED`; claim/support `REPAIR`; C1 `REPAIR`.

**Đối chiếu:** Node Điều 24 khoản 1b/2022 là miễn GDQP, không phải học bổng. Quy định quyền lợi/GPA dùng xét học bổng không cung cấp ngưỡng rèn luyện Khá bắt buộc cho trường hợp nêu.

**Hướng sửa:** Cần quy định học bổng khuyến khích học tập của đơn vị/nguồn khác được phê duyệt. Trong corpus đã khóa nên đổi INSUFFICIENT_EVIDENCE, không gán căn cứ miễn GDQP cho ngưỡng rèn luyện.

**Nguồn PDF đã kiểm:**

- [3626 canonical](../../data/main_data/canonical/3626_2022_quy_che_dao_tao_dai_hoc_ban_scan.pdf), trang PDF 22, 37, 38, 46: Điều 24 khoản 1b; Điều 36 khoản 1, 4c; Điều 43 khoản 2.

**Node đang gắn trong v7:** `ev-1` → `node:vnu_qd_3626_2022:attached_regulation:article_24:clause_1:point_b`.

### pilot-292 — Có phát biểu sai/áp dụng sai

**Câu hỏi:** Khóa 2011, trường có quy định số tín chỉ tối thiểu sinh viên phải đăng ký học trong mỗi học kỳ. Vậy kỳ cuối của khóa học, em có bắt buộc phải đăng ký đủ tối thiểu 14 tín chỉ không?

**Review:** đáp án `WRONG`; claim/support `REPAIR`; C1 `REPAIR`.

**Đối chiếu:** Quy chế 2010 không cho ngoại lệ tự động học kỳ cuối trong mức tối thiểu 14 tín chỉ như answer. Điều 28 khoản 1a cho cơ chế xin ít hơn cần chấp thuận đơn vị. Ngoại lệ kỳ cuối được ghi ở 2014, không tự chuyển sang khóa 2011.

**Hướng sửa:** Dùng Điều 28 khoản 1a/2010, nêu cơ chế chấp thuận thay vì miễn tự động. ev-1 Điều 25 khoản 4a về thời khóa biểu không hỗ trợ.

**Nguồn PDF đã kiểm:**

- [3079 canonical](../../data/main_data/canonical/3079_2010_quy_che_dao_tao_dai_hoc_trich_tu_phan_I.pdf), trang PDF 25, 26: Điều 25 khoản 4a; Điều 28 khoản 1a.
- [5115 canonical](../../data/main_data/canonical/5115_2014_quy_che_dao_tao_dai_hoc.pdf), trang PDF 18: Điều 20 khoản 1a — đối chiếu nhầm năm.

**Node đang gắn trong v7:** `ev-1` → `node:vnu_qd_3079_2010:attached_regulation:article_25:clause_4:point_a`.

### pilot-293 — Chưa đủ căn cứ để khẳng định đáp án

**Câu hỏi:** Em khóa QH-2018. Em nghe nói nếu điểm rèn luyện bị xếp loại Yếu liên tiếp nhiều kỳ thì sẽ bị buộc thôi học. Chính xác là bị Yếu mấy học kỳ liên tiếp thì em sẽ bị buộc thôi học ạ?

**Review:** đáp án `UNSUPPORTED`; claim/support `REPAIR`; C1 `REPAIR`.

**Đối chiếu:** Điều 41/2014 là xử lý học vụ theo kết quả học tập, không phải điểm rèn luyện. Không đủ căn cứ cho kết luận rèn luyện yếu hai học kỳ thì bị buộc thôi học. Claim đồng nhất học vụ và rèn luyện.

**Hướng sửa:** Rà quy định công tác sinh viên/đánh giá rèn luyện của đơn vị; đổi INSUFFICIENT_EVIDENCE hoặc viết câu mới về cảnh báo học vụ có đủ dữ kiện. Không dùng ngưỡng GPA cho rèn luyện.

**Nguồn PDF đã kiểm:**

- [5115 canonical](../../data/main_data/canonical/5115_2014_quy_che_dao_tao_dai_hoc.pdf), trang PDF 32, 33, 42, 43: Điều 32; Điều 41 khoản 1–2.

**Node đang gắn trong v7:** `ev-1` → `node:vnu_qd_5115_2014:attached_regulation:article_41:clause_1`.

### pilot-294 — Chưa đủ căn cứ để khẳng định đáp án

**Câu hỏi:** Em nhập học năm 2022. Hôm qua nhà em có tang nên em không thể tham gia thi kết thúc môn. Em muốn xin điểm I để thi đợt sau, vậy em có thời hạn bao lâu để nộp đơn xin phép và minh chứng cho trường?

**Review:** đáp án `UNSUPPORTED`; claim/support `REPAIR`; C1 `REPAIR`.

**Đối chiếu:** Không tìm thấy hạn nộp đơn năm ngày làm việc trong các quy định vắng thi/I. ev-1 Điều 38 khoản 6 là công bố điểm (15 ngày), không phải hạn xin thi bù. Cần sự chấp thuận lý do; I và X cũng phải phân biệt.

**Hướng sửa:** Bỏ hạn năm ngày tự sinh; dùng Điều 38 khoản 8/Điều 41 khoản 5 để nêu phạm vi bảo lưu/trả nợ, cần quy trình đơn vị nếu hỏi deadline. Có thể chuyển INSUFFICIENT_EVIDENCE cho thời hạn cụ thể.

**Nguồn PDF đã kiểm:**

- [3626 canonical](../../data/main_data/canonical/3626_2022_quy_che_dao_tao_dai_hoc_ban_scan.pdf), trang PDF 40, 41, 44, 45: Điều 38 khoản 6, 8; Điều 41 khoản 2c, 5.

**Node đang gắn trong v7:** `ev-1` → `node:vnu_qd_3626_2022:attached_regulation:article_38:clause_6`.

### pilot-295 — Chưa thấy lỗi nội dung trọng yếu

**Câu hỏi:** Em là K68 (khóa 2023), kỳ này điểm trung bình chung học kỳ của em là 2.30. Cho em hỏi GPA này thì xếp hạng học lực gì?

**Review:** đáp án `PASS`; claim/support `PASS`; C1 `PASS`.

**Đối chiếu:** GPA học kỳ 2,30 thuộc Trung bình (2,00–2,49) theo Điều 45 khoản 2d/2022; không nhầm với hạng tốt nghiệp.

**Hướng sửa:** Giữ nội dung; sửa metadata chung và sourceForms để phản ánh bảng khoảng điểm thực tế.

**Nguồn PDF đã kiểm:**

- [3626 canonical](../../data/main_data/canonical/3626_2022_quy_che_dao_tao_dai_hoc_ban_scan.pdf), trang PDF 48: Điều 45 khoản 2d.

**Node đang gắn trong v7:** `ev-1` → `node:vnu_qd_3626_2022:attached_regulation:article_45:clause_2:point_d`.

### pilot-296 — Có phát biểu sai/áp dụng sai

**Câu hỏi:** Em khóa 2017, đang học trường Nhân văn, muốn chuyển sang trường Khoa học xã hội khác cùng trong VNU. Điều kiện chuyển trường cần em học xong ít nhất mấy kỳ ở trường cũ?

**Review:** đáp án `WRONG`; claim/support `REPAIR`; C1 `REPAIR`.

**Đối chiếu:** Ngưỡng “đã học ít nhất một học kỳ” cho mọi chuyển trường không được hỗ trợ. Điều 26 khoản 2b/2014 nói sinh viên từ ngoài ĐHQGHN chuyển vào không phải năm thứ nhất/năm cuối, khác chuyển giữa hai đơn vị trong ĐHQGHN. ev-1 chỉ là hạn đăng ký học phần.

**Hướng sửa:** Làm rõ trường đi/đến và quy định chuyển giữa đơn vị; không coi hết một học kỳ đã hết năm thứ nhất. Nêu giới hạn corpus/điều kiện áp dụng thay vì gắn một kỳ cho mọi chuyển trường.

**Nguồn PDF đã kiểm:**

- [5115 canonical](../../data/main_data/canonical/5115_2014_quy_che_dao_tao_dai_hoc.pdf), trang PDF 19, 26, 27: Điều 20 khoản 3b; Điều 26 khoản 2–4.

**Node đang gắn trong v7:** `ev-1` → `node:vnu_qd_5115_2014:attached_regulation:article_20:clause_3:point_b`.

### pilot-297 — Thiếu điều kiện, chưa đủ hoặc mâu thuẫn

**Câu hỏi:** Bạn em khóa QH-2015 học ngành Toán học với chương trình 120 tín chỉ. Ra trường bạn ấy sẽ được cấp bằng Cử nhân hay Kỹ sư?

**Review:** đáp án `PARTIAL`; claim/support `REPAIR`; C1 `REPAIR`.

**Đối chiếu:** Cử nhân phù hợp khối lượng 120 tín chỉ của chương trình chuẩn: Điều 13 khoản 2a ghi cử nhân 120–140, kỹ sư 140–160. Nhưng claim khối ngành KHTN/KHXH&NV đều cấp cử nhân không nằm trong căn cứ được dẫn; ev-1 khoản 2đ là thiết kế ngành chính–ngành phụ.

**Hướng sửa:** Dùng Điều 13 khoản 2a và giới hạn kết luận theo chương trình chuẩn đã nêu; nếu cần loại văn bằng thực cấp cần thông tin chương trình. Bỏ suy diễn tổng quát mọi ngành khoa học tự nhiên/xã hội từ node ngành phụ.

**Nguồn PDF đã kiểm:**

- [5115 canonical](../../data/main_data/canonical/5115_2014_quy_che_dao_tao_dai_hoc.pdf), trang PDF 12, 13: Điều 13 khoản 2a, đ.

**Node đang gắn trong v7:** `ev-1` → `node:vnu_qd_5115_2014:attached_regulation:article_13:clause_2:point_dd`.

### pilot-298 — Thiếu điều kiện, chưa đủ hoặc mâu thuẫn

**Câu hỏi:** Em khóa QH-2022 chương trình chuẩn, khoa em thông báo sinh viên không bắt buộc làm khóa luận tốt nghiệp. Nếu em không làm khóa luận thì phải làm gì để đủ tín chỉ tốt nghiệp?

**Review:** đáp án `PARTIAL`; claim/support `REPAIR`; C1 `REPAIR`.

**Đối chiếu:** Có học phần thay khóa luận do đơn vị quy định tại Điều 21 khoản 7c. Nhưng gold dùng Điều 43 khoản 2 công thức GPA và tự nói tương đương khối lượng/chuyên môn mà nhóm này không chứng minh. Cần chương trình cụ thể để biết các môn và số tín chỉ.

**Hướng sửa:** Dùng Điều 21 khoản 7c; trả lời học các học phần thay thế theo quy định đơn vị, không tự đặt số tín chỉ/tên môn. Phân biệt tiền đề khoa thông báo và nghĩa vụ theo chương trình; làm rõ nếu hỏi danh mục cụ thể.

**Nguồn PDF đã kiểm:**

- [3626 canonical](../../data/main_data/canonical/3626_2022_quy_che_dao_tao_dai_hoc_ban_scan.pdf), trang PDF 5, 21, 46: Điều 5 khoản 2đ; Điều 21 khoản 7c; Điều 43 khoản 2.

**Node đang gắn trong v7:** `ev-1` → `node:vnu_qd_3626_2022:attached_regulation:article_43:clause_2`.

### pilot-299 — Chưa đủ căn cứ để khẳng định đáp án

**Câu hỏi:** Em là K68 (khóa 2023), lớp em muốn cử 1 bạn làm lớp trưởng nhưng chưa biết quyền lợi. Lớp trưởng có được cộng thêm điểm gì không?

**Review:** đáp án `UNSUPPORTED`; claim/support `REPAIR`; C1 `REPAIR`.

**Đối chiếu:** Điều 33 khoản 1c/2022 là trách nhiệm giảng viên, không phải quyền cộng điểm rèn luyện cho lớp trưởng. Điều về ban cán sự/cố vấn không xác lập mức thưởng hay quyền đương nhiên đó.

**Hướng sửa:** Cần quy định đánh giá rèn luyện/công tác sinh viên của đơn vị. Đổi INSUFFICIENT_EVIDENCE nếu vẫn hỏi quyền cộng điểm; không lấy nghĩa vụ giảng viên làm bằng chứng thưởng sinh viên.

**Nguồn PDF đã kiểm:**

- [3626 canonical](../../data/main_data/canonical/3626_2022_quy_che_dao_tao_dai_hoc_ban_scan.pdf), trang PDF 17, 33, 35: Điều 20 khoản 1a; Điều 33 khoản 1c; Điều 34 khoản 3d.

**Node đang gắn trong v7:** `ev-1` → `node:vnu_qd_3626_2022:attached_regulation:article_33:clause_1:point_c`.

### pilot-300 — Chưa thấy lỗi nội dung trọng yếu

**Câu hỏi:** Chào phòng đào tạo, em sinh viên khóa 2023, kỳ này em sẽ làm thủ tục tốt nghiệp. Điểm trung bình chung tích lũy toàn khóa của em là 3.0. Vậy em sẽ được bằng hạng gì?

**Review:** đáp án `PASS`; claim/support `PASS`; C1 `PASS`.

**Đối chiếu:** GPA tích lũy toàn khóa 3,0 nằm trong hạng tốt nghiệp Khá (2,50–3,19) theo Điều 47 khoản 5c/2022. Hạ hạng khoản 7 chỉ áp dụng nhóm xuất sắc/giỏi, không làm thay đổi trường hợp Khá này.

**Hướng sửa:** Giữ nội dung; sửa metadata chung. Có thể thêm prohibited claim tránh dùng bảng học lực học kỳ thay bảng hạng tốt nghiệp.

**Nguồn PDF đã kiểm:**

- [3626 canonical](../../data/main_data/canonical/3626_2022_quy_che_dao_tao_dai_hoc_ban_scan.pdf), trang PDF 50: Điều 47 khoản 5c, 7.

**Node đang gắn trong v7:** `ev-1` → `node:vnu_qd_3626_2022:attached_regulation:article_47:clause_5:point_c`.

## Cách chuyển từ candidate sang gold

1. Giữ v7 và T87 nguyên trạng; tạo version sửa riêng cùng change log từng ID.
2. Sửa referenceAnswer, requiredClaims, prohibitedClaims, allOf/OR supportOptions
   theo PDF; không chỉ sửa câu trả lời rồi để rubric cũ. Tách điểm thi/điểm học
   phần, GPA học kỳ/các học phần/tích lũy, chương trình thứ nhất/thứ hai, quyền
   chung/điều kiện riêng. Ghi phép tính và điều kiện/ngoại lệ đầy đủ.
3. Với nhóm nguồn không đủ, chọn có chủ đích: đổi thành INSUFFICIENT_EVIDENCE
   kèm sourceSearchPlan và giới hạn; đổi thành câu khác đủ nguồn; hoặc loại
   khỏi tập trả lời có căn cứ và ghi lý do. Không bịa evidence để vẫn đủ 50
   câu retrieval. Câu thiếu dữ kiện có thể chuyển CLARIFICATION đúng contract.
4. Sửa schema/page/quote/applicability, coverage/family/provenance và kiểm lại.
   Mỗi claim phải được chứng minh bằng đúng nhóm đoạn thực cần, không ép chỉ
   một leaf nếu parent/exception là điều kiện quyết định.
5. Người thực hiện đọc PDF, duyệt từng case; khóa version/rubric và ghi phạm vi
   dataset. Review assistant này chỉ là đầu vào cho bước đó.
6. Chấm lại cả Hybrid/Book/Adaptive trên cùng version. Nếu chỉ sửa nhãn và
   question/input không đổi, có thể rescore các saved outputs **đủ nội dung
   chứng minh label mới** với cùng protocol; nếu thay question/dữ kiện/kiểu
   case thì phải chạy lại tương ứng cho cả ba. Báo đầy đủ tập/mẫu số mới, không
   so trực tiếp số mới với số cũ khác nhãn hoặc tự bỏ case khó.

Không cần cải tiến retriever dựa vào kết quả v7 trước khi nhãn được xác nhận.
Việc sửa gold theo PDF khác với tune gold để ưu ái một hệ thống; không sử dụng
ranking/output của ba RAG để quyết định đáp án pháp lý trong audit này.

## Verification và artifact

- Read-only metadata audit: `tmp/t88/audit_metadata.py` → `metadata-audit.json`.
- Manual source notes: `tmp/t88/review_records.py` → `review-records.json`.
- Report builder: `tmp/t88/build_report.py` → báo cáo này và `review.csv`.
- `source-manifest.json`, ảnh gốc theo trang, text locator và các cặp nghi ngờ
  ở `tmp/t88/`. Cache/artifact tự sinh không commit.
- `verification.json`: 50 ID/input bindings, counts tính từ records, nguồn
  trong page inventory đã đọc, hashes input/ba PDF sau review không thay đổi.
- Chỉ thay tài liệu review/task và ghi chú liên kết T87; không sửa candidate,
  corpus, code runtime, scorer hoặc các kết quả T87; không gọi Modal.

**Task audit hoàn tất; dataset gold chưa hoàn tất.** Chưa có người duyệt cuối,
chưa tạo v8, chưa rescore/rerun và chưa chứng nhận chất lượng gold/held-out.
