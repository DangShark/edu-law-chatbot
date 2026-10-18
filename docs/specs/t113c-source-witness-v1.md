# T113C — canonical quote witness và output rejection diagnostics

14/10/2026. Bug fix theo acceptance T113C/user duyệt sau C2, không đổi kiến trúc,
model, corpus, gold, prompt ngữ nghĩa hoặc public HTTP response/error-code unions.

## Acceptance

1. Quote nguồn có thể khác whitespace nhưng mọi ký tự không phải whitespace
   phải giữ nguyên, case-sensitive, không Unicode folding/sửa dấu/số/phủ định.
   Tìm contiguous span và materialize chính substring của evidence; giữ offsets
   để kiểm witness. Blank/absent/reordered/changed quote bị từ chối.
2. EvidenceId phải tồn tại; node thuộc chính evidence/coveredNodeIds; node con
   phải resolve canonical đúng doc và nằm trong page range của evidence. Quote
   phải có cả trong presented text và excerpt của chính node, không lấy sibling.
   Với own node, page ranges có quan hệ chứa nhau (excerpt con hoặc family có
   tiêu đề ở trang trước); với covered node, canonical range phải nằm trong
   presented range. Không nhận ranges rời nhau. Quote vẫn phải thuộc chính node.
   Runtime cung cấp canonical resolver; caller Python không có resolver chỉ được
   bind own node theo presented text, witness canonical=null, không chứng nhận canonical.
   Áp dụng cả requirements và release. Không dùng nguồn thay inputQuote caller;
   inputQuote vẫn literal exact trong question; known slots/missing release giữ.
3. Tối đa hai output attempts. Phân biệt syntax/schema/source/domain trong
   diagnostics nội bộ bằng mã/path allowlisted, không raw values/exception text.
   Giữ public error codes và shape; trace hiện có vẫn fieldPaths/hash, server log
   bổ sung category/reason và hash tương ứng để đối chiếu. Domain acceptance
   không chứng minh model hiểu đúng sự cần thiết của missing slot.
4. Tests tái hiện trước fix, positives whitespace + negatives số/phủ định/node/
   document/page/caller facts, fake workflow và diagnostics; không mạng unit test.
   Replay saved outputs chỉ offline/schema/source/callback checks, không sửa raw
   outputs hoặc coi thay đổi cơ học là chấm lại chất lượng/khôi phục workflow.
5. Giữ v6 raw/snapshots/score/labels và archive355inputs nguyên. Source runtime
   mới không còn khớp freeze v6 cũ là expected; không cập nhật freeze cũ để né drift.
   Full pytest/Ruff/mypy, hash/doc check trước COMPLETE; không mở live mới ở task này.

## Delivery

COMPLETE_OFFLINE14/10. Trace attempt dùng `INVALID_JSON` cho lỗi parse và
`INVALID_SCHEMA` cho source/domain/shape; public unions và final provider error
vẫn giữ tương thích. Log `structured_output_rejected` có category/reason/path và
hash, không raw values; hiệu lực trong workflow telemetry scope. Hai attempts
không thay input/schema hoặc tự sửa verdict âm. ID evidence quá dài cũng thành
source rejection có kiểm soát, không để tràn giới hạn chuyển đổi integer.
[Verification và giới hạn](../operations/t113c-source-witness-20261014.md).
