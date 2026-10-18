# ADR-0082 — tiếp sáu slot NOT_RUN, không reset smoke v5

ACCEPTED,13/10/2026. User trả lời: “Duyệt tiếp 6 slot, giữ counter và hồ sơ cũ”.

[Run gốc](../operations/v5-technical-smoke-20261013.md) dừng INPUT_DRIFT sau4slot
pilot-002,20Qwencalls, vì freeze tính nhầm generatedNexttypes. Report gốc SHA256
`07bd47f1d94593777a0462b789e2e6ab46f04ba5cb0b3755d31fd0296529d922`, manifest
`592b60e38ab297203c13172d0872dd63adac479dec79f0e134c045a253fd63c5` giữ nguyên.

Cho phép continuation **chỉ6NOT_RUN**:pilot-146×4methods,pilot-019Adaptive và
outside-scopeAdaptive. Counter bắt đầu20, tổng cap320/remaining≤300; mỗislot32,
8h từ reservation ban đầu, không reset bằng directory mới. Exclusive continuation
reservation, original attempts1–20 bất biến, newcalls21+; full10rows báo segmented
freeze. Không chạy lại4slots, best-of, hoặc tự coi originalFAIL thànhPASS.

Freeze mới chỉ cho thay đổi harness: diagnostic budget/protocol/continuation/CLI
và bỏ đúng generated`apps/web/next-env.d.ts` khỏi futureinputselection. Mọi RAG
businesslogic/prompt/provider/API/nativebaseline/corpus/index/realwebconfig phải
giữ nguyên; drift ngoài allowlist dừng trước inference. Old/new hashes ghi rõ.
Không sửa protocolv5/lock/ADR0081; thêm runtime snapshot/linkage/approval này.
Không đổi model/role/thinking/verifier/tolerance hoặc dùng gold vào workflow.

Sau sixslots phải kiểm full10 technical/behavior/source/lineage; chưa auto mở
development hoặc judge. T109/T116quality vẫnOPEN. Quyền development/fixed12 có
điều kiện theo ADR0081, không trở thành permission reset smoke từ ADR này.
