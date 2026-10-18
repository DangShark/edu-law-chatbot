# T116D — rà nguồn và khóa hai batch trước live

Ngày13/10/2026. Quyền: ADR0077 (AI review được user giao) và ADR0078 (một
instructionV2, hai batch có điều kiện). Chưa có inference V2 khi ghi biên bản này.

## Nguồn và nhãn

Batch đầu giữ nguyên32input/reference/nhãn của LEGACY; chỉ profile/prompt hash
khác. Batch xác nhận có32controls từ8families khác, chọn theo metadata trước
authoring/live:002,003,004,006,008,012,014,016. Curated development, không random
hoặc held-out. Mỗi family4variants,2Strictpositive/2negative; tổng16/16.

Root và `t116d_fresh_source_review` đã xem17trang canonical và rà toàn bộ8reference,
32variants/labels trước live. Đây là hai lượt AI review, không phải human review
hay chứng nhận đúng pháp lý. Không dùng verifier/judge outputs để tạo nhãn.

| Canonical PDF | Trang PDF (1-based) đã xem |
|---|---|
|3079/2010|5,29,44,48,54|
|5115/2014|6,19,23,38,41,47|
|3626/2022 scan|5,19,44,47,48,53|

Ảnh/audit: `tmp/pdfs/t116d-fresh-20261013/pages.json`. Không phải tìm kiếm âm tính
toàn corpus. Literal node spans, document/path/page/hash được resolver kiểm;
freeze giữ SHA của3PDF/Tree/Graph/Mapping. Canonical không sửa.

Các điểm đã chốt: lưu đề/đáp án/bài thi≥2năm từ ngày thi; khóa luận5–10tín chỉ
theo chương trình;8,4→B+; buộc thôi học khi2kỳ liên tiếp không đăng ký. GPA cần
giữ qualifier D trở lên/tự chọn tự do, học phầnP được chỉ định, I/X tạm thời;
không suy mọi học phần ngoại ngữ đều bị loại. Phạm vi áp dụng giữ ngoại lệ Giám
đốc ĐHQGHN xem xét. Tương đương học phần giữ80%/50% và điểmD ngành thứ nhất;
rút theo nhu cầu tuần5 kỳ chính khác nhánh bắt buộc giảm tải.

Phản biện độc lập không tìm sai nội dung/nhãn. Một aside không cần thiết về
43(2)/2022 trong reference008 đã bỏ trước freeze vì không có witness trong
context; không đổi đáp án/labels theo điểm chấm. Hai phép tính trung gian sai
nhưng final rõ đúng có nhãn[1,0,1]; citation sai thuộc tính[0,1,1]; thiếu thành
phần câu trả lời nhưng các claim đã nêu đúng là[1,1,0]. Ba axes độc lập theo§5.1.

## Khóa và gate

- Development: `tmp/t116/v2-development-freeze-v1/`, manifestSHA
  `0060a3fa4a8f1cd1bf290b9f1161cc9fcda1ede51aefbeea12f9aeacd3a94665`.
- Confirmation: `tmp/t116/v2-confirmation-freeze-v1/`, manifestSHA
  `80fa4df2b43c93b9053c38786d804bcc66f55f300f00e69667cacde444d4395c`.
- Cả64AI_REVIEWED, humanReviewedfalse,32uniqueinputs/batch,8families/batch
  không giao nhau. Nhãn/rationale/lineage không vào payloadjudge.
- DeepSeek official/deepseek-flash/temp0/output2048/thinkingdisabled, cùngrubric.
  StrictFA0/16,FR≤2/16,0errors cho mỗi batch; tối đa2attempt/input64/batch128total.
- Runner chỉ chạy confirmation khi developmentPASS; manifest snapshots khóa
  trước batch1 và kiểm lại trước batch2/cuối run, không cho refreeze sau thấy điểm.
- Mọi raw attempts/scores giữ; không selective rejudge/relabel/lowerbar/default
  promotion hoặc mở final. Legacy gateFAIL vẫn nguyên lịch sử.

## Kiểm chứng trước live

RED→GREEN profile/defaultidentity/schema consistency/profile binding/conditional
gate/CLI. Mutation RAM đảo điều kiệnPASS bị3test bắt, source file không đổi.
Rà code độc lập tìm một lỗi ranh giới: packet confirmation có thể refreeze
giữa hai batch; đã bổ sung snapshot guard và regressionRED→GREEN6PASS.
Không API/key/`.env` được đọc/in trong chuẩn bị; inference chỉ qua CLI đã duyệt.
