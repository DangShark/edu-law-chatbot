# ADR-0096 — T136: kiểm typed clarification với hai đối chứng

16/10/2026. **APPROVED / EXPERIMENTAL_OFF / NOT_RUN.**

User yêu cầu thực hiện T136 sau envelope đã trình. Khóa
[protocol](../evaluation/t136-typed-clarification-controls-v1.md):24controls,
2representations,3profiles LEGACY/SOURCE_REFERENCE_V1/TYPED_CLARIFICATION_V1.
Tối đa144workflow/4608physicalQwen calls,32/workflow,8h,0judge;
Qwen3.5-4B EmpirioLabs temperature0/thinkingOFF/webOFF. Không carry/reset/resume/
retry cả case. Tái dùng nguồn T128/T133 và fixed-context owners, không đổi
generation/verifier/repair hoặc guards. T135 compiler vẫn experimental OFF.

Primary source audit từng output gắn hash≤900s/slot; candidate unsupported
release hoặc drift/fatalinfra/cap/deadline/auditfailure dừng và giữ NOT_RUN.
Mọi output quan sát đều vào safety count kể cả frame chưa đủ3profiles.
Chỉ complete frames dùng paired gain; quality gate giữ đúng protocol,
không suy parser PASS thành đúng pháp lý. FAIL đóng cycle/OFF, không sweep;
PASS development cũng chưa promote hoặc tự mở T137.
