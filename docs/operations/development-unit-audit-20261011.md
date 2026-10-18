# T110C — audit đơn vị và protocol v2, 11/10/2026

**TECHNICAL_AUDIT_COMPLETE; SOURCE_ALIGNMENT_AND_USER_REVIEW_PENDING.**
Đã thực hiện bước tiếp theo của T115B/C offline. Chưa gọi EmpirioLabs/DeepSeek,
chưa đo chất lượng và chưa tự duyệt protocol/gold. T110/T115 tổng thể vẫn mở.

## Phát hiện và sửa

Bridge cũ kiểm target và descendants, bỏ qua đoạn mở đầu khoản dù nó đã có trong
chunk của điểm con. Gold requirement có thể gồm chính khoản mở đầu và điểm con;
đủ text nhưng bridge không mang ancestor excerpt vào visibility check.

Đã sửa `canonical_chunk_bridge.py`: thêm **legal ancestors cùng địa chỉ document/
segment/Điều** vào candidate excerpts, vẫn kiểm toàn source excerpt/fragments.
Không dùng ID/title metadata để credit; không thêm source text vào chunk/prompt.
Không nhận sibling, document root/part hoặc node văn bản khác. Citation chỉ nhận
ancestor khi text thật đã hiện trong chunk. Không hardcode câu hỏi/case/gold IDs.

RED2FAIL → focusedGREEN28PASS. Mutation tắt ancestor condition →3FAIL,
restore SHA-256 `F52686614118711D36CC377E572E9E0E7FB26E36E105E2B7F5B493CFD09BE829`.
Receipt T115B/C cũ giữ nguyên: nó dùng bridge hash trước fix, không rewrite kết quả.

## Source availability — không phải điểm retrieval

Gom **toàn bộ** text kho cùng document, dùng exact full-fragment scorer rules để
audit required support groups. Không retrieval, không giới hạn top5/36000, không
LLM và không source selection theo gold ở runtime. Chỉ eval-side diagnostic.

| Kho/mẫu | Trước fix: cases chưa đủ | Sau fix: cases chưa đủ |
|---|---|---|
| Frozen50:45grounded | pilot-005,229,299 | pilot-005 |
| Development300:268grounded | pilot-001,005,009,214,229,289,299 | pilot-001,005,009 |

All-store article/family visibility đạt tất cả requirement groups của45/268
cases tương ứng. Đây không là Recall@5, benchmark score hoặc human legal review.
Không dùng các con số này để hứa runtime retrieval đạt100%.

## Hạn chế còn lại: header không nằm trong chunk body

| Case | Canonical address | Fragments không thấy trong toàn body native |
|---|---|---|
| pilot-001 | 2010,Điều42 | Chỉ tiêu đề Điều42 (1/37 fragments) |
| pilot-005 | 2022,Điều22 | Chỉ tiêu đề Điều22 (1/29 fragments) |
| pilot-009 | 2014,Điều41 | Chỉ tiêu đề Điều41 (1/30 fragments) |
| pilot-009 | 2022,Điều44 | Chỉ tiêu đề Điều44 (1/35 fragments) |

2010,Điều49 củapilot-009 không thiếu fragments. Các body fragments của bốn Điều
trên đều có trong kho native, nhưng scorer full-node đòi cả title. Vì vậy không
gọi đây là thiếu căn cứ pháp lý thực chất hoặc lỗi trả lời baseline. Canonical
addresses/title metadata được gửi riêng trong prompt, nhưng metric2.2 hiện chỉ
credit text; không tự nới metric để credit annotation.

Đây là lý do chưa mở quality comparison chính. Ba lựa chọn cần review:

1. Đồng nhất xử lý source/header ở artifacts/context của mọi methods trước run,
   giữ native algorithms, pin artifacts mới và bảo toàn lịch sử; cần plan rõ cho
   index/graph provenance, không patch text mà giữ vectors/hash cũ.
2. Thêm common visible-source/claim-span view versioned, áp dụng cả bốn methods,
   giữ native2.2 reports; phải review criterion/fixtures trước outputs, không bỏ
   title theo gold hoặc làm unit riêng lớn hơn cho Adaptive.
3. Giữ hiện trạng chỉ để development diagnostic, công bố source/header/granularity
   confound; không dùng thứ hạng đó làm bằng chứng phương pháp vượt baseline.

Không tự chọn cách1/2 hoặc sửa các repo ngoài workspace. Protocol v2 giữ cảnh báo
và sample nguyên vẹn; chưa chạy inference nên review không dựa trên method thắng.

## Unit size và search-budget audit

Native512 chunks:216/127/169 theo2010/2014/2022. Adaptive164 articles:60/50/54.
BookRAG726 families:281/212/233. Số families không là số group cuối/query.

| Catalog text UTF-8 | Min | Median | P95 | Max | Tổng bytes |
|---|---:|---:|---:|---:|---:|
| Native chunks | 82 | 622 | 1846,60 | 2273 | 393717 |
| Canonical articles | 87 | 1879,50 | 5863,25 | 8827 | 384587 |
| Canonical families (`resolve_group`) | 21 | 303 | 1638 | 5211 | 383853 |

Không catalog unit đơn nào >36000. Family text không gồm ranking path prefix;
cuối query có grouped units khác. Native vs article @5 rất khác granularity;
fixed selected-text budget/final-context coverage phải báo song song.

Native top_k100 là adaptation từfinal5, B2 candidate breadth100. Internal Hybrid
candidateLimit20/lane/document, weighted RRF1/10, route/planner/escalation thật
khác native. Cùng36000evidence-text bytes không có nghĩa bằng search depth, prompt
tokens, số calls hoặc CPU/GPU. DEEP non-thinking role16384 chung không bật thinking.

## Provenance

Read-only inventory xác minh57 source/artifact files của native checkouts; bundle
loader kiểm hashes/canonical PDFs/encoder/mapping và không nạp model.
Native graph `humanReviewed=false`, không tự nâng trạng thái bằng audit text.

- Canonical Tree SHA-256:
  `FD8E0D00D2DEFF68D1B02ED63F9783B2769B725D4175866477881EFB5B373E44`.
- BookRAG bundle manifest SHA-256:
  `875B28B7B081873D6D79FA55363CC2C295E39A31671E900688E8AE6B30BC1FC4`.
- Internal Hybrid manifest SHA-256:
  `5969A5B7AAAA70879A17199DC178B730DC0624A4B4D78E08363182430C77C682`.
- Digest của inventory57fileHashes (JSON sort_keys,separators=(',',':')):
  `5052698ea49ceaa5198d914ca44a9d21cd9b38167d7a9ae588c5f602ff685548`.
  File-level hashes ở `tmp/t115/baseline-inventory-v1.json`; không hash credential.

Không đổi source PDF,Tree/Graph/Mapping/index hoặc native checkout. Sửa bridge chỉ
ở eval_harness; production web/defaults và lịch sử scorer giữ nguyên.

## Freeze và verification

[Protocol v2 để duyệt](../evaluation/empiriolabs-development-protocol-v2.md).
Freezer offline đã tạo `tmp/t110/protocol-v2`; CLI freeze và common-protocol loader
PASS, sample bằng v1 nguyên byte, bốn file v1 và57 native files không đổi.
Status DEVELOPMENT_PROTOCOL_PENDING_REVIEW, không tự nâng APPROVED.

- Protocol snapshot SHA-256:
  `3f9669f480017e5157234af515f5be05c590a2ddf3e89250a889a8401f0babed`.
- Lock manifest SHA-256:
  `33cbd46f5cc305f2db71241e3ccb1ad42da413d7cdc5ef4314c48a01abdd5f3c`.
- Bridge/common workflow focused28PASS, freeze/runner fixtures19PASS;
  root **1432PASS**, một warning Starlette/httpx deprecation,88,14s.
- Ruff all3packages PASS; strict mypy Python3.12 **181sourcefiles PASS**.
- Mutation3FAIL rồi restore đúng bridge hash; không đổi scorer/gold/thresholds.
  Không đánh dấu review/live gate hoàn tất bằng test PASS.

T110C còn user decision về source/header treatment, unit/search-budget adaptations
và statistical contrasts. T109 role/dev/web live receipts và T116 human judge
calibration vẫn còn. Không khởi chạy comparison200pairs/judge theo lệnh cũ chỉ
vì snapshot v2 đã tồn tại.
