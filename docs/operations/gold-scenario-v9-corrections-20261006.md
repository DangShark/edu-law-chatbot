# T91 — Sửa 50 scenario v6 thành candidate v9

Cập nhật liên kết T95: ba dataset riêng đã gộp và xóa; link dataset dưới đây
trỏ file 300 hiện hành. Phạm vi/hash/caseId trong báo cáo vẫn là nguồn lịch sử;
tra [mapping T95](gold-300-merge-20261006.manifest.json) trước khi đối chiếu.

Ngày 06/10/2026. **CORRECTION_COMPLETE / SCENARIO_V9_HUMAN_REVIEW_PENDING**.

Đã sửa đủ `pilot-201`–`pilot-250` theo [source review T90](gold-v6-source-review-20261006.md). Bản mới là [gold-scenario-50-candidates-v9.json](../../data/benchmarks/gold-300-candidates-v1.json). Đây là phiên bản sửa của bộ **scenario v6**, không phải bản thay thế bộ `gold-50-candidates-v8.json` mà người dùng đã chốt.

Giữ 50 ID, thứ tự, khóa tuyển sinh và mục đích tình huống; tất cả vẫn là `SCENARIO_CALCULATION`. Giữ nguyên v6 để tái lập T85/T86. Không chạy Modal, không sửa runtime/scorer/corpus và không có điểm benchmark mới.

| Phạm vi sửa | Số câu |
| --- | ---: |
| requestedRegulationYears và diễn giải căn cứ theo khóa | 50 |
| Question và providedFacts | 9 |
| Reference answer | 12 |
| Required claims / supportOptions | 22 |
| Evidence / locator / quote | 14 |
| questionFamilyId theo các nhóm gần trùng đã kiểm | 7 |

Các hàng có thể giao nhau. Bảy reference answers PARTIAL của T90 đều đã được xử lý; việc sửa question nhiều hơn bảy là do thêm hình thức chính quy ở 219/220 và thống nhất GPA tích lũy/số học kỳ ở 241. Câu 224 được sửa giới hạn đáp án và ngoại lệ, không cần đổi question.

## Sửa nội dung và bằng chứng

- **210, 241, 250:** ghi đúng loại điểm: học kỳ / tích lũy / trung bình chung các học phần. 210 đủ điều kiện được xét, không đương nhiên được nhận.
- **218, 234, 235, 243:** nêu rõ các tín chỉ được tính và nhóm loại trừ. 234/235 dùng khối lượng **trung bình một học kỳ** theo kế hoạch chuẩn, học kỳ chính không cuối khóa, thay cho kế hoạch riêng kỳ này.
- **201, 224, 225, 238:** giữ phạm vi kết luận và ngoại lệ liên quan; không biến điều kiện thông thường thành cấm tuyệt đối mọi trường hợp.
- **237:** làm rõ phủ định bao trùm cả cảnh báo và xét kỷ luật; không hiểu thành chỉ cần thoát một trong hai tình trạng.
- **205, 206, 211, 218, 220, 224, 225, 236–239, 242, 246, 249, 250:** supportOptions nối đoạn thực sự mang scope/điều kiện/hậu quả với leaf cần dùng. Không chỉ thêm evidence rời rồi vẫn chấm một leaf không đủ nghĩa.
- **233:** question xác định 12 kỳ đã dùng và kỳ thứ 13 đều là các kỳ được tính, không có thời gian loại trừ/ngoại lệ. Chỉ cần Điều 16 khoản 1 điểm d chứng minh 8+4=12; không bắt retrieve thêm các nhánh nghỉ quân đội hoặc điều trị khi chúng không phát sinh trong tình huống. Nếu câu hỏi chỉ cho số kỳ lịch, đáp án này không được áp máy móc.

Câu 242 có một khác biệt locator đã được kiểm trên **PDF scan trang 38**: node `article_36:clause_3:point_d` chứa cả đoạn cuối khoản 3 áp dụng cho a/b/c. V9 ghi legalLocation là **đoạn cuối khoản 3**, quote chỉ chép nguyên văn đoạn a/b/c; không sửa index và không gọi đó là ngoại lệ riêng điểm d. Câu 246 lấy câu mở buộc thôi học ở khoản 2 cùng điểm a; không bắt thêm đoạn thông báo địa phương ở trang tiếp theo.

## Chín câu có question mới

| ID | Tiền đề làm rõ |
| --- | --- |
| 210 | GPA học kỳ tính đến lúc xét; đạo đức và ý thức tổ chức kỷ luật. |
| 218 | 20 tín chỉ đều được tính trong cap, đã loại các nhóm tại Điều 20. |
| 219 | Đang học chính quy tại VNU. |
| 220 | Đang học chính quy tại VNU. |
| 233 | 12/13 kỳ được tính; không có thời gian loại trừ hoặc ngoại lệ. |
| 234 | Trung bình kế hoạch chuẩn 18; kỳ chính không cuối; 11 được tính; chưa được đồng ý dưới mức tối thiểu. |
| 235 | Trung bình kế hoạch chuẩn 18; kỳ chính không cuối; 28 được tính. |
| 241 | GPA tích lũy 2,7 và đã học hai kỳ, thống nhất với providedFacts. |
| 243 | Ngoài 3 GDTC và 3 tự chọn tự do không còn nhóm bị loại khác trong 40. |

Việc làm rõ tiền đề thay đổi input; các số đo v6 không được gán lại cho v9. Không thay các câu khó bằng chủ đề khác, không chọn cách sửa theo output RAG.

## Nguồn và provenance

Dùng cùng ba Markdown/PDF canonical đã khóa ở T90; 40 trang Markdown và 7 trang PDF đã đọc/kiểm tại T90 vẫn có cùng hash. T91 đọc thêm Markdown 3626 trang 48 để xác nhận đoạn tiếp của khoản 44.2; bản gold chỉ lấy câu mở liên quan ở trang 47. Các quote mới được lấy từ SourceResolver, kiểm lại từng source fragment với Markdown theo khoảng trang; không sửa câu chữ pháp lý hay lấy text hỗ trợ 2022 làm document thứ tư.

| Quy chế | Nguồn đối chiếu |
| --- | --- |
| 3079/2010 | [Markdown](../../data/interim_markdown/documents/vnu_qd_3079_2010.md), [PDF canonical](../../data/main_data/canonical/3079_2010_quy_che_dao_tao_dai_hoc_trich_tu_phan_I.pdf) |
| 5115/2014 | [Markdown](../../data/interim_markdown/documents/vnu_qd_5115_2014.md), [PDF canonical](../../data/main_data/canonical/5115_2014_quy_che_dao_tao_dai_hoc.pdf) |
| 3626/2022 | [Markdown](../../data/interim_markdown/documents/vnu_qd_3626_2022.md), [PDF scan canonical](../../data/main_data/canonical/3626_2022_quy_che_dao_tao_dai_hoc_ban_scan.pdf) |

applicability.basis nêu điều hiệu lực 57.1/2010, 47.1/2014 hoặc 51/2022 cùng trang canonical. `requestedRegulationYears=[]` vì năm khóa học không phải yêu cầu một năm quy chế cụ thể. Manifest lưu hash nguồn, schema, tree, dataset và hai đoạn trích chọn lọc; thông tin model/prompt/thời điểm sinh v6 chưa có bằng chứng được ghi UNKNOWN.

## Thay đổi từng ID

Tất cả các dòng đều sửa applicability. Bảng chỉ liệt kê thêm các trường khác; [changelog before/after](../../output/archives/benchmark-history-20261006/gold-scenario-50-candidates-v9.changes.json) giữ đầy đủ nội dung trước và sau để đối chiếu.

| ID | Trường sửa thêm | Lý do / căn cứ chính |
| --- | --- | --- |
| pilot-201 | referenceAnswer, requiredClaims | Nêu rõ ngoại lệ xin đăng ký dưới mức tối thiểu, không kết luận mọi đăng ký dưới 14 đều bị cấm. Căn cứ: Điều 28, Khoản 1; Điều 28, Khoản 1, Điểm a. |
| pilot-202 | — | Giữ nội dung và căn cứ đã đạt review T90; chỉ sửa metadata năm/căn cứ khóa. Căn cứ: Điều 28, Khoản 3, Điểm c. |
| pilot-203 | — | Giữ nội dung và căn cứ đã đạt review T90; chỉ sửa metadata năm/căn cứ khóa. Căn cứ: Điều 28, Khoản 2, Điểm d. |
| pilot-204 | — | Giữ nội dung và căn cứ đã đạt review T90; chỉ sửa metadata năm/căn cứ khóa. Căn cứ: Điều 28, Khoản 5. |
| pilot-205 | coverage, requiredClaims, evidence | Bổ sung parent xác lập phạm vi/nhóm điều kiện vào allOf cùng leaf; không suy phạm vi chỉ từ tên node. Căn cứ: Điều 32, Khoản 1, Điểm a; Điều 32, Khoản 1. |
| pilot-206 | referenceAnswer, requiredClaims | Nhóm ngưỡng/áp dụng cần khoản 2 + điểm b; nêu chính xác loại GPA học kỳ. Căn cứ: Điều 32, Khoản 2; Điều 32, Khoản 2, Điểm b. |
| pilot-207 | — | Giữ nội dung và căn cứ đã đạt review T90; chỉ sửa metadata năm/căn cứ khóa. Căn cứ: Điều 32, Khoản 4. |
| pilot-208 | — | Giữ nội dung và căn cứ đã đạt review T90; chỉ sửa metadata năm/căn cứ khóa. Căn cứ: Điều 32, Khoản 5. |
| pilot-209 | — | Giữ nội dung và căn cứ đã đạt review T90; chỉ sửa metadata năm/căn cứ khóa. Căn cứ: Điều 33, Khoản 1, Điểm b. |
| pilot-210 | question, userContext, referenceAnswer, requiredClaims | Làm rõ GPA học kỳ và cả đạo đức/ý thức tổ chức kỷ luật; giữ phân biệt đủ điều kiện xét với đương nhiên được nhận. Căn cứ: Điều 33, Khoản 4, Điểm a. |
| pilot-211 | coverage, requiredClaims, evidence | Bổ sung parent xác lập phạm vi/nhóm điều kiện vào allOf cùng leaf; không suy phạm vi chỉ từ tên node. Căn cứ: Điều 34, Khoản 2, Điểm b; Điều 34, Khoản 2. |
| pilot-212 | — | Giữ nội dung và căn cứ đã đạt review T90; chỉ sửa metadata năm/căn cứ khóa. Căn cứ: Điều 37, Khoản 2, Điểm a; Điều 37, Khoản 2, Điểm b; Điều 37, Khoản 3. |
| pilot-213 | — | Giữ nội dung và căn cứ đã đạt review T90; chỉ sửa metadata năm/căn cứ khóa. Căn cứ: Điều 43, Khoản 4, Điểm b. |
| pilot-214 | — | Giữ nội dung và căn cứ đã đạt review T90; chỉ sửa metadata năm/căn cứ khóa. Căn cứ: Điều 43, Khoản 9. |
| pilot-215 | — | Giữ nội dung và căn cứ đã đạt review T90; chỉ sửa metadata năm/căn cứ khóa. Căn cứ: Điều 43, Khoản 2. |
| pilot-216 | questionFamilyId | Đồng bộ họ quy tắc gần trùng đã kiểm T90; không coi các biến thể/cross-dataset này là holdout độc lập. Căn cứ: Điều 5, Khoản 2, Điểm d. |
| pilot-217 | — | Giữ nội dung và căn cứ đã đạt review T90; chỉ sửa metadata năm/căn cứ khóa. Căn cứ: Điều 20, Khoản 1, Điểm a. |
| pilot-218 | question, userContext, coverage, referenceAnswer, requiredClaims, evidence | Khóa rõ phạm vi 20 tín chỉ; thêm Điều 20 khoản 1 cho loại trừ, không đánh đồng tổng đăng ký với số được tính. Căn cứ: Điều 21, Khoản 1, Điểm c; Điều 20, Khoản 1. |
| pilot-219 | question, userContext | Nêu rõ hình thức chính quy tại VNU để phù hợp phạm vi đăng ký chương trình thứ hai. Căn cứ: Điều 24, Khoản 1, Điểm a. |
| pilot-220 | question, userContext, coverage, requiredClaims, evidence | Bổ sung parent xác lập phạm vi/nhóm điều kiện vào allOf cùng leaf; không suy phạm vi chỉ từ tên node. Nêu rõ hình thức chính quy tại VNU để phù hợp phạm vi đăng ký chương trình thứ hai. Căn cứ: Điều 24, Khoản 1, Điểm b; Điều 24, Khoản 1. |
| pilot-221 | — | Giữ nội dung và căn cứ đã đạt review T90; chỉ sửa metadata năm/căn cứ khóa. Căn cứ: Điều 25, Khoản 1, Điểm a. |
| pilot-222 | — | Giữ nội dung và căn cứ đã đạt review T90; chỉ sửa metadata năm/căn cứ khóa. Căn cứ: Điều 25, Khoản 2, Điểm a. |
| pilot-223 | — | Giữ nội dung và căn cứ đã đạt review T90; chỉ sửa metadata năm/căn cứ khóa. Căn cứ: Điều 25, Khoản 3. |
| pilot-224 | coverage, referenceAnswer, requiredClaims, prohibitedClaims, evidence | Bổ sung parent xác lập phạm vi/nhóm điều kiện vào allOf cùng leaf; không suy phạm vi chỉ từ tên node. Sửa đáp án và claims tuyệt đối thành diện thông thường; bảo toàn thẩm quyền quyết định trường hợp đặc biệt ở khoản 2. Căn cứ: Điều 26, Khoản 2, Điểm c; Điều 26, Khoản 2. |
| pilot-225 | coverage, requiredClaims, evidence | Bổ sung parent xác lập phạm vi/nhóm điều kiện vào allOf cùng leaf; không suy phạm vi chỉ từ tên node. Căn cứ: Điều 26, Khoản 2, Điểm b; Điều 26, Khoản 2. |
| pilot-226 | — | Giữ nội dung và căn cứ đã đạt review T90; chỉ sửa metadata năm/căn cứ khóa. Căn cứ: Điều 19, Khoản 1, Điểm c. |
| pilot-227 | — | Giữ nội dung và căn cứ đã đạt review T90; chỉ sửa metadata năm/căn cứ khóa. Căn cứ: Điều 36, Khoản 1. |
| pilot-228 | — | Giữ nội dung và căn cứ đã đạt review T90; chỉ sửa metadata năm/căn cứ khóa. Căn cứ: Điều 36, Khoản 2; Điều 38, Khoản 2, Điểm a; Điều 36, Khoản 3. |
| pilot-229 | — | Giữ nội dung và căn cứ đã đạt review T90; chỉ sửa metadata năm/căn cứ khóa. Căn cứ: Điều 32, Khoản 4, Điểm b. |
| pilot-230 | — | Giữ nội dung và căn cứ đã đạt review T90; chỉ sửa metadata năm/căn cứ khóa. Căn cứ: Điều 32, Khoản 4, Điểm c. |
| pilot-231 | — | Giữ nội dung và căn cứ đã đạt review T90; chỉ sửa metadata năm/căn cứ khóa. Căn cứ: Điều 35, Khoản 7. |
| pilot-232 | questionFamilyId | Đồng bộ họ quy tắc gần trùng đã kiểm T90; không coi các biến thể/cross-dataset này là holdout độc lập. Căn cứ: Điều 19, Khoản 2, Điểm c. |
| pilot-233 | question, userContext, coverage, referenceAnswer, requiredClaims | Phân biệt học kỳ lịch với học kỳ được tính; giới hạn kết luận khi không có thời gian loại trừ/ngoại lệ như dữ kiện. Khi đã nêu rõ 13 kỳ được tính, chỉ cần nguồn giới hạn 8+4, không bắt lấy thêm các nhánh nghỉ học không phát sinh trong tình huống. Căn cứ: Điều 16, Khoản 1, Điểm d. |
| pilot-234 | questionFamilyId, question, userContext, referenceAnswer, requiredClaims | Làm rõ trung bình kế hoạch chuẩn thay vì kế hoạch riêng kỳ này, kỳ chính không cuối khóa và các tín chỉ được tính; giữ phép tính 12/27. Đồng bộ họ quy tắc gần trùng đã kiểm T90; không coi các biến thể/cross-dataset này là holdout độc lập. Căn cứ: Điều 21, Khoản 1. |
| pilot-235 | questionFamilyId, question, userContext, referenceAnswer, requiredClaims | Làm rõ trung bình kế hoạch chuẩn thay vì kế hoạch riêng kỳ này, kỳ chính không cuối khóa và các tín chỉ được tính; giữ phép tính 12/27. Đồng bộ họ quy tắc gần trùng đã kiểm T90; không coi các biến thể/cross-dataset này là holdout độc lập. Căn cứ: Điều 21, Khoản 1. |
| pilot-236 | coverage, requiredClaims, evidence | Bổ sung parent xác lập phạm vi/nhóm điều kiện vào allOf cùng leaf; không suy phạm vi chỉ từ tên node. Căn cứ: Điều 28, Khoản 1, Điểm đ; Điều 28, Khoản 1. |
| pilot-237 | coverage, referenceAnswer, requiredClaims, evidence | Bổ sung parent xác lập phạm vi/nhóm điều kiện vào allOf cùng leaf; không suy phạm vi chỉ từ tên node. Làm rõ phạm vi phủ định cho cả cảnh báo và xét kỷ luật; không diễn giải hoặc thành chỉ cần thoát một tình trạng. Căn cứ: Điều 28, Khoản 1, Điểm d; Điều 28, Khoản 1. |
| pilot-238 | coverage, referenceAnswer, requiredClaims, evidence | Bổ sung parent xác lập phạm vi/nhóm điều kiện vào allOf cùng leaf; không suy phạm vi chỉ từ tên node. Giới hạn kết luận ở điều kiện tiếp nhận đang xét, không cấm tuyệt đối mọi quyết định đặc biệt. Căn cứ: Điều 29, Khoản 2, Điểm d; Điều 29, Khoản 2. |
| pilot-239 | coverage, requiredClaims, evidence | Bổ sung parent xác lập phạm vi/nhóm điều kiện vào allOf cùng leaf; không suy phạm vi chỉ từ tên node. Căn cứ: Điều 27, Khoản 2, Điểm e; Điều 27, Khoản 2. |
| pilot-240 | questionFamilyId | Đồng bộ họ quy tắc gần trùng đã kiểm T90; không coi các biến thể/cross-dataset này là holdout độc lập. Căn cứ: Điều 32, Khoản 2, Điểm b. |
| pilot-241 | question, userContext, referenceAnswer, requiredClaims | Ghi chính xác GPA tích lũy; đồng bộ question/context hai học kỳ, không thay đổi kết luận bị chặn bởi kỷ luật. Căn cứ: Điều 36, Khoản 3, Điểm d. |
| pilot-242 | requiredClaims, evidence | Bổ sung heading quyền nghỉ. Locator ev-2 là đoạn cuối khoản 3, không phải quy tắc riêng điểm d; trích nguyên văn đúng đoạn a/b/c từ node, không buộc lấy thêm nội dung nghỉ cá nhân không liên quan. PDF trang 38 đã xác nhận T90. Căn cứ: Điều 36, Khoản 3, Điểm c; Điều 36, Khoản 3, đoạn cuối về các đối tượng ở điểm a, b, c; Điều 36, Khoản 3. |
| pilot-243 | questionFamilyId, question, userContext, requiredClaims | Khóa rõ chỉ có hai nhóm loại trừ trong 40 tín chỉ để đáp án đúng chính xác 34, không chỉ tối đa 34. Đồng bộ họ quy tắc gần trùng đã kiểm T90; không coi các biến thể/cross-dataset này là holdout độc lập. Căn cứ: Điều 17, Khoản 2. |
| pilot-244 | — | Giữ nội dung và căn cứ đã đạt review T90; chỉ sửa metadata năm/căn cứ khóa. Căn cứ: Điều 42, Khoản 3; Điều 42, Khoản 5. |
| pilot-245 | — | Giữ nội dung và căn cứ đã đạt review T90; chỉ sửa metadata năm/căn cứ khóa. Căn cứ: Điều 44, Khoản 1; Điều 44, Khoản 1, Điểm c. |
| pilot-246 | questionFamilyId, requiredClaims, evidence | Bổ sung câu mở khoản 2 xác lập hậu quả buộc thôi học cùng điểm a; giới hạn vẫn cần khoản 1. Không bắt đoạn thông báo địa phương ở trang kế tiếp. Đồng bộ họ quy tắc gần trùng đã kiểm T90; không coi các biến thể/cross-dataset này là holdout độc lập. Căn cứ: Điều 44, Khoản 1; Điều 44, Khoản 2, Điểm a; Điều 44, Khoản 2. |
| pilot-247 | — | Giữ nội dung và căn cứ đã đạt review T90; chỉ sửa metadata năm/căn cứ khóa. Căn cứ: Điều 20, Khoản 3, Điểm a. |
| pilot-248 | — | Giữ nội dung và căn cứ đã đạt review T90; chỉ sửa metadata năm/căn cứ khóa. Căn cứ: Điều 46, Khoản 1, Điểm h. |
| pilot-249 | coverage, requiredClaims, evidence | Bổ sung parent xác lập phạm vi/nhóm điều kiện vào allOf cùng leaf; không suy phạm vi chỉ từ tên node. Căn cứ: Điều 27, Khoản 2, Điểm đ; Điều 27, Khoản 2. |
| pilot-250 | referenceAnswer, requiredClaims, evidence | Thêm scope chiều chuyển vào khoản 2; ngưỡng là trung bình chung các học phần, không tự gọi là GPA tích lũy. Căn cứ: Điều 29, Khoản 1; Điều 29, Khoản 2, Điểm b; Điều 29, Khoản 2. |

## Verification đã chạy

- 50/50 JSON Schema PASS; public load_candidate_cases và evidence_requirement_groups tải đủ 50 câu / 118 claim groups.
- 75 evidence entries / 68 node duy nhất: document/path/hash/page/quote và locator khớp nguồn. Hai quote là fragment nguyên văn được ghi riêng; một locator override có provenance PDF. Không có source fragment lệch Markdown.
- ID/question/claim/evidence không trùng trong case; mọi evidence đều được liên kết trong supportOptions; changelog tái dựng đúng v9 từ v6.
- Kiểm phép tính và tiền đề của 11 tình huống số học/so ngưỡng, cùng các sửa scope, loại GPA và giới hạn kết luận. Kết quả kiểm cấu trúc/số học không được báo thành legal accuracy hoặc Recall.
- V6, v8 user-approved, sáu hash Markdown/PDF, schema/tree không đổi; 171 frozen runtime inputs khớp T87; 43 output fingerprints T85/T86/T87 không đổi. Không gọi mạng/model; không có điểm retrieval/answer mới.

SHA-256 v9: `faf611cff86312e0f12d5b482be68270b6c463bff3702b21ef6b6cbd88472caa`.

[Verification đầy đủ](../../output/archives/benchmark-history-20261006/gold-scenario-50-candidates-v9.verification.json), [manifest](../../output/archives/benchmark-history-20261006/gold-scenario-50-candidates-v9.manifest.json), [plan/acceptance T91](../../tasks/gold-scenario-v9-correction-plan.md). Authoring/verification offline ở tmp/t91 chỉ phục vụ curation; không có rule theo ID/câu hỏi được thêm vào runtime. Artifact bền vững là JSON và báo cáo liên kết ở trên.

## Trạng thái sử dụng gold

**Bản sửa đã hoàn tất; review/chốt cuối của người dùng cho scenario v9 còn pending.** Approval v8 không tự chuyển sang v9. Schema giữ CANDIDATE_UNREVIEWED, quyết định người duyệt nằm ngoài candidate.

Đã gộp họ 234/235 và đồng bộ năm cặp gần trùng/related với pilot200/v8 theo T90; v9 có 49 questionFamilyId. Đây chỉ là các overlap đã xác nhận, không chứng minh đã tìm hết họ ngữ nghĩa. Bộ này đã dùng để phân tích/phát triển hệ thống nên vẫn là development/regression, không phải heldout độc lập dù question đã sửa hoặc người dùng chốt sau đó. Khi làm split cuối phải rà và tách theo họ tình huống, không chỉ theo ID.
