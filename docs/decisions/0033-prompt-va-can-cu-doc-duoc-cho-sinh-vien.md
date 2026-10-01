# ADR-0033: Prompt tiếng Việt và căn cứ đọc được cho sinh viên

## Bối cảnh

Prompt cũ tập trung vào schema/citation nhưng chưa phân biệt rõ dữ kiện tình
huống với quy tắc pháp lý, suy luận kết hợp nhiều nguồn với bịa nội dung, hoặc
thiếu bằng chứng với quy định cấm. Verifier chưa định nghĩa từng cờ đánh giá.
Repair có mã lỗi theo số claim nhưng không nhận bản nháp. Renderer chỉ in mã
E và chuyển mọi phép tính xuống cuối, làm mạch giải thích khó đọc.

## Quyết định

- Năm agent giữ vai trò/schema riêng. Clarification chỉ hỏi thông tin cá nhân
  cần thiết; router quyết định nhu cầu truy xuất, không suy đáp án từ trí nhớ.
  Document scope là tập nguồn tìm kiếm, không tự chứng minh tính áp dụng.
- Generator dùng facts trong question/context và luật trong evidence để kết
  luận. Kết luận có điều kiện, nhiều nguồn hoặc tính toán được phép khi đủ tiền
  đề; phải dẫn toàn bộ căn cứ cần thiết. Thiếu nguồn không chứng minh nguồn
  không có quy định. Không bắt model xuất chuỗi suy nghĩ dài.
- Verifier định nghĩa supported/complete/applicable/granular độc lập; không
  đánh trượt chỉ vì diễn đạt lại hoặc suy luận hợp lệ. Vẫn bác citation sai,
  thiếu tiền đề, điều kiện hoặc phần câu hỏi trọng yếu. Không tự coi ví dụ JSON
  true là nhãn mặc định; không đánh giá vẻ đẹp văn phong bằng các cờ pháp lý.
- Repair nhận previousClaims cùng evidence và feedback; bản nháp là đối tượng
  cần sửa, không phải bằng chứng. Không thêm vòng hoặc lượt LLM cho trình bày.
- Renderer hiển thị hierarchyPath và documentNumber từ citation đã resolve
  trước [E#], giữ đủ các node dù cùng evidenceId và giữ nguyên thứ tự claim,
  kể cả phép tính. Không tự sinh năm, Điều/Khoản hoặc kết luận mới từ node ID.
- Phép tính có nhãn nhưng gộp vào văn xuôi phải qua repair về claim riêng để
  không bỏ qua kiểm số học xác định. Không coi prompt là cơ chế cưỡng chế schema.

## Xác minh và giới hạn

Fixture offline kiểm contract và formatter; live fixture độc lập kiểm hành vi
prompt trên các kiểu câu, không thay thế đánh giá gold/human review. Cùng LLM
sinh và kiểm vẫn có thể mắc lỗi tương quan. Các tối ưu latency cần đo riêng;
thay prompt không hứa hẹn tốc độ. Không sửa tập gold hoặc các quy chế.

Live smoke ngày 23/09/2026 dùng DeepSeek-V4-Flash/FPT, temperature=0. Ba tình
huống với nguồn **giả lập** (tra cứu thủ tục, so sánh ba phiên bản, phép tính kết
hợp ngoại lệ) đều PASS; nội dung được rà lại với fixture. Verifier bác bản nháp
cố ý biến quyền xem xét thành tự động được duyệt; lượt repair riêng sửa đúng lỗi.
Clarification không hỏi hồ sơ cho lời chào; router chọn Standard cho thủ tục
đơn lẻ và Hierarchical cho câu liên kết thời gian nghỉ/thời hạn/điều kiện; General
trả không citation. Đây là chín kiểm tra chức năng, không phải độ chính xác gold.
Lần smoke đầu phát hiện phép tính gộp trong văn xuôi lọt kiểm xác định; đã thêm
test RED/GREEN, chặn dạng này và chạy lại smoke với phép tính tách riêng.
Không đo lại latency end-to-end trên index thật hoặc kiểm giao diện trình duyệt
trong lát này; không dùng thời gian fixture nhỏ để kết luận hệ thống nhanh hơn.
