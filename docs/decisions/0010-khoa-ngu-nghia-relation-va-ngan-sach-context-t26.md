# ADR-0010: Khóa ngữ nghĩa relation và ngân sách context T26

## Trạng thái

Đã chấp thuận. ADR này bổ sung ADR-0003, ADR-0007 và ADR-0009 cho T26; không
thay đổi ontology năm relation hoặc provider/model đã khóa.

## Ngày

2026-08-24

## Bối cảnh

Ontology hiện mới liệt kê tên relation nhưng chưa khóa hướng cạnh và kiểu endpoint.
Nếu để LLM tự diễn giải, cùng một quan hệ có thể được sinh theo hai chiều hoặc nối
những loại thực thể không có nghĩa, làm graph không tái lập dù output vẫn đúng JSON.

Người thực hiện xác nhận model card `DeepSeek-V4-Flash` trên FPT Marketplace công bố
context length 500K token và max output 200K token. FPT công khai endpoint Chat
Completions tương thích và cho phép điều chỉnh `max_tokens`, nhưng chưa có contract
công khai riêng về structured output cho model này. Vì vậy T26 có thể tận dụng context
lớn hơn T25 nhưng vẫn phải giữ request non-streaming, JSON-only và có ngân sách theo
task.

## Quyết định

### Hướng và kiểu endpoint

| Relation | Source | Target | Ý nghĩa trong MVP |
|---|---|---|---|
| `MAPPED_TO` | `PROVISION` | `DOCUMENT` | Quy định thuộc logical document nào. |
| `DEFINED_IN` | `LEGAL_CONCEPT` | `PROVISION` | Khái niệm được định nghĩa hoặc giải thích trực tiếp trong quy định. |
| `REFERS_TO` | `PROVISION` | `PROVISION` | Quy định nguồn dẫn chiếu rõ tới quy định đích trong corpus. |
| `APPLIES_TO` | `PROVISION` | `COHORT_PERIOD` | Quy định áp dụng rõ cho khóa/nhóm người học theo thời điểm. |
| `SUPERSEDES` | `DOCUMENT` | `DOCUMENT` | Văn bản mới thay thế văn bản cũ theo bằng chứng nguyên văn. |

- Không cho self-loop.
- Source của bốn relation đầu phải là candidate cục bộ của context, trừ source
  `DOCUMENT` của `SUPERSEDES` là document hiện hành của context.
- Target phải là entity ID đã có trong tập candidate T25; T26 không tạo entity mới.
- `REFERS_TO` chỉ được sinh khi text có dẫn chiếu rõ, không suy ra chỉ vì hai quy định
  cùng chủ đề. `SUPERSEDES` chỉ dùng bằng chứng thay thế rõ, không suy ra từ năm ban hành.
- Mỗi relation phải có quote nguyên văn từ clean Tree trong đúng context; mọi output
  ban đầu là `UNREVIEWED`.
- Evidence quote có thể dài tối đa 2.000 ký tự. Đây chỉ là giới hạn serialization;
  quote dài vẫn phải khớp nguyên văn trong đúng node và không có khoảng trắng ngoài.

### Chia context và ngân sách

1. Context T26 dùng lát cắt một Điều cùng toàn bộ Khoản/Điểm con. Phần Quyết định ban
   hành dùng một context riêng cho mỗi document. Pilot theo Chương và theo bốn Điều đã
   lặp lỗi HTTP 524 ở gateway FPT; lát cắt một Điều giữ catalog target toàn document
   nhưng giới hạn source/evidence để response hoàn tất trước timeout gateway.
2. Mỗi context chứa full text của lát cắt, local entity IDs và catalog entity tham
   chiếu tối giản. Catalog có toàn bộ ba `DOCUMENT`, các `PROVISION` thuộc logical
   document hiện tại và các entity cục bộ cần cho `DEFINED_IN`/`APPLIES_TO`. Không gửi
   toàn bộ `PROVISION` của cả ba văn bản vào mọi context vì làm tăng nhiễu và có thể
   biến một văn bản ngoài corpus chỉ được nhắc tới thành endpoint graph.
3. Giới hạn context serialization của T26 là 450.000 ký tự. Đây là guard xác định,
   không được trình bày như phép quy đổi chính xác từ ký tự sang token.
4. T25 tiếp tục dùng 8.192 output token. T26 dùng tối đa 16.384 output token và timeout
   client 600 giây; provider adapter từ chối cấu hình vượt hard cap 200.000 token. Model
   capacity lớn không loại bỏ timeout ở gateway đứng trước model.
5. Không dùng `stream=true`, `response_format` hoặc tool calling khi chưa có contract
   chính thức được kiểm chứng. Response hoàn chỉnh phải qua schema, endpoint-policy và
   evidence-grounding validator trước khi ghi candidate.
6. Smoke live có opt-in riêng và phải đạt trước full run. Full run ghi checkpoint sau
   từng context, không retry mù khi kết quả request không rõ.

## Các phương án đã cân nhắc

### Một request cho toàn corpus

- Ưu điểm: ít lần gọi và tận dụng context window lớn.
- Nhược điểm: attention bị dàn trải, output rất lớn và một lỗi làm mất toàn batch.
- Không chọn: khó resume và khó cô lập lỗi hơn lát cắt theo Chương.

### Một request cho mỗi Điều như T25

- Ưu điểm: evidence cục bộ, resumable và đã vượt qua ca 524 của context rộng.
- Nhược điểm: 167 request và tốn overhead.
- Chọn sau pilot: catalog target cùng document vẫn cho phép phân giải dẫn chiếu liên Điều.

### Luôn đặt max output 200K

- Ưu điểm: giảm nguy cơ truncation.
- Nhược điểm: tăng unbounded-consumption risk và không cải thiện chất lượng khi schema
  đã giới hạn số entity/relation trong từng lát cắt.
- Không chọn: 16K đủ dư địa cho một Điều và giảm rủi ro response vượt timeout gateway.

## Hệ quả

- Policy có thể được kiểm thử xác định độc lập với chất lượng model.
- Context T26 có catalog tham chiếu lớn hơn T25 nhưng vẫn giữ 167 lát cắt nhỏ; mỗi
  failure có thể retry độc lập mà không làm mất kết quả đã đạt.
- Model capacity không thay review gate: relation chỉ được dùng retrieval sau
  `APPROVED`.
- Nếu FPT thay đổi model limit hoặc công bố structured-output contract, phải pilot và
  cập nhật ADR trước khi đổi request shape hay hard cap.

## Kết quả triển khai

- Batch v5 có 167 context: 164 Điều và 3 phần quyết định; context lớn nhất 67.784 ký
  tự, thấp hơn guard 450.000 ký tự.
- Live smoke đạt 5/5. Full runner sau checkpoint/retry đạt 167/167 context, 0 failure;
  một số request tạm thời trả HTTP 524 hoặc output sai schema/evidence đều bị từ chối
  trước khi retry.
- Full report sinh 923 occurrence, hợp nhất xác định thành 911 relation candidate:
  622 `MAPPED_TO`, 215 `DEFINED_IN`, 62 `REFERS_TO`, 10 `APPLIES_TO` và 2
  `SUPERSEDES`.
- Review phân tầng 39 candidate chấp nhận 35 và loại 4 false positive ngữ nghĩa. Vì
  vậy toàn bộ candidate set vẫn `UNREVIEWED`; không dùng trực tiếp cho retrieval.
