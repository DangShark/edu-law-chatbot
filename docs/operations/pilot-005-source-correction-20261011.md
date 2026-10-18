# Sửa candidate pilot-005 theo nguồn canonical

Ngày: 11/10/2026. Phạm vi: sửa riêng một development candidate theo yêu cầu
người dùng; không phê duyệt gold, không sửa retrieval/scorer để tăng điểm.

## Đối chiếu nguồn

Đã xem trực quan trang PDF **21** của bản scan canonical 3626/2022 (trang in 20),
và đối chiếu các khoản với `data/processed/clean-tree-v1-1.json`.
SHA-256 PDF: `b0f0a386357987dfc6610ebec504979ef998c1ca5dce03bfe579076fe1ddbf2f`.

- Khoản 1 Điều 22: kết quả học tập ở cơ sở đào tạo trong và ngoài nước được
  đơn vị đào tạo xem xét công nhận, chuyển đổi sang tín chỉ của chương trình
  đang theo học.
- Khoản 2 Điều 22: Hội đồng chuyên môn của đơn vị đào tạo xem xét quyết định
  trên cơ sở đối sánh chuẩn đầu ra, nội dung và khối lượng học tập, cách thức
  đánh giá học phần và các điều kiện bảo đảm chất lượng.

Đáp án cũ về khả năng được xem xét không sai về nguyên tắc, nhưng chỉ bám đoạn
mở đầu Điều 22 và chưa thể hiện đầy đủ cơ chế ở khoản 1–2. Không coi nội dung
đoạn mở đầu về thủ trưởng đơn vị là sai; tránh đồng nhất nó với mọi quyết định
công nhận mà bỏ Hội đồng chuyên môn.

## Thay đổi

Giữ nguyên câu hỏi, `caseId`, `questionFamilyId`, `DIRECT` và
`CANDIDATE_UNREVIEWED`. Đáp án và ba required claims nay nêu rõ khả năng xem xét,
cơ quan/tiêu chí xem xét, và không bảo đảm công nhận một học phần cụ thể chỉ từ
dữ kiện câu hỏi. Hai evidence trích nguyên văn riêng khoản 1 và khoản 2, cùng
canonical PDF page21, thay evidence whole-article.

Coverage chuyển sang `MULTI_PASSAGE_ONE_DOCUMENT`, `PROSE`; không gán EXCEPTION
cho hai khoản được dùng. Scope note giới hạn câu hỏi ở nguyên tắc xem xét,
không hỏi số tín chỉ tối đa hoặc trường hợp trao đổi sinh viên ở khoản 3–4.
Support options tương ứng: claim1 dùng khoản1, claim2 dùng khoản2, claim3 dùng
cả hai. Không dùng câu trả lời hoặc điểm của phương pháp để chọn evidence.

Đây là sửa annotation theo nội dung câu hỏi/nguồn, không phải giải pháp tổng
quát cho vấn đề header/full-node của metric. Kiểm tra máy không thay thế duyệt
ngữ nghĩa của người biên soạn.

## Integrity và phiên bản

- SHA-256 dataset trước: `6cbba2df562d0cfe7c5a8f30d0f38294d1e975a5e6b85dc7460b282844ab329f`.
- SHA-256 dataset sau: `ada60627dedd467ab8efb8dba9acfb85a9e6ffda02c3f4a47299427e3efd8f7c`.
- So sánh hash JSON object đã chuẩn hóa: chỉ `pilot-005` thay đổi; **299/300**
  bản ghi còn lại giữ nguyên.
- **16/16** file bảo vệ giữ nguyên byte/hash: tám file của hai snapshot v1/v2,
  ba canonical PDF, Tree v1.1, Graph v4.2/v5 và Mapping v4.2/v5.
- Snapshot v1/v2 vẫn mô tả nguồn cũ; loader từ chối cả hai với
  `Frozen source/sample/protocol drift` khi dùng dataset hiện tại, đúng contract.
  Không ghi đè locks hoặc tự freeze/duyệt snapshot mới.

Con số thiếu credit 1/45 trong audit T110C là kết quả **trước lần sửa này**.
Cần audit lại annotation/source availability và khóa snapshot mới trước lượt
so sánh tiếp theo; không relabel điểm cũ hoặc coi sửa candidate là cải thiện
chất lượng retrieval. T110/T111 tổng thể vẫn mở.

## Verification offline

- Test contract mới đã tái hiện trước sửa: 1 FAIL, 2 PASS; sau sửa cùng test
  protocol/sample: **17 PASS**.
- JSON Schema Draft 2020-12: **300/300** candidate hợp lệ.
- Hai quote khớp text node Tree, page/path và SHA-256 PDF; assertion tự động PASS.
- Ruff ba package PASS; mypy ba source package PASS (**181 source files**).
- Full regression: **1435 PASS**, một warning deprecation có sẵn từ
  Starlette/httpx TestClient; không bỏ hoặc hạ ngưỡng test.
- `git diff --check` trên các tài liệu/task được sửa PASS.

Lần chạy focused đầu sau sửa có 13 setup errors do thư mục cha `tmp/t111/`
chưa tồn tại; đã tạo đúng thư mục và chạy lại đủ 17 test PASS, không né test.

Không đọc credential, gọi API/judge, deploy Modal, fine-tune/ACD hoặc ghi
checkout baseline bên ngoài workspace. Không sửa corpus/index/runtime prompts.
