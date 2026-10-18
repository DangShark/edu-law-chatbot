# T93 — Sửa 23 bản ghi pilot200 theo review nguồn T92

Cập nhật liên kết T95: ba dataset riêng đã gộp và xóa; link dataset dưới đây
trỏ file 300 hiện hành. Phạm vi/hash/caseId trong báo cáo vẫn là nguồn lịch sử;
tra [mapping T95](gold-300-merge-20261006.manifest.json) trước khi đối chiếu.

Ngày 06/10/2026. **CORRECTION_COMPLETE / PILOT200_V2_HUMAN_REVIEW_PENDING**.

Đã tạo [gold-pilot-200-candidates-v2.json](../../data/benchmarks/gold-300-candidates-v1.json), sửa đúng 23 ID REPAIR từ [T92](gold-pilot-200-source-review-20261006.md). 177 bản ghi còn lại bằng nguyên bản. Giữ đủ 200 ID, thứ tự, familyId, dữ kiện người hỏi, cohort và requestedRegulationYears; nêu năm 2022 trong câu 125 để khớp metadata đã có. Bản gốc đã dùng benchmark được giữ nguyên, không xóa hoặc tự chuyển các lần chạy sang v2.

## Kiểm tra cuối và giới hạn

- 200/200 JSON Schema và public loader hợp lệ; 181 câu có căn cứ / 19 câu clarification hoặc thiếu bằng chứng.
- 380/380 evidence entries đúng node/document/path/hash/page; quote khớp node và là đoạn liên tục trên đúng trang Markdown được khai báo.
- 367 nhóm claim có căn cứ, 405 requiredClaims tổng cộng kể cả câu không-grounded. Liên kết allOf không bị đứt, không có evidence mồ côi.
- Kiểm đọc lại 23 sửa theo nguồn; 200 change records tái dựng chính xác v2 từ bản gốc. Không bắt mọi ancestor, chỉ thêm đoạn parent cần chứng minh quyền, hậu quả hoặc phạm vi.
- Sáu hash Markdown/PDF và 432 protected inputs không đổi, gồm runtime/config/index/schema, bản pilot gốc, v8/v9/v6, kết quả cũ và audit T92 được khóa. Không gọi Modal, model, judge hoặc đo benchmark mới.

Đây là kiểm dữ liệu của assistant và verification offline, **không phải Recall/Accuracy chatbot hoặc human approval**. Pilot200 đã dùng để phát triển hệ thống nên v2 là development/regression, không trở thành independent held-out. Chưa biết đầy đủ provenance model/prompt đã sinh dataset; không tự bổ sung thông tin đó. User cho phép sửa không được ghi thành user đã chốt bản v2.

## Nội dung sửa

| ID | Sửa theo nguồn |
| --- | --- |
| pilot-006 | Thêm mở đầu khoản buộc thôi học, ghép với điều kiện không đăng ký 2 học kỳ liên tiếp. |
| pilot-011 | Hai quote parent cảnh báo đổi thành riêng đoạn cuối liên tục. |
| pilot-015 | Chọn riêng quy tắc chia đều điểm thưởng; locator là đoạn cuối khoản 2, không riêng điểm b. |
| pilot-018 | Thêm mở đầu quyền xin nghỉ/bảo lưu; bỏ đoạn học trở lại không liên quan; bổ sung claim kết luận đủ điều kiện xin nghỉ. |
| pilot-037 | Chọn đoạn cuối liên tục về trả nợ I, tiếp tục học và ngoại lệ. |
| pilot-056 | Chọn riêng giới hạn điểm công bố/sở hữu trí tuệ; locator đoạn cuối khoản 2. |
| pilot-066 | Thêm hai mở đầu xác lập chính quy và vừa làm vừa học năm 2010. |
| pilot-068 | Làm rõ chỉ so sánh khoản 2 thông thường, năm 2010 là trường công lập; nói chính xác loại GPA. |
| pilot-076 | Thay evidence sai về xếp hạng bằng khoản quy định thông tin ghi trên bằng. |
| pilot-087 | Thêm mở đầu xác lập mức I, không chỉ dẫn trường hợp ốm/thi được cho phép. |
| pilot-091 | Thêm mở đầu về cảnh báo học vụ; giữ dữ kiện đơn vị chọn tiêu chí và phép tính 10/18. |
| pilot-092 | Thêm mở đầu buộc thôi học, ghép với hết hạn nghỉ mà không có đơn học lại. |
| pilot-125 | Nêu rõ Quy chế 2022, phạm vi khoản 3 chuyển từ nước ngoài và ngôn ngữ của chương trình. |
| pilot-126 | Giới hạn nhóm chuyển trường khoản 3; bỏ đoạn bảo lưu học phần không thuộc căn cứ miễn kiểm tra. |
| pilot-128 | Thêm mở đầu quyền xin nghỉ/bảo lưu, ghép với điều động đại diện quốc gia. |
| pilot-142 | Bỏ ý thẩm quyền quy định giá trị hệ số không được hỏi và chưa có trong evidence. |
| pilot-149 | Hỏi đúng mốc giải quyết đơn; không biến thành hạn nộp; locator và quote là đoạn cuối khoản. |
| pilot-151 | Thêm căn cứ lựa chọn một hoặc hai tiêu chí; không coi ngưỡng là tự động áp dụng ở mọi đơn vị. |
| pilot-152 | Thêm căn cứ lựa chọn tiêu chí ở cả hai quy chế, bảo toàn so sánh F tồn đọng và tỷ lệ 50%. |
| pilot-153 | Thay hai quote ghép bằng đoạn cuối liên tục về tối đa 2 lần liên tiếp. |
| pilot-169 | Thêm mở đầu không được xem xét chuyển về VNU, ghép với điều kiện kỷ luật. |
| pilot-179 | Chọn riêng đoạn lựa chọn tiêu chí cảnh báo liên tục; giữ tính toán 1,59 < 1,60. |
| pilot-196 | Hỏi con số phần trăm/khấu trừ ghi trực tiếp; giữ quyền trả lại học phí, bỏ cấm tuyệt đối diễn giải 100%. |

Số bản ghi đổi theo trường (các nhóm có giao nhau): `coverage`: 9, `requiredClaims`: 15, `evidence`: 21, `question`: 5, `applicability`: 3, `referenceAnswer`: 7, `prohibitedClaims`: 5, `sourceSearchPlan`: 1.

Không thêm yêu cầu tối đa hai lần cảnh báo vào claim của 151/152 vì câu hỏi này so sánh ngưỡng; đoạn quote có nội dung đó nhưng claim mới chỉ kiểm phạm vi lựa chọn tiêu chí. Ba claim mới của 018/151/152 lần lượt thể hiện kết luận xin nghỉ và điều kiện áp dụng, không phải ba điểm trả lời mới do thay runtime.

## Các điểm cần đọc khi chốt dữ liệu

- **068:** loại trừ trường hợp đặc biệt/quốc tế; tránh biến một nhóm điều kiện của khoản 2 thành toàn bộ điều kiện chuyển trường.
- **125/126:** bậc 4 và miễn kiểm tra thuộc nhóm khoản 3 Điều 29/2022; không coi là điều kiện của mọi chuyển trường hoặc tự động đủ để được nhận.
- **149:** văn bản nêu mốc giải quyết đơn. Năm 2010: hai tuần trước học kỳ mới; 2014/2022: hai tuần trước hết hạn nghỉ. Không suy thêm một hạn nộp độc lập.
- **196:** giữ nhãn INSUFFICIENT_EVIDENCE cho thông tin con số %/khấu trừ viết trực tiếp. Quyền được trả lại học phí có trong cả ba quy chế. Diễn giải quyền trả lại không bị bác bỏ chỉ vì văn bản không viết chữ “100%”; cần phân biệt diễn giải với khẳng định đó là một con số được ghi trong văn bản. Có trace tìm toàn corpus và đọc điều rút học phần/kinh phí, không lấy tìm từ khóa đơn thuần làm chứng minh pháp lý.
- **Locator đoạn cuối khoản:** năm entry 015/ev-2, 056/ev-1 và 149/ev-1–3 được lưu override vì index gắn đoạn cuối vào point con. Giữ node để tái lập retrieval, mô tả locator đúng phạm vi pháp lý; không sửa index để làm đẹp điểm.

## Artifact và tái kiểm

- [200 before/after và lý do](../../output/archives/benchmark-history-20261006/gold-pilot-200-candidates-v2.changes.json).
- [200 review records và trạng thái chốt riêng](../../output/archives/benchmark-history-20261006/gold-pilot-200-candidates-v2.review-records.json).
- [Manifest/hash nguồn, input được bảo vệ, quote/locator](../../output/archives/benchmark-history-20261006/gold-pilot-200-candidates-v2.manifest.json).
- [Các đoạn nguồn bổ sung](../../output/archives/benchmark-history-20261006/gold-pilot-200-candidates-v2.source-checks.json).
- [380 evidence checks](../../output/archives/benchmark-history-20261006/gold-pilot-200-candidates-v2.evidence-checks.json).
- [Trace riêng câu 196](../../output/archives/benchmark-history-20261006/gold-pilot-200-candidates-v2.negative-search.json).
- [Verification PASS](../../output/archives/benchmark-history-20261006/gold-pilot-200-candidates-v2.verification.json).

Lệnh tái kiểm trong workspace hiện tại (script QC tạm không phải runtime của chatbot):

```powershell
$env:PYTHONIOENCODING='utf-8'
.venv/Scripts/python.exe tmp/t93/verify_corrections.py
```

Nếu script tạm được dọn, `changes.json` vẫn giữ đủ changedFields/before/after của 200 ID để tái dựng dữ liệu, manifest lưu hash và đầu vào verification; dùng API công khai `load_candidate_cases`, `evidence_requirement_groups`, `SourceResolver` và JSON Schema để tái kiểm. Không có sửa business logic trong script QC.

Các kết quả retrieval trước đây vẫn thuộc hash dataset cũ. Với 16 evidence entries và 3 nhóm claim grounded bổ sung, không được ghép điểm cũ với gold v2 hoặc khẳng định hiệu quả RAG tăng từ lần sửa dữ liệu này.

SHA-256 v2: `646c1f3fec40217e64b3c3b4c93f20eaf27392f119fb18b00ccf55cee2f3db4a`.

SHA-256 bản gốc giữ nguyên: `633ed378e2c014ad480e311983c18a1d4c0ba9475259f8a76e6f56a2b8488df8`.
