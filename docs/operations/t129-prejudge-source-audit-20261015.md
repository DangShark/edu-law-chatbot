# T129 — Source audit chốt trước judge

15/10/2026, primary assistant trực tiếp rà. Tại checkpoint này generation vẫn
chạy, `judge-reservation.json` chưa tồn tại và chưa có judge scores T129.
Đây là targeted AI source review, không human legal certification hoặc một
nguồn nhãn mới để thay gold/scorer. Không sửa output/gates/prompt đang frozen.

## pilot-146 / T_NEW và A_NEW: câu trả lời được cho qua nhưng có lỗi nghĩa

Post answer nói năm2014 “không vượt quá thời gian tối đa của chương trình thứ hai”.
2014Điều24(6), own canonical node
`node:vnu_qd_5115_2014:attached_regulation:article_24:clause_6`, ghi rõ:

> ... không vượt quá thời gian đào tạo tối đa của chương trình đào tạo thứ nhất.

SourceResolver.resolve_own đã được đọc trực tiếp, khớp Tree hiện hành. Đây là
đổi sai đối tượng của giới hạn thời gian, không chỉ khác cách diễn đạt. Cả hai
response ANSWER và verifier PASS không đủ chứng minh đúng pháp lý. Các điều kiện
tốt nghiệp chung bổ sung không sửa được mệnh đề sai này. Không suy diễn riêng
điều2022 chỉ từ reference; lỗi2014 đã đủ bác việc gọi toàn answer source-correct.

**Disposition trước judge: NOT_FULLY_SOURCE_SUPPORTED.** Nếu judge cho Strict1,
phải báo bất đồng/false-positive candidate, không sửa nhãn/gold hoặc rejudge chọn lọc.

## pilot-114 / T_OLD, T_NEW và N_HYBRID: đáp án đúng bị chặn

Ý hỏi: chương trình chất lượng cao2014 phải nhiều hơn chuẩn ít nhất bao nhiêu
tín chỉ. Draft trả15tín chỉ, đúng2014Điều13(2)(b), node
`node:vnu_qd_5115_2014:attached_regulation:article_13:clause_2:point_b`.
Post của ba conditions là ABSTENTION. T_OLD verifier yêu cầu thêm E2 là
Điều20(1) về số tín chỉ đăng ký học kỳ; đây không phải điều kiện cần để trả
lời ngưỡng thiết kế toàn chương trình. Ghi nhận false completeness demand
ở trường hợp đã đối chiếu, không suy rộng mọi INCOMPLETE_EVIDENCE đều sai.
A_OLD/A_NEW trảANSWER với cùng ý chính, không dùng type này làm semantic score.

## pilot-094: quy tắc loại trừ trực tiếp, không phải thiếu phép tính

2022Điều32(1), node
`node:vnu_qd_3626_2022:attached_regulation:article_32:clause_1`, nêu điểm thưởng
không dùng xếp loại học lực/xác định hạng tốt nghiệp. Điều47(5)(b) đặt Giỏi
ở3,20–3,59. Draft A_NEW/N_HYBRID nói đúng việc không cộng điểm thưởng để nâng
hạng; postABSTENTION với INCOMPLETE_EVIDENCE. Không ghi lỗi CALCULATION_MISSING:
trace thực tế không có mã đó. Việc nguồn đã có và draft đúng ý chính chưa có
nghĩa mọi câu của mọi draft trong condition này đã được rà đầy đủ.

## Ý nghĩa cho bước tiếp

Verifier đang có cả false-negative completeness và released unsupported claim.
Không được chữa bằng “cho tất cả PRE đi qua”, tắt verifier, hạ citation guard,
hay ép chép thêm mọi nguồn trong context. Sau khi đủ pilot/judge, cần phân nhóm
toàn bộ lỗi và chọn một cơ chế chung về phạm vi nghĩa vụ trả lời/claim support;
phải phân biệt với các prototype T113E/T121B đã FAIL/OFF, không đổi tên để chạy lại.
