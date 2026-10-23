# T160 — Đặc thù và mức kế thừa của ba quy chế đào tạo VNU: 2010, 2014, 2022

Ngày khảo sát: **22/10/2026**. Phạm vi: đúng ba Markdown user chỉ định trong `data/interim_markdown/documents/`. Đây là khảo sát mô tả nguồn, không sửa dữ liệu, không gán nhãn benchmark, không thay đổi hệ thống RAG.

## 1. Kết luận trực tiếp

**Nhận định “ba bản có nền chung, kế thừa rồi bổ sung/sửa đổi và đổi cách diễn đạt” là có cơ sở, đặc biệt với 2014 → 2022. Nhưng nhận định “chủ yếu chỉ khác cách dùng từ, quy định nhìn chung không đổi” không phù hợp với bằng chứng.**

- **Về khung chủ đề:** mức kế thừa cao. Tất cả 47 Điều của bản 2014 đều tìm được Điều tương ứng theo chủ đề chính trong bản 2022; 2022 có thêm bốn Điều riêng. Đây là đối ứng chủ đề, không phải 47 Điều giữ nguyên nội dung.
- **Về cấu trúc pháp quy:** không đồng nhất. 2010 có 11 chương/57 Điều; 2014 có 9 chương/47 Điều; 2022 có 9 chương/51 Điều. Số Điều, khoản, điểm không phải định danh ổn định xuyên phiên bản.
- **Về câu chữ:** 2014–2022 gần nhau nhất. Độ trùng cụm 5 từ toàn thân quy chế khoảng **72,0%**, so với **42,5%** cho 2010–2014 và **36,8%** cho 2010–2022. Công thức và giới hạn ở mục 4.
- **Về nội dung điều chỉnh:** có thay đổi đáng kể về đối tượng, điều kiện, giới hạn số tín chỉ, cảnh báo/buộc thôi học, thời gian học, học đồng thời hai chương trình, tính điểm và công nhận tốt nghiệp. Một câu bổ sung ngắn có thể làm đổi kết quả áp dụng dù phần còn lại của Điều gần như giữ nguyên.

Không thể suy từ phép đo chữ rằng “72% pháp lý không đổi”, hoặc “28% quy định đã sửa”. Khảo sát này không có nhãn chuyên gia cho toàn bộ mệnh đề quy phạm để tính tỷ lệ đó.

## 2. Nguồn, phạm vi và cách kiểm tra

### 2.1. Ba đầu vào

| Năm | Quyết định | Markdown | Số trang PDF canonical |
|---|---|---|---:|
| 2010 | 3079/QĐ-ĐHQGHN, 26/10/2010 | [2010](../../data/interim_markdown/documents/vnu_qd_3079_2010.md) | 55 |
| 2014 | 5115/QĐ-ĐHQGHN, 25/12/2014 | [2014](../../data/interim_markdown/documents/vnu_qd_5115_2014.md) | 50 |
| 2022 | 3626/QĐ-ĐHQGHN, 21/10/2022 | [2022](../../data/interim_markdown/documents/vnu_qd_3626_2022.md) | 53 |

Số trang là số trang **file canonical**, không phải số in trên trang hay số trang riêng phần quy chế. Bản 2010 trích từ tập văn bản nên số in trên trang khác vị trí PDF. Bản text hỗ trợ 2022 không phải văn bản thứ tư.

**Ranh giới đo:** thân quy chế từ Chương I đến hết Điều cuối. Không tính ba Điều của quyết định ban hành, YAML metadata, comment provenance/hash, header lặp và mục lục cuối bản 2014. Giữ nội dung bảng, số liệu, công thức và đoạn mở đầu không đánh số. Nối bốn tiêu đề xuống dòng chỉ trong bộ đo: 2010 Đ13/Đ30, 2022 Đ24/Đ27. Không sửa Markdown nguồn.

### 2.2. Trình tự và mức kiểm chứng

1. Kiểm toàn bộ 155 tiêu đề Điều, danh mục chương và chuỗi số Điều; lập đối ứng theo chủ đề chính, xét gộp/tách/chuyển vị trí.
2. Đọc đối chiếu các cụm nội dung; kiểm sâu các điều kiện và con số ở mục 6, cùng các chuyển cấu trúc khoản/điểm ở mục 5. Ma trận ở phụ lục bao phủ toàn bộ Điều; không có nghĩa đã adjudicate từng mệnh đề pháp lý của 155 Điều.
3. Đếm marker khoản/điểm trong Markdown; kiểm số khoản tăng liên tục từ 1 trong từng Điều có khoản đánh số. Đếm marker không thay thế kiểm định extraction toàn văn bằng chuyên gia.
4. Đo trùng chữ tất định, không dùng embedding/LLM hay graph correspondence hiện có để làm bằng chứng độc lập.
5. Kiểm trực quan bảy trang PDF canonical: 2010 PDF p48/p49; 2014 PDF p21; 2022 PDF p18/p24/p47/p50. Các trang này xác nhận những dẫn chứng quan trọng về học vụ, xếp loại, rút học phần, giới hạn đăng ký, hai chương trình và hạ hạng tốt nghiệp. Không tuyên bố đã kiểm hình ảnh toàn bộ 158 trang.

Đã tra cứu bổ trợ các nguồn VNU: [bài đăng 3079/2010](https://www.vnu.edu.vn/home/?C1645%2FN10085%2FQUY-CHe-daO-TaO-daI-HoC-o-daI-HoC-QUoC-GIA-Ha-NoI.htm=), [bài đăng 5115/2014 của UET](https://uet.vnu.edu.vn/quy-che-dao-tao-dai-hoc-cua-dai-hoc-quoc-gia-ha-noi-theo-quyet-dinh-5115qd-dhqghn/), [bản quy chế 3626 trên USSH](https://ussh.vnu.edu.vn/vi/van-ban/detail/Quy-che-dao-tao-dai-hoc-tai-Dai-hoc-Quoc-gia-Ha-Noi-Ap-dung-tu-khoa-QH-2022-X-19452/?download=1&id=0). Hai bài HTML đầu không mở được toàn văn trong phiên (UET trả 403); kết luận/đếm dựa trên file local, không suy từ snippet web. PDF USSH có 52 trang phần quy chế, không đồng nhất số trang với scan canonical 53 trang có quyết định ban hành.

### 2.3. Không nhầm ba bản chụp với lịch sử sửa đổi đầy đủ

Điều 2 quyết định ban hành 2014 ghi thay thế cả 3079/2010 **và Quyết định 685 ngày 08/3/2013 sửa đổi, bổ sung bản 2010**. Vì vậy, chênh lệch giữa hai file 2010 và 2014 không chứng minh mọi thay đổi đều lần đầu xuất hiện năm 2014. Không bổ sung 685 vào corpus trong khảo sát này. Tương tự, báo cáo không kết luận tính đầy đủ của mọi văn bản phát sinh giữa các mốc hay hiệu lực hiện nay ngoài ba file được hỏi.

## 3. Cấu trúc chương và Điều

### 3.1. Tổng quan

| Chỉ tiêu trong thân quy chế | 2010 | 2014 | 2022 |
|---|---:|---:|---:|
| Chương | 11 | 9 | 9 |
| Điều | 57 | 47 | 51 |
| Marker khoản `1.`, `2.`, … | 221 | 162 | 179 |
| Marker điểm `a)`, `b)`, … | 277 | 210 | 262 |
| Điều không có khoản đánh số | 7 | 2 | 4 |

Đây là **số marker biểu hiện trong bản Markdown**, không cộng các gạch đầu dòng, dòng trong bảng, hoặc đoạn mở đầu thành khoản/điểm mới. Số khoản/điểm giảm không tự chứng minh số quy định giảm: bản sau có thể gộp, rút gọn và dẫn sang văn bản khác.

### 3.2. Ma trận chương

| Nhóm chủ đề | 2010 | 2014 | 2022 |
|---|---|---|---|
| Quy định chung | I, Đ1–8 | I, Đ1–9, thêm tuyển sinh | I, Đ1–10, thêm liên kết trong nước |
| Chương trình đào tạo | II, Đ9–13 | II, Đ10–14 | II, Đ11–15 |
| Tuyển sinh, chương riêng | III, Đ14–22 | Không còn chương riêng; Đ9 khái quát | Không có chương riêng; Đ9 và phần tuyển chọn tại Đ27 |
| Tổ chức đào tạo | IV, Đ23–34 | III, Đ15–26 | III, Đ16–29 |
| Nghiên cứu khoa học SV | V, Đ35–37 | IV, Đ27–29 | IV, Đ30–32 |
| Giảng viên/cố vấn | VI, Đ38–39 | V, Đ30–31 | V, Đ33–34, thêm giáo viên chủ nhiệm trong tên chương |
| Nghĩa vụ/quyền lợi SV | VII, Đ40–41 | VI, Đ32–33 | VI, Đ35–36 |
| Kiểm tra/thi/đánh giá | VIII, Đ42–50 | VII, Đ34–42 | VII, Đ37–45 |
| Công nhận tốt nghiệp | IX, Đ51–53 | VIII, Đ43–45 | VIII, Đ46–48 |
| Kiểm định, chương riêng | X, Đ54–56 | Không còn chương riêng | Không có chương riêng |
| Thi hành/tổ chức thực hiện | XI, Đ57 | IX, Đ46–47 | IX, Đ49–51 |

**2010 → 2014:** giữ bộ khung quản lý đào tạo nhưng thu gọn mạnh chương tuyển sinh và không giữ chương kiểm định riêng. Nội dung đảm bảo chất lượng/công khai vẫn hiện diện ở các Điều khác; “không còn Điều riêng” không có nghĩa nghĩa vụ đã bị bãi bỏ trong toàn bộ hệ thống pháp luật.

**2014 → 2022:** cả chín nhóm chương được duy trì theo chủ đề và thứ tự. Bốn Điều riêng thêm là:

- **Đ10:** liên kết đào tạo trong nước — điều kiện tổ chức, trách nhiệm, kiểm định và tỷ lệ giảng viên cơ hữu.
- **Đ22:** công nhận kết quả học tập và chuyển đổi tín chỉ — có tiền thân ở khoản 6 Đ20/2014, nay tách riêng và mở rộng.
- **Đ28:** chuyển ngành học — không đồng nhất với chuyển trường hoặc chuyển đổi chương trình chuẩn/tài năng/chất lượng cao.
- **Đ50:** báo cáo, lưu trữ, công khai thông tin — có nội dung liên quan đã xuất hiện rải rác ở bản trước; không gọi toàn bộ chủ đề này là hoàn toàn mới.

## 4. Giống nhau đến mức nào?

### 4.1. Cùng chủ đề và cùng tên Điều

| Cặp bản | Cặp Điều theo chủ đề chính, 1–1 | Giữ nguyên tên trong các cặp này | Giữ cùng số Điều | Thân Điều trùng chuỗi từ sau chuẩn hóa |
|---|---:|---:|---:|---:|
| 2010–2014 | 44 | 28/44 | 8/44 | 0/44 |
| 2014–2022 | 47 | 41/47 | 9/47 | 3/47 |
| 2010–2022 | 44 | 25/44 | 8/44 | 0/44 |

44 cặp không tính chương tuyển sinh 2010, ba Điều kiểm định và Đ57 tách/gộp. Các phần đó được xử lý riêng ở phụ lục, không bị coi là “không có tương ứng”. 47 cặp 2014–2022 bao phủ mọi Điều 2014 ở **chủ đề chính**; một Điều có thể đồng thời cung cấp nội dung cho Điều khác ở 2022.

Ba cặp thân Điều trùng chuỗi từ sau chuẩn hóa là:

1. 2014 **Đ10** ↔ 2022 **Đ11**: cấu trúc chương trình đào tạo.
2. 2014 **Đ28** ↔ 2022 **Đ31**: tổ chức, quản lý hoạt động nghiên cứu khoa học sinh viên.
3. 2014 **Đ39** ↔ 2022 **Đ42**: các tiêu chí đánh giá kết quả học tập.

“Trùng chuỗi từ” đã bỏ hoa/thường, khoảng trắng và dấu câu, giữ chữ/số; không phải byte-identical hay kết luận độc lập về hiệu lực pháp lý. Không có Điều trùng toàn thân cũng không có nghĩa toàn bộ quy tắc bên trong đều thay đổi.

### 4.2. Độ trùng chữ toàn văn

Chuẩn hóa Unicode NFC, chữ thường, bỏ markup/comment/header; tách token bằng `\w+` (đơn vị chữ/số cách nhau bởi dấu câu/khoảng trắng, thường gần âm tiết tiếng Việt, **không phải từ vựng đã word-segment**). Đổi dấu cộng superscript về `+` trước khi tách. Không thay từ đồng nghĩa, không xóa số hay dẫn chiếu Điều. Lấy multiset các cụm 5 token liên tiếp **bên trong từng Điều**, không tạo cụm chạy qua ranh giới Điều.

Với tổng số lần xuất hiện cụm 5 token ở hai bản là `N_A`, `N_B`, số trùng `I = Σ min(count_A(g), count_B(g))`:

- Dice = `2I / (N_A + N_B)`.
- Containment phía A = `I / N_A`; phía B = `I / N_B`.

| Cặp bản A–B | Dice toàn thân | Cụm của A cũng có trong B | Cụm của B cũng có trong A |
|---|---:|---:|---:|
| 2010–2014 | **42,47%** | 32,64% | 60,78% |
| 2014–2022 | **71,96%** | **85,70%** | 62,02% |
| 2010–2022 | **36,79%** | 32,05% | 43,19% |

**Cách đọc đúng:** khoảng 85,7% số lần xuất hiện cụm 5 token của bản 2014 có cụm tương ứng trong bản 2022. Bản 2022 có nhiều nội dung thêm/viết lại nên chiều ngược lại thấp hơn. Phép đo đếm trùng ở toàn văn, có thể trùng cả cách hành văn phổ biến ở Điều khác; nó không chứng minh cùng vị trí hay cùng nghĩa. Ma trận Điều ở phụ lục xử lý phần vị trí.

Không dùng phần bù `100 − Dice` làm tỷ lệ sửa đổi pháp lý. Đổi một con số, thêm phủ định/ngoại lệ, hoặc đổi loại điểm trung bình có thể ảnh hưởng lớn nhưng chỉ làm thay đổi ít cụm từ. Ngược lại, “môn học” → “học phần” làm giảm trùng chữ dù có nhiều nội dung kế thừa. Điểm của Điều còn bị ảnh hưởng bởi việc chuyển nội dung ra Điều khác, độ dài và định dạng bảng.

### 4.3. Phân bố 47 cặp Điều 2014–2022

| Mức Dice 5-token của cặp Điều | Số cặp |
|---|---:|
| Từ 90% trở lên | 13, gồm ba cặp trùng chuỗi từ |
| Từ 75% đến dưới 90% | 15 |
| Từ 50% đến dưới 75% | 10 |
| Dưới 50% | 9 |

Ví dụ: 2014 Đ41 ↔ 2022 Đ44 **85,5%** nhưng có thêm điều kiện cảnh báo/buộc thôi học; 2014 Đ44 ↔ 2022 Đ47 **81,3%** nhưng đổi thời hạn, điều kiện hạ hạng. Vì thế “rất giống chữ” vẫn chưa đủ để trả lời “không thay đổi”.

## 5. Khoản và điểm: giống nội dung không đồng nghĩa giữ nguyên cây

| Hiện tượng | Dẫn chứng nguồn | Ý nghĩa |
|---|---|---|
| Tách khoản thành Điều riêng | 2014 Đ20 khoản 6 → phần mở đầu/Đ22 của 2022 | Không ghép 2014 Đ20 chỉ với 2022 Đ21 rồi kết luận mất quy định bảo lưu |
| Đổi số khoản sau khi tách | 2014 Đ20 khoản 7/8 → 2022 Đ21 khoản 6/7 | Cùng nhãn khoản 6 ở hai bản không chỉ cùng nội dung |
| Thêm điểm trong cùng khoản | 2014 Đ38 khoản 2 có a–d; 2022 Đ41 khoản 2 có a, b, c, d, đ | Thêm loại đạt không phân mức P làm các điểm phía sau dịch ký hiệu |
| Thêm khoản giữa/cuối cấu trúc | 2014 Đ24 có 6 khoản; 2022 Đ26 có 7 khoản | Quy tắc dừng chương trình thứ hai chuyển từ khoản 5 sang khoản 6 và đổi nội dung |
| Cùng điểm, thêm điều kiện | 2014 Đ24 khoản 1 điểm c ↔ 2022 Đ26 khoản 1 điểm c | Cùng vị trí tương đối nhưng điều kiện điểm/đầu vào khác |
| Không có khoản đánh số → có khoản | 2010 Đ31 trình bày liên tục; 2014 Đ23 chia 3 khoản; 2022 Đ25 chia 4 khoản | Không ép đối ứng 1–1 theo marker cho văn bằng thứ hai |
| Chuyển đoạn thành khoản rõ | 2010 Đ42 đánh giá môn học không có khoản số; 2014 Đ34 và 2022 Đ37 đều chia 6 khoản | Khác hình thức cây dù cùng nhóm đánh giá học phần |
| Tách một Điều thành hai | 2010 Đ57 → 2014 Đ46 (tổ chức thực hiện) + Đ47 (hiệu lực) | Cần quan hệ một–nhiều |
| Đổi bộ điều kiện nhưng giữ bảng ngưỡng | 2010 Đ50 khoản 2 ↔ 2014 Đ42 khoản 2 ↔ 2022 Đ45 khoản 2 | Ngưỡng xếp loại giữ, loại điểm dùng để xét đổi từ tích lũy sang học kỳ |

Trong bản 2010 còn dùng hệ chữ điểm `a,b,c,d,e,f…`; các bản sau có cả `đ` và một số chữ Latin như `f`. Không nên tự chuẩn hóa ký hiệu điểm theo bảng chữ cái dự kiến rồi mất ID gốc. Bên dưới điểm còn có gạch đầu dòng, điều kiện “và/hoặc”, bảng và dẫn chiếu; tổng số marker không thể hiện hết số quy tắc.

## 6. Những thay đổi nội dung có thể làm đổi câu trả lời

Các bảng dưới so sánh nội dung **được ghi trong ba file**, không kết luận hiệu lực cho một sinh viên cụ thể nếu chưa xét khóa học/đối tượng và quy định đơn vị.

### 6.1. Từ 2010 sang 2014

| Chủ đề | 2010 | 2014 | Nguồn |
|---|---|---|---|
| Rút học phần và hoàn học phí | Chậm nhất 4 tuần học kỳ chính, 2 tuần học kỳ phụ | Trong 2 tuần học kỳ chính, 1 tuần học kỳ phụ | [Đ29/2010](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L1108), [Đ21/2014](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L616) |
| Học cải thiện điểm | Môn đạt D trở lên; ghi giới hạn một lần/môn | Các học phần đạt D, D+; khoản này không giữ câu giới hạn một lần | [Đ28 khoản 5](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L1008), [Đ20 khoản 5](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L534) |
| Xếp loại học lực | Căn cứ điểm trung bình chung tích lũy | Căn cứ điểm trung bình chung học kỳ | [Đ50](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L1920), [Đ42](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L1217) |
| Ghép kết quả học kỳ phụ khi xử lý học vụ | Vào học kỳ chính tiếp theo | Vào học kỳ chính ngay trước học kỳ phụ | [Đ49](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L1891), [Đ41](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L1183) |
| Cơ chế cảnh báo/buộc thôi học | Có các ngưỡng điểm dẫn trực tiếp đến buộc thôi học tại khoản 3; cảnh báo có dải ngưỡng khác | Các tiêu chí điểm/nợ F được đưa vào cơ chế cảnh báo; buộc thôi học có tiêu chí vượt số lần cảnh báo | Cùng hai Điều trên. Không rút gọn thành “ngưỡng không đổi” |
| Định nghĩa các loại điểm trung bình | Đánh giá kết quả học tập liệt kê 4 tiêu chí | Liệt kê 5 tiêu chí, thêm điểm trung bình chung các học phần, gồm đạt và không đạt từ đầu khóa | [Đ47](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L1834), [Đ39](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L1122) |
| Học đồng thời hai chương trình | Với SV VNU: học kỳ 3–7, xét điểm trung bình chung học kỳ từ 2,00; có nhóm SV trường công lập ngoài VNU riêng | Đã học ít nhất 2 học kỳ; xét điểm trung bình chung tất cả học phần từ đầu khóa từ 2,00; phạm vi tại khoản 1 là SV chính quy ở đơn vị VNU | [Đ32](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L1192), [Đ24](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L687) |
| Ngoại ngữ và điểm trung bình | Danh mục môn điều kiện không nêu ngoại ngữ; phần loại trừ tính điểm không nêu ngoại ngữ | Đưa ngoại ngữ vào học phần điều kiện và danh mục không tính các loại điểm trung bình | [Đ5/Đ48](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L177), [Đ5/Đ40](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L144) |
| Chuẩn đầu ra ngoại ngữ | B1/B2/C1 theo nhóm chương trình, kèm ví dụ IELTS | Bậc 3/4/5 theo khung 6 bậc và phân nhóm chương trình đã thay đổi | [Đ11 khoản 4](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L401), [Đ12 khoản 3](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L327). Không coi toàn bộ là đổi tên khung |

Ví dụ cụ thể cho xếp loại: sinh viên có điểm học kỳ 3,30 nhưng điểm tích lũy 2,70 sẽ có kết quả phân loại khác khi dùng hai loại điểm, dù bảng ngưỡng “Giỏi từ 3,20” giống nhau. Đây là minh họa từ công thức, không phải hồ sơ sinh viên thực tế.

### 6.2. Từ 2014 sang 2022

| Chủ đề | 2014 | 2022 | Nguồn |
|---|---|---|---|
| Tín chỉ đăng ký học kỳ chính | Tối thiểu 14/16/18 tùy chương trình, không tính học kỳ cuối; danh mục loại trừ có ngoại ngữ | Tối thiểu 2/3, tối đa 3/2 khối lượng trung bình/học kỳ theo kế hoạch chuẩn, không tính học kỳ cuối; danh mục loại trừ không còn ngoại ngữ | [Đ20 khoản 1](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L534), [Đ21 khoản 1](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L603) |
| Thời gian tối đa hoàn thành khóa | Thời gian thiết kế +4 học kỳ với khóa 4–dưới 5 năm; +6 với khóa 5–6 năm | Không vượt quá 2 lần thời gian kế hoạch chuẩn; có cách tính riêng cho phần miễn trừ liên thông | [Đ16 khoản 1 điểm d](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L438), [Đ17 khoản 1 điểm d](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L487) |
| Học đồng thời hai chương trình, điều kiện điểm | Từ 2,00 và các điều kiện khác của khoản 1 | Điểm từ 2,5 + đáp ứng ngưỡng bảo đảm chất lượng đầu vào, **hoặc** từ 2,0 + đáp ứng điều kiện trúng tuyển chương trình thứ hai trong năm tuyển sinh | [Đ24 khoản 1 điểm c](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L687), [Đ26 khoản 1 điểm c](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L800) |
| Dừng/tốt nghiệp chương trình thứ hai | Dừng nếu học lực yếu ở một trong hai chương trình; điều kiện tốt nghiệp tại khoản 6 | Theo dõi điểm tích lũy/cảnh báo của chương trình thứ nhất, loại khỏi danh sách khi thuộc trường hợp nêu; thêm yêu cầu đăng ký muộn nhất 2 năm trước xét tốt nghiệp thứ hai | Cùng hai Điều trên, khoản 5/6 của 2014 và khoản 6/7 của 2022 |
| Hạ hạng tốt nghiệp | SV xuất sắc/giỏi bị hạ một hạng nếu bị kỷ luật từ cảnh cáo | Thêm trường hợp học phần phải học lại vượt quá 5% tổng tín chỉ chương trình | [Đ44 khoản 7](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L1254), [Đ47 khoản 7](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L1670) |
| Hoàn thiện điều kiện còn thiếu sau hết thời gian học | 5 năm cho GDQP-AN, GDTC, kỹ năng bổ trợ | 3 năm; danh mục còn mở sang chuẩn ngoại ngữ, CNTT nếu có | [Đ44 khoản 10](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L1254), [Đ47 khoản 10](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L1670) |
| Cảnh báo học vụ | Điểm F tồn đọng quá 24 tín chỉ ở điểm c khoản 1 | Thêm nhánh “hoặc” tín chỉ không đạt trong học kỳ vượt 50% đăng ký | [Đ41 khoản 1 điểm c](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L1183), [Đ44 khoản 1 điểm c](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L1581) |
| Buộc thôi học | Bốn nhóm điểm a–d khoản 2 | Thêm không đăng ký học 2 học kỳ liên tiếp | Cùng hai Điều, khoản 2 |
| Ngoại ngữ trong chương trình | Học phần điều kiện, không tính điểm trung bình | Nêu riêng là học phần phải tích lũy; danh mục loại trừ tính điểm ở Đ43 không còn ngoại ngữ/kỹ năng bổ trợ như Đ40/2014 | [Đ5/Đ40](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L1136), [Đ5/Đ43](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L1531). Cần đọc đồng thời quy định loại học phần, không kết luận mọi học phần kỹ năng đều tính điểm |
| Điểm P | Chưa liệt kê loại đạt không phân mức tại bảng quy đổi | Thêm P từ 5,0 trở lên cho học phần chỉ yêu cầu đạt, không tính điểm trung bình | [Đ38 khoản 2](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L1051), [Đ41 khoản 2 điểm b](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L1448) |
| Văn bằng thứ hai | Khoản 1 có chính quy cho người có bằng chính quy và vừa làm vừa học | Khoản 1 chỉ nêu hình thức vừa làm vừa học; thêm công khai tiêu chí/quy trình ở khoản 4 | [Đ23](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L677), [Đ25](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L782) |
| Chuyển đổi tín chỉ | Quy định bảo lưu/tương đương ở khoản 6 Đ20 | Điều riêng: giới hạn công nhận/chuyển đổi tối đa 50%; trao đổi SV ngoài VNU không vượt 25%; ngoại lệ đào tạo giáo viên theo hướng dẫn Bộ | [Đ20](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L534), [Đ22 khoản 3/4](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L686) |
| Dạy và đánh giá trực tuyến | Có nhắc lớp trực tuyến trong hình thức dạy học, không có hai giới hạn này ở các Điều tương ứng | Đ20: tối đa 30% chương trình bằng lớp trực tuyến, có ngoại lệ bất khả kháng theo hướng dẫn; Đ37: đánh giá trực tuyến đóng góp không quá 50% trọng số | [Đ4/Đ19/Đ34](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L130), [Đ20](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L560), [Đ37 khoản 5](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L1295) |
| Giờ giảng dạy/học tập | 07–21 giờ hàng ngày; nghỉ giữa tiết 10 phút | Với chính quy: 06–20 giờ, trừ Chủ nhật; nghỉ không quá 10 phút; có hoạt động đặc thù theo đơn vị | [Đ18](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L505), [Đ19](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L554) |

Không giản lược điều kiện hai chương trình năm 2022 thành “GPA tăng từ 2,0 lên 2,5”: văn bản có **hai nhánh lựa chọn**, gắn với điều kiện đầu vào khác nhau. Cũng không coi các tiêu chí cảnh báo là tự động áp đồng loạt: Điều học vụ vẫn quy định quyền đơn vị lựa chọn một/hai tiêu chí và số lần cảnh báo trong giới hạn đã nêu.

### 6.3. Những phần kế thừa rõ

- Năm học hai học kỳ chính và một học kỳ phụ; học kỳ chính 15 tuần học, 3–4 tuần thi. Năm 2022 bổ sung một tuần dự phòng, nên giữ khung nhưng không trùng toàn bộ.
- Các khối kiến thức chung/lĩnh vực/khối ngành/nhóm ngành/ngành; nguyên tắc mở ngành; mô hình quản lý đào tạo hai cấp.
- Trọng số kết thúc học phần không dưới 60% ở cả ba bản; 2022 bổ sung điều kiện đánh giá trực tuyến.
- Thang điểm chữ A+/A/B+/B/C+/C/D+/D/F và quy đổi hệ 4 chủ yếu được giữ. Năm 2022 thêm P và điều chỉnh quy định liên quan, nên không gọi cả Điều tính điểm là giữ nguyên.
- Các mốc xếp loại 3,60/3,20/2,50/2,00 được giữ; cần phân biệt loại điểm dùng để xếp loại học lực và điểm dùng xét hạng tốt nghiệp.
- Bảng điểm thưởng nghiên cứu khoa học 0,20/0,15/0,10/0,07 ở cấp VNU/Bộ được kế thừa. Điều kiện sử dụng kết quả công trình, đối tượng hoặc quyền lợi bổ sung có thay đổi.
- Văn bằng thứ hai tiếp tục có các mức đối sánh nội dung từ 80%, từ 50% đến dưới 80%, dưới 50%; hình thức đào tạo và công khai quy trình thay đổi.

## 7. Đặc thù dữ liệu cần giữ khi sử dụng cho RAG

1. **Cùng chủ đề, nhiều phiên bản với khác biệt nhỏ nhưng có hệ quả lớn.** Một đoạn sai năm có thể rất giống ngôn từ và vẫn trả lời sai điều kiện.
2. **Định danh cần kèm văn bản và phần văn bản.** Cả quyết định ban hành và quy chế đi kèm đều có Điều 1–3; “Điều 2” một mình không đủ. Cùng Điều 21 qua các năm cũng không cùng chủ đề.
3. **Đối ứng không chỉ một–một.** Có tách/gộp, chuyển khoản ra Điều riêng, nội dung mới trong Điều cũ và nội dung cũ được diễn đạt lại. Ma trận này là gợi ý khảo sát, chưa phải bộ nhãn `CORRESPONDS_TO/changeType` đã duyệt.
4. **Cây có nhiều hình dạng.** Điều có khoản, Điều không khoản, điểm trực tiếp dưới Điều, mở đầu không đánh số, bảng và gạch đầu dòng. Bỏ intro/điều kiện “và/hoặc” có thể làm mất nghĩa.
5. **Áp dụng theo khóa học.** 2010 Đ57 ghi từ QH2010; 2014 Đ47 từ QH2014; 2022 Đ51 từ khóa tuyển sinh năm 2022. Cần phân biệt năm ban hành với khóa/đối tượng áp dụng; không chọn bản chỉ vì năm văn bản lớn nhất.
6. **Lớp trình bày gây nhiễu.** 2014 có mục lục lặp tiêu đề Điều, header lặp và bảng qua trang; 2022 chủ yếu trích từ support text có ánh xạ scan; 2010 có tiêu đề xuống dòng và số trang tập văn bản. Những phần này không phải nội dung pháp quy mới.

Không suy từ khảo sát rằng một retriever/graph/profile nào tốt hơn; báo cáo chỉ mô tả nguồn dữ liệu. Không có thay đổi kiến trúc hay thí nghiệm mới được promote từ kết quả này.

## 8. Hồ sơ, tái lập và giới hạn

- [Audit JSON](t160-corpus-comparison-20261022.audit.json): hash ba đầu vào, số lượng, công thức đo, kết quả và kiểm tra coverage.
- [CSV 135 cặp Điều chính](t160-article-pairs-20261022.csv): 44 cặp 2010–2014, 47 cặp 2014–2022, 44 cặp 2010–2022; có số dòng nguồn và điểm trùng chữ. CSV này chỉ chứa cặp 1–1 chính; đọc phụ lục để thấy gộp/tách/Điều riêng thêm.
- Bộ đo offline tạm trong workspace: `tmp/t160-corpus-comparison-20261022/measure.py`; lệnh `.venv\Scripts\python.exe tmp\t160-corpus-comparison-20261022\measure.py`. Tệp tạm không thuộc package production. Công thức trong mục 4 là đặc tả tái lập độc lập với việc giữ thư mục tạm.
- Không chạy LLM, judge hoặc đánh giá chất lượng RAG; không sửa nguồn/canonical/gold/freeze. Không có phần trăm sửa đổi pháp lý đã được chuyên gia phê duyệt.

## Phụ lục A. Đối chiếu toàn bộ Điều theo chủ đề chính

Mỗi dòng là một nhóm đối ứng để đọc nguồn. Cột Dice chỉ so phần thân **2014–2022** ở cặp chủ đề chính, không phải điểm giống nghĩa. Các nhận xét là mô tả khác biệt; không thay thế đọc toàn bộ Điều/đơn vị áp dụng. Link trỏ dòng tiêu đề trong Markdown.

| Chủ đề theo bản 2014 | 2010 | 2014 | 2022 | Dice 2014–2022 | Ghi chú |
|---|---|---|---|---:|---|
| Phạm vi điều chỉnh và đối tượng áp dụng | [Đ1](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L73) | [Đ1](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L87) | [Đ1](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L70) | 60.5% | 2022 tách rõ hình thức đào tạo, chương trình áp dụng, thành 3 khoản. |
| Phân cấp tổ chức và quản lý đào tạo | [Đ2](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L82) | [Đ2](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L93) | [Đ2](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L82) | 72.0% | Giữ hai cấp; sửa phân công học phần và công nhận học tập trao đổi. |
| Nguyên tắc đảm bảo chất lượng và hiệu quả giáo dục | [Đ3](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L140) | [Đ3](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L117) | [Đ3](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L121) | 85.7% | Khung 5 nguyên tắc giữ, chỉnh cách diễn đạt. |
| Hình thức dạy học, tín chỉ, giờ tín chỉ | [Đ4](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L156) | [Đ4](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L130) | [Đ4](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L132) | 94.7% | Giữ quy đổi chủ yếu; 2022 thêm giờ tín chỉ bài tập. |
| Học phần | [Đ5](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L177) | [Đ5](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L144) | [Đ5](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L152) | 80.5% | Ngoại ngữ đổi vai; quy định khóa luận và mã học phần thay đổi. |
| Chương trình đào tạo | [Đ6](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L233) | [Đ6](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L180) | [Đ6](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L202) | 61.9% | Danh mục chương trình thay đổi; không chỉ đổi tên. |
| Hình thức đào tạo | [Đ7](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L267) | [Đ7](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L201) | [Đ7](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L225) | 37.9% | Mở rộng địa điểm, phương thức hoạt động; dẫn sang liên kết trong nước. |
| Kinh phí đào tạo | [Đ8](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L289) | [Đ8](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L207) | [Đ8](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L238) | 91.3% | Giữ công thức học phí; thêm trả theo kỳ, điều chỉnh sử dụng kinh phí. |
| Tuyển sinh | Đ14–22 (thu gọn) | [Đ9](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L270) | [Đ9](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L291) | 84.2% | Giữ cách phân cấp; đổi các hạn báo cáo/phân bổ chỉ tiêu. |
| Cấu trúc chương trình đào tạo | [Đ9](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L358) | [Đ10](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L298) | [Đ11](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L356) | 100.0% | Trùng chuỗi từ toàn thân sau chuẩn hóa. |
| Nguyên tắc xây dựng ngành học mới | [Đ10](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L378) | [Đ11](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L313) | [Đ12](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L367) | 96.6% | Gần nguyên văn; không trùng tuyệt đối. |
| Chuẩn đầu ra của chương trình đào tạo | [Đ11](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L401) | [Đ12](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L327) | [Đ13](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L379) | 47.3% | Sửa chuẩn đầu ra và phân nhóm ngoại ngữ; 2022 không giữ mục bậc 5 chuẩn quốc tế. |
| Thiết kế chương trình đào tạo | [Đ12](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L451) | [Đ13](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L366) | [Đ14](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L410) | 82.5% | Giữ quy trình 4 bước; sửa giới hạn tín chỉ và danh mục chương trình. |
| Tổ chức xây dựng, ban hành chương trình đào tạo | [Đ13](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L529) | [Đ14](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L415) | [Đ15](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L463) | 73.3% | 2022 bổ sung cập nhật/điều chỉnh theo phân cấp. |
| Học kỳ | [Đ23](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L906) | [Đ15](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L430) | [Đ16](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L482) | 78.4% | 2022 thêm 1 tuần dự phòng. |
| Khóa học | [Đ24](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L913) | [Đ16](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L438) | [Đ17](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L487) | 71.8% | Đổi cách xác định thời gian tối đa, thời gian vừa làm vừa học. |
| Kế hoạch đào tạo | [Đ25](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L944) | [Đ17](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L470) | [Đ18](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L522) | 91.8% | Giữ khung công bố; hạn kế hoạch VNU 15/6 đổi 30/6. |
| Thời gian hoạt động giảng dạy và học tập | [Đ26](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L972) | [Đ18](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L505) | [Đ19](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L554) | 41.6% | Giờ 07–21 đổi 06–20, trừ Chủ nhật đối với chính quy. |
| Tổ chức lớp học | [Đ27](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L976) | [Đ19](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L509) | [Đ20](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L560) | 75.8% | 2022 thêm dạy trực tuyến và giới hạn lịch học tập trung. |
| Đăng ký học phần | [Đ28](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L1008) | [Đ20](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L534) | [Đ21](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L603) | 77.7% | Khoản 6 cũ chuyển Đ22; đổi tải tín chỉ, điều kiện và đánh số khoản. |
| Rút bớt học phần đã đăng ký | [Đ29](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L1108) | [Đ21](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L616) | [Đ23](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L717) | 94.4% | Giữ hạn rút 2 tuần/1 tuần; sửa dẫn chiếu và chi tiết thủ tục. |
| Đối tượng được miễn, tạm hoãn học các học phần giáo dục quốc phòng - an ninh, giáo dục thể chất | [Đ30](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L1132) | [Đ22](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L635) | [Đ24](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L736) | 69.6% | Sửa điều kiện miễn/hoãn GDQP-AN, giấy xác nhận và đối tượng. |
| Đào tạo văn bằng thứ hai | [Đ31](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L1175) | [Đ23](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L677) | [Đ25](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L782) | 80.0% | 2022 chỉ nêu vừa làm vừa học tại khoản 1, thêm công khai quy trình. |
| Học cùng lúc hai chương trình đào tạo | [Đ32](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L1192) | [Đ24](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L687) | [Đ26](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L800) | 58.7% | Đổi điều kiện đầu vào, dừng học và thời điểm đăng ký trước tốt nghiệp. |
| Chuyển đổi sinh viên giữa các chương trình đào tạo | [Đ33](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L1217) | [Đ25](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L711) | [Đ27](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L849) | 39.6% | 2022 mở rộng thành tuyển chọn, giảng dạy và chuyển đổi tài năng/CLC. |
| Chuyển trường | [Đ34](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L1274) | [Đ26](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L750) | [Đ29](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L966) | 72.8% | Thay điều kiện đánh giá năng lực bằng điều kiện trúng tuyển/capacity/đồng ý. |
| Hoạt động nghiên cứu khoa học của sinh viên | [Đ35](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L1324) | [Đ27](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L786) | [Đ30](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L1015) | 94.3% | Giữ hai hình thức hoạt động; thêm giao nhiệm vụ và định hướng NCKH. |
| Tổ chức và quản lý hoạt động nghiên cứu khoa học của sinh viên | [Đ36](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L1333) | [Đ28](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L793) | [Đ31](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L1023) | 100.0% | Trùng chuỗi từ toàn thân sau chuẩn hóa. |
| Điểm thưởng thành tích nghiên cứu khoa học của sinh viên | [Đ37](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L1359) | [Đ29](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L809) | [Đ32](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L1045) | 91.7% | Giữ mức thưởng; 2022 thêm cơ chế hỗ trợ NCKH tài năng/CLC. |
| Giảng viên | [Đ38](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L1401) | [Đ30](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L847) | [Đ33](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L1090) | 33.2% | Mở rộng quyền lợi, chuẩn giảng viên tài năng/CLC và hỗ trợ hướng dẫn. |
| Cố vấn học tập | [Đ39](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L1451) | [Đ31](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L864) | [Đ34](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L1164) | 71.7% | Thêm giáo viên chủ nhiệm và điều kiện/ngoại lệ tương ứng. |
| Nghĩa vụ của sinh viên | [Đ40](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L1478) | [Đ32](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L896) | [Đ35](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L1193) | 86.1% | Giữ khung kỷ luật thi; thêm nghĩa vụ riêng SV tài năng/CLC. |
| Quyền lợi của sinh viên | [Đ41](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L1535) | [Đ33](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L936) | [Đ36](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L1250) | 46.3% | Mở rộng lý do nghỉ tạm thời, sửa điều kiện, thêm quyền lợi tài năng/CLC. |
| Đánh giá kết quả học phần | [Đ42](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L1614) | [Đ34](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L958) | [Đ37](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L1295) | 88.6% | Giữ trọng số kết thúc ≥60%; bổ sung đánh giá trực tuyến ≤50%. |
| Tổ chức kiểm tra đánh giá và thi kết thúc học phần | [Đ43](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L1653) | [Đ35](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L975) | [Đ38](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L1320) | 73.0% | Điều chỉnh thủ tục, gộp khoản; thêm kiểm tra/thi tài năng/CLC. |
| Chấm khoá luận, đồ án tốt nghiệp | [Đ44](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L1722) | [Đ36](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L1009) | [Đ39](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L1382) | 43.5% | Thêm bảo vệ trực tuyến, điều kiện hội đồng và yêu cầu tài năng/CLC. |
| Kỷ luật đối với cán bộ coi thi, tổ chức thi, chấm thi | [Đ45](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L1734) | [Đ37](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L1019) | [Đ40](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L1420) | 98.4% | Rất gần nguyên văn; ký hiệu điểm cuối đổi f thành g. |
| Cách tính điểm đánh giá bộ phận, điểm học phần | [Đ46](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L1772) | [Đ38](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L1051) | [Đ41](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L1448) | 87.8% | Thêm loại đạt P; các điểm sau dịch ký hiệu, sửa chi tiết xử lý điểm. |
| Đánh giá kết quả học tập | [Đ47](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L1834) | [Đ39](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L1122) | [Đ42](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L1515) | 100.0% | Trùng chuỗi từ toàn thân sau chuẩn hóa. |
| Cách tính điểm trung bình chung | [Đ48](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L1849) | [Đ40](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L1136) | [Đ43](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L1531) | 90.9% | Giữ hệ 4 và công thức; đổi danh mục loại trừ khỏi tính điểm. |
| Xử lý học vụ | [Đ49](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L1891) | [Đ41](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L1183) | [Đ44](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L1581) | 85.5% | Thêm nhánh không đạt >50% học kỳ, không đăng ký 2 kỳ liên tiếp. |
| Xếp loại học lực | [Đ50](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L1920) | [Đ42](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L1217) | [Đ45](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L1620) | 93.8% | Giữ thang và dùng điểm học kỳ; khác định dạng/cách viết. |
| Điều kiện tốt nghiệp | [Đ51](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L1943) | [Đ43](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L1234) | [Đ46](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L1646) | 82.4% | Giữ ngưỡng chính; sửa nhóm chương trình, dẫn chiếu/chuyển đổi. |
| Công nhận tốt nghiệp và cấp bằng đại học | [Đ52](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L1969) | [Đ44](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L1254) | [Đ47](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L1670) | 81.3% | Thêm thời hạn 3 tháng, điều kiện học lại >5%; 5 năm đổi 3 năm. |
| Quyền hạn cấp bằng đại học | [Đ53](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L2015) | [Đ45](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L1283) | [Đ48](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L1726) | 88.9% | Giữ mô hình cấp bằng; cập nhật Trường/Khoa trực thuộc. |
| Tổ chức thực hiện | [Đ57](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L2165) | [Đ46](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L1298) | [Đ49](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L1740) | 25.4% | 2022 mở rộng trách nhiệm phổ biến, thanh tra và giám sát. |
| Hiệu lực thi hành | [Đ57](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L2165) | [Đ47](../../data/interim_markdown/documents/vnu_qd_5115_2014.md#L1303) | [Đ51](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L1791) | 47.9% | Đổi khóa áp dụng, gộp thành đoạn không đánh số khoản. |

## Phụ lục B. Các phần ngoài đối ứng chính

| 2010 | 2014 | 2022 | Cách xử lý |
|---|---|---|---|
| Đ14–22, Chương tuyển sinh | Đ9 khái quát tuyển sinh, không mang lại mọi chi tiết cũ | Đ9 khái quát; Đ27 có tuyển chọn tài năng/CLC | Quan hệ thu gọn/phân bố lại; không nói cả 9 Điều cũ được giữ nguyên trong Đ9 |
| [Đ54: Kiểm định](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L2030) | Đ3 giữ nguyên tắc bắt buộc kiểm định; không còn Điều quy trình kiểm định tương đương | Đ3, Đ10 có yêu cầu kiểm định nhưng không tái hiện toàn bộ Đ54 | Không còn Điều riêng; không suy ra kiểm định bị bãi bỏ |
| [Đ55: Công khai](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L2071) | Một phần liên quan Đ17, Đ44 | Nội dung liên quan Đ18, Đ47, Đ50 | Đối ứng một phần, khác phạm vi/chi tiết |
| [Đ56: Lấy ý kiến SV](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L2144) | Không có Điều riêng tái hiện toàn bộ | Không có Điều riêng tái hiện toàn bộ | Chỉ kết luận trong ba quy chế, không kết luận toàn bộ nghĩa vụ bên ngoài corpus |
| [Đ57](../../data/interim_markdown/documents/vnu_qd_3079_2010.md#L2165) | Đ46 + Đ47 | Đ49 + Đ51 | Tách tổ chức thực hiện khỏi hiệu lực |
| Có các tiền đề liên kết trong chương tuyển sinh | Không có Điều riêng tương ứng | [Đ10: Liên kết trong nước](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L306) | Điều riêng thêm, có nhiều điều kiện tổ chức |
| Đ28 khoản 6 | Đ20 khoản 6 | [Đ22: Công nhận/chuyển đổi tín chỉ](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L686) | Tách và mở rộng, có giới hạn 50%/25% |
| Không có Điều riêng về chuyển ngành phổ quát như 2022 | Không có Điều riêng tương ứng | [Đ28: Chuyển ngành](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L948) | Phân biệt với Đ33/2010, Đ25/2014 chuyển đổi chương trình và chuyển trường |
| Nội dung báo cáo/công khai/lưu trữ rải rác | Nội dung báo cáo/công khai/lưu trữ rải rác | [Đ50: Báo cáo/lưu trữ/công khai](../../data/interim_markdown/documents/vnu_qd_3626_2022.md#L1758) | Điều riêng thêm và mở rộng; không gọi mọi nội dung là hoàn toàn mới |
