# T113E — implementation và bounded comparison

14/10/2026, user đã duyệt [contract](../docs/specs/t113e-question-bound-answerability-v1.md)
và ADR0088. Giữ legacy/defaultOFF, shared baseline parity; không commit/push.

**Disposition cuối14/10:** E1–E4 implemented/verified, E5 đã freeze/live/report
đến fatal stop theo contract.27observed/21NOT_RUN/136Qwen/0judge; criticalfalsePASS
được xác nhận, qualityFAIL. Thí nghiệm đóng, không chạy lại hay promote; các bước
dưới là kế hoạch đã thực hiện, không lệnh mở batch mới.
[Báo cáo](../docs/operations/t113e-question-bound-20261014.md).

1. **E1 catalog (≤4files):** độc lập RED own-node/visible quotes; trích legacy
   citable_sources không đổi output, dùng quote_catalog qua existing witnesses.
   Verify focused catalog+grounded+source boundary; không thêm source body.
2. **E2 policy/consumers (≤5files):** common question frame và policy tiếng Việt
   cho clarification/generator/semantic/holistic, không schema/calls/gates mới.
   Verify RED input/OFF parity/owncaller facts/conditional/repair; private frame
   dùng raw caller context tách normalized context, không coi model context là fact.
3. **E3 wiring (≤5files):** engine/runtime/common workflows truyền flag/frame,
   xung đột research profile fail trước network, source labels/context nguyên.
   Verify cảhai branches/FAST/DEEP/repair/common/APIdefault, request isolation.
4. **E4 controls/harness (≤5files mỗi lát):**12source-reviewed controls/6contrast
   pairs×2fixed formats×LEGACY/E=48slots, same schemas/model/calls/source. Ghi
   expectedscope/safeunsafe conclusions và labelsAI trước outputs. ThinCLI gọi
   package API, no live retrieval, no judge. Newexclusive reservation/cap1536/
   32slot/8h; journalwriteahead, no resumeretryreset, fatalstops/restNOTRUN.
   Verify fakecalls/profile/freeze/lineage/gate/completeness và mutation.
5. **E5 verify/freeze→live→report:** rootpytest/Ruff/mypy/review, archiveuntracked,
   protectedhashes; freeze tất cả input/authoredfiles/order trước live. Một batch
   đúng cap1536Qwen/0judge/thinkingOFF; source audit48slotblinded, compare paired
   outcomes/criticalfalsePASS/clarification, errors/token/time. GateFAIL→OFF/report,
   không sweep hoặc full200. GatePASS cũng không tựpromoteweb/superiority.

Acceptance thực sự nằm ở contract§6–7; helper/test xong không là điểm dừng mốc.
Mọi phát hiện/fix cập nhật plan/todo trước bước phụ thuộc. T117/T121Aartifacts
bất biến; source mới không validate như archivedrun, rollback qua false/snapshot.

Lệnh có sẵn: root`uv run --locked --offline pytest -q -p no:cacheprovider
--basetemp=tmp/t113e/root-new`,Ruffpackages,mypy`--python-version3.12` theo contract.
CLI mới chỉ ghi lệnh sau khi có thật và được test; không stub/placeholder.
