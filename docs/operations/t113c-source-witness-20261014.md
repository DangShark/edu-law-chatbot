# T113C — canonical quote witness và diagnostics

14/10/2026. **COMPLETE_OFFLINE**, theo bước tiếp sau T117/C2 được user duyệt.
Đã dùng debugging/TDD để tái hiện trước sửa, triển khai từng lát và review năm
trục (đúng, dễ đọc, kiến trúc, an toàn, hiệu năng). Không inference live, không
đổi model/router/retriever/semantic system prompts/temperature/gold/corpus/Tree/
Graph/Mapping/index. Không đổi public HTTP response unions hoặc thêm error codes.

## 1. Sửa tổng quát

- `workflow/source_witness.py`: chỉ cho phép khác whitespace, case-sensitive.
  Lấy lại chính substring nguyên văn và offsets trong presented text/canonical
  excerpt; không casefold, sửa dấu, đổi số/phủ định hoặc ghép các đoạn rời nhau.
  Cả requirements lẫn release phải dẫn đúng evidence/node/doc/page và có quote
  trong chính node được dẫn. Membership trong family không cho phép mượn sibling.
- Own node hỗ trợ hai dạng page range lồng nhau: excerpt con của canonical article,
  hoặc presented family mở rộng do tiêu đề ở trang trước. Covered-node canonical
  range phải nằm trong presented range. Không cho qua range rời nhau; kiểm quote
  của chính node vẫn bắt buộc. Đây là tương thích metadata presentation đã có,
  không sửa metadata hay bổ sung căn cứ.
- Runtime có canonical resolver. Python caller không truyền resolver chỉ bind
  được own-node presented span, canonical=null; không thể chứng nhận covered node.
  Witness là private Python attribute, không thêm field vào model dump/API.
- Caller `inputQuote` vẫn phải là substring exact trong question; known slots,
  missing release và các model constraints giữ nguyên. ID evidence dài 5.000
  chữ số bị từ chối có kiểm soát, không gây integer conversion ValueError.
- `providers/diagnostics.py`/`workflow/structured.py`: typed internal rejection,
  log `structured_output_rejected` có category/reason/path allowlisted + hashes,
  stage/attempt; hiển thị cả ở formatter thông thường. Không raw output, câu hỏi,
  giá trị/key không biết hoặc exception text. Category: JSON_SYNTAX / SCHEMA /
  SOURCE_BINDING / DOMAIN; root model constraint thuộc DOMAIN, không phải parse.
- Trace attempt dùng INVALID_JSON cho parse, INVALID_SCHEMA cho source/domain/
  shape. Final provider error vẫn INVALID_JSON tương thích cũ sau hai attempts:
  mã cuối này **không được dùng để suy nguyên nhân syntax**. Xem attempt paths và
  rejection event cùng input/response hash. Không tăng attempts hoặc retry HTTP.
  Correction chỉ thêm static reason/path, giữ original input/schema; semantic
  negative hợp contract không bị retry hoặc đổi verdict.

Không hardcode câu benchmark, năm, ngưỡng pháp lý hay nhãn đúng/sai. Unit fixtures
mới hoàn toàn synthetic. Quote/source PASS chỉ chứng minh provenance, **không**
chứng minh đúng nghĩa, cần hỏi missing slot hay legal answer đúng.

## 2. Kiểm thử và review

- RED ban đầu: 8 failures về whitespace/ownership; diagnostics 6 failures;
  sau đó có RED riêng cho page range có heading và evidence ID quá dài.
- GREEN cuối: **99 focused PASS**, **2.376 root PASS**, 1 warning Starlette/httpx
  có sẵn. 47 tests mới so với root2.329 trước T113C.
- **Ruff toàn packages PASS; mypy RAG/eval/API 215 source files PASS**.
- Hai public clarification JSON schemas đối chiếu archive: identical. Local links
  của contract/receipt và `git diff --check` PASS; không stage/commit thay đổi.
- Mutation: đảo điều kiện document ownership làm 2 negative tests fail;
  đã restore và chạy root GREEN sau restore.
- Review phát hiện fixture cũ chỉ cho resolve ở generation, hoặc đưa synthetic
  evidence khác excerpt của FakeSources: đã cấp đúng canonical fixture. Giữ các
  assertions về route, call count, normalized context và không generation.
  Test shape-error được cập nhật từ INVALID_JSON sang INVALID_SCHEMA với path
  "$", theo taxonomy mới; không bỏ test/assertions để che lỗi.
- Không dependency/lockfile/API schema/front-end changes trong task này.

Lệnh root:

```powershell
$env:UV_CACHE_DIR = 'D:/edu-law-chatbot/tmp/uv-cache'
$env:PYTHONIOENCODING = 'utf-8'
uv run --locked --offline pytest -q -p no:cacheprovider --basetemp=tmp/t113c/pytest-root-final
uv run --locked --offline ruff check packages
uv run --locked --offline mypy --python-version 3.12 packages/rag_engine/src packages/eval_harness/src packages/query_api/src
```

Không dùng lại basetemp trên khi tái lập; chọn suffix mới. Lệnh focused ở
[README package](../../packages/rag_engine/README.md#t113c-source-bound-clarification-validation).

## 3. Offline replay đủ158 saved grounding responses

Reconstruct presented evidence bằng đúng `CanonicalHeadingPresentation`, assert
từng evidenceId/nodeId/coveredNodeIds/documentId/text bằng payload đã gửi. Dùng
canonical resolver production; không load encoder hay gọi network.

Mỗi saved response được replay độc lập qua callback thật với FakeJsonChatProvider,
lặp cùng response tối đa hai lần để kiểm cả đường lỗi. Đây **không** là chạy lại
chuỗi hai responses thực tế, không sinh correction mới bằng LLM hoặc đo workflow
recovery. Callback cũ nạp từ archive đã kiểm SHA, trong module in-memory riêng;
dùng base contracts không đổi. Mọi158responses giữ trong mẫu số.

| Callback cũ → mới | Số saved responses |
|---|---:|
| Rejected → accepted required | 20 |
| Rejected → accepted release | 2 |
| Accepted required → accepted required | 11 |
| Accepted required → source rejected | 3 |
| Rejected → source rejected | 63 |
| Rejected → domain rejected | 59 |
| Tổng | 158 |

Mới có33accepted contract responses,66source rejections,59domain rejections.
66source:38quote không thuộc canonical node,24quote không visible,4node không
thuộc evidence. 59domain:20model constraints,22caller fact không exact trong
question,17missing release. Thứ tự kiểm quyết định reason đầu tiên; một response
có thể đồng thời có nhiều vấn đề, không diễn giải counts là nguyên nhân độc lập.

Trong63attempts C2 từng xếp quote-fail nhưng whitespace-visible:22nay accepted,
28vẫn source fail,13domain fail. Hai node-binding failures calls612/616 vẫn bị
chặn SOURCE_NODE. Ba response cũ từng accepted nay source-rejected:
calls602/pilot-195,629/pilot-209,641/pilot-090, đều Adaptive requirements có quote
visible nhưng không thuộc excerpt của node canonical được dẫn. Không dùng chúng
để hạ gate hoặc thay reference.

**22response qua kiểm tra cơ học không đồng nghĩa cứu22workflow hay tăng điểm.**
Một câu hỏi làm rõ có quote đúng vẫn có thể hỏi sai thông tin; generator/verifier
và judge chưa được cải thiện về ngữ nghĩa bởi task này. Giữ nguyên toàn bộ score
và status T117, không gán lại type/quality cho historical rows.

Artifacts ignored:

- `tmp/t113c/offline-replay.json`: đủ158rows, call/case/method, hashes và transitions.
- `tmp/t113c/replay-command.ps1`: audit command read-only nạp saved data + package APIs.
  SHA `194b2bebfb320f0ef958d9f9a1d87993cea39f4db487b3b00ed86b144d0862df`.
- Replay JSON SHA `df61000d756a5368fc9046b977b2fa3201dbc59acd81cd19d5ca37aea796ee4a`.
- `tmp/t113c/preservation.json`: source/input/artifact hashes.
- `tmp/t113c/verification.json`: root/focused/lint/types/schema parity và hashes;
  không chứa raw prompt/output hoặc credential.

## 4. Bảo toàn kết quả cũ

Rehash **355/355 archived inputs PASS** với embedded execution overlay;
**11/11 original raw/report/judge/source-label artifacts PASS** theo auditv2.
Gold300 và canonical bundle không thay; production source resolver đã load/verify
bundle khi replay. ZIP SHA vẫn
`25d27800e5dfdd84b3d25f9327162cd8963e22e97a6ec058b5401605f830fd86`;
overlay SHA vẫn
`587a661a86cf0c71588c6c82fd8b4c71dac52d14368b72be0fd3f7c3d94243ab`;
Gold SHA vẫn
`ada60627dedd467ab8efb8dba9acfb85a9e6ffda02c3f4a47299427e3efd8f7c`.

Bốn existing source inputs đã khác runtime freeze cũ: diagnostics.py,
clarification.py, clarification_grounding.py, structured.py; thêm source_witness.py.
Expected drift, **không cập nhật old freeze để chạy model mới dưới hồ sơ cũ**.

## 5. Hướng tiếp, chưa tự mở live

T113C đã xong phạm vi code/provenance/diagnostics offline, không đóng T109/T116
quality hoặc chứng minh Adaptive vượt baseline. C2 vẫn là báo cáo lịch sử bất biến.

Ưu tiên một contract/controls riêng cho **cách model chọn node/quote và xác định
dữ kiện làm rõ thực sự cần thiết**, dùng chung bốn methods. Giữ source gates vừa
kiểm, không chuyển các response invalid thành accepted bằng nới luật. Cần giả
thuyết đơn, đối chứng âm/dương độc lập, fixed-context, profile/freeze mới và budget/
stop/gate được chốt trước live. Không mặc định nối T119/rebuild graph hoặc T120/
đổi router từ các lỗi shared này; T118 vẫn conditional, sources-first vẫn OFF.
