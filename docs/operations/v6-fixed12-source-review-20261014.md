# T117D — rà căn cứ fixed12 trước inference

14/10/2026. Reviewer: USER_DELEGATED_AI theo quyền user; không HUMAN_REVIEWED.
Selection metadata-only giữ đúng protocol v5/v6; chưa có output development mới
hoặc fixed12 khi rà. Source packet: `tmp/t117/v6-fixed12-source-20261014.json`;
random24: `tmp/t117/v6-random24-selection-20261014.json`.

Đã đối chiếu 25 evidence entries với resolver của citation-tree canonical và
xem trực quan 20 trang PDF (chỉ số PDF bắt đầu1), ảnh tại
`tmp/t117/fixed-source-pages/`. Context dùng nguyên điều liên quan, giữ điều kiện,
ngoại lệ và các mức đối chứng; quote kiểm nguyên văn sau chuẩn hóa whitespace.
Đây là kiểm source packet cho chẩn đoán, không tái phê duyệt gold300.

| Case | Căn cứ / trang PDF | Kết quả rà phạm vi |
|---|---|---|
| 002 | 2010 Điều43(8),44 | Ít nhất hai năm kể từ ngày thi; khác tài liệu lưu vĩnh viễn. |
| 119 | 2014 Điều37(2)(đ),37 | Mất bài thi nằm dưới tiêu đề Cảnh cáo; context giữ cả tiêu đề. |
| 042 | 2010 Điều30(1)(a),29 | Người nước ngoài được miễn toàn bộ chương trình GDQP-AN. |
| 215 | 2022 Điều25(1–4),24 | VLVH văn bằng hai: ≥80%/≥D; 50–<80% không bảo lưu; thẩm quyền đơn vị. |
| 146 | 2014 Điều24(6),25;2022 Điều26(7),25 | Tốt nghiệp chương trình thứ nhất, giới hạn tối đa và đăng ký trước ít nhất2năm của2022. |
| 142 | Điều8 ba bản,2010:8/2014:9/2022:8 | h1 học lần đầu,h2 học lại,h3 cải thiện,h4 tự chọn tự do; không suy hệ số số học. |
| 029 | 2010 Điều43(3),43;2014 Điều35(3),36;2022 Điều38(3),40 | Thi chính ít nhất1tháng; phụ ít nhất1tuần, cả ba bản. |
| 073 | 2010 Điều50(2),49;2014 Điều42(2),43;2022 Điều45(2),48 | Tích lũy ở2010, học kỳ ở2014/2022; không đổi thành hạng tốt nghiệp. |
| 077 | 2010 Điều30(1)(c),30 | Hoàn thành nghĩa vụ quân sự chỉ miễn thực hành kỹ năng quân sự, vẫn kiểm tra/thi. |
| 094 | 2022 Điều32(1),32 và Điều47(5)(b),50 | Thưởng không dùng hạng tốt nghiệp;3,58 thuộc Giỏi. Giữ cả điều47 với ngoại lệ hạ hạng. |
| 179 | 2014 Điều41(1),42 | Năm ba dưới1,60; quyền chọn tiêu chí của đơn vị có trong context; câu đã cho tiêu chí áp dụng. |
| 256 | 2010 Điều32(1–2),31 | Nhóm trường công lập Hà Nội dùng2,50; không nhầm ngưỡng2,00 của sinh viên VNU. |

Phần `cases` gửi generation chỉ có question/context/literal evidence/metadata và
question parts. Source audit/review, reference, required claims không gửi vào
generation. Mọi source context dưới36.000bytes kể cả JSON metadata bảo thủ.
Thứ tự article theo node ID được khóa trước inference, không chọn theo kết quả.
Final execution overlay pin packet, lựa chọn audit và receipt này cùng code.
