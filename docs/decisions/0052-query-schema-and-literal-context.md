# ADR-0052 — Schema theo vai trò, context đổi điểm và usage từng call

Ngày 04/10/2026. ACCEPTED theo yêu cầu sửa hai vấn đề truy vấn/context của người dùng.
Bổ sung ADR-0043/0044/0051; không đổi corpus, index, embedding, model hoặc QLoRA.

## Bằng chứng trước sửa

Hai câu người dùng với context rỗng đều trả ANSWER trong một lần tái hiện:
học cải thiện dùng Hierarchy, 35 evidence, 24.049 total tokens/5 calls; B+ dùng
Hybrid, 11 evidence, 54.588 total tokens/5 calls. Không kết luận lỗi báo bởi người
dùng luôn tái hiện hoặc thiếu lựa chọn quy chế là nguyên nhân duy nhất.

Code chỉ dùng `json_object`, nên syntax JSON không bảo đảm schema role. T81 đã
có CLAIM_COUNT_MISMATCH và generation schema error. Verifier trả sai cấu trúc
lại được coi như FAIL nội dung để yêu cầu generator viết lại, gây lượt gọi dư.
Grounded retry gửi nguyên prompt ở greedy decoding, không có hướng dẫn sửa schema.
Hybrid lấp ngân sách text 36.000 byte rồi generator thêm text node con/metadata;
ngân sách đó không phải kích thước toàn prompt. UI hiển thị tổng mọi call như
"Token API", dễ bị hiểu là context của một call.

## Quyết định

- Per-call ContextVar truyền JSON schema qua AsyncChatAdapter/to_thread tới
  RemoteChatClient, host và vLLM; không lưu schema vào state chung của client.
  Giữ `json_object` cho consumer chưa đặt schema. Generator ràng buộc số section;
  semantic/holistic verifier ràng buộc số phần tử theo input. Local validators
  và citation/semantic/arithmetic gates vẫn quyết định chấp nhận nội dung.
  Live biến thể C+ còn phát hiện node đúng nhưng evidenceId sai; generator schema
  ràng buộc từng cặp evidenceId–nodeId thuộc selected context, không sửa nhãn
  hậu kiểm hay cho qua citation sai. Đây là membership, không bảo đảm supported.
  Node nguồn được chọn trước nhãn evidence trong schema/prompt để tránh việc
  chọn E1 trước rồi bị grammar ép sang node khác. Kiểm tra nguồn độc lập còn
  phát hiện verifier LLM false PASS cho citation C+ không chứa C+; direct literal
  conversion có thêm gate anchor trong chính cited excerpt theo từng văn bản.
  Gate này chỉ là điều kiện cần, không xác nhận giá trị số hoặc legal correctness.
- Verifier sai schema có một lần correction tại chính role verifier, giữ nguyên
  input. Nếu vẫn sai, báo PROVIDER_OUTPUT_ERROR, không kết luận legal abstention.
  Generator retry nhận hướng dẫn schema; không chấp nhận output bị cắt/sai citation.
- Grade/thang điểm là regulatory lookup có thể trả theo ba phiên bản; không
  cần gọi clarification chỉ vì người dùng chưa chọn quy chế.
- Với Hybrid FAST, không nhiều vế, câu đổi một ký hiệu điểm tường minh và ngắn:
  ưu tiên **toàn điều** trong candidates chứa đúng ký hiệu. Đây là literal query
  anchor, không là bảng đáp án/threshold. Có điều kiện học lại/tốt nghiệp, nhiều
  ký hiệu, nhiều vế hoặc thiếu ký hiệu ở một văn bản thì giữ context rộng. Scope,
  candidates và byte-budget round-robin không đổi. Không bật reranker mới.
- Generator/verifier đều giữ excerpt nguyên văn của từng citation. Thử nghiệm
  dedup bằng span Unicode đã rút lại: Qwen 4B không chọn ổn định đúng khoản từ
  metadata span; kiểm trực tiếp C+ phát hiện citation sai dù LLM verifier PASS.
  Không đổi chất lượng grounding lấy giảm token. Dedup serialization chỉ nghiên
  cứu lại khi có representation và verification bảo toàn nguồn; hiện giảm
  context bằng bỏ whole evidence dư trong direct literal lookup. Text evidence,
  provenance/canonical citation và local source lookup không đổi.
- Trace có usage từng call và max prompt/total mỗi call, tách khỏi tổng workflow.
  Không suy token từ bytes; usage thiếu thì max/tổng tương ứng là null.

## Đánh giá

T82 giữ artifact dưới tmp/t82, tests offline và live smoke giới hạn. Diagnostic
paired Hybrid context trên bộ 200 dùng label sau khi code/selector đã khóa,
không tune rules/prompt theo referenceAnswer. Đây không phải điểm full Adaptive,
không là so sánh thắng baseline hoặc human-reviewed legal accuracy.
Bộ hiện tại có nhãn CANDIDATE_UNREVIEWED; so sánh cuối phải review/khóa test,
giữ generator/decoding/corpus/metric và protocol context đồng nhất.

Schema decoding theo [vLLM structured outputs](https://docs.vllm.ai/en/stable/features/structured_outputs/).
Plan và verification: [T82](../../tasks/query-evidence-efficiency-plan.md).
