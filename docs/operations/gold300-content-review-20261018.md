# Rà nội dung bộ 300 câu — căn cứ và đáp án (18/10/2026, T146)

Phạm vi: `data/benchmarks/gold-300-candidates-v1.json` (sha256 `ada60627…f8f7c`, đã khóa T111).
Đây là review do agent thực hiện theo yêu cầu user ngày 18/10, không phải review pháp lý độc lập
của con người. Phần sửa đã được áp dụng sau khi user duyệt, xem mục "Áp dụng".

## Cách làm

1. Kiểm cơ học 541/541 evidence với `data/processed/clean-tree-v1-1.json`: node tồn tại, đúng
   văn bản, trang nằm trong khoảng trang của node, quote là chuỗi con của toàn văn node,
   Điều trong `legalLocation` khớp `nodeId`, mọi evidence đều được claim dùng, năm văn bản của
   evidence nằm trong năm được hỏi. Kết quả: 0 lỗi.
2. Đối chiếu trang với PDF: 2010 (lớp text) và 2022 (bản text hỗ trợ, trang canonical = trang
   hỗ trợ + 1) khớp ở mọi quote tìm được; quote không tìm được do bảng/công thức/xuống dòng, đã
   kiểm thủ công bằng cụm đặc trưng. 2014 là bản scan không có lớp text: chỉ kiểm bằng ảnh
   trang 24 và 42 (khớp). Trang dùng là số trang PDF đếm từ 1, khác số in ở chân trang.
3. Đọc từng câu cùng toàn văn các Điều được trích; tính lại phép tính; rà thêm điều khoản liên
   quan bằng tìm kiếm toàn corpus khi nghi thiếu căn cứ, ngoại lệ hoặc có xung đột nội tại;
   với câu `INSUFFICIENT_EVIDENCE`, tìm lại từ khóa để xác nhận corpus thật sự không có đáp án.
4. Kiểm quy chế áp dụng theo khóa: 3079 cho QH2010–2013, 5115 cho QH2014–2021, 3626 từ khóa
   tuyển sinh 2022 (Điều 57/2010, Điều 47/2014, Điều 51/2022). Không câu nào chọn sai quy chế.

## Kết quả

| Mức | Số câu | Ý nghĩa |
| --- | ---: | --- |
| Đạt | 283 | Căn cứ đúng, đủ cho phạm vi hỏi; đáp án đúng, có căn cứ. |
| Cần sửa | 2 | Thiếu căn cứ khiến đáp án thiếu hoặc gây hiểu sai. |
| Gợi ý nhỏ | 15 | Kết luận đúng; nên bổ sung căn cứ hoặc bỏ chữ thừa. |
| Sai kết luận | 0 | — |

Mọi phép tính đều đúng khi tính lại (ví dụ pilot-013 = 3,20; pilot-017 = 7/120 ≈ 5,83%;
pilot-221 = min(18; 24); pilot-262 = 0,15/2; pilot-284 = 2/3 × 18 = 12).

### Cần sửa

**pilot-008** (tập dev T140): câu hỏi yêu cầu rà *toàn bộ* học phần không tính vào điểm trung
bình. Với 2022, evidence chỉ dùng Điều 5 khoản 2 điểm g (GDTC, GDQP-AN, kỹ năng bổ trợ).
Điều 43 khoản 2 (trang 46) cùng văn bản chỉ ghi GDQP-AN và GDTC, không nhắc kỹ năng bổ trợ.
Đây là mâu thuẫn trong chính văn bản 2022 mà đáp án không nêu, đồng thời prohibited claim
"không được nói kỹ năng bổ trợ được tính" coi Điều 5 là kết luận duy nhất. Đề xuất: thêm
Điều 43 khoản 2 làm evidence; ghi rõ hai điều quy định khác nhau; cân nhắc lại prohibited claim.

**pilot-064** (tập held-out T140): đáp án nói Quy chế 2010 "không ấn định khoảng cách cụ thể"
cho việc công bố thời khóa biểu. Điều này chỉ đúng với Điều 28 khoản 2 điểm b. Cả ba quy chế
còn có quy định "chậm nhất 1 tháng trước khi học kỳ mới bắt đầu" đơn vị phải thông báo thời khóa
biểu và cách thức đăng ký: 2010 Điều 25 khoản 4 (trang 25), 2014 Điều 17 khoản 5 (trang 16),
2022 Điều 18 khoản 5 (trang 16–17). Đề xuất: bổ sung ba căn cứ này và tách hai mốc ("trước
học kỳ" và "trước thời gian đăng ký": 2014 ≥ 2 tuần, 2022 01 tháng).

### Gợi ý nhỏ

| Câu | Loại | Nội dung |
| --- | --- | --- |
| pilot-005 | căn cứ | Phần mở đầu Điều 22/2022 nói thẳng "học tại trường đại học nước ngoài … được xem xét công nhận"; có thể thêm làm căn cứ tương đương. |
| pilot-014 | đáp án | Nên nêu 2014 Điều 23 khoản 3: Thủ trưởng đơn vị quyết định bảo lưu cho từng sinh viên. |
| pilot-039 | căn cứ | Năm điều kiện của 2022 Điều 28 khoản 1 không có evidence; có thể thêm khoản 2 (không xét chuyển ngành từ năm thứ hai). |
| pilot-060 | đáp án | 2022 Điều 7 khoản 1 cũng thêm quy tắc địa điểm cho hệ chính quy, không chỉ vừa làm vừa học. |
| pilot-100 | căn cứ | Ý "ba quy chế đều cấp giấy chứng nhận điểm" nên gắn 2010 Đ51 k3, 2014 Đ43 k3, 2022 Đ46 k3. |
| pilot-203 | ghi chú | Prohibited "… như gold v7 nói" tham chiếu phiên bản cũ. |
| pilot-204 | căn cứ | Nên thêm 2014 Điều 21 khoản 3 điểm c (rút học phần không được vi phạm mức tối thiểu). |
| pilot-216 | đáp án | Câu "không chỉ theo điều kiện không trùng môn" không xuất phát từ câu hỏi; có thể thêm 2010 Đ41 k12. |
| pilot-217 | căn cứ | Ý "thủ trưởng quy định điều kiện đăng ký khóa luận" nên gắn 2014 Điều 20 khoản 8 điểm a. |
| pilot-223 | đáp án | Câu về "thiếu bản chứng chỉ giấy" không liên quan dữ kiện câu hỏi. |
| pilot-233 | đáp án | Câu mở đầu và prohibited về "cap 25 tín chỉ" không xuất phát từ câu hỏi. |
| pilot-236 | ghi chú | Prohibited về "chương trình Nhiệm vụ chiến lược" không có trong corpus lẫn câu hỏi. |
| pilot-241 | ghi chú | Cụm "không gán điều miễn GDQP" và prohibited về Điều 24 nhắm vào lỗi của phiên bản cũ. |
| pilot-244 | ghi chú | Claim/prohibited về "hạn năm ngày làm việc" và "như v7" là dấu vết phiên bản cũ; câu hỏi không nêu mốc này. |
| pilot-248 | ghi chú | Prohibited về "Điều 43 công thức GPA quy định học phần thay thế" là dấu vết phiên bản cũ. |

Các mục "ghi chú" ở nhóm 201–250 (nguồn Gold50 v8) là cụm còn sót từ lần sửa lỗi của phiên bản
trước. Chúng không làm sai kết luận, nhưng có thể làm judge phạt câu trả lời không nhắc tới
một mốc mà câu hỏi không hề nêu.

## Áp dụng (18/10, user duyệt sửa tại chỗ)

User duyệt: "tôi duyệt sửa 2 câu cần sửa vì thiếu căn cứ và 15 câu nên chỉnh nhẹ nhé và lưu thẳng
vào file …gold-300-candidates-v1.json nhé ko cần tạo file khác".

- **Đã sửa 16 câu.** pilot-008 thêm ev-9 (2022 Đ43 k2, trang 46), claim-9 và nêu mâu thuẫn với Đ5
  k2 g; prohibited được viết lại. pilot-064 thêm ev-4…ev-9 (2010 Đ25 k4 + điểm a; 2014 Đ17 k5 +
  điểm a; 2022 Đ18 k5 + điểm a), claim-4…6; đáp án tách hai mốc. Các câu 014, 204 thêm evidence
  và claim. Các câu 039, 060, 100, 217 chỉnh đáp án/claim, nêu điều khoản trong lời văn; câu hành
  vi không thêm evidence để giữ ngữ nghĩa chấm. Các câu 203, 216, 223, 233, 236, 241, 244, 248
  bỏ hoặc viết lại cụm chữ sót từ phiên bản cũ.
- **Không sửa pilot-005.** Thêm đoạn mở đầu Điều 22 làm căn cứ sẽ đi ngược quyết định sửa ngày
  11/10 ([biên bản](pilot-005-source-correction-20261011.md)), vốn đã bỏ căn cứ cả Điều để dùng
  khoản 1–2, và có test khóa quyết định đó. Tôi đã thử thêm, test báo lỗi nên đã hoàn lại.
- **Toàn vẹn dữ liệu.** caseId, caseType, family, câu hỏi và trạng thái candidate không đổi;
  evidence tăng từ 541 lên 550; `sourceScope` tính lại theo tập evidence. Hash
  `ada60627…f8f7c` → `5d94e440483799413e5a94b7065a2df155aff98329642ba2b9f66c33111cd634`. Bản byte
  cũ ở `output/archives/benchmark-history-20261018/gold-300-candidates-v1.pre-t146.json` (thư mục
  bị gitignore, file dataset cũng chưa được git theo dõi).
- **Ràng buộc hash đã chuyển sang hash mới**, đồng thời ghi hash trước: `t140-split-v1.json`
  (thêm `sourceRevision`; dựng lại split cho đúng dev/held-out cũ), `benchmark-usage-ledger-v1.json`
  (chỉ thay hash), approval (`revisions`) và lock (bindings + `revisions`). Các tài liệu lịch sử
  nhắc hash cũ được giữ nguyên.
- **Kiểm tra.** `benchmark-qc` có ledger: 300/300 schema, 550/550 evidence, 0 blocker, nhóm REVIEW
  không đổi so với trước khi sửa. `pytest packages/eval_harness/tests`: 1021 pass, 4 fail, 20 error.
  Chạy lại trên bản byte cũ: 2 fail và 20 error vẫn có sẵn (cần index ngoài repo
  `D:\base_line_KLTN\…`). Thay đổi này chỉ gây thêm 2 fail ở `test_calibration_pilot`, vì
  `docs/evaluation/judge-calibration-fresh-family-plan-v1.json` (dùng pilot-008/014) và kế hoạch
  family v1 đóng băng `sourceSha256` cũ. Chưa sửa bản đóng băng này; đang chờ user quyết định.
- **Quyết định tiếp theo của user (18/10).** (1) Đóng băng lại kế hoạch calibration theo hash mới:
  hai file plan đổi `sourceSha256` và thêm `sourceRevision`; file authored fresh32/pilot32 giữ
  nguyên. Mẫu calibration có đáp án tham chiếu và căn cứ riêng nên không đổi theo dataset.
  `test_calibration_pilot` đạt; toàn bộ eval_harness còn 1023 pass, 2 fail và 20 error trùng với kết
  quả trên bản gốc. (2) Không chấm lại T140–T145.
- **Ảnh hưởng đến kết quả.** Mọi điểm đã báo cáo (T140–T145) được đo trên bản cũ và không chấm
  lại theo quyết định của user. `scripts/maintenance/verify_gold300_merge.py` kiểm byte của lần gộp 06/10, nên chỉ khớp với
  bản lưu trữ.

## Giới hạn

- Trang 2014 chỉ kiểm bằng mẫu ảnh. Phần còn lại dựa vào QC T111 với cây dữ liệu.
- Kiểm "đủ căn cứ" dựa trên toàn văn các Điều được trích và tìm kiếm có chủ đích, không đọc lại
  từng dòng của cả ba văn bản cho mỗi câu.
- Review này không đổi trạng thái `candidateStatus`, `heldOut` hay approval. Nếu sửa dataset
  phải tạo phiên bản mới, khóa lại và chấm lại các hệ thống liên quan (gold standard C4).
