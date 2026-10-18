# T117B3c2 / T124A — verification trước execution freeze

14/10/2026. B3c2 implementation và T124A offline COMPLETE; T117C/D live tiếp nối
trong cùng quyền user đã duyệt, chất lượng T109/T116 vẫn OPEN.

Judge720/24 physical attempts, max2/exact input, saved-stage rebind/dedupe,
write-ahead START/FINISH, auth/config/model/streak/deadline stops được kiểm thử.
Fixed12 có reservation/caps riêng, một initial generation+verifier; random24
chọn metadata trước outputs. [Nguồn đã rà](v6-fixed12-source-review-20261014.md)
gồm25entries/20trang canonical, USER_DELEGATED_AI.

T124A resample nguyên family10000/seed20261010, weighted cases, CI95% và
99,1667% cho6contrasts. Missing eligible score giữ INCOMPLETE; no-answer0,
không drop lỗi hoặc chọn subset. Report giữ các stage/denominators độc lập.

Verification: focused38PASS; root2329PASS/1existingStarlettewarning;
RuffPASS, mypy214sourcefilesPASS. Mutation `calls >= cap` thành `calls > cap`
làm test global720 FAIL đúng dự kiến; đã restore và root suite đạt.
Accepted smoke replay343inputsPASS/54historicalcalls; dry final overlay355inputs
PASS.335runtime inputs cũ nguyên, gold/source/protocol/receipt cũ không đổi.

Lỗi hạ tầng test đầu tiên: Windows từ chối pytest temp cũ WinError5; đã dùng
basetemp mới dưới tmp/t117, giữ artifact cũ. Không sửa source để né test lỗi.

Execution mới sẽ ở `tmp/t117/v6-development-20261014` và
`tmp/t117/v6-fixed12-20261014`, manifest/journals/raw outcomes được giữ.
Các test offline không chứng minh model accuracy hoặc Adaptive superiority.

Snapshot trước mọi sửa runtime tiếp theo:
`tmp/t117/v6-execution-inputs-20261014.zip`, SHA-256
`25d27800e5dfdd84b3d25f9327162cd8963e22e97a6ec058b5401605f830fd86`.
Đã mở lại kiểm355/355input digests + execution overlay (356entries) byte-exact;
baseline hashes uppercase/lowercase so theo giá trị digest, không sửa manifest.
Archive chứa bytes phiên bản đã đo, không credentials; không tự chứng minh
portable replay/quality hoặc đóng T126 toàn bộ.
