# T92 — Review nguồn toàn bộ gold-pilot-200

Ngày 06/10/2026. **AUDIT_COMPLETE / NOT_READY_FOR_GOLD_AS_IS / HUMAN_REVIEW_PENDING**.

**Bản hiện tại cần sửa trước khi chốt làm gold.** Đã kiểm đủ `pilot-001`–`pilot-200`:
question, providedFacts, applicability, referenceAnswer, requiredClaims,
prohibitedClaims, evidence và các phương án allOf. Đối chiếu các đoạn nguồn với
ba Markdown đã khóa; đọc thêm điều khoản/đoạn trước sau khi cần xác định phạm vi,
hậu quả, ngoại lệ; kiểm trực quan 15 trang PDF canonical ở các điểm cần xác nhận.
Dataset gốc được giữ nguyên. Không có lần chạy retrieval, generation, judge hoặc Modal mới.

| Phạm vi đánh giá chất lượng dữ liệu | PASS | Cần sửa/làm rõ |
| --- | ---: | ---: |
| Riêng referenceAnswer trong phạm vi question/context | 195 | 5 |
| Nội dung + độ đủ căn cứ/nhãn hành vi, chưa tính locator/quote | 183 | 17 |
| Bản ghi nguyên trạng, thêm metadata/locator/quote | 177 | 23 |

PASS nghĩa là assistant chưa thấy lỗi trọng yếu trong phạm vi câu được hỏi,
**không phải Accuracy chatbot, Recall retrieval hoặc human approval**. Năm
reference cần sửa là `068`, `125`, `126`, `149`, `196`; chủ yếu thiếu giới hạn
phạm vi hoặc nhãn/chuẩn chấm chưa rõ, không phải năm phép tính đều sai.
23 câu khác có khuyến nghị làm đoạn trích rõ hơn hoặc quản lý họ tình huống;
khuyến nghị được tách khỏi 23 bản ghi REPAIR, không cộng thành lỗi bắt buộc.

## Artifact và kiểm kỹ thuật

Input: [gold-pilot-200-candidates.json](../../output/archives/benchmark-history-20261006/gold-pilot-200-candidates.json).
SHA-256 trước/sau:
`633ed378e2c014ad480e311983c18a1d4c0ba9475259f8a76e6f56a2b8488df8`.

- [200 records review và hướng sửa](../../output/archives/benchmark-history-20261006/gold-pilot-200.source-review-20261006.records.json).
- [Manifest, phân bố và hashes input được bảo vệ](../../output/archives/benchmark-history-20261006/gold-pilot-200.source-review-20261006.manifest.json).
- [Kiểm schema/liên kết/quote từng evidence](../../output/archives/benchmark-history-20261006/gold-pilot-200.source-review-20261006.metadata.json).
- [Trace rà corpus cho 10 câu thiếu bằng chứng](../../output/archives/benchmark-history-20261006/gold-pilot-200.source-review-20261006.negative-search.json).
- [Screen overlap và nhận xét cặp](../../output/archives/benchmark-history-20261006/gold-pilot-200.source-review-20261006.overlap.json).
- [Trang PDF đã render/đọc và hash nguồn](../../output/archives/benchmark-history-20261006/gold-pilot-200.source-review-20261006.pdf-checks.json).
- [Verification cuối](../../output/archives/benchmark-history-20261006/gold-pilot-200.source-review-20261006.verification.json).

200/200 hợp lệ JSON Schema, ID/claim/evidence duy nhất trong phạm vi tương ứng,
mọi support ID giải được; không có evidence thừa không được claim dùng.
181 câu có bằng chứng, 364 evidence entries, 317 node khác nhau và 364 nhóm
claim requirement theo API công khai của evaluator hiện tại. Đây là thống kê
annotation, không phải số đoạn retrieval hoặc điểm benchmark.

364/364 document/path/hash/page-in-range đúng và quote khớp excerpt node sau
chuẩn hóa khoảng trắng. 358/364 quote là substring liên tục trong vùng Markdown
tương ứng. Sáu trường hợp còn lại: `011/ev-2`, `011/ev-4`, `037/ev-1`,
`153/ev-1`, `153/ev-2`, `179/ev-2`. Chúng là đầu/cuối khoản được SourceResolver
ghép qua các điểm con; không phải sáu nội dung pháp lý bị bịa. Tuy nhiên cần
trích một đoạn liên tục hoặc thể hiện rõ các fragment/lược đoạn để quote không
giả là nguyên văn liên tục của PDF. Riêng đủ nghĩa vẫn phải kiểm thủ công:
`076` vượt qua tất cả kiểm kỹ thuật nhưng dẫn sai ý được hỏi.

## Nguồn đã đối chiếu

Markdown là artifact trích xuất, không phải quy chế mới và không thay citation
scan. Hash front matter của ba Markdown khớp PDF canonical. Dùng PAGE markers
và excerpt đã kiểm khớp Markdown để rà từng evidence; không tuyên bố đã đọc
liền toàn bộ mọi trang PDF. Trace lexical cho câu thiếu bằng chứng quét toàn bộ
55/50/53 trang tương ứng, rồi đọc các điều liên quan và loại near-miss.

| Quy chế | Markdown dùng | Trang PDF canonical kiểm trực quan thêm |
| --- | --- | --- |
| 3079/2010 | [Markdown 2010](../../data/interim_markdown/documents/vnu_qd_3079_2010.md) | 41, 45, 46, 48, 50 |
| 5115/2014 | [Markdown 2014](../../data/interim_markdown/documents/vnu_qd_5115_2014.md) | 34, 38, 45 |
| 3626/2022 | [Markdown 2022](../../data/interim_markdown/documents/vnu_qd_3626_2022.md) | 13, 38, 43, 44, 46, 49, 50 |

Trang trên là PDF đếm từ 1, khác số trang in trên tài liệu. 3626 text chỉ hỗ trợ
trích xuất; chứng cứ/trang/hashes vẫn trỏ scan canonical. Đã xác nhận trực quan:
ngưỡng cảnh báo lạ của 2010 là đúng bản gốc; B+ thang 10 và thang 4 khác nhau;
P từ 5,0 không tính GPA ở 2022; bốn đợt xét tốt nghiệp cùng cụm tháng sáu/bảy;
hạ hạng do học lại vượt 5%; nội dung bằng có ảnh ở 2010; và hạn giải quyết đơn.

## Các lỗi phải xử lý trước khi chốt

**Sai evidence mặc dù đáp án đúng — `pilot-076`.** `ev-1` hiện là Điều 52.2.a
2010: “Xuất sắc ... 3,60 đến 4,00”. Nó không chứng minh tên ngành, hình thức,
hạng và ảnh trên bằng. Căn cứ đúng là đoạn đầu Điều 52.2, cùng PDF trang 50.
Thay node/quote/support cho claim-1; không sửa câu trả lời chỉ để hợp evidence sai.

**Câu hỏi/đáp án chưa khớp phạm vi — năm reference sau:**

| ID | Vấn đề | Hướng sửa |
| --- | --- | --- |
| 068 | Khái quát nhóm chuyển từ trường ngoài trong 2010, chưa ghi nhóm thông thường là trường công lập và còn các trường hợp đặc cách | Ghi phạm vi khoản 2/3/4 rõ; giữ riêng GPA tích lũy 2010 và GPA các học phần của các bản sau |
| 125 | Question không nói năm, nhưng metadata ghi “câu hỏi nêu rõ” và tự chọn 2022; 2010 dẫn yêu cầu ngôn ngữ khác | Thêm rõ năm 2022 vào question hoặc thiết kế lại câu so sánh/hỏi thêm; không coi metadata là dữ kiện người dùng |
| 126 | Ngưỡng chứng chỉ bậc 4 đúng nhưng nhóm áp dụng của khoản 3 Điều 29 chưa được xác định trong câu | Ghi rõ nhóm người nước ngoài/SV Việt Nam đang học ở nước ngoài thuộc khoản 3 |
| 149 | Hỏi hạn nộp đơn nhưng mốc trong nguồn là thủ trưởng giải quyết đơn, đặc biệt 2014 có hai câu riêng | Đổi question sang hạn giải quyết hoặc nêu chưa thể suy ra hạn nộp chính xác; giữ locator đoạn cuối khoản |
| 196 | Buộc abstain/cấm trả lời 100% chỉ vì nguồn không ghi trực tiếp con số %, dù đã quy định trả lại học phí | Làm rõ câu hỏi về tỷ lệ ghi trực tiếp hay thực thi có khấu trừ; duyệt lại nhãn và prohibitedClaims, không tự kết luận tỷ lệ thực tế ngoài corpus |

**Thiếu phần chứng minh hậu quả/quyền/phạm vi hoặc ý bổ sung — 12 support REPAIR:**
`006`, `018`, `066`, `076`, `087`, `091`, `092`, `128`, `142`, `151`,
`152`, `169`. Ví dụ leaf “Không đăng ký học 2 học kỳ liên tiếp” không tự
chứng minh hậu quả **buộc thôi học**; điều kiện ốm/tai nạn không tự chứng minh
ký hiệu **I**; nhóm ngưỡng cảnh báo chưa tự chứng minh quyền đơn vị chọn tiêu chí.
Records chỉ rõ đoạn mở đầu/đoạn cuối cần nối. `142` riêng ba claim h1–h4 đã đủ,
nhưng answer thêm thẩm quyền xây dựng định mức ngoài quotes hiện có; có thể bỏ
chi tiết không được hỏi hoặc trích tiếp đúng đoạn.

**Locator/quote/metadata cần sửa — chín bản ghi:** `011`, `015`, `037`,
`056`, `076`, `125`, `149`, `153`, `179`. `015` và `056` nên ghi đoạn cuối
Điều 32 khoản 2, tránh tưởng chia thưởng/công bố chỉ thuộc bảng giải cấp đơn vị
ở điểm b. Node trích xuất không quyết định scope pháp lý khi ranh giới đoạn
cuối bị gắn dưới leaf. `076`, `125`, `149` giao với các nhóm lỗi trên.

Không bắt mọi parent/ancestor vào allOf. Câu hỏi chỉ kiểm **một điều kiện** và
đã đủ dữ kiện như `180`, `182`, `184`, `186`, `188` không cần biến thành bài
chứng minh toàn bộ thủ tục. Những đề nghị thêm tiêu đề để snippet đọc độc lập
(`055`, `074`, `113`, `137`... trong records) được ghi là khuyến nghị, không
tự coi cả nhóm này có đáp án sai. Các phương án căn cứ tương đương đủ nghĩa
vẫn cần được chấp nhận khi duyệt gold, không thiết kế gold theo cách pack của RAG.

## Clarification và insufficient

Chín clarification được giữ về mặt nội dung: `019`, `039`, `095`, `096`,
`097`, `191`, `192`, `193`, `195`. Thông tin còn thiếu có thể làm đổi kết luận
cho trường hợp cá nhân; không chỉ vì câu không nói năm mà tự bắt hỏi thêm.
`194` đúng khi trả thẳng năm thứ nhất: 28 tín chỉ thấp hơn mọi ngưỡng năm hai
35/40/45, tín chỉ bị loại chỉ làm số tính hợp lệ giảm.

Trong mười insufficient, chín câu chưa thấy chi tiết được hỏi trong corpus:
`020` hạn phúc khảo bài thi học phần; `040` hạn trả lời email; `098` hạn quyết
định chuyển ngành 2022; `099` số lần rút mỗi kỳ; `100` phí cấp chứng nhận điểm;
`197` hạn phản hồi cải thiện; `198` hạn cấp bảng điểm/phụ lục ngoại ngữ;
`199` hạn giải quyết khiếu nại; `200` số lần gặp trực tiếp mỗi kỳ.
Trace lưu toàn bộ query/hits/pages, nhận xét near-miss và giới hạn kết luận.
Không suy “không thấy trong corpus” thành “mọi đơn vị đều không có quy định”.
`196` cần làm rõ nhãn như trên; vắng một cách viết con số không đủ để cấm
mọi suy luận từ quyền được trả lại học phí. Đây là giới hạn của gold hiện tại,
không phải kết luận pháp lý rằng thực tế mọi khoản thu đều hoàn 100%.

## Độ phủ, họ tình huống và tính độc lập

| Chiều | Phân bố hiện tại |
| --- | --- |
| Thao tác | 60 DIRECT; 60 SYNTHESIS_COMPARISON; 61 SCENARIO_CALCULATION; 9 CLARIFICATION; 10 INSUFFICIENT_EVIDENCE |
| Nguồn | 111 SINGLE_PASSAGE; 61 MULTI_DOCUMENT; 9 MULTI_PASSAGE_ONE_DOCUMENT; 19 NONE |
| Cách hỏi | 131 NATURAL; 64 FORMAL; 5 ABBREVIATED |
| Dạng nguồn, có thể chồng | 176 PROSE; 8 TABLE; 74 EXCEPTION; 4 FORMULA |
| Câu/họ đã gán | 200 câu khác nguyên văn; 191 questionFamilyId |

Bộ trải các mảng tổ chức đào tạo, chương trình, thi/điểm, học vụ, chuyển ngành/
trường, quyền lợi, NCKH và tốt nghiệp. Có tình huống biên, nhưng nhiều câu
SCENARIO chỉ là đối chiếu một ngưỡng, không phải 61 câu tính toán nhiều bước.
Nhãn EXCEPTION gồm điều kiện/ngoại lệ theo cách gán hiện tại; không báo 74
ngoại lệ pháp lý độc lập. Tên topic là free text nên cùng chủ đề có nhiều tên.
Bộ có ít viết tắt/lỗi gõ, ít bảng/công thức; câu tổng hợp không chứng minh
phân bố câu hỏi thật của sinh viên. Đây là mô tả độ phủ, không tự đặt quota mới.

Không có trùng nguyên văn. Có chín họ đã gán hai câu: ví dụ `114/172`
tra cứu và tình huống thiếu một tín chỉ tăng thêm; `125/185` ngôn ngữ;
`030/194` bảng xếp năm. Nên giữ biến thể nhưng split theo họ/quy tắc.
`118/177` cũng là tra cứu điều kiện dự thi và tình huống điểm bộ phận bằng 0,
nhưng familyId khác nhau; cần gộp nhóm trước khi tách bộ. **191 nhãn hiện có
không chứng minh 191 tình huống ngữ nghĩa độc lập.**

Screen dùng similarity câu >=0,63 hoặc tập node không rỗng giống hệt sinh
87 cặp nội bộ và 9 cặp cross v8/v9; records có nhận xét. Đây không phải số
cặp trùng ngữ nghĩa: `022/118` cùng node nhưng hỏi hạn thông báo và điều kiện
dự thi; `141/142` cùng node nhưng hỏi cơ sở thu và ý nghĩa hệ số. Cross có
quan hệ quy tắc đã xác nhận `182/257`, `047/232`, `056/240`; cần quản lý split,
không tự loại chỉ vì cùng nguồn. Screen này không bảo đảm tìm hết overlap.

Pilot200 đã được dùng chạy thử, chẩn đoán và cải tiến router/retrieval trước
T92. Do đó sau sửa/duyệt vẫn thích hợp làm **development/regression benchmark**;
không trở thành independent heldout chỉ nhờ đổi tên/khóa hash. Cần bộ chưa dùng
để chỉnh hệ thống, tách theo họ tình huống, nếu muốn báo tổng quát hóa.
Các record hiện tại không có trường model thực chạy/prompt/thời điểm sinh/
người duyệt từng câu; không tự suy provenance từ tên model dự kiến trong plan.
V8 đã user chốt là quyết định riêng, không tự chuyển approval sang pilot200.

## Thứ tự tiếp theo

1. Tạo phiên bản sửa riêng nếu user yêu cầu; sửa 23 ID theo records, giữ lịch sử bản đã đo.
2. Chốt cách hỏi/nhãn `196`, phạm vi `068/125/126`, và đối tượng thời hạn `149`.
3. Đối chiếu các phương án bằng chứng đủ nghĩa, gộp họ và hoàn thiện provenance;
   người thực hiện duyệt cuối theo tiêu chuẩn gold v1 rồi khóa bản/hashes/rubric.
4. Nếu annotation đã thay, chạy lại cùng các hệ thống trên cùng bản sửa; không
   so trực tiếp điểm mới với điểm cũ khác gold và không dùng chúng làm heldout độc lập.

T92 hoàn thành review, không hoàn thành thay user duyệt gold. Input và ba
nguồn giữ hash; 416 file runtime/config/bộ v8/v9 và output lịch sử được bảo vệ
giữ nguyên trong verification. Không sửa metric, pipeline, corpus hoặc dataset.

## Bảng kiểm đủ 200 ID

Ký hiệu: PASS là chưa thấy lỗi trọng yếu; REPAIR là cần sửa theo audit assistant.
Các khuyến nghị bổ sung nằm trong records, không tự cộng thành lỗi. Cả 200
vẫn HUMAN_REVIEW_PENDING. Bảng dưới được xuất từ cùng 200 records ở trên.

| ID | Review | Nhận xét theo nguồn |
| --- | --- | --- |
| pilot-001 | PASS | Không dưới 60%; không phải mức cố định/tối đa. PDF 2010 trang 41 xác nhận. |
| pilot-002 | PASS | Ít nhất hai năm cho đề/đáp án/bài thi; phân biệt bảng điểm lưu vĩnh viễn. |
| pilot-003 | PASS | Khóa luận/đồ án 2014 có khối lượng 5–10 tín chỉ. |
| pilot-004 | PASS | 8,4 thuộc B+ của thang 10; PDF 2014 trang 38 xác nhận. |
| pilot-005 | PASS | Công nhận học phần ngoài trường có điều kiện cùng nội dung/thời lượng; giữ quyền quyết định các học phần khác. |
| pilot-006 | REPAIR | Ngưỡng hai học kỳ không đăng ký đúng, nhưng quote điểm d chưa chứa kết luận buộc thôi học. |
| pilot-007 | PASS | Giữ riêng 7–21 giờ của 2010/2014 và 6–20 giờ, trừ Chủ nhật của 2022. |
| pilot-008 | PASS | Phân biệt học phần bị loại khỏi GPA; không suy mọi học phần ngoại ngữ đều bị loại ở 2022. |
| pilot-009 | PASS | Học kỳ phụ cộng vào kỳ chính tiếp theo ở 2010, ngay trước ở 2014/2022. |
| pilot-010 | PASS | So sánh riêng điều kiện điểm: 2014 từ 2,00; 2022 hai nhánh điểm kết hợp đầu vào. |
| pilot-011 | REPAIR | Các khoảng cảnh báo 2010 khác tiêu chí dưới ngưỡng 2014/2022; quote parent ghép không liên tục cần biểu diễn rõ. |
| pilot-012 | PASS | Giữ QH2010/QH2014/tuyển sinh từ 2022 và không tự mở rộng ngoại lệ Điều 51. |
| pilot-013 | PASS | A=3,7; B+=3,5; C=2; loại GDTC: 25,6/8=3,20. PDF 2022 trang 46 xác nhận. |
| pilot-014 | PASS | 85% giữ kết quả; 65% tự học và thi; 40% học lại theo các dải môn của văn bằng thứ hai. |
| pilot-015 | REPAIR | 0,20 chia bốn bằng 0,05; câu chia đều nằm đoạn cuối khoản 2, không riêng giải cấp đơn vị. |
| pilot-016 | PASS | Tuần năm đã quá hạn bốn tuần: giữ đăng ký, F nếu không học, không hoàn học phí. |
| pilot-017 | PASS | 7/120=5,83% vượt 5%; hạng xuất sắc bị hạ một hạng thành giỏi theo 2022. |
| pilot-018 | REPAIR | Hai kỳ, GPA 2,05 và không thuộc diện buộc thôi học đáp ứng điều kiện xin nghỉ cá nhân; chưa tự thay quyết định chấp thuận. |
| pilot-019 | PASS | GPA tích lũy 1,35 chưa đủ: năm đào tạo, quy chế và tiêu chí đơn vị có thể đổi kết luận. |
| pilot-020 | PASS | Phúc khảo tuyển sinh là near-miss; không tìm thấy hạn nộp phúc khảo bài thi kết thúc học phần trong corpus. |
| pilot-021 | PASS | Cố vấn 2010 có trình độ thạc sĩ, hai năm giảng dạy và am hiểu chương trình. |
| pilot-022 | PASS | Bảy ngày làm việc công bố điểm bộ phận; không thay bằng ngày lịch hay hạn chấm thi. |
| pilot-023 | PASS | Đánh giá trực tuyến không quá 50% trọng số và bảo đảm trung thực/công bằng/khách quan. |
| pilot-024 | PASS | Hoàn thành đăng ký chậm nhất một tháng trước kỳ học theo 2010. |
| pilot-025 | PASS | Bản chính bằng tốt nghiệp chỉ cấp một lần, không cấp lại theo 2014. |
| pilot-026 | PASS | Ba tháng từ khi đủ điều kiện tốt nghiệp và hoàn thành nghĩa vụ; không chỉ từ lúc nộp đơn. |
| pilot-027 | PASS | Hai kỳ chính, kỳ phụ; giữ thời lượng học/thi và khác biệt tuần dự trữ 2022. |
| pilot-028 | PASS | 2010 cho D trở lên, một lần; 2014/2022 chỉ D/D+; điểm mới thay điểm cũ, không chọn max. |
| pilot-029 | PASS | Lịch thi chính trước một tháng, phụ trước một tuần ở cả ba văn bản. |
| pilot-030 | PASS | Các mốc năm 1–4 giống nhau; năm 5/6 khác. Không áp cột chuẩn cho chương trình khác. |
| pilot-031 | PASS | Quay lại hoàn thành học phần điều kiện: năm năm ở 2010/2014, ba năm và thêm điều kiện ở 2022. |
| pilot-032 | PASS | Hội đồng ít nhất ba; các yêu cầu bảo vệ trực tuyến/tài năng giữ riêng, không áp đồng loạt. |
| pilot-033 | PASS | 12<14, không có chấp thuận dưới tối thiểu; kể cả có tín chỉ bị loại thì không làm tăng số hợp lệ. |
| pilot-034 | PASS | Khiển trách thi lần đầu trừ 25%, không nhầm cảnh cáo trừ 50%. |
| pilot-035 | PASS | 40% trực tuyến vượt 30% trong điều kiện bình thường; giữ ngoại lệ bất khả kháng. |
| pilot-036 | PASS | 55% công nhận vượt trần 50% khi không thuộc ngoại lệ ngành đào tạo giáo viên. |
| pilot-037 | REPAIR | Chưa trả nợ I vẫn học tiếp nếu không bị buộc thôi học; parent quote ghép qua các điểm cần minh bạch. |
| pilot-038 | PASS | Vắng thi chính đáng: kỳ phụ theo điều kiện hoặc bảo lưu điểm thành phần thi kỳ sau, không tự cho mọi trường hợp. |
| pilot-039 | PASS | GPA chuyển ngành 2,70 chưa đủ để kết luận toàn bộ; cần năm học, đầu vào và các điều kiện khác. |
| pilot-040 | PASS | Có nhiệm vụ cố vấn nhưng không có số giờ/ngày phải phản hồi email trong ba quy chế. |
| pilot-041 | PASS | Hoàn thành thủ tục nhập học trong 15 ngày từ thông báo trúng tuyển theo 2010. |
| pilot-042 | PASS | Sinh viên nước ngoài được miễn toàn bộ GDQP-AN; nên giữ tiêu đề khoản để xác định chương trình được miễn. |
| pilot-043 | PASS | Nhiều giải nghiên cứu khoa học chỉ cộng một lần ở mức cao nhất. |
| pilot-044 | PASS | Lấy phản hồi người học về giảng viên định kỳ; không tự thêm khảo sát hàng tuần. |
| pilot-045 | PASS | Tự học hoặc học ở cơ sở khác có sự cho phép của thủ trưởng; không tự ý chuyển tín chỉ. |
| pilot-046 | PASS | Không đủ tốt nghiệp vẫn được cấp chứng nhận điểm đã tích lũy; không suy thành bằng đại học. |
| pilot-047 | PASS | Lớp dưới sĩ số tối thiểu không tổ chức; đăng ký lớp khác nếu thiếu khối lượng tối thiểu. |
| pilot-048 | PASS | Thông báo kết quả đăng ký khi đủ khối lượng tối thiểu; không tự thêm thời hạn phản hồi. |
| pilot-049 | PASS | Thông báo kết quả khóa luận/đồ án theo mốc một tuần sau kết thúc hội đồng. |
| pilot-050 | PASS | Tốt nghiệp sớm/muộn phải gửi đơn Phòng Đào tạo; không thay bằng đề nghị miệng. |
| pilot-051 | PASS | Khóa luận/đồ án F: làm lại hoặc học phần thay thế theo quy định; không tự đủ tốt nghiệp. |
| pilot-052 | PASS | Danh sách tốt nghiệp công khai mã SV/họ tên/ngày sinh/ngành, không tự thêm GPA. |
| pilot-053 | PASS | Dạy tập trung không quá 15 giờ/tuần và bốn giờ/ngày cho một học phần. |
| pilot-054 | PASS | Trao đổi học tập chịu trần 25%, phân biệt trần công nhận kết quả học tập 50%. |
| pilot-055 | PASS | Mốc học kỳ thứ tư đúng; nên đưa scope tài năng/chất lượng cao vào đoạn trích. |
| pilot-056 | REPAIR | Công bố/sở hữu trí tuệ không quá 0,2 điểm, mức cụ thể do thủ trưởng quy định bằng văn bản; locator nên ghi đoạn cuối khoản 2. |
| pilot-057 | PASS | Nhận diện đúng tài liệu điểm lưu vĩnh viễn, phân biệt bài thi lưu tối thiểu hai năm. |
| pilot-058 | PASS | 45 ngày trước khai giảng là hạn báo cáo theo điều được hỏi, không áp cho hồ sơ sinh viên. |
| pilot-059 | PASS | Giữ riêng giờ tín chỉ lý thuyết/thực hành/tự học từng quy chế; không đồng nhất mọi loại tiết. |
| pilot-060 | PASS | Chính quy tập trung liên tục; vừa làm vừa học linh hoạt theo mô tả văn bản 2022. |
| pilot-061 | PASS | Chuẩn đầu ra được quy định trong đề cương, các mục/ngôn ngữ được đối chiếu đúng hai văn bản. |
| pilot-062 | PASS | Thời gian tối đa đúng từng loại chương trình, không trộn cộng học kỳ với hai lần thời gian thiết kế 2022. |
| pilot-063 | PASS | Giữ các hạn 31/7, 15/6, 30/6 và phân biệt đơn vị báo cáo ĐHQG với kế hoạch đơn vị. |
| pilot-064 | PASS | Thông báo lịch trước đăng ký: 2010 không nêu khoảng tối thiểu ở điểm này, 2014 hai tuần, 2022 một tháng. |
| pilot-065 | PASS | Đăng ký thêm/đổi: hai tuần chính, một tuần phụ; không nhầm hạn rút của 2010. |
| pilot-066 | REPAIR | 2010: hai điểm về VB2 chưa chứa tên hình thức chính quy/VLVH nằm ở mở đầu khoản 1/2. |
| pilot-067 | PASS | Giữ đúng học kỳ 2010 so với các học phần 2014/2022; scope 'chương trình này' cần phần định danh nhóm tài năng/CLC. |
| pilot-068 | REPAIR | So sánh ngưỡng cơ bản đúng nhưng 2010 giới hạn trường công lập và có đặc cách; không khái quát mọi trường ngoài. |
| pilot-069 | PASS | Phân biệt yêu cầu năm học/tỷ lệ nghiên cứu trong điều tương ứng; không suy các bản sau có cùng tỷ lệ. |
| pilot-070 | PASS | Nghỉ hẳn vì cá nhân hoàn kinh phí ngân sách; không coi là toàn bộ tiền học phí tự nộp. |
| pilot-071 | PASS | 2010 ngân hàng 200–500 câu; hai bản sau không nêu số này trong điều tương ứng. |
| pilot-072 | PASS | P có ở 2022, không tính GPA; hai fragment một node của 2010 là hợp lệ, không gộp bỏ tùy ý. |
| pilot-073 | PASS | Xếp loại học lực: tích lũy ở 2010, học kỳ ở 2014/2022; phân biệt hạng tốt nghiệp. |
| pilot-074 | PASS | Ngưỡng 2,00/2,50 đúng theo nhóm chương trình; nên giữ phần mở đầu điều kiện tốt nghiệp khi trích leaf. |
| pilot-075 | PASS | Nguồn ghi bốn đợt cùng cụm tháng sáu và bảy, không tự biến thành năm đợt; PDF 2014/2022 xác nhận. |
| pilot-076 | REPAIR | Đáp án thông tin trên bằng đúng, nhưng ev-1 trích GPA xuất sắc; thiếu đoạn đầu khoản 2 Điều 52/2010. |
| pilot-077 | PASS | Hoàn thành nghĩa vụ quân sự: miễn thực hành nhưng phải thi lý thuyết, không miễn toàn bộ. |
| pilot-078 | PASS | Mang thai được tạm hoãn GDTC theo điều kiện, không biến thành miễn học vĩnh viễn. |
| pilot-079 | PASS | Công trình có thể thay học phần tự chọn khi hội đồng quyết định và SV có nguyện vọng; giữ các điều kiện riêng. |
| pilot-080 | PASS | F ở tự chọn có điều kiện có thể học lại hoặc học môn khác cùng khối; không áp lựa chọn này cho mọi môn bắt buộc. |
| pilot-081 | PASS | 2010 kết quả đăng ký chỉ được chấp nhận sau khi hoàn thành nộp học phí. |
| pilot-082 | PASS | Sao chép bài/mang tài liệu theo nhóm cảnh cáo bị trừ 50%, không nhầm đình chỉ. |
| pilot-083 | PASS | Thi hộ/nhờ thi hộ lần đầu đình chỉ một năm, lần hai buộc thôi học theo 2014. |
| pilot-084 | PASS | Nghỉ vì động viên quân đội không tính vào thời gian tối đa trong quy định được dẫn. |
| pilot-085 | PASS | Học phần bắt buộc F phải học lại chính học phần đó, không tự chọn thay. |
| pilot-086 | PASS | X nghĩa là chưa nhận kết quả thi, không đồng nghĩa không đạt/F. |
| pilot-087 | REPAIR | Lý do ốm/tai nạn được cho phép là điều kiện mức I; leaf chưa chứa tên kết quả I. |
| pilot-088 | PASS | 3,65 xuất sắc theo điểm nhưng kỷ luật cảnh cáo làm hạ thành giỏi; phân biệt GPA học kỳ và tích lũy. |
| pilot-089 | PASS | Điểm nâng cao 8 đổi thành 9 khi thuộc phạm vi chuyển đổi được hỏi; không cộng mọi môn. |
| pilot-090 | PASS | C+ thấp hơn B nên không đạt điều kiện học phần để chuyển vào tài năng/CLC; chưa xét các điều kiện còn lại. |
| pilot-091 | REPAIR | 10/18>50%; việc dùng tiêu chí đã là dữ kiện, nhưng gold quote nên chứa liên kết tiêu chí với cảnh báo học vụ. |
| pilot-092 | REPAIR | Không có đơn học trở lại là trường hợp buộc thôi học; leaf chưa có phần tuyên bố hậu quả. |
| pilot-093 | PASS | 3,19 thuộc Khá trong xếp loại học lực học kỳ theo 2022, không phải hạng bằng cuối khóa. |
| pilot-094 | PASS | Điểm thưởng không dùng xác định hạng tốt nghiệp; 3,58 thuộc Giỏi theo ngưỡng gốc, không nâng thành Xuất sắc. |
| pilot-095 | PASS | GPA 2,8 không đủ kết luận chuyển trường: quy chế, năm học, trường/đầu vào và sự đồng ý còn thiếu. |
| pilot-096 | PASS | GPA 3,1 không đủ xét vào tài năng/CLC: còn điểm học phần, ngoại ngữ và điều kiện chương trình. |
| pilot-097 | PASS | Sức khỏe chưa đủ để kết luận miễn GDQP; cần loại miễn/hoãn, hồ sơ và quy chế áp dụng. |
| pilot-098 | PASS | Điều 28/2022 chuyển ngành có điều kiện/chấp thuận, không có thời hạn tối đa giải quyết tính bằng ngày. |
| pilot-099 | PASS | Có hạn theo tuần/khối lượng/thủ tục rút, không có số lần tối đa rút trong một học kỳ. |
| pilot-100 | PASS | Có quyền cấp chứng nhận điểm, không có bảng phí cấp; lệ phí tuyển sinh/học phí là near-miss. |
| pilot-101 | PASS | Ngoại lệ học phí sư phạm trong văn bản 2010; không suy là quy định hiện hành áp mọi khóa. |
| pilot-102 | PASS | Chỉ tiêu tuyển sinh thông báo đơn vị trước 30/6 theo 2010. |
| pilot-103 | PASS | Thi tuyển văn bằng thứ hai hai môn theo quy định; không tự thêm môn thứ ba. |
| pilot-104 | PASS | Nhập học/công nhận kết quả đúng mốc tối đa hai tháng của đối tượng hỏi. |
| pilot-105 | PASS | Khai báo thông tin cá nhân trong một tuần từ nhập học, không từ thi tuyển. |
| pilot-106 | PASS | Lệ phí tuyển sinh nhóm được hỏi theo quy định Bộ; không bịa số tiền. |
| pilot-107 | PASS | Lớp khóa học có giáo viên chủ nhiệm và ban cán sự lớp; phân biệt lớp môn học. |
| pilot-108 | PASS | Hướng dẫn khóa luận/đồ án tối đa 10 giờ quy chuẩn theo điều được hỏi; không suy thành 10 SV. |
| pilot-109 | PASS | Quyền đề đạt/khiếu nại đến thủ trưởng đơn vị; không có hạn xử lý cụ thể tại đây. |
| pilot-110 | PASS | Công khai thông tin đầu năm đúng phạm vi, không suy tất cả dữ liệu cá nhân phải công khai. |
| pilot-111 | PASS | Mã lớp học phần và số thứ tự khi một học phần nhiều lớp, không nhầm mã khóa. |
| pilot-112 | PASS | 2014 thông báo chỉ tiêu cho đơn vị trước 30/6, không nhầm hạn 15/6 lập kế hoạch. |
| pilot-113 | PASS | Bậc 5 chương trình chuẩn quốc tế đúng; nên giữ tiêu đề chuẩn đầu ra ngoại ngữ. |
| pilot-114 | PASS | Chất lượng cao 2014 tăng tối thiểu 15 tín chỉ so với chuẩn tương ứng. |
| pilot-115 | PASS | Số giờ hướng dẫn do thủ trưởng quy định trong phạm vi hỏi; không áp trần của văn bản khác. |
| pilot-116 | PASS | Cùng học phần nhiều lớp phải dùng cùng đề/lịch thi theo văn bản được hỏi. |
| pilot-117 | PASS | Giúp đỡ/nhắc nhở là trách nhiệm cố vấn; nên lưu tiêu đề khoản 3 để rõ chủ thể. |
| pilot-118 | PASS | Dự thi phải điểm bộ phận >0, đủ học phí và điều kiện đơn vị; không chỉ điểm bộ phận. |
| pilot-119 | PASS | Làm mất bài thi nằm nhóm cảnh cáo đối với cán bộ; nên giữ tên điều về cán bộ khi trích. |
| pilot-120 | PASS | Đơn vị hướng dẫn chi tiết không trái quy chế; không tự tạo quyền bỏ điều kiện cấp ĐHQG. |
| pilot-121 | PASS | Liên kết trong nước chỉ VLVH, loại ngành sức khỏe cấp chứng chỉ hành nghề theo 2022. |
| pilot-122 | PASS | 70% nội dung/khối lượng giảng dạy bởi giảng viên cơ hữu là yêu cầu của đơn vị chủ trì; nên giữ định danh chủ thể. |
| pilot-123 | PASS | Từ tuyển sinh 2024 yêu cầu kiểm định đối với đơn vị phối hợp; nên giữ định danh, không nhầm kiểm định chương trình chủ trì. |
| pilot-124 | PASS | Chuyển đi ngoài ĐHQG phải thủ trưởng đơn vị đồng ý; không gán GPA của chuyển về. |
| pilot-125 | REPAIR | Câu không nêu năm nhưng metadata/đáp án tự chọn 2022. Bản 2010 dẫn Điều 20 không ấn định bậc 4 như 2022. |
| pilot-126 | REPAIR | Bậc 4 chứng chỉ đúng trong khoản về đối tượng quốc tế; câu cần giới hạn đối tượng, không áp miễn kiểm tra cho mọi chuyển trường. |
| pilot-127 | PASS | Điều kiện cơ bản GVCN đúng; nguồn có trường hợp đặc biệt do thủ trưởng quy định, nên nói điều kiện thông thường. |
| pilot-128 | REPAIR | Điều động đại diện quốc gia là trường hợp được xin nghỉ/bảo lưu; quote leaf thiếu phần tuyên bố quyền. |
| pilot-129 | PASS | Giảng viên gửi danh sách dự thi/không dự thi chậm nhất một ngày sau kết thúc giảng dạy. |
| pilot-130 | PASS | Hạn 31/12 cho báo cáo tương ứng đúng; không coi là mọi loại báo cáo đều cùng hạn. |
| pilot-131 | PASS | Cử nhân chuẩn 120–140 ở 2010/2014, tối thiểu 120 ở 2022; giữ cách diễn đạt từng văn bản. |
| pilot-132 | PASS | 2014 kỹ sư 140–160; 2022 nêu 150 trong dãy mức thiết kế. Không tự thêm 'cố định tối đa' hoặc giải thích khác nguồn. |
| pilot-133 | PASS | 2010 CLC 140–155; 2014/2022 tăng ít nhất 15 so với chuẩn tương ứng. |
| pilot-134 | PASS | 2010 tài năng 160–170; 2014/2022 tăng ít nhất 30 so với chuẩn. |
| pilot-135 | PASS | Ngành chính–phụ 15–29 bổ sung ở 2010, ít nhất 15 ở hai bản sau; không tự lấy trần 29 cho 2022. |
| pilot-136 | PASS | Ngành kép/song ngành bổ sung ít nhất 30 so với ngành thứ nhất, học phần chung tích lũy một lần. |
| pilot-137 | PASS | Bậc 3 chuẩn/ngành chính–phụ đúng; nên giữ tiêu đề ngoại ngữ để khớp ý claim. |
| pilot-138 | PASS | Bậc 4 tài năng/CLC đúng; nên giữ tiêu đề ngoại ngữ và nhóm liên kết đúng phạm vi. |
| pilot-139 | PASS | 2014 năm nhóm chuẩn đầu ra, 2022 bốn nhóm; leaf liệt kê nên kèm tiêu đề khoản. |
| pilot-140 | PASS | Nguyên tắc không trùng ngành; chỉ 2014/2022 nêu đặc biệt do Giám đốc quyết định. Tên điều đủ định hướng, không cần toàn bộ điều làm allOf. |
| pilot-141 | PASS | 2010/2014 học phí theo tín chỉ, 2022 theo kỳ hoặc tín chỉ; không suy đơn giá giống nhau. |
| pilot-142 | REPAIR | h1 lần đầu/h2 lại/h3 cải thiện/h4 tự chọn tự do đúng; lời giải thêm thẩm quyền định mức cần quote tiếp theo. |
| pilot-143 | PASS | 2010 đủ điểm bộ phận/học phí; 2014/2022 điểm bộ phận >0 cùng điều kiện còn lại. |
| pilot-144 | PASS | Khác ngành chính và ít nhất hai kỳ là các điều kiện, chưa đủ toàn bộ; nên giữ mở đầu khoản xác định chính quy và đăng ký CT2. |
| pilot-145 | PASS | Dừng CT2 theo học lực ở một trong hai chương trình 2014; 2022 theo CT1/cảnh báo như nguồn, không đồng nhất mọi GPA. |
| pilot-146 | PASS | Chỉ tốt nghiệp CT2 khi đã tốt nghiệp CT1; 2022 thêm mốc đăng ký hai năm và giới hạn đào tạo. |
| pilot-147 | PASS | Học phần chung tương đương chỉ tích lũy một lần; còn lại học đủ cả hai chương trình. |
| pilot-148 | PASS | Giới hạn thời gian CT2 gắn CT1 trong các quy chế, không cộng độc lập hai thời gian tối đa. |
| pilot-149 | REPAIR | Mốc nguồn là thời hạn giải quyết đơn, không thể tự biến thành hạn sinh viên nộp đơn. Đoạn cuối khoản không riêng lý do cá nhân. |
| pilot-150 | PASS | 2010/2014 tên điều Cố vấn; 2022 Giáo viên chủ nhiệm, cố vấn. Giữ khác biệt chủ thể. |
| pilot-151 | REPAIR | Các ngưỡng GPA tích lũy đúng; phần cho đơn vị chọn tiêu chí có trong reference nhưng thiếu quote parent. |
| pilot-152 | REPAIR | F tồn đọng quá 24 và thêm >50% học kỳ 2022; cần phần đơn vị lựa chọn tiêu chí để tránh kết luận tự động. |
| pilot-153 | REPAIR | Không quá hai cảnh báo liên tiếp là giới hạn đơn vị; không biến thành miễn buộc thôi học. Quote parent ghép cần minh bạch. |
| pilot-154 | PASS | Thông báo địa phương chậm nhất một tháng sau quyết định buộc thôi học, không sau lần cảnh báo. |
| pilot-155 | PASS | D tối thiểu 4 cho loại phân mức; P từ 5 ở 2022 không tính GPA, không đổi ngưỡng đạt mọi học phần thành 5. |
| pilot-156 | PASS | Quyền giảm giờ/phụ cấp/tập huấn đúng; nên giữ tiêu đề quyền lợi của cố vấn/GVCN. |
| pilot-157 | PASS | Gian lận NCKH/tiểu luận/khóa luận có đình chỉ một năm và lần hai buộc thôi học theo đoạn được dẫn. |
| pilot-158 | PASS | Phân biệt chữ ký hiệu trưởng trường thành viên và Giám đốc cho đơn vị trực thuộc theo từng văn bản. |
| pilot-159 | PASS | Hạng CT2 căn cứ cả kết quả bảo lưu CT1 và kết quả CT2, không chỉ học phần mới. |
| pilot-160 | PASS | Làm lộ đề/gian lận chấm thi: hạ bậc hoặc buộc thôi việc; nên giữ định danh cán bộ, không áp mức này cho sinh viên. |
| pilot-161 | PASS | 141>140, vượt khung chương trình chuẩn 2010; không chỉ so với tối thiểu 120. |
| pilot-162 | PASS | 14<15, thiếu ngưỡng bổ sung ngành phụ; không cộng lại tổng chương trình. |
| pilot-163 | PASS | 39<40, thiếu tín chỉ trùng điều kiện thiết kế bằng kép, không phải điều kiện cấp hai bằng đã học xong. |
| pilot-164 | PASS | Dị tật vận động và giấy huyện: miễn thực hành hoặc chọn môn GDTC đặc thù, không miễn mọi nội dung. |
| pilot-165 | PASS | Đã hoàn thành GDTC phù hợp trình độ là diện miễn toàn bộ theo nguồn. |
| pilot-166 | PASS | Thi vấn đáp cần ít nhất một cán bộ coi thi ngoài giảng viên hỏi; không tính giảng viên hỏi là cán bộ bổ sung. |
| pilot-167 | PASS | Vắng thi không chính đáng coi bỏ thi nhận 0; không dùng quy tắc vắng có lý do. |
| pilot-168 | PASS | 0,84 thuộc [0,80;0,85) cho kỳ đầu 2010, không áp ngưỡng dưới 0,80 của bản mới. |
| pilot-169 | REPAIR | Kỷ luật cảnh cáo trở lên không được xem xét chuyển về; leaf thiếu phần nêu kết luận cấm xem xét. |
| pilot-170 | PASS | Khối lượng sau rút phải ít nhất 10 theo 2010; chín không đạt, không áp mốc 18 của bản sau. |
| pilot-171 | PASS | Mang vật dụng cấm sau bóc đề: đình chỉ, 0 và ra phòng ngay; quote chứa cả hành vi và hậu quả. |
| pilot-172 | PASS | 14<15 tăng thêm nên CLC không đạt; cùng họ với 114, không xem là tình huống độc lập hoàn toàn. |
| pilot-173 | PASS | 29<30 tăng thêm nên tài năng không đạt; khác loại chương trình của 172. |
| pilot-174 | PASS | Chín so với tám kỳ là thêm một, đáp ứng riêng chênh lệch 1–2; chưa chứng minh toàn chương trình hợp lệ. |
| pilot-175 | PASS | Tuần hai thuộc hạn hai tuần và giả định đủ thủ tục: được trả lại học phí. |
| pilot-176 | PASS | 7×0,4+8×0,6=7,6; làm tròn một chữ số, đổi B; trọng số thi đủ 60%. |
| pilot-177 | PASS | Điểm bộ phận 0 không >0 dù điều kiện khác đủ; tình huống biên của quy tắc 118. |
| pilot-178 | PASS | C không trong danh sách D/D+ học cải thiện của khoản 5; giữ giới hạn phạm vi điều khoản. |
| pilot-179 | REPAIR | 1,59<1,60 năm ba, đơn vị chọn tiêu chí là dữ kiện; parent ghép quote nên trích phần cần thiết liên tục. |
| pilot-180 | PASS | Đúng 24 chưa 'quá 24'; chỉ hỏi riêng nhánh F tồn đọng, không kết luận không bị cảnh báo bởi mọi nhánh. |
| pilot-181 | PASS | 500000×(1×3+1,5×2)=3000000; hệ số là giả định đề bài, hai fragment cùng node khác trang hợp lệ. |
| pilot-182 | PASS | 2,49<2,50, không đạt riêng GPA chuyển ngành; giả định các điều kiện khác đã đủ. |
| pilot-183 | PASS | Đã học năm thứ hai không xét chuyển ngành theo khoản 2; GPA cao không thay điều kiện năm. |
| pilot-184 | PASS | Đang năm thứ nhất không đạt điều kiện chuyển về; không cần hỏi GPA thêm để kết luận riêng điều kiện này. |
| pilot-185 | PASS | Bậc 3<4, không thuộc miễn, không đạt riêng điều kiện ngôn ngữ cho đối tượng quốc tế. |
| pilot-186 | PASS | 2,40≥2,0 kết hợp trúng tuyển đạt một nhánh; không kết luận đủ toàn Điều 26. |
| pilot-187 | PASS | 18 tháng<24 tháng, không đáp ứng đăng ký CT2 muộn nhất hai năm trước xét tốt nghiệp. |
| pilot-188 | PASS | Không ghi hình/âm đầy đủ thiếu một điều kiện bảo vệ trực tuyến, không tự phủ nhận mọi kết quả bảo vệ. |
| pilot-189 | PASS | Tốt nghiệp đại học đúng ngoại ngữ cần dùng là diện miễn kiểm tra; không tự đủ điều kiện chuyển trường. |
| pilot-190 | PASS | Lý do chính đáng và chủ nhiệm Khoa/Bộ môn cùng giảng viên đồng ý: được đánh giá bổ sung. |
| pilot-191 | PASS | GPA 2,40 chưa đủ CT2; cần quy chế/hình thức/học kỳ/ngành/đầu vào/đơn/học phí có điều kiện. |
| pilot-192 | PASS | Dưới tín chỉ tối thiểu phụ thuộc chương trình/quy chế/kỳ cuối/số hợp lệ và chấp thuận, cần hỏi thêm. |
| pilot-193 | PASS | Vắng thi thiếu lý do/chấp thuận nên cần hỏi; không nói mọi vắng thi đều có kỳ phụ. |
| pilot-194 | PASS | 28<35/40/45, kết luận năm một bất biến qua ba văn bản/nhóm chương trình; không hỏi thêm vô ích. |
| pilot-195 | PASS | GPA 2,40 chưa đủ tốt nghiệp: nhóm chương trình còn có ngưỡng 2,50 và các điều kiện khác. |
| pilot-196 | REPAIR | Không có con số phần trăm viết trực tiếp nhưng có quyền trả lại học phí; nhãn buộc abstain/cấm 100% dễ chấm sai suy luận hợp lý. |
| pilot-197 | PASS | Có chấp nhận đăng ký cải thiện nhưng không thấy hạn phản hồi riêng tính bằng ngày; không lấy hạn đăng ký/công bố điểm. |
| pilot-198 | PASS | Có cấp bảng điểm/phụ lục ngoại ngữ, không thấy hạn ngày riêng; ba tháng cấp bằng không phải hạn dịch/cấp phụ lục. |
| pilot-199 | PASS | Quyền khiếu nại/nguyện vọng có ở 2010, không có hạn giải quyết cụ thể trong corpus; không suy luật chung bên ngoài. |
| pilot-200 | PASS | Trách nhiệm thường xuyên theo dõi/tư vấn không quy định tối thiểu số lần gặp trực tiếp từng SV mỗi kỳ. |
