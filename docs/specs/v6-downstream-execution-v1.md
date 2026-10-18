# V6 downstream execution — T117B3c

14/10/2026. Implementation contract dưới ADR0085/protocol v6; không sửa
runtime, rubric, ngưỡng hay profile đã qua smoke ngày13/10.

## Receipt và execution overlay

Preflight offline phải kiểm SHA-256 của đúng lock/runtime freeze, sample và
manifest/report/cases/attempts/browser receipt/screenshot đã ghi ở báo cáo v6
smoke. Đọc lại gate từ records/journal, không tin riêng nhãn PASS trong report.
Reservation smoke phải trỏ đúng output/freeze, không resume. Mọi input trong
snapshot runtime cũ vẫn phải khớp. Không sửa snapshot cũ để thêm code mới.

Các module evaluation mới `v6_receipt.py`, `v6_development.py`, `v6_judgment.py`,
`v6_sources.py`, `v6_fixed.py`, `paired_statistics.py`, `v6_report.py` và
`v6_pipeline.py` được bổ sung ngoài snapshot đó; execution overlay mới pin riêng
chúng, source packet/random24 selection/source-review receipt và contract này.
Không cho thêm source runtime/API/web/baseline không được snapshot nhận diện.
Overlay là harness mới, không phải code đã tham gia smoke cũ. Không thay đổi
luồng xử lý câu hỏi hoặc tái diễn giải các kết quả âm thành quality PASS.

## Development generation

API `freeze_v6_development(root)` tạo overlay offline, không credentials
hoặc network; `validate_v6_development` kiểm lại receipt/runtime/overlay.
`run_v6_development` chỉ chạy khi explicit opt-in; reuse common/native runner và
diagnostic budget, không copy generator/retriever. Đúng50case ×4methods, thứ tự
interleaved seed20261013 hiện có. Max6400Qwen/32calls workflow/8h/timeout240s,
không carried counter/whole-case retry. Exclusive reservation ở protocol gốc,
không đổi output hay tạo overlay khác để reset. Lưu đủ200outcomes kể cả lỗi và
NOT_RUN, PRE/POST/trace và saved judge inputs. Report chỉ đo diagnostic completion,
không chất lượng pháp lý. Generation gọi0judge.

Global judge budget720 được enforce trước transport bởi `BoundedJudgeProvider`:
hai attempts/exact input, một lineage và saved PRE/POST dedupe, START/FINISH
fsync, deadline/streak/auth/config/model stops. Fixed12 dùng source packet đã
SOURCE_REVIEWED, nguồn nguyên điều+canonical metadata, source/sample hashes;
selection audit24 được khóa trước output. Generation cap72 và judge cap24 dùng
reservation riêng; một initial draft+verifier/case, không repair/regenerate.

`validate_v6_development` kiểm source packet/selection trước credentials/network.
Execution overlay pin các dependencies đã hoàn thiện và 335 runtime inputs cũ.
CLI `python -m edu_law_eval.v6_pipeline freeze|validate|run` nối cả mốc; action
run cần `--confirm-live-api`, kế thừa quyền user. Không freeze production khi
code còn sửa; một overlay/reservation/batch, không resume hoặc reset counters.
Batch development kể cả judge có chung deadline8h từ reservation generation;
fixed12 có deadline8h riêng. Semantic/schema failures giữ outcomes; fatal stop
không tự chạy lại. Judge provisional LEGACY; mẫu số giữ45grounded/method.

T124A bootstrap10000/seed20261010 resample cả family, weighted theo số cases;
CI95% và99,1667% cho6primary contrasts. Thiếu judge score giữ INCOMPLETE, không
tính CI trên selected pairs. Task tổng/final-quality không đóng từ phép đo này.

## Verification

TDD offline: altered/cross-profile/unknown receipt, input/addition drift, overlay
tamper, duplicate reservation ở output khác, opt-in trước credentials, cap và
denominator preservation. Revalidate frozen335inputs và replay receipt thật,
root pytest/Ruff/mypy. Không network trong unit tests; không sửa gold300.
