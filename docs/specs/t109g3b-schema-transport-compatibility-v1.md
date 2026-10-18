# T109G3B — đề xuất tương thích schema sinh JSON

Trạng thái: **APPROVED_DEVELOPMENT_ONLY**, user duyệt12/10/2026.
Điều chỉnh riêng wire/generation acceptance của
[premise-bound v1](t109g3b-premise-bound-review-v1.md), theo ADR-0074;
không bật profile cho web. Approval không là kết quả đã triển khai hoặc qua gate.

## Bằng chứng và vấn đề

G3B offline đạt nhưng schema đầy đủ bị model service từ chối trước output.
Control cùng endpoint/key/model với schema đơn giản HTTP200. Schema G3B với
benign smoke input vẫn HTTP400; thử các constructs riêng: `contains` và
`uniqueItems` HTTP400, `if/then`, `allOf`, `not`, `anyOf` HTTP200 trên các schemas
nhỏ đã thử. Đây là quan sát dịch vụ12/10, không khẳng định mọi tổ hợp của bốn
constructs sau luôn được hỗ trợ. Không suy ra model suy luận sai từ HTTP400.
[Receipt](../operations/t109-premise-bound-review-20261012.md).

Docs EmpirioLabs xác nhận model hỗ trợ JSON Schema nhưng không nêu đủ subset
keywords. Không lấy Draft2020-12-valid làm bằng chứng grammar provider chấp nhận.
[Model API](https://docs.empiriolabs.ai/models/qwen3-5-4b),
[error contract](https://docs.empiriolabs.ai/errors).

## Điều chỉnh đã duyệt

Tách **review acceptance contract** khỏi **generation grammar** chỉ trong
development premise profile. Không generic fallback ở transport hoặc đổi
schema của generator, router, judge hay legacy/source-first profiles.

- Server vẫn thực thi toàn bộ contract v1: strict index/type/ownership,
  unique indices/codes, ít nhất một RULE premise, status/check/code consistency,
  field bounds, semantic review/holistic và hai-attempt maximum. Chỉ output qua
  toàn bộ acceptance mới được dùng; không cắt field, đổi verdict hoặc retry FAIL.
- Grammar request giữ typed envelope, required fields/extra-forbid, enum và
  mọi bounds hiện có; kind/index/status bindings giữ khi provider chấp nhận.
  Không gửi `contains`/`uniqueItems` đã bị từ chối. Các invariants phụ thuộc
  chúng phải được giữ đầy đủ ở server và mô tả rõ trong prompt/correction.
- Không xóa keywords cơ học khỏi schema hiện tại: xóa `contains` trong một
  điều kiện `if` sẽ đổi nghĩa của điều kiện. Tạo generation schema riêng từ
  typed contract; test acceptance độc lập trên full schema + server validator.
- Prompt phân biệt grammar hỗ trợ lúc sinh với review contract bắt buộc;
  không nói grammar tương đương hoặc bảo đảm tất cả invariants. Catalog/source/
  question/claim và effective schemas giữ nguyên giữa hai attempts.
- Output grammar hợp lệ vẫn có thể FAIL acceptance; ghi diagnostics và giữ
  failures trong denominator. Không tự chuyển sang JSON mode/LLM khác nếu lỗi.

Thay đổi này **giảm mức ràng buộc tại thời điểm sinh** đối với các constructs
provider không nhận, không giảm mức kiểm tra lúc nhận output hay semantic gate.
Có rủi ro tăng output/correction failures; phải đo lại, không bảo đảm readiness.
Vì khác acceptance “wire/server cùng enforce” đã duyệt, user đã duyệt rõ
trước implementation; không coi là sửa syntax tương đương.

## Plan/todo thực hiện sau approval

1. Cập nhật ADR/spec acceptance về hai schemas; independent RED: grammar không
   có unsupported constructs, full validator vẫn bác toàn bộ invalid mutations,
   trường hợp grammar-valid nhưng missing/duplicate/wrong kind vẫn bị chặn.
2. Wiring/profile không đổi; focused/parity/root/Ruff/mypy, không mạng trong test.
   Không xóa tests của profile cũ hoặc sửa expected verdict để làm xanh.
3. Freeze version mới giữ nguyên8controls và mọi receipt lỗi. Tổng lượt G3B và
   transport controls đã dùng10/40; version tiếp tối đa30calls, gồm corrections.
   Không tăng thinking/output bounds hoặc whole-case retry để chọn kết quả.
4. Source audit mọi local/holistic output. Chỉ khi mọi positive/negative đúng,
   zero provider/output errors mới G4. Nếu vẫn lỗi, báo diagnosis/next decision;
   không promote default, đóng T109/C1 hoặc chạy so sánh chất lượng tiếp.

## Không thay đổi

Corpus ba quy chế, canonical PDFs, gold/scorer, AITeamVN encoder/index,
Tree/Graph/Mapping, native Hybrid/BookRAG routes, DeepSeek judge/data-building,
temperature0/thinkingOFF, default web và không Modal/ACD/finetune.
