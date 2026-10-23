# Benchmark v2 — taxonomy kiểu suy luận và quy tắc gán nhãn

Quyết định: [ADR-0114](../../docs/decisions/0114-branch-separation-hierarchical-tree-graph-link.md) · task T163A.
Mỗi câu có `caseType` (hành vi, như v1, thêm `OUT_OF_SCOPE`) và khối `reasoning` (kiểu suy luận, nhánh kỳ vọng, đường
suy luận gold). Nhãn do agent gán/soạn và ghi lý do; user duyệt khoảng 100 câu. Đường suy luận gold được soạn từ văn bản,
**không** dựa vào cạnh của bất kỳ graph nào (tránh graph tự chấm graph).

## 1. Kiểu suy luận (`reasoning.type`)

| Mã | Định nghĩa | `expectedRoute` | Số câu mục tiêu |
|---|---|---|---:|
| `OUT_OF_SCOPE` | Không thuộc quy chế đào tạo của ba văn bản (thời tiết, lập trình, học phí ngoài quy chế, quy chế trường khác…) | `GENERAL_LLM` | 20 |
| `CLARIFICATION` | Thiếu dữ kiện quyết định câu trả lời (thường là khóa/quy chế áp dụng) | `null` | 15 |
| `INSUFFICIENT_EVIDENCE` | Trong phạm vi chủ đề nhưng ba văn bản không quy định | `null` | 20 |
| `L1_LOOKUP` | Câu trả lời nằm trong **một** đơn vị (Khoản, hoặc Điều không Khoản, kèm các Điểm của nó) của một văn bản; chỉ cần đọc | `HYBRID_RAG` | 70 |
| `L2_LIGHT_REASONING` | Một văn bản; đối chiếu dữ kiện của người hỏi với điều kiện/ngưỡng, hoặc gom vài đơn vị **cùng một Điều**, hoặc câu nhiều ý mà mỗi ý trả lời bằng một đơn vị độc lập (trait `MULTI_PART`) | `HYBRID_RAG` | 50 |
| `R1_CROSS_DOCUMENT` | Phải dùng căn cứ từ ≥ 2 văn bản: so sánh, thay đổi qua phiên bản | `HIERARCHICAL_RAG` | 45 |
| `R2_REFERENCE_EXCEPTION` | Đơn vị cần dùng dẫn chiếu tường minh sang đơn vị khác ("theo quy định tại Điều…", "khoản 2 Điều này") hoặc một ngoại lệ/giới hạn nằm ở **Điều khác** sửa kết luận; câu trả lời cần cả hai | `HIERARCHICAL_RAG` | 30 |
| `R3_MULTI_HOP_CHAIN` | ≥ 2 quy tắc ở **các Điều khác nhau** của một văn bản mà kết luận phụ thuộc vào việc nối chúng: hệ quả/trạng thái của quy tắc trước là điều kiện của quy tắc sau (`LEADS_TO`, `REQUIRES`), hoặc hai quy tắc cùng ràng buộc một khái niệm (`SHARES_CONCEPT`); không dựa trên dẫn chiếu tường minh | `HIERARCHICAL_RAG` | 35 |
| `R4_CALCULATION` | Phải tính ra một số mới để kết luận: cộng/trừ/nhân/chia, tỷ lệ, trung bình có trọng số, quy đổi thang điểm qua bảng, cộng thời hạn | `HIERARCHICAL_RAG` | 40 |
| `R5_STRUCTURE_AGGREGATE` | Hỏi về cấu trúc (chương/mục gồm những điều nào) hoặc liệt kê/đếm mọi trường hợp rải trên nhiều Điều của một văn bản | `HIERARCHICAL_RAG` | 25 |

Phân bố chấp nhận ±10% mỗi nhóm; tổng mục tiêu 350.

## 2. Quy tắc ranh giới

1. **Khóa/năm nhập học** chỉ quyết định văn bản áp dụng. Câu hỏi về một khóa dùng một văn bản → không phải R1. Phân giải
   phiên bản là việc chung của mọi nhánh.
2. **L2 và R4**: so một số người hỏi đưa ra với một ngưỡng ("GPA 1,9 có bị cảnh báo không") là L2. Phải tính ra một số mới
   (tổng tín chỉ trừ môn không tính, điểm trung bình, quy đổi, mốc ngày) là R4, kể cả khi mọi dữ kiện nằm trong một đơn
   vị. Tra một bảng một lần (điểm 8,4 → B+) là L1.
3. **L2 và R3**: nhiều đơn vị cùng Điều là L2. Các Điều khác nhau và nối bằng hệ quả là R3. Nối bằng dẫn chiếu tường minh
   là R2 (kể cả dẫn chiếu sang khoản khác cùng Điều). Ngoại lệ cùng Điều không có dẫn chiếu không làm câu thành R2 (ghi
   trait `EXCEPTION_SAME_ARTICLE`). Một Điều chỉ là ngữ cảnh, không quyết định kết luận, thì không làm câu thành R3.
4. **L1 và L2**: chỉ đọc một đơn vị là L1, kể cả khi câu hỏi viết dạng tình huống. Phải đối chiếu dữ kiện của người hỏi
   với điều kiện/ngưỡng để kết luận là L2.
5. **R1** phải cần căn cứ ở ≥ 2 văn bản. Lấy hiệu giữa hai giá trị của hai phiên bản không tính là R4.
6. **Nhiều kiểu cùng có mặt**: nhãn chính theo thứ tự ưu tiên R3 > R4 > R2 > R1 > R5 > L2 > L1; các kiểu còn lại ghi vào
   `reasoning.traits`.
7. Câu cũ có căn cứ gold sai hoặc thiếu so với định nghĩa thì sửa căn cứ hoặc loại câu, ghi lý do. Không đổi nhãn để vừa
   căn cứ cũ.

## 3. Đường suy luận gold (`reasoning.path`)

Mỗi bước `{from, relation, to, note}` nối hai `evidenceId` của chính câu đó. `hops` = số bước. Một Điểm và Khoản cha
chứa nó là cùng một đơn vị, không cần bước.

| `relation` | Nghĩa |
|---|---|
| `SAME_PARENT` | Hai đơn vị cùng Điều cha hoặc cùng Chương (cấu trúc cây) |
| `REFERS_TO` | `from` dẫn chiếu tường minh tới `to` |
| `EXCEPTION_TO` | `from` là ngoại lệ hoặc giới hạn của quy tắc ở `to` |
| `LEADS_TO` | Hệ quả/trạng thái ở `from` là điều kiện kích hoạt `to` |
| `REQUIRES` | `from` đòi điều kiện tiên quyết được quy định ở `to` |
| `PARAMETER_OF` | `from` cung cấp ngưỡng/hệ số/công thức dùng trong phép tính ở `to` |
| `CORRESPONDS_TO` | Hai đơn vị ở hai văn bản quy định cùng nội dung (đối ứng phiên bản) |
| `SHARES_CONCEPT` | Hai đơn vị ở hai Điều khác nhau của cùng văn bản cùng quy định một khái niệm/đối tượng (cần gom để trả lời đủ) |

Ràng buộc (validator kiểm): L1 có `hops = 0`; L2 chỉ dùng `SAME_PARENT`; R1 có `CORRESPONDS_TO` và ≥ 2 văn bản; R2 có
`REFERS_TO` hoặc `EXCEPTION_TO`; R3 có ≥ 1 bước `LEADS_TO`/`REQUIRES`/`SHARES_CONCEPT`; R5 có ≥ 1 bước; R4 có thể
`hops = 0` khi mọi dữ kiện nằm trong một đơn vị; các nhóm hành vi không có evidence và path.

## 4. Nguồn và chọn câu

- Câu cũ: 360 câu `gold-300-candidates-v1.json` + 25 câu `rule-chain-v1.json` (45 câu stress v2 đã nằm trong bộ 360).
  Nhãn từng câu và lý do ở [relabel-v1.json](v2-authoring/relabel-v1.json); pilot-572 bị loại (gold chưa xác định,
  user 23/10).
- Nhóm dư (L1, L2, R1) được chọn tất định theo seed, phân tầng theo văn bản và chủ đề; không chọn theo điểm của bất kỳ
  phương pháp nào. Câu không được chọn vẫn nằm trong bản archive.
- Câu mới soạn từ văn bản nguồn, trích nguyên văn, kiểm phép tính bằng code.
