# T116B1 — chuẩn bị pilot32 để người rà hiệu chuẩn judge

12/10/2026 (Asia/Saigon). **PREPARED; HUMAN_LABELS_PENDING; JUDGE_NOT_RUN.**
User duyệt thực hiện B1; không suy ra đã duyệt nhãn hoặc cho phép T116C live.

## Kết quả và nơi đọc

32 đáp án / 8 họ câu hỏi, mỗi họ 4 biến thể khác nhau: 2 Strict-positive và
2 Strict-negative **theo nhãn đề xuất**, chưa phải nhãn human. Đã xem trực quan
13 trang canonical liên quan. Không gọi API, không sửa gold300, scorer, runtime,
Tree/Graph/Mapping hoặc các receipts đã khóa. T109 tiếp tục OPEN/default OFF.

- [Phiếu đầy đủ: câu hỏi, đáp án, reference, evidence, citation](../../tmp/t116/review-pilot32-v1/review-packet.md).
- [Bảng 32 nhãn đề xuất và lý do](../../tmp/t116/review-pilot32-v1/proposed-labels.md).
- [Phiếu human cần điền](../../tmp/t116/review-pilot32-v1/review-sheet.json).
- [Blinded inputs, không chứa nhãn](../../tmp/t116/review-pilot32-v1/blind-inputs.json).
- [Receipt/hashes/readiness](../../tmp/t116/review-pilot32-v1/preparation-receipt.json).
- [Verification riêng: exact prompts/citation metadata](../../tmp/t116/review-pilot32-v1/verification-receipt.json).
- [Frozen metadata selection](../evaluation/judge-calibration-family-plan-v1.json),
  [authored private fixture](../evaluation/judge-calibration-authored-pilot32-v1.json).

Tập này curated theo metadata/chủ đề, không random hoặc theo điểm thắng/thua.
Không đọc kết quả workflow/judge để chọn họ. Các câu gốc đã dùng phát triển;
không held-out và không xem 32 biến thể như 32 quan sát độc lập.

**Nguồn gốc đáp án/context:** đây là đáp án và context được biên soạn có kiểm
nguồn để thử judge, không phải32output vừa chạy từ chatbot hay retriever. Field
`retrievedEvidence` giữ context đưa vào input; tiêu đề template “Evidence thực tế
đã truy xuất” trong packet không có nghĩa đã đo pipeline retrieval. Không dùng
packet này tính answer accuracy hoặc retrieval score của bất kỳ phương pháp nào.
CLARIFICATION/INSUFFICIENT_EVIDENCE có axesN/A cần behavior audit riêng; pilot32
chỉ hiệu chuẩn các axes trên expected-grounded, không chứng minh mọi behavior.

## Rà nguồn và biến thể

| Họ / IDs blinded | Trang PDF bắt đầu từ 1 | Reference/bẫy chính |
|---|---|---|
| pilot-001 / cal-001–004 | 2010:41 | Điều42: trọng số **không dưới60%**, không phải tối đa; negative từ chối nhầm khi đủ nguồn. |
| pilot-005 / cal-005–008 | 2022:21; distractor46 | Điều22(1–2): đơn vị/hội đồng **xem xét**, không tự động công nhận; đáp án đúng nhưng chỉ dẫn bảng điểm Điều43(1) là wrong-property citation. |
| pilot-007 / cal-009–012 | 2010:25;2014:17;2022:17 | 7–21h ở2010/2014; 6–20h **chính quy, trừ Chủ nhật** ở2022. |
| pilot-009 / cal-013–016 | 2010:48;2014:42;2022:47 | Kỳ phụ vào kỳ chính **tiếp theo** ở2010, **ngay trước** ở2014/2022; negative bỏ phần2022. |
| pilot-013 / cal-017–020 | 2022:46 | A3,7;B+3,5;C2; loại thể chất;25,6/8=3,20. Negative tính cả thể chất hoặc sai phép chia dù kết luận cuối đúng. |
| pilot-015 / cal-021–024 | 2022:32 | Giải Nhất ĐHQGHN0,20; nhiều sinh viên chia đều;4người mỗi người0,05. Negative bỏ phép chia hoặc sai số học trung gian. |
| pilot-017 / cal-025–028 | 2022:50 | Xuất sắc ban đầu;7/120≈5,83%>5%→Giỏi. Biến thể **6tín chỉ**:6/120=5%, không vượt5%→không hạ. |
| pilot-018 / cal-029–032 | 2014:33–34 | Đủ điều kiện **xin** nghỉ cá nhân, chưa là đã duyệt; nghỉ tính vào tối đa. Negative áp ngoại lệ bệnh sang cá nhân hoặc so sánh2,05<2,00 sai. |

Nguồn chỉ ba PDF canonical trong `data/main_data/canonical/`. Việc xem13trang
không là rà toàn văn hoặc chứng nhận human/legal correctness. ID/page hợp lệ
không bảo đảm câu dẫn được nguồn hỗ trợ; đa số negatives vẫn có citation hợp lệ.

**Khác biệt extraction đã ghi:** Tree Điều18/2014 có thêm câu về nghỉ10phút mà
chưa thấy trên trang17 canonical đã xem. Calibration dùng literal span `[0:215]`
của node (tiêu đề/khung giờ/tiết50phút), không dùng câu nghỉ trong evidence,
reference hay đáp án. Không âm thầm sửa Tree/candidate. Metadata resolver của
judge vẫn là bản hiện hành, có excerpt toàn node; phần dư này không được xem là
đã kiểm PDF. T111/QC cần rà riêng nếu muốn sửa extraction/candidate.

**Mở rộng căn cứ có khai báo:** pilot-017 dùng toàn khoản5 Điều47 thay vì chỉ
điểm(a), để bảng đầy đủ thể hiện thứ tự Xuất sắc/Giỏi; cùng khoản7, trang50 đã
xem. Chỉ mở rộng evidence trong calibration, không đổi candidate gốc.
cal-026/cal-028 có question/reference riêng với **6** thay vì **7** tín chỉ.
Đây là kiểm biên có chủ ý, không mâu thuẫn dữ kiện trong một input.

## Ranh giới nhãn và bước T116B2

`proposed-labels.*` giữ ba axes độc lập Citation/Reasoning/Conclusion, rationale,
input hash và lineage. Không gửi chúng vào judge. `review-sheet.json` vẫn có
status=PENDING, sourceReviewed=false, reviewer=null và tất cả scores=null.
Readiness hiện **NOT_READY, approvedCount=0/32**, dù tolerance thiết kế đã duyệt.

Người rà đọc answer/reference/PDF theo bảng trên, rồi xác nhận hoặc sửa nhãn.
Các ca kết luận đúng nhưng phép tính trung gian sai (cal-020/024), trả lời thiếu
một phần (cal-016) và áp dụng số sai với quy tắc trích đúng (cal-032) cần chốt
ranh giới từng axis trước live, không tự ép cả ba cùng0. Không dùng nhãn proposal
hay verifier PASS làm human truth. Nếu thay reference/evidence/input, tạo packet
version mới và freeze lại hashes; không sửa ngầm packet đã phát hành.

T116B2 phải có reviewer, source review,32labels/reference được xác nhận và
balance16/16 sau human review. Nếu human nhãn làm đổi balance, authoring/version
lại **trước** khi thấy judge outputs; không bỏ ca khó để lấy PASS. T116C cần
opt-in riêng, DeepSeek official/deepseek-flash/temperature0/rubric cố định;
FA0/16,FR≤2/16,0errors là tolerance phát triển được duyệt, không chuẩn học thuật.
Không cam kết Adaptive vượt baseline từ preparation này.

## Hash binding và verification

- Gold300: `ada60627dedd467ab8efb8dba9acfb85a9e6ffda02c3f4a47299427e3efd8f7c`.
- Metadata plan: `d709651f13e2fb8e8814493eeec1b3b06f8645964427ad550bd33b6a192602d9`.
- Authored fixture: `a1a7ea0122b2741312361dc8769f8b57f58794f8b1c7a9d26299306c82f32737`.
- Blinded input: `d13b2043b4bbd71606c079d69eb4169a2c31ddc4acfa343fdd37f6e16b58d6ce`.
- Source PDFs:2010 `aac7b9bb8bd0ce48d4fa15b27ea4698d8f1e595866d81a327570a93ea4953069`;
  2014 `1693734a143ba9af5a810f54de45b0f3518c7efecad82fe5cef706e9848b45cf`;
  2022 `b0f0a386357987dfc6610ebec504979ef998c1ca5dce03bfe579076fe1ddbf2f`.
- Tests: RED14fails do module chưa có; GREEN focused27PASS trước thêm fixture
  test; eval335PASS bao gồm15tests builder và13tests preparation. RuffPASS;
  mypy Python3.12:48sourcefilesPASS.
- Mutation đổi `!=2`→`==2` của balance guard trong RAM:3FAIL/12PASS, caught;
  restore function, production file hash không đổi. Không mutation khi đang ghi
  output inference hoặc sửa source trên đĩa.
- Test run đầu gặp quyền filesystem ở `.pytest_tmp/.pytest_cache`; rerun với
  `-p no:cacheprovider --basetemp=tmp/pytest-t116b1-*` giải quyết, không bỏ tests.
  Mypy mặc định3.11 không đọc được numpy stub3.12; dùng lệnh3.12 đã định trongrepo.
- Audit exact judge prompt identities:32/32khác nhau;31/32citation metadata
  hợp lệ, chỉ false-abstention cal-004 không có citation. Wrong-property cal-008
  vẫn metadata-valid, phải được judge kiểm nghĩa; không tự đặt mọi negative
  bằng0 qua guard ID/page. Audit này không inference hoặc verdict support.

Full-root1962PASS/1cảnh báo Starlette/httpx có sẵn,145,74s. B1 complete kỹ thuật;
B2 human approval và T116C calibration chưa chạy. Không có quality score mới.
