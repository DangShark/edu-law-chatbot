# Tiêu chuẩn gold dataset đánh giá câu trả lời Edu-Law — pilot v1

Cập nhật: 11/09/2026; chốt bốn tiêu chí sau khi gộp các chiều bao phủ, giữ phạm vi đã thống nhất.
Tài liệu chốt mục tiêu và cách thiết kế; chưa có mẫu nào được công nhận là gold.

## 1. Mục tiêu và phạm vi

**Xây dựng gold dataset làm chuẩn đối sánh để đánh giá chất lượng câu trả lời của hệ thống truy vấn quy chế đào tạo đại học.**

Gold dùng để kiểm câu trả lời có đúng nội dung, đúng quy chế áp dụng, lập luận hợp lý, đủ điều kiện/ngoại lệ và có căn cứ hay không. Các hệ thống được so sánh phải dùng cùng câu hỏi, dữ kiện và chuẩn chấm; không chọn mẫu vì một phương pháp trả lời tốt hơn phương pháp khác.

- Nguồn: đúng ba quy chế ĐHQGHN 3079/2010, 5115/2014 và 3626/2022.
- Người hỏi mục tiêu: sinh viên có nhu cầu tìm hiểu quy chế đào tạo đại học.
- Đầu ra trước mắt: bộ tiêu chí để báo cáo giảng viên và khoảng 20 mẫu do GPT‑6 Astra soạn, người thực hiện kiểm tra cuối cùng.
- Dữ liệu fine-tune đã có, nằm ngoài công việc này.
- Không yêu cầu nhãn route/slot, benchmark retrieval riêng hoặc bộ challenge verifier riêng. Đoạn nguồn được lưu để kiểm chứng và chấm câu trả lời.
- Pipeline sinh tự động được xem xét sau khi tiêu chuẩn và bộ mẫu đã ổn.

Phạm vi này áp dụng cho bộ gold QA đang xây dựng, không tự thay đổi kiến trúc hệ thống hoặc toàn bộ kế hoạch thí nghiệm của repo.

## 2. Bốn tiêu chí thiết kế gold dataset

| Tiêu chí | Chức năng |
|---|---|
| **C1. Đáp án chính xác, đầy đủ và có căn cứ** | Bảo đảm từng gold answer đáng tin cậy. |
| **C2. Đúng quy chế và điều kiện áp dụng** | Bảo đảm không nhầm thời kỳ, khóa tuyển sinh hoặc đối tượng. |
| **C3. Tính đa dạng và độ bao phủ của câu hỏi** | Kiểm toàn tập theo nội dung, thao tác, cách hỏi và dạng nguồn. |
| **C4. Không trùng lặp và sử dụng benchmark nhất quán** | Bảo đảm kết quả đánh giá công bằng và có thể tái lập. |

### C1. Đáp án chính xác, đầy đủ và có căn cứ

**Tại sao chọn?** Đáp án chuẩn sai hoặc thiếu điều kiện sẽ khiến việc đánh giá hệ thống sai theo. Citation tồn tại chưa chứng minh kết luận đúng.

**Yêu cầu:** mỗi mẫu trả lời theo quy chế có đáp án tham chiếu, các ý bắt buộc và đoạn nguồn hỗ trợ. Bảo toàn con số, điều kiện và ngoại lệ liên quan đến câu hỏi. Chấp nhận cách diễn đạt hoặc căn cứ tương đương nếu thực sự đủ.

**Cách kiểm tra:** đối chiếu từng ý với nguồn, kiểm tính đầy đủ trong phạm vi hỏi; tính lại phép tính nếu có. Người thực hiện xác nhận nội dung cuối cùng.

### C2. Đúng quy chế và điều kiện áp dụng

**Tại sao chọn?** Ba quy chế có nội dung gần nhau nhưng không thể tùy ý dùng điều kiện của văn bản này để kết luận cho đối tượng thuộc văn bản khác.

**Yêu cầu:** phân biệt năm quy chế với khóa tuyển sinh; có căn cứ xác định đối tượng áp dụng. Câu so sánh giữ rõ kết luận của từng văn bản. Khi thiếu dữ kiện quyết định đáp án, ghi thông tin cần hỏi thêm.

**Cách kiểm tra:** đọc điều khoản áp dụng và chuyển tiếp liên quan, đối chiếu dữ kiện câu hỏi; không mặc định dùng quy chế mới nhất. Không suy thêm hồ sơ sinh viên ngoài dữ kiện đã cung cấp.

### C3. Tính đa dạng và độ bao phủ của câu hỏi

**Tại sao chọn?** Từng mẫu có thể đúng nhưng toàn bộ dataset vẫn bị lệch nếu chỉ tập trung vào một chủ đề, một thao tác đơn giản, một cách diễn đạt hoặc một dạng nguồn. Khi đó, kết quả benchmark chưa phản ánh đầy đủ những câu hỏi hệ thống cần xử lý.

**Yêu cầu:** toàn tập cần được thiết kế và báo cáo theo bốn chiều:

- **Nội dung:** trải trên các chủ đề quan trọng có trong corpus như tổ chức đào tạo, học phần, thi/đánh giá, học vụ, quyền lợi/nghĩa vụ và tốt nghiệp.
- **Thao tác trả lời:** có tra cứu trực tiếp, tổng hợp/so sánh và vận dụng tình huống hoặc tính toán. Đây là nhóm thao tác, không mặc định là ba mức khó tăng dần.
- **Cách hỏi:** có câu rõ ràng, tự nhiên theo cách sinh viên hỏi; có thể thêm viết tắt hoặc lỗi chính tả có kiểm soát. Có tình huống cần hỏi lại hoặc chưa thể kết luận vì nguồn không đủ.
- **Dạng nguồn:** có đoạn văn, bảng, công thức và điều kiện/ngoại lệ khi các cấu trúc đó thực sự xuất hiện trong nguồn. Số nguồn cần dùng được ghi riêng: một đoạn, nhiều đoạn cùng văn bản hoặc nhiều văn bản.

**Cách kiểm tra:** lập bảng phân bố thực tế theo bốn chiều và giải thích lý do chọn. Không yêu cầu mỗi câu đồng thời bao phủ mọi chiều và không coi tỷ lệ 40/40/20 là chuẩn bắt buộc. Với câu tình huống, kiểm dữ kiện đủ để kết luận; với câu tính toán, lưu phép tính, đơn vị và quy tắc làm tròn khi cần. Với bảng/công thức/ngoại lệ, đối chiếu quan hệ hàng–cột, biến số–đơn vị và điều kiện–ngoại lệ với bản gốc.

Các biến thể cách diễn đạt phải giữ nguyên dữ kiện nếu dùng để kiểm tính ổn định. Câu do LLM tạo được ghi là tổng hợp, không tuyên bố đại diện cho câu hỏi thực tế nếu chưa có dữ liệu người dùng. Việc giữ đúng định dạng Markdown/JSON không tự chứng minh nội dung cấu trúc đã được hiểu đúng.

### C4. Không trùng lặp và sử dụng benchmark nhất quán

**Tại sao chọn?** Nhiều câu chỉ đổi cách diễn đạt của cùng tình huống có thể làm số lượng và kết quả đánh giá trông lớn hơn năng lực được kiểm thực tế.

**Yêu cầu:** nhận diện họ tình huống, hạn chế lặp; biến thể cùng họ không tính như các tình huống độc lập. Chốt phiên bản và chuẩn chấm trước khi so sánh hệ thống; không sửa gold để khớp output của một hệ thống.

**Cách kiểm tra:** kiểm trùng nguyên văn và tương đồng ngữ nghĩa trong bộ gold; review cặp đáng ngờ, ghi lý do giữ/loại. Nếu sửa lỗi nguồn/đáp án sau khi đã chạy đánh giá, lưu phiên bản và chấm lại các hệ thống liên quan trên cùng bản sửa. Không dùng benchmark để điều chỉnh hệ thống rồi báo kết quả trên chính bộ đó như một phép đánh giá độc lập.

## 3. Cách quyết định mẫu đủ chất lượng

C1–C2 kiểm trực tiếp từng mẫu. C3–C4 kiểm nhãn từng mẫu và phân bố/chất lượng toàn tập; không yêu cầu mỗi câu đồng thời có bảng, công thức và nhiều văn bản.

Người thực hiện dùng **Đạt / Cần sửa / Loại**, kèm lý do. Mẫu chưa kiểm ghi **Chưa kiểm tra**. Không cộng điểm để bù lỗi đáp án bằng văn phong tự nhiên.

Mẫu được nhận làm gold khi nguồn, đáp án và phạm vi áp dụng đã được người thực hiện xác nhận, câu hỏi chấm được và vấn đề trùng lặp đã được xử lý. Toàn tập được kiểm lại độ phủ trước khi khóa benchmark.

Kiểm tự động xác nhận định dạng/liên kết/quote không thay review nội dung. LLM phản biện chỉ đề xuất sửa. Với một người duyệt cuối, ghi đúng quy trình này; không báo độ đồng thuận nhiều người khi chưa thực hiện.

## 4. Thông tin cần lưu cho mỗi mẫu

| Thành phần | Nội dung |
|---|---|
| Mã mẫu và họ tình huống | Nhận diện mẫu và các biến thể cùng tình huống. |
| Câu hỏi và dữ kiện | Nguyên văn câu hỏi, hồ sơ/bối cảnh đã cung cấp. |
| Đáp án tham chiếu | Câu trả lời được chấp nhận, bằng tiếng Việt, đúng phạm vi hỏi. |
| Các ý bắt buộc | Kết luận, điều kiện, ngoại lệ hoặc bước tính cần có. |
| Lỗi không được chấp nhận | Dùng sai quy chế, thiếu ngoại lệ làm đổi kết luận, suy diễn dữ kiện… |
| Bằng chứng nguồn | Văn bản, Điều/Khoản/Điểm, trang PDF và đoạn trích hỗ trợ từng ý; căn cứ tương đương nếu có. |
| Phạm vi áp dụng | Quy chế/đối tượng và căn cứ chọn; điểm chưa đủ thông tin nếu có. |
| Nhãn mô tả | Chủ đề, thao tác trả lời, cấu trúc nguồn, số nguồn, kiểu trả lời mong đợi. |
| Thông tin sinh và duyệt | Model thực dùng, phiên bản prompt, thời điểm; kiểm máy/LLM riêng; người duyệt, quyết định và ghi chú sửa. |

Kiểu trả lời mong đợi chỉ mô tả đáp án: trả lời có căn cứ, hỏi làm rõ hoặc chưa thể kết luận vì thiếu bằng chứng. Với hai kiểu sau, đáp án tham chiếu ghi thông tin cần hỏi hoặc giới hạn cần nêu; không ép tạo kết luận pháp lý/citation giả. Không cần suy ra nhánh xử lý bên trong hệ thống.

Với câu thiếu bằng chứng, phải rà nguồn phù hợp và ghi lý do thiếu; không lấy một lần tìm kiếm không có kết quả làm bằng chứng corpus không chứa đáp án.

Phụ lục kỹ thuật lưu node ID nếu có, đường dẫn và SHA-256 nguồn để truy vết phiên bản. Trang PDF đếm từ 1. Bản text 3626 chỉ hỗ trợ trích xuất; citation trỏ PDF scan canonical. Quote khớp dữ liệu trích xuất và quote đúng bản PDF là hai kiểm tra riêng.

## 5. Dùng gold để chấm câu trả lời của hệ thống

Tiêu chí chất lượng dataset khác với điểm chất lượng câu trả lời hệ thống sinh. Trên nhóm câu có đáp án quy chế, gold hỗ trợ ba phép chấm trong định hướng answer evaluation của repo:

| Khía cạnh | Câu hỏi khi chấm output hệ thống |
|---|---|
| Citation Accuracy | Nguồn dẫn có đúng, hỗ trợ nội dung và đủ cho các ý cần dẫn không? |
| Reasoning Accuracy | Áp dụng quy định, nối điều kiện/ngoại lệ và tính toán có đúng không? |
| Conclusion Accuracy | Kết luận có đúng đáp án tham chiếu, đúng phạm vi và đủ ý bắt buộc không? |

Chấp nhận diễn đạt tương đương, không yêu cầu chép giống đáp án mẫu. Độ giống câu chữ không thay kiểm con số, phủ định, điều kiện và kết luận. Bộ gold này không bổ sung metric retrieval hoặc đánh giá module verifier riêng.

Câu cần hỏi lại/chưa thể kết luận có checklist riêng: nêu đúng thông tin thiếu hoặc giới hạn bằng chứng, không bịa kết luận. Báo riêng nhóm này, không ép chấm citation pháp lý hoặc trộn vào mẫu số nhóm trả lời có căn cứ.

Rubric chi tiết và mẫu số phải chốt trước khi chạy benchmark. Việc ghi tên metric không có nghĩa scorer đã được triển khai hoặc chạy đánh giá.

## 6. Kế hoạch pilot khoảng 20 mẫu

Phân bố làm việc đề xuất:

| Nhóm chính, không chồng lấn | Số mẫu |
|---|---:|
| Tra cứu trực tiếp | 6 |
| Tổng hợp hoặc so sánh quy định | 6 |
| Vận dụng tình huống hoặc tính toán | 6 |
| Cần làm rõ dữ kiện | 1 |
| Chưa thể kết luận vì nguồn không đủ | 1 |
| **Tổng** | **20** |

Trong 18 câu có căn cứ, chọn nguồn trải trên cả ba quy chế và nhiều chủ đề. Gắn nhãn bảng/công thức/ngoại lệ và thời kỳ trên chính các câu này, không cộng thành mẫu mới. Có thể điều chỉnh phân bố theo chất lượng nguồn, phải ghi số thực tế và lý do. Không bắt buộc câu kiến thức tổng quát ngoài quy chế trong pilot này.

Hai mươi mẫu dùng thử cách biên soạn và duyệt, chưa phải cỡ mẫu chứng minh hiệu quả chung của hệ thống. Phân bố này thay đề xuất pilot cũ trong tài liệu, không tự thay quy mô benchmark toàn dự án.

## 7. Quy trình thực hiện và trạng thái

1. Chọn căn cứ, đọc điều kiện/ngoại lệ liên quan trong nguồn.
2. GPT‑6 Astra soạn câu hỏi, đáp án, ý bắt buộc và bằng chứng theo tiêu chí.
3. Kiểm định dạng, quote, nguồn, phép tính và câu trùng; ghi kết quả kiểm tự động riêng với nhận xét nội dung của LLM.
4. Người thực hiện đối chiếu PDF, sửa/duyệt từng mẫu và kiểm độ phủ toàn tập.
5. Khi bộ mẫu ổn, xem xét pipeline tự động và kế hoạch mở rộng; chỉ khóa benchmark khi review cùng chuẩn chấm đã hoàn tất.

Trạng thái: **candidate do LLM soạn → người thực hiện sửa/duyệt → gold**.
Mẫu chưa duyệt vẫn là candidate dù kiểm tự động đã đạt. Ghi model thực dùng; không gán provenance GPT‑6 Astra khi chưa gọi đúng model. Chưa sinh 20 mẫu trong lượt thống nhất tài liệu này; không tự đánh dấu R2/B1 hoặc các task hoàn tất.

## 8. Cơ sở khoa học của tiêu chí và độ đo

Các nguồn dưới đây là paper gốc hoặc trang công bố của tác giả/hội nghị, được đối chiếu ngày 10/09/2026. **Bốn tiêu chí và bộ ba độ đo của đề tài là thiết kế tổng hợp, điều chỉnh cho quy chế ĐHQGHN; không có một paper được dẫn nào quy định nguyên bộ này.**

### 8.1. Từng tiêu chí tham khảo từ đâu?

| Tiêu chí | Nghiên cứu làm cơ sở | Nội dung tiếp thu và giới hạn |
|---|---|---|
| **C1. Đáp án chính xác, đầy đủ, có căn cứ** | [ALCE — Gao et al., 2023](https://aclanthology.org/2023.emnlp-main.398/); [LegalBench-RAG — Pipitone & Alami, 2024](https://arxiv.org/abs/2408.10343) | ALCE phân biệt tính đúng của đáp án với chất lượng citation. LegalBench-RAG gắn câu hỏi pháp lý với đoạn nguồn cụ thể. Đề tài tiếp thu việc đối chiếu từng ý với bằng chứng; yêu cầu Điều/Khoản/Điểm và PDF canonical là điều chỉnh theo corpus. LegalBench-RAG nghiên cứu retrieval, không cung cấp trực tiếp độ đo đáp án cho đề tài. |
| **C2. Đúng quy chế và điều kiện áp dụng** | [TimeQA — Chen et al., 2021](https://arxiv.org/abs/2108.06314) | TimeQA xây dựng câu hỏi có đáp án phụ thuộc thời gian, yêu cầu hiểu và suy luận thời gian. Đây là cơ sở cho việc kiểm đúng thời kỳ. Cách ánh xạ khóa tuyển sinh, hiệu lực và chuyển tiếp phải lấy từ chính quy chế ĐHQGHN; TimeQA không xác lập quy tắc pháp lý đó. |
| **C3. Tính đa dạng và độ bao phủ của câu hỏi** | [HotpotQA — Yang et al., 2018](https://aclanthology.org/D18-1259/); [DROP — Dua et al., 2019](https://aclanthology.org/N19-1246/); [TAT-QA — Zhu et al., 2021](https://aclanthology.org/2021.acl-long.254/); [CheckList — Ribeiro et al., 2020](https://aclanthology.org/2020.acl-main.442/); [Datasheets for Datasets — Gebru et al., 2021](https://arxiv.org/abs/1803.09010) | HotpotQA hỗ trợ thiết kế câu nhiều nguồn và so sánh; DROP hỗ trợ câu cần suy luận rời rạc; TAT-QA hỗ trợ bảng, văn bản và tính toán; CheckList hỗ trợ tổ chức theo năng lực và biến đổi cách hỏi; Datasheets hỗ trợ mô tả thành phần và độ phủ. Đề tài tổng hợp thành bốn chiều: nội dung, thao tác, cách hỏi và dạng nguồn. Chủ đề cụ thể cùng tỷ lệ mẫu là lựa chọn riêng; các paper không chứng minh câu tổng hợp đại diện cho nhu cầu thực tế của sinh viên ĐHQGHN. |
| **C4. Không trùng lặp, sử dụng benchmark nhất quán** | [Lee et al., 2022](https://aclanthology.org/2022.acl-long.577/); [Datasheets for Datasets](https://arxiv.org/abs/1803.09010) | Lee et al. cho thấy trùng lặp và overlap có thể ảnh hưởng đánh giá; Datasheets hỗ trợ ghi lịch sử và giới hạn sử dụng dữ liệu. Đề tài vận dụng nguyên tắc kiểm trùng trong gold và quản lý phiên bản. Quy tắc họ tình huống/khóa chuẩn chấm là quy trình riêng; dẫn nghiên cứu này không mở lại công việc dữ liệu fine-tune. |

### 8.2. Từng độ đo tham khảo từ đâu?

Ba tên ở mục 5 là **độ đo vận dụng của đề tài**. Cần phân biệt metric thực sự trong paper với rubric được đề tài thiết kế thêm:

| Độ đo của đề tài | Nguồn và phép đo trong nghiên cứu | Cách vận dụng vào đánh giá đáp án quy chế |
|---|---|---|
| **Citation Accuracy** | [ALCE](https://aclanthology.org/2023.emnlp-main.398/), phần đánh giá citation quality: citation recall kiểm mức hỗ trợ cho các phát biểu; citation precision kiểm đóng góp của các citation. | Kế thừa nguyên tắc hỗ trợ và độ đủ bằng chứng, thêm kiểm đúng quy chế và vị trí nguồn. Điểm đạt/không đạt ở cấp câu trả lời là rubric riêng, **không đồng nhất với citation precision/recall của ALCE**. Chỉ khớp số Điều hoặc node ID không đủ. |
| **Reasoning Accuracy** | [HotpotQA](https://aclanthology.org/D18-1259/) có supporting-fact và joint evaluation; [DROP](https://aclanthology.org/N19-1246/) và [TAT-QA](https://aclanthology.org/2021.acl-long.254/) đánh giá đáp án bằng EM/F1 trong các bài toán cần suy luận, với TAT-QA có annotation phép suy ra đáp án. | Các paper hỗ trợ thiết kế bài toán nhiều bước và kiểm kết quả suy luận, **không trực tiếp cung cấp metric Reasoning Accuracy cho lập luận pháp lý**. Đề tài phải tự định nghĩa checklist áp dụng điều kiện, ngoại lệ và phép tính trên phần giải thích được trả ra. Không suy rằng đáp án cuối đúng thì toàn bộ lập luận đúng; không chấm quá trình suy nghĩ nội bộ của model. |
| **Conclusion Accuracy** | [ALCE](https://aclanthology.org/2023.emnlp-main.398/) đánh giá correctness tách khỏi citation; [DROP](https://aclanthology.org/N19-1246/) và [TAT-QA](https://aclanthology.org/2021.acl-long.254/) dùng đối chiếu đáp án tham chiếu qua EM/F1. | Kế thừa đối chiếu với gold answer; điều chỉnh thành kiểm kết luận, con số, phạm vi và các ý bắt buộc. Cách chấm nhị phân cho đáp án dài tiếng Việt là thiết kế của đề tài, **không phải lấy nguyên EM/F1 hay correctness metric của paper**. Cho phép diễn đạt tương đương. |

EM (Exact Match) kiểm khớp chính xác theo quy tắc chuẩn hóa của benchmark; F1 trong các benchmark QA nêu trên đo mức khớp đáp án theo quy tắc của từng bộ. Chúng không tự xác nhận lập luận đúng hoặc đủ ngoại lệ pháp lý.

Khi rubric nhị phân được khóa, có thể tổng hợp mỗi khía cạnh bằng `Accuracy = số câu đạt khía cạnh / số câu thuộc tập chấm khía cạnh`. Đây là cách tổng hợp của đề tài, không phải công thức sao chép từ ALCE. Phải ghi rõ tập chấm và xử lý lỗi: hệ thống không trả lời câu vốn có đủ căn cứ không được tự loại khỏi mẫu số; lỗi công cụ chấm phải xử lý hoặc báo chưa hoàn tất. Câu cần hỏi lại/thiếu bằng chứng vẫn được báo riêng theo mục 5.

### 8.3. Những lựa chọn không được gán cho paper

- Quy mô pilot 20 mẫu, phân bố 6/6/6/1/1, ba quy chế và việc người thực hiện duyệt cuối là lựa chọn của đề tài.
- Bốn tiêu chí là khung thiết kế dataset; ba Accuracy là cách đánh giá output. Điểm hệ thống cao không chứng minh dataset tốt và không quyết định giữ một câu trong gold.
- Bộ trạng thái Đạt/Cần sửa/Loại và ngưỡng đạt từng Accuracy cần rubric riêng; không coi việc trích dẫn paper là đã xác nhận độ tin cậy của rubric hoặc LLM judge.
- Bằng chứng nghiên cứu về thời gian, bảng hoặc suy luận được vận dụng sang quy chế; tính đúng của từng đáp án vẫn phải đối chiếu ba văn bản nguồn.

### 8.4. Danh mục tài liệu tham khảo

1. Gao, T., Yen, H., Yu, J., & Chen, D. (2023). **Enabling Large Language Models to Generate Text with Citations.** EMNLP 2023, 6465–6488. DOI: [10.18653/v1/2023.emnlp-main.398](https://doi.org/10.18653/v1/2023.emnlp-main.398). Xem phần Evaluation, đặc biệt Correctness và Citation Quality.
2. Pipitone, N., & Alami, G. (2024). **LegalBench-RAG: A Benchmark for Retrieval-Augmented Generation in the Legal Domain.** arXiv:2408.10343. [Paper](https://arxiv.org/abs/2408.10343). Xem cách xây benchmark và xác định đoạn bằng chứng pháp lý.
3. Chen, W., Wang, X., & Wang, W. Y. (2021). **A Dataset for Answering Time-Sensitive Questions.** NeurIPS 2021, Datasets and Benchmarks Track. [Paper/TimeQA](https://arxiv.org/abs/2108.06314). Xem thiết kế dữ liệu và câu hỏi phụ thuộc thời gian.
4. Yang, Z., et al. (2018). **HotpotQA: A Dataset for Diverse, Explainable Multi-hop Question Answering.** EMNLP 2018, 2369–2380. DOI: [10.18653/v1/D18-1259](https://doi.org/10.18653/v1/D18-1259). Xem supporting facts, comparison questions và evaluation metrics.
5. Dua, D., et al. (2019). **DROP: A Reading Comprehension Benchmark Requiring Discrete Reasoning Over Paragraphs.** NAACL-HLT 2019, 2368–2378. DOI: [10.18653/v1/N19-1246](https://doi.org/10.18653/v1/N19-1246). Xem question types và evaluation metrics.
6. Zhu, F., et al. (2021). **TAT-QA: A Question Answering Benchmark on a Hybrid of Tabular and Textual Content in Finance.** ACL-IJCNLP 2021, 3277–3287. DOI: [10.18653/v1/2021.acl-long.254](https://doi.org/10.18653/v1/2021.acl-long.254). Xem Answer Type and Derivation Annotation và Evaluation Metrics.
7. Ribeiro, M. T., Wu, T., Guestrin, C., & Singh, S. (2020). **Beyond Accuracy: Behavioral Testing of NLP Models with CheckList.** ACL 2020, 4902–4912. DOI: [10.18653/v1/2020.acl-main.442](https://doi.org/10.18653/v1/2020.acl-main.442). Xem capabilities, test types và invariance tests.
8. Gebru, T., et al. (2021). **Datasheets for Datasets.** Communications of the ACM, 64(12), 86–92; bản thảo đầu tiên năm 2018. [Bản tác giả](https://arxiv.org/abs/1803.09010). Xem Motivation, Composition, Collection Process và Maintenance.
9. Lee, K., et al. (2022). **Deduplicating Training Data Makes Language Models Better.** ACL 2022, 8424–8445. DOI: [10.18653/v1/2022.acl-long.577](https://doi.org/10.18653/v1/2022.acl-long.577). Xem phân tích near-duplicates và train–test overlap; ở đây chỉ tham khảo cơ sở kiểm trùng cho tính tin cậy của đánh giá.

## 9. Mẫu JSON để LLM sinh candidate

Contract máy đọc cho **một bản ghi** là [gold-pilot-candidate-v1.schema.json](gold-pilot-candidate-v1.schema.json) (JSON Schema Draft 2020-12). Đây là contract soạn **candidate QA cho pilot**, chưa phải schema benchmark chính thức của `eval_harness`/T58 và không làm thay đổi dev set hiện có. Để sinh 20 mẫu, yêu cầu LLM tạo từng bản ghi hợp lệ theo schema; khi lưu batch, dùng JSONL UTF-8 (một object JSON trên một dòng). Nên giao ID và kế hoạch phân bố từ ngoài prompt, tránh để model tự quyết định toàn bộ 20 câu hoặc tự nhận chúng là gold.

Ví dụ dưới đây minh họa **một candidate tra cứu trực tiếp**, dựa trên Điều 26 của quy chế 2010 trong Clean Tree v1.1. Đoạn trích và metadata đã đối chiếu với Tree; trang PDF và sự đầy đủ của căn cứ **vẫn chờ người thực hiện kiểm trên PDF canonical**. Ví dụ không phải một mẫu gold đã duyệt.

```json
{
  "schemaVersion": "answer-gold-candidate-v1",
  "candidateStatus": "CANDIDATE_UNREVIEWED",
  "caseId": "pilot-001",
  "questionFamilyId": "family-2010-thoi-gian-giang-day",
  "question": "Theo quy chế đào tạo đại học năm 2010, đơn vị đào tạo tổ chức giảng dạy trong khoảng giờ nào mỗi ngày?",
  "userContext": { "providedFacts": [] },
  "caseType": "DIRECT",
  "coverage": {
    "topic": "Thời gian hoạt động giảng dạy",
    "questionStyle": "NATURAL",
    "sourceForms": ["PROSE"],
    "sourceScope": "SINGLE_PASSAGE"
  },
  "applicability": {
    "requestedRegulationYears": [2010],
    "cohortYear": null,
    "basis": "Câu hỏi nêu rõ quy chế năm 2010.",
    "scopeNote": "Chỉ trình bày nội dung quy chế 2010; không suy từ đó rằng quy chế này áp dụng cho một sinh viên cụ thể."
  },
  "referenceAnswer": "Theo Điều 26 của quy chế 2010, thời gian hoạt động giảng dạy của đơn vị đào tạo là từ 7 giờ đến 21 giờ hằng ngày.",
  "requiredClaims": [
    {
      "claimId": "claim-1",
      "text": "Thời gian hoạt động giảng dạy của đơn vị đào tạo theo quy chế 2010 là từ 7 giờ đến 21 giờ hằng ngày.",
      "supportOptions": [{ "allOfEvidenceIds": ["ev-1"] }]
    }
  ],
  "prohibitedClaims": [
    "Không áp dụng mốc giờ này cho quy chế khác hoặc cho một sinh viên cụ thể khi câu hỏi không cung cấp căn cứ áp dụng."
  ],
  "evidence": [
    {
      "evidenceId": "ev-1",
      "documentId": "vnu_qd_3079_2010",
      "canonicalPdfPath": "data/main_data/canonical/3079_2010_quy_che_dao_tao_dai_hoc_trich_tu_phan_I.pdf",
      "canonicalPdfSha256": "aac7b9bb8bd0ce48d4fa15b27ea4698d8f1e595866d81a327570a93ea4953069",
      "canonicalPdfPage": 25,
      "nodeId": "node:vnu_qd_3079_2010:attached_regulation:article_26",
      "legalLocation": "Điều 26 — Thời gian hoạt động giảng dạy",
      "quote": "Thời gian hoạt động giảng dạy của đơn vị đào tạo từ 7 giờ đến 21 giờ hàng ngày"
    }
  ],
  "missingInformation": [],
  "sourceSearchPlan": []
}
```

### 9.1. Quy tắc điền trường theo bốn tiêu chí

| Tiêu chí | Trường liên quan | Quy tắc |
|---|---|---|
| C1 | `referenceAnswer`, `requiredClaims`, `prohibitedClaims`, `evidence` | Mỗi ý bắt buộc của câu có đáp án quy chế phải có ít nhất một phương án hỗ trợ trong `supportOptions`. Mỗi phương án chứa **đủ tất cả** `allOfEvidenceIds`; các phương án là lựa chọn thay thế nhau. Phải thỏa **mọi** `requiredClaims`. `quote` chép nguyên văn, không viết lại cho đẹp. Không bịa node, trang, SHA-256 hoặc căn cứ khi đầu vào chưa cung cấp. |
| C2 | `userContext`, `applicability` | `providedFacts` chỉ ghi dữ kiện thực sự có trong câu hỏi/bối cảnh. `requestedRegulationYears` là năm **văn bản được hỏi**, `cohortYear` là năm khóa tuyển sinh được nêu rõ; hai loại năm không hoán đổi. Nếu không biết, dùng `null`/mảng rỗng và giải thích trong `basis`/`scopeNote`. |
| C3 | `caseType`, `coverage` | `caseType` chọn đúng một nhóm chính; `coverage` gắn nhãn chủ đề, văn phong, dạng nguồn và phạm vi nguồn. Các nhãn là dữ liệu thống kê; phải kiểm phân bố trên toàn batch, không coi một dòng JSON đủ chứng minh độ bao phủ. |
| C4 | `caseId`, `questionFamilyId`, `schemaVersion` | ID là duy nhất trong batch; biến thể cùng tình huống dùng chung `questionFamilyId`. Phiên bản schema không phải phiên bản gold đã khóa. Trùng lặp ngữ nghĩa và tính độc lập của tập phải được review ngoài JSON Schema. |

`caseType` có năm giá trị: `DIRECT`, `SYNTHESIS_COMPARISON`, `SCENARIO_CALCULATION`, `CLARIFICATION`, `INSUFFICIENT_EVIDENCE`. Ba loại đầu là câu có đáp án dựa trên quy chế; `evidence` không rỗng và từng `requiredClaims[].supportOptions` không rỗng. Ví dụ, `[{"allOfEvidenceIds":["ev-1","ev-2"]},{"allOfEvidenceIds":["ev-3"]}]` nghĩa là **cần cả ev-1 và ev-2, hoặc chỉ ev-3** để hỗ trợ *một* ý. Với `CLARIFICATION`, `referenceAnswer` là câu hỏi làm rõ, `missingInformation` ghi dữ kiện cần hỏi, còn `evidence` và `supportOptions` để rỗng. Với `INSUFFICIENT_EVIDENCE`, `referenceAnswer` nêu giới hạn không thể kết luận; `sourceSearchPlan` liệt kê những phần corpus cần rà. Đây **chỉ là kế hoạch rà**, chưa chứng minh đã rà hoặc nguồn thực sự thiếu; người review phải ghi kết quả kiểm riêng trước khi nhận mẫu.

`requiredClaims` của hai loại không có đáp án quy chế mô tả nội dung bắt buộc của câu hỏi làm rõ/lời từ chối, không phải kết luận pháp lý. `sourceForms` để rỗng và `sourceScope` là `NONE`. `prohibitedClaims` có thể là `[]` nếu không có lỗi đặc thù cần nhắc, nhưng vẫn phải kiểm các suy diễn sai khi review. Nếu câu hỏi cần phép tính, mô tả dữ kiện và phép tính cần kiểm trong `requiredClaims`; schema này chưa tự tính hoặc xác nhận kết quả số học.

### 9.2. Đoạn hướng dẫn có thể đưa cho LLM

> Hãy tạo **một JSON object**, không kèm Markdown, đúng `gold-pilot-candidate-v1.schema.json` và `caseId`/`questionFamilyId` được giao. Chỉ dùng ba PDF canonical và các đoạn nguồn/metadata được cung cấp. Đầu tiên xác định khả năng trả lời và quy chế áp dụng, sau đó viết câu hỏi tự nhiên, đáp án tham chiếu, các ý bắt buộc, lỗi cần tránh và đoạn trích hỗ trợ từng ý. Giữ `candidateStatus` bằng `CANDIDATE_UNREVIEWED`. Không tự nhận đã kiểm PDF hoặc được người duyệt chấp thuận. Nếu không xác định được quote, node, trang hoặc SHA-256 từ nguồn được cung cấp, không bịa giá trị: báo thiếu đầu vào để người biên soạn bổ sung, thay vì tạo một bản ghi có vẻ hợp lệ. Không thêm nhãn route/slot hoặc dữ liệu fine-tune.

JSON Schema chỉ kiểm cấu trúc/kiểu dữ liệu và một số ràng buộc theo loại câu. Trước khi nhận gold, kiểm thêm: `evidenceId`/`claimId` duy nhất và mọi tham chiếu trong `allOfEvidenceIds` tồn tại; document ID khớp path/node/hash; quote khớp node **và** PDF canonical; trang và phạm vi Điều/Khoản/Điểm đúng; mỗi phương án bằng chứng thực sự đủ hỗ trợ ý được liên kết; tình huống áp dụng đúng; phép tính đúng; câu trùng/họ câu và độ phủ toàn tập. Kết quả kiểm máy, nhận xét LLM, danh tính/quyết định của người review và manifest/hash khi khóa benchmark phải được ghi bởi quy trình bên ngoài output LLM; model không tự điền các trường phê duyệt này.
